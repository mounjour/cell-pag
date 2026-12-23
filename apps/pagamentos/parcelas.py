"""Edição de uma parcela: data, valor e "valor a mais".

``valor_previsto`` continua sendo o que se cobra (mensagem, Pix e telas já leem dele); o ajuste fica em
``acrescimo`` para que, ao recalcular o contrato, o valor a mais não se perca: previsto = base + acrescimo.
"""

import datetime
from decimal import Decimal

from django.db import transaction
from django.db.models import Exists, OuterRef, Q

from .acordos import Aviso, _renovar_pix
from .models import Acordo, Pagamento, Vencimento
from .recorrencia import primeira_cobranca_para_vencimento


class ParcelaInvalida(Exception):
    """Edição que não pode ser aplicada (a mensagem já é para o usuário)."""

    def __init__(self, mensagem: str, campo: str | None = None):
        super().__init__(mensagem)
        self.campo = campo  # campo do formulário que causou o erro: é ele que fica vermelho


def valor_base(vencimento: Vencimento) -> Decimal:
    """Valor da parcela sem o ajuste."""
    return vencimento.valor_previsto - vencimento.acrescimo


def motivo_para_nao_editar(vencimento: Vencimento) -> str:
    if vencimento.contrato.quitado:
        return "O contrato já está quitado."
    if vencimento.status == Vencimento.Status.PAGO:
        return "Esta parcela já está paga."
    return ""


@transaction.atomic
def editar_parcela(
    vencimento: Vencimento, *, data_vencimento: datetime.date, valor_base: Decimal,
    acrescimo: Decimal = Decimal("0.00"), motivo: str = "", autor=None,
) -> list[Aviso]:
    """Aplica data, valor base e ajuste. Levanta ``ParcelaInvalida``. Devolve avisos sobre o Pix."""
    vencimento = Vencimento.objects.select_for_update().select_related("contrato").get(pk=vencimento.pk)
    if texto := motivo_para_nao_editar(vencimento):
        raise ParcelaInvalida(texto)
    valor_base = valor_base.quantize(Decimal("0.01"))
    acrescimo = acrescimo.quantize(Decimal("0.01"))
    novo_previsto = valor_base + acrescimo
    if novo_previsto <= 0:
        raise ParcelaInvalida(
            "Com este desconto a parcela fica zerada ou negativa. O valor precisa ser maior que zero." if valor_base > 0
            else "O valor da parcela precisa ser maior que zero.",
            "acrescimo" if valor_base > 0 else "valor_base",
        )
    if novo_previsto < vencimento.valor_pago:
        raise ParcelaInvalida(
            f"A parcela já recebeu R$ {vencimento.valor_pago:.2f}".replace(".", ",") + ". O valor não pode ficar abaixo disso.",
            "valor_base",
        )

    mudou_valor = novo_previsto != vencimento.valor_previsto
    mudou_data = data_vencimento != vencimento.data_vencimento
    if mudou_data:
        vencimento.data_original = vencimento.data_original or vencimento.data_vencimento
        vencimento.data_vencimento = data_vencimento
        vencimento.juros_abonado = Decimal("0.00")  # o juros recomeça a contar da nova data
    vencimento.valor_previsto = novo_previsto
    vencimento.acrescimo = acrescimo
    vencimento.acrescimo_motivo = motivo.strip()[:120] if acrescimo else ""
    vencimento.aplicar_valor_pago(vencimento.valor_pago, salvar=False)
    vencimento.save()
    avisos = []
    if mudou_data:
        avisos.extend(_reagendar_proximas(vencimento, autor))
    if mudou_valor or mudou_data:
        avisos.extend(_renovar_pix(vencimento, "Parcela editada", autor))
    return avisos


def segue_sequencia(contrato) -> bool:
    """Mudar a data de uma parcela leva junto as seguintes: diária, semanal e quinzenal de 15 em 15 dias.

    Mensal e quinzenal em dias fixos do mês ficam de fora: ali a data mudada vale só para aquela parcela.
    """
    estruturas = (contrato.Estrutura.DIARIA, contrato.Estrutura.SEMANAL, contrato.Estrutura.QUINZENAL)
    return contrato.estrutura in estruturas and not contrato.dias_cobranca_mes


def _reagendar_proximas(vencimento: Vencimento, autor=None) -> list[Aviso]:
    """Reagenda a sequência a partir de uma parcela cuja data mudou.

    A alteração passa a ser o novo marco do contrato, para que parcelas ainda não geradas também sigam
    o intervalo. Ficam como estão as parcelas já pagas, as que receberam baixa e as prorrogadas em acordo.
    """
    contrato = vencimento.contrato
    if not segue_sequencia(contrato):
        return []

    contrato.primeira_cobranca = primeira_cobranca_para_vencimento(
        vencimento.data_vencimento, vencimento.numero - 1, contrato.estrutura
    )
    contrato.atualizar_data_prevista_quitacao(salvar=False)
    contrato.save(update_fields=["primeira_cobranca", "data_prevista_quitacao", "atualizado_em"])

    avisos = []
    # Subconsulta, não ``pagamentos__isnull``: o PostgreSQL recusa FOR UPDATE no lado nulo de um LEFT JOIN.
    posteriores = (
        Vencimento.objects.select_for_update()
        .filter(
            ~Exists(Pagamento.objects.filter(vencimento=OuterRef("pk"))),
            ~Exists(Acordo.objects.filter(vencimento=OuterRef("pk"), tipo=Acordo.Tipo.NOVA_DATA, desfeito_em__isnull=True)),
            contrato=contrato, numero__gt=vencimento.numero,
        )
        .exclude(status=Vencimento.Status.PAGO)
        .order_by("numero")
    )
    for posterior in posteriores:
        nova_data = contrato.data_da_parcela(posterior.numero)
        mudou = posterior.data_vencimento != nova_data
        if not mudou and posterior.data_original is None:
            continue
        # Sem ``data_original``: isso é calendário, não prorrogação; editar o contrato ainda pode mover.
        posterior.data_original = None
        campos = ["data_vencimento", "data_original", "atualizado_em"]
        if mudou:
            posterior.data_vencimento = nova_data
            posterior.juros_abonado = Decimal("0.00")
            campos.append("juros_abonado")
        posterior.save(update_fields=campos)
        if mudou:
            avisos.extend(_renovar_pix(posterior, "Calendário alterado", autor))
    return avisos


def _pix_desatualizado(venc) -> bool:
    """Pix estático aberto cujo valor (sem juros do atraso) ou data não bate mais com a parcela."""
    from django.conf import settings

    from .models import CobrancaCora

    if settings.PIX_MODO != "estatico":
        return False
    pix = CobrancaCora.objects.filter(vencimento=venc).exclude(
        status__in=(CobrancaCora.Status.PAGO, CobrancaCora.Status.CANCELADO)
    ).first()
    return pix is not None and (pix.data_vencimento != venc.data_vencimento or pix.valor - pix.juros != venc.saldo)


def realinhar_calendario(contrato, anterior) -> None:
    """Quando a edição muda o calendário de um contrato que já tem baixa, não pula datas.

    As parcelas com baixa guardam a data antiga, mas o calendário é contado desde a parcela 1:
    a data nova podia cair no número de uma parcela já paga e sumir. Aqui a primeira parcela
    depois da última com baixa recebe a primeira data do calendário novo posterior à data dela.
    A ``primeira_cobranca`` é deslocada para as parcelas ainda não geradas seguirem a mesma conta.
    """
    campos = ("estrutura", "primeira_cobranca", "dias_cobranca_mes")
    if contrato.quitado or not contrato.primeira_cobranca:
        return
    if all(getattr(contrato, campo) == getattr(anterior, campo) for campo in campos):
        return
    ultima = (
        contrato.vencimentos.filter(Q(status=Vencimento.Status.PAGO) | Q(pagamentos__isnull=False))
        .order_by("-numero")
        .first()
    )
    if ultima is None:
        return

    posicao = 1
    while (proxima := contrato.data_da_parcela(posicao)) <= ultima.data_vencimento:
        posicao += 1
    contrato.primeira_cobranca = primeira_cobranca_para_vencimento(
        proxima, ultima.numero, contrato.estrutura, contrato.dias_cobranca_mes
    )
    contrato.save(update_fields=["primeira_cobranca", "atualizado_em"])


def ressincronizar_parcelas_em_aberto(contrato) -> int:
    """Depois de editar o contrato, leva valor e data novos às parcelas ainda sem baixa.

    Mantém o ``acrescimo`` de cada parcela e não mexe em parcela prorrogada em acordo
    (``data_original``) nem em parcela já paga ou com pagamento. Devolve quantas mudaram.
    """
    if contrato.quitado or contrato.valor_parcela is None:
        return 0
    mudadas = 0
    for venc in contrato.vencimentos.exclude(status=Vencimento.Status.PAGO).filter(pagamentos__isnull=True):
        novo_valor = contrato.valor_parcela + venc.acrescimo
        nova_data = venc.data_vencimento if venc.data_original else contrato.data_da_parcela(venc.numero)
        if novo_valor == venc.valor_previsto and nova_data == venc.data_vencimento:
            if _pix_desatualizado(venc):  # parcela certa, mas o código Pix guardado ficou com valor ou data antigos
                _renovar_pix(venc, "Contrato editado")
            continue
        venc.valor_previsto = novo_valor
        venc.data_vencimento = nova_data
        venc.save(update_fields=["valor_previsto", "data_vencimento", "atualizado_em"])
        _renovar_pix(venc, "Contrato editado")
        mudadas += 1
    return mudadas
