"""Próximas cobranças: o que a rotina das 8h30 vai cobrar nos próximos dias.

Parcelas em aberto (com saldo a receber) de contratos não quitados, cuja data de cobrança cai de amanhã em diante.
Parcela vencida ou do dia continua no "Cobrar hoje". Só existem as parcelas já geradas (a rotina gera
com ~60 dias de antecedência), o que cobre as janelas de 7, 14 e 30 dias.
"""

import datetime
from decimal import Decimal

from django.utils import timezone

from django.db.models import Count, F, Max

from apps.contratos.models import Contrato

from .contatos import promessas_em_aberto
from .models import CobrancaCora, Vencimento

JANELAS = (7, 14, 30)


MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]


def proximas_cobrancas(dias: int = 14, hoje: datetime.date | None = None, com_atraso: bool = False) -> dict:
    """``{"dias", "grupos": [{"data", "itens", "total"}], "total", "quantidade"}`` agrupado por data.

    Com ``com_atraso`` (a tela Próximas cobranças), a primeira parcela futura de quem já está em atraso leva
    junto as parcelas atrasadas e o juros, que é o que o cliente de fato vai receber. Sem ele (relatório
    financeiro e lembrete) o valor é só o saldo da parcela, para não contar duas vezes o que já está em atraso."""
    hoje = hoje or timezone.localdate()
    fim = hoje + datetime.timedelta(days=dias)
    parcelas = list(
        Vencimento.objects.filter(data_vencimento__gt=hoje, data_vencimento__lte=fim)
        .em_aberto()
        .exclude(contrato__status="quitado")
        .select_related("contrato__cliente")
        .order_by("data_vencimento", "contrato__cliente__nome", "numero")
    )
    suspensas = set(
        CobrancaCora.objects.filter(vencimento__in=parcelas, status=CobrancaCora.Status.CANCELADO)
        .values_list("vencimento_id", flat=True)
    )
    promessas = promessas_em_aberto(hoje, contrato_ids={p.contrato_id for p in parcelas})
    # Cliente que já está em atraso: a cobrança da primeira parcela futura leva junto as atrasadas e o juros
    # (mesma conta do "Cobrar hoje" e da mensagem), senão o valor da lista engana.
    from .agenda import parcelas_a_cobrar, resumo_cobranca

    primeira_do_contrato: dict[int, Vencimento] = {}
    for parcela in parcelas:
        primeira_do_contrato.setdefault(parcela.contrato_id, parcela)
    contratos_em_atraso = {
        cid for cid, p in primeira_do_contrato.items() if com_atraso and parcelas_a_cobrar(p.contrato, hoje)
    }
    grupos: list[dict] = []
    for parcela in parcelas:
        if not grupos or grupos[-1]["data"] != parcela.data_vencimento:
            grupos.append({
                "data": parcela.data_vencimento, "itens": [], "total": Decimal("0.00"),
                "em_dias": (parcela.data_vencimento - hoje).days,
            })
        item = {
            "parcela": parcela, "suspensa": parcela.pk in suspensas, "promessa": promessas.get(parcela.contrato_id),
            "valor": parcela.saldo, "em_atraso": Decimal("0.00"), "atrasadas_n": 0,
        }
        if parcela.contrato_id in contratos_em_atraso and primeira_do_contrato[parcela.contrato_id] is parcela:
            r = resumo_cobranca(parcela.contrato, parcela.data_vencimento)
            item.update(valor=r["total"], em_atraso=r["total"] - parcela.saldo, atrasadas_n=max(r["quantidade"] - 1, 0))
        grupos[-1]["itens"].append(item)
        grupos[-1]["total"] += item["valor"]
    por_data = {g["data"]: g for g in grupos}
    calendario = []
    for n in range(1, dias + 1):
        dia = hoje + datetime.timedelta(days=n)
        g = por_data.get(dia)
        item = {"data": dia, "qtd": len(g["itens"]) if g else 0, "total": g["total"] if g else Decimal("0.00")}
        if dia.month != (calendario[-1]["data"].month if calendario else None):
            # Início de mês: o calendário ganha um título ("Novembro") e recomeça alinhado ao dia da semana.
            item["mes"] = MESES[dia.month - 1]
            item["vazios_antes"] = range((dia.weekday() + 1) % 7)
        calendario.append(item)
    return {
        "dias": dias, "grupos": grupos, "quantidade": len(parcelas), "sem_parcelas": contratos_sem_parcelas(fim),
        "calendario": calendario,
        "primeiro_dia": grupos[0]["data"] if grupos else None,
        "total": sum((g["total"] for g in grupos), Decimal("0.00")),
    }


def contratos_sem_parcelas(ate: datetime.date) -> list:
    """Contratos ativos cuja próxima parcela prevista cai até ``ate``.

    A data gravada em um vencimento pode ter sido antecipada/remarcada. Portanto, não usamos a
    maior ``data_vencimento`` gerada para decidir se falta geração: isso produziria um falso alerta
    quando a última parcela foi antecipada, embora a próxima parcela do cronograma ainda esteja
    fora da janela. A próxima data deve ser calculada pelo número da próxima parcela.
    """
    candidatos = list(
        Contrato.objects.exclude(status=Contrato.Status.QUITADO).exclude(valor_parcela__isnull=True)
        .annotate(geradas=Count("vencimentos"), ultima_numero=Max("vencimentos__numero"))
        .filter(num_parcelas__gt=F("geradas"))
        .select_related("cliente").order_by("cliente__nome")
    )
    resultado = []
    for contrato in candidatos:
        proximo_numero = (contrato.ultima_numero or 0) + 1
        if contrato.data_da_parcela(proximo_numero) <= ate:
            resultado.append(contrato)
    return resultado
