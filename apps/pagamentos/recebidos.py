"""Pix recebidos direto na Cora (transferência comum) que ainda não viraram baixa no sistema.

O webhook da Cora só avisa dos QR codes gerados pelo sistema. Quem paga pela chave Pix cai no extrato,
sem parcela ligada. Aqui o extrato é lido (só leitura), cada entrada vira um `RecebimentoCora` e o sistema
sugere de quem é (pelo CPF e, na falta dele, pelo nome) para a equipe registrar o pagamento com um clique.
"""

import datetime
import logging
import re
import unicodedata

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from . import cora_api
from .models import CobrancaCora, Pagamento, RecebimentoCora
from .pix_cora import PREFIXO_BAIXA_AUTOMATICA

logger = logging.getLogger("pagamentos.recebidos")

PREFIXO_BAIXA_EXTRATO = "Baixa automática pelo extrato da Cora"
#: Só entradas recentes recebem baixa sozinhas; as mais antigas ficam para a equipe conferir.
JANELA_BAIXA_AUTOMATICA = datetime.timedelta(hours=36)

_CHAVE_SINCRONIA = "recebidos_cora_sincronizado"
_TTL_SINCRONIA = 300  # no máximo uma consulta ao extrato a cada 5 minutos


def sincronizar(dias: int = 30, forcar: bool = False) -> str:
    """Traz as entradas Pix do extrato para o banco. Devolve o texto do erro ("" quando deu certo)."""
    if settings.CORA_PROVIDER != "cora":
        return ""
    if not forcar and cache.get(_CHAVE_SINCRONIA):
        return ""
    hoje = timezone.localdate()
    try:
        entradas = cora_api.listar_extrato(hoje - datetime.timedelta(days=dias), hoje + datetime.timedelta(days=1))
    except cora_api.CoraErro as exc:
        return f"Não consegui consultar o extrato da Cora agora: {exc}"

    # O cache evita consultas repetidas, mas não é uma trava: duas execuções
    # podem passar por aqui ao mesmo tempo. O get_or_create abaixo é a barreira
    # definitiva, apoiada pelo unique=True de entrada_id.
    existentes = set(RecebimentoCora.objects.values_list("entrada_id", flat=True))
    novas = [e for e in entradas if e["id"] not in existentes and e["tipo"] == "PIX"]
    # Pagamento de um QR do próprio sistema já tem baixa pelo webhook: não entra na lista.
    de_qr = _entradas_de_qr(novas)
    for entrada in sorted(novas, key=lambda e: e["recebido_em"]):  # a mais antiga quita primeiro
        recebimento, criado = RecebimentoCora.objects.get_or_create(
            entrada_id=entrada["id"],
            defaults={
                "valor": entrada["valor"], "recebido_em": entrada["recebido_em"],
                "tipo": entrada["tipo"], "nome": entrada["nome"], "documento": entrada["documento"],
            },
        )
        if not criado:
            continue
        de_fatura = entrada["id"] in de_qr
        if de_fatura:
            recebimento.situacao = RecebimentoCora.Situacao.VINCULADO
            recebimento.tratado_em = timezone.now()
            recebimento.save(update_fields=["situacao", "tratado_em"])
        if not de_fatura:
            _tratar_entrada_nova(recebimento)
    cache.set(_CHAVE_SINCRONIA, True, _TTL_SINCRONIA)
    return ""


def _faturas_sem_entrada() -> list[CobrancaCora]:
    """Faturas (QR) da Cora pagas cuja entrada no extrato ainda não foi reconhecida.

    Só vale a fatura que a própria Cora confirmou (com baixa pelo webhook ou marcada como duplicidade). O registro
    marcado como pago por uma baixa do extrato ou pelo código estático não é fatura paga: se contasse, o próximo Pix
    de mesmo valor sumiria da lista sem gerar pagamento. Cada fatura corresponde a uma única entrada.
    """
    desde = timezone.now() - datetime.timedelta(days=45)
    faturas = []
    pagas = (CobrancaCora.objects.filter(status=CobrancaCora.Status.PAGO, pago_em__gte=desde)
             .exclude(cora_id__isnull=True).exclude(cora_id="").select_related("vencimento__contrato__cliente"))
    for fatura in pagas:
        baixas = Pagamento.objects.filter(vencimento=fatura.vencimento_id, observacao__contains=f"({fatura.cora_id})")
        if not (fatura.duplicada or baixas.exists()):
            continue
        if RecebimentoCora.objects.filter(pagamento__in=baixas).exists():
            continue  # a equipe já ligou uma entrada a esta baixa
        faturas.append(fatura)

    # Entradas já reconhecidas como de QR (registradas sem pagamento ligado) ocupam a fatura delas.
    reconhecidas = RecebimentoCora.objects.filter(
        situacao=RecebimentoCora.Situacao.VINCULADO, pagamento__isnull=True, recebido_em__gte=desde,
    ).order_by("recebido_em")
    for item in reconhecidas:
        _consumir_fatura(faturas, item.valor, item.recebido_em, item.documento)
    return faturas


def _consumir_fatura(faturas: list, valor, recebido_em, documento: str) -> bool:
    """Tira da lista a fatura de mesmo valor, paga até 2 dias antes ou depois e do mesmo CPF (a mais próxima)."""
    candidatas = [
        f for f in faturas
        if f.total_pago == valor and abs((f.pago_em - recebido_em).total_seconds()) < 2 * 86400
        and (not documento or f.vencimento.contrato.cliente.cpf == documento)
    ]
    if not candidatas:
        return False
    faturas.remove(min(candidatas, key=lambda f: abs((f.pago_em - recebido_em).total_seconds())))
    return True


def _entradas_de_qr(entradas: list[dict]) -> set[str]:
    """Ids das entradas novas do extrato que são o pagamento de um QR do sistema."""
    from apps.clientes.models import Cliente

    if not entradas:
        return set()
    faturas = _faturas_sem_entrada()
    em_ordem = sorted(entradas, key=lambda e: e["recebido_em"])
    # Primeiro quem tem o CPF do cliente da fatura.
    de_qr = {
        e["id"] for e in em_ordem
        if e["documento"] and _consumir_fatura(faturas, e["valor"], e["recebido_em"], e["documento"])
    }
    # Depois quem não dá para identificar (sem CPF, ou CPF de fora do cadastro: um parente pagando o QR).
    # CPF de outro cliente não entra: é o pagamento da parcela dele.
    cpfs = set(Cliente.objects.values_list("cpf", flat=True))
    de_qr |= {
        e["id"] for e in em_ordem
        if e["id"] not in de_qr and e["documento"] not in cpfs - {""}
        and _consumir_fatura(faturas, e["valor"], e["recebido_em"], "")
    }
    return de_qr


def _tratar_entrada_nova(recebimento: RecebimentoCora) -> None:
    """Entrada nova: se já foi registrada à mão, só liga; se for recente e clara, dá a baixa sozinha."""
    try:
        registrado = _pagamento_ja_registrado(recebimento)
        if registrado is not None:
            vincular(recebimento.pk, registrado, None)
        elif timezone.now() - recebimento.recebido_em <= JANELA_BAIXA_AUTOMATICA:
            baixar_automaticamente(recebimento)
    except Exception:  # uma entrada com problema não pode travar as outras
        logger.exception("Falha ao tratar a entrada %s do extrato", recebimento.entrada_id)


def _pagamento_ja_registrado(recebimento: RecebimentoCora):
    """Pagamento Pix do mesmo CPF, no mesmo dia e com o mesmo total (parcela + juros): foi registrado à mão.

    A baixa feita pelo webhook não conta: ela pertence à entrada do QR dela, reconhecida em :func:`_entradas_de_qr`."""
    if not recebimento.documento:
        return None
    dia = timezone.localtime(recebimento.recebido_em).date()
    candidatos = Pagamento.objects.filter(
        contrato__cliente__cpf=recebimento.documento, data_pagamento=dia, forma=Pagamento.Forma.PIX,
    ).exclude(recebimentos_cora__isnull=False).exclude(observacao__startswith=PREFIXO_BAIXA_AUTOMATICA)
    return next((p for p in candidatos if p.valor_pago + p.juros_pago == recebimento.valor), None)


def estornar_liberando_extrato(pagamento) -> bool:
    """Estorna a baixa e devolve o Pix do extrato para \"A registrar\" (senão sumiria da lista sem ter pagamento).

    Devolve se a baixa havia transportado saldo para parcelas seguintes."""
    RecebimentoCora.objects.filter(pagamento=pagamento).update(
        situacao=RecebimentoCora.Situacao.NOVO, pagamento=None, tratado_em=None, tratado_por=None,
    )
    return bool(pagamento.estornar())


def ligar_entrada_ao_pagamento(pagamento, usuario):
    """Pagamento Pix registrado à mão (tela ou chat) depois de a entrada já estar na lista: liga as duas.

    Só liga quando é inequívoco: mesmo CPF, mesmo dia, mesmo total (parcela + juros) e uma única entrada."""
    cpf = pagamento.contrato.cliente.cpf
    if pagamento.forma != Pagamento.Forma.PIX or not cpf:
        return None
    candidatos = [
        r for r in RecebimentoCora.objects.filter(situacao=RecebimentoCora.Situacao.NOVO, documento=cpf, valor=pagamento.valor_pago + pagamento.juros_pago)
        if timezone.localtime(r.recebido_em).date() == pagamento.data_pagamento
    ]
    if len(candidatos) != 1:
        return None
    vincular(candidatos[0].pk, pagamento, usuario)
    return candidatos[0]


def _principal_coberto(contrato, parcela, valor, dia):
    """Quanto do ``valor`` é principal, quando ele permite baixa sozinha a partir de ``parcela`` (a mais antiga).

    Vale a soma exata (parcela + juros) das N parcelas vencidas mais antigas. Vale também o que fica entre o
    principal e o total de tudo o que o Pix cobra hoje: assim quem pagou o código de ontem (juros menor) é
    reconhecido. Qualquer outro valor devolve ``None``.
    """
    from .agenda import parcelas_a_cobrar
    from .pix_cora import composicao_do_pix

    parcelas = parcelas_a_cobrar(contrato, dia)
    if parcelas and parcelas[0].numero == parcela.numero:
        principal = total = 0
        for item in parcelas:
            principal += item.saldo
            total += item.total
            if total == valor:
                return principal
    principal, juros = composicao_do_pix(parcela, dia)
    if principal > 0 and principal <= valor <= principal + juros:
        return principal
    return None


def baixar_automaticamente(recebimento: RecebimentoCora) -> Pagamento | None:
    """Dá a baixa quando o CPF de quem pagou é de um cliente e o valor casa com **um só** contrato.

    O valor aceito está em :func:`_principal_coberto`. Com várias parcelas, a baixa é um único pagamento na mais
    antiga e o excedente quita as seguintes. Se mais de um contrato casar, ou nenhum, a entrada fica na lista
    para a equipe decidir. Se sobrar atraso, o cliente recebe a cobrança do restante (:func:`_avisar_cliente`).
    """
    from apps.clientes.models import Cliente

    from .comprovantes import ao_confirmar_pix
    from .limpeza import encerrar_cobranca_automatica

    if not recebimento.documento:
        return None
    dia = timezone.localtime(recebimento.recebido_em).date()
    candidatos = []
    for cliente in Cliente.objects.filter(cpf=recebimento.documento, ativo=True):
        for contrato in cliente.contratos.exclude(status="quitado"):
            parcela = (
                contrato.vencimentos.em_aberto().order_by("numero").first()
            )
            if parcela is None:
                continue
            principal = _principal_coberto(contrato, parcela, recebimento.valor, dia)
            if principal is not None:
                candidatos.append((contrato, parcela, principal))
    if len(candidatos) != 1:
        return None

    contrato, parcela, principal = candidatos[0]
    with transaction.atomic():
        abertas = list(contrato.vencimentos.em_aberto().order_by("numero"))
        suspensa = CobrancaCora.objects.filter(vencimento=parcela, status=CobrancaCora.Status.CANCELADO).exists()
        pagamento = Pagamento(
            contrato=contrato, vencimento=parcela, data_pagamento=dia, valor_pago=principal,
            juros_pago=recebimento.valor - principal, forma=Pagamento.Forma.PIX,
            observacao=f"{PREFIXO_BAIXA_EXTRATO} ({recebimento.entrada_id}).",
        )
        pagamento.registrar()
        vincular(recebimento.pk, pagamento, None)
        encerrar_cobranca_automatica(pagamento)
        ainda_abertas = set(contrato.vencimentos.em_aberto().values_list("pk", flat=True))
        pagas = [v for v in abertas if v.pk not in ainda_abertas]
        pix = CobrancaCora.objects.filter(vencimento=parcela).first()
        if pix is not None:
            pix.total_pago, pix.pago_em, pix.status = recebimento.valor, recebimento.recebido_em, CobrancaCora.Status.PAGO
            pix.juros = pagamento.juros_pago  # o QR podia cobrar mais parcelas do que as pagas agora
            pix.save()
            ao_confirmar_pix(pix, pagamento, confirmar=False)
        # Depois do commit: nunca fazer chamada de rede dentro da transação da baixa.
        transaction.on_commit(lambda: _avisar_cliente(
            contrato, recebimento.valor, [] if suspensa else pagas, pix.pk if pix else None,
        ))
    return pagamento


def _avisar_cliente(contrato, valor, pagas, pix_id) -> None:
    """Uma mensagem só por Pix: a cobrança do restante, quando cabe; senão, a confirmação de sempre."""
    from .cobranca import enviar_cobranca_do_restante
    from .comprovantes import enviar_confirmacao

    try:
        if enviar_cobranca_do_restante(contrato, valor, pagas):
            return
    except Exception:  # a baixa já foi gravada: o cliente ainda precisa da confirmação
        logger.exception("Falha ao cobrar o restante do contrato %s", contrato.pk)
    if pix_id:
        enviar_confirmacao(pix_id)


def _normaliza(texto: str) -> list[str]:
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return [parte for parte in re.split(r"[^a-z0-9]+", sem_acento) if len(parte) > 2]


def sugestoes(recebimento: RecebimentoCora) -> list[dict]:
    """Clientes prováveis (CPF igual ao de quem pagou; senão, o nome do cliente está no nome do remetente)."""
    from apps.clientes.models import Cliente

    ativos = Cliente.objects.filter(ativo=True)
    por_cpf = list(ativos.filter(cpf=recebimento.documento)) if recebimento.documento else []
    if por_cpf:
        candidatos, motivo = por_cpf, "mesmo CPF"
    else:
        partes = set(_normaliza(recebimento.nome))
        candidatos = [c for c in ativos if (nome := set(_normaliza(c.nome))) and nome <= partes][:3]
        motivo = "mesmo nome"
    resultado = []
    for cliente in candidatos:
        contratos = [
            (contrato, contrato.parcela_em_aberto())
            for contrato in cliente.contratos.exclude(status="quitado").select_related("cliente")
        ]
        resultado.append({"cliente": cliente, "motivo": motivo, "contratos": [c for c in contratos if c[1] is not None]})
    return resultado


def painel() -> dict:
    a_registrar = list(RecebimentoCora.objects.filter(situacao=RecebimentoCora.Situacao.NOVO))
    for item in a_registrar:
        item.sugestoes = sugestoes(item)
    tratados = RecebimentoCora.objects.exclude(situacao=RecebimentoCora.Situacao.NOVO).select_related("tratado_por")[:10]
    return {"a_registrar": a_registrar, "tratados": tratados}


def vincular(recebimento_id, pagamento, usuario) -> None:
    """Marca a entrada do extrato como registrada e a liga ao pagamento criado."""
    if not recebimento_id:
        return
    RecebimentoCora.objects.filter(pk=recebimento_id, situacao=RecebimentoCora.Situacao.NOVO).update(
        situacao=RecebimentoCora.Situacao.VINCULADO, pagamento=pagamento, tratado_em=timezone.now(),
        tratado_por=usuario,
    )


def ignorar(recebimento_id, usuario) -> bool:
    return bool(RecebimentoCora.objects.filter(pk=recebimento_id, situacao=RecebimentoCora.Situacao.NOVO).update(
        situacao=RecebimentoCora.Situacao.IGNORADO, tratado_em=timezone.now(), tratado_por=usuario,
    ))
