"""Prévia de baixa, sem gravar pagamentos ou alterar parcelas."""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .agenda import parcelas_a_cobrar
from .models import Pagamento, Vencimento


def moeda(valor):
    return f"R$ {valor:.2f}".replace(".", ",")


def prever_pagamento(contrato, vencimento, valor, juros=Decimal("0.00")):
    linhas = [f"Recebimento: {moeda(valor)} de parcelas + {moeda(juros)} de juros = {moeda(valor + juros)}."]
    restante = vencimento.saldo - valor
    if restante > 0:
        linhas.append(
            f"Parcela {vencimento.numero}: pagamento parcial; faltam {moeda(restante)}, que continuam sendo cobrados "
            "nesta parcela (com o juros do atraso) até quitar."
        )
        linhas.append("Os juros ficam registrados à parte. Prévia com os saldos atuais; nenhum pagamento foi salvo.")
        return "\n".join(linhas)
    linhas.append(f"Parcela {vencimento.numero}: ficará paga.")
    seguintes = contrato.vencimentos.filter(numero__gt=vencimento.numero).exclude(
        status=Vencimento.Status.PAGO,
    ).order_by("numero")
    for alvo in seguintes:
        if not restante:
            break
        novo_valor = alvo.valor_previsto + restante
        abatimento = min(-restante, alvo.valor_previsto)
        linhas.append(f"Parcela {alvo.numero}: abatimento de {moeda(abatimento)}; previsto: {moeda(max(novo_valor, Decimal('0.00')))}.")
        restante = min(novo_valor, Decimal("0.00"))
    if restante:
        linhas.append(f"Sem próxima parcela disponível: {moeda(abs(restante))} ficará como crédito no contrato, para as próximas parcelas geradas.")
    linhas.append("Os juros ficam registrados à parte. Prévia com os saldos atuais; nenhum pagamento foi salvo.")
    return "\n".join(linhas)


def retrato_do_contrato(contrato, hoje):
    """Os números do contrato num dado momento, para o quadro de antes e depois da baixa."""
    abertas = list(contrato.vencimentos.em_aberto().order_by("numero"))
    cobraveis = parcelas_a_cobrar(contrato, hoje)
    atrasadas = [p for p in cobraveis if p.dias_atraso > 0]
    ultima = contrato.vencimentos.order_by("-numero").values_list("numero", flat=True).first() or 0
    a_gerar = max((contrato.num_parcelas or 0) - ultima, 0)
    falta = sum((v.saldo for v in abertas), Decimal("0.00"))
    falta += a_gerar * (contrato.valor_parcela or Decimal("0.00")) + contrato.saldo_transportado
    return {
        "pagas": contrato.vencimentos.filter(status=Vencimento.Status.PAGO).count(),
        "total_parcelas": contrato.num_parcelas,
        "falta": max(falta, Decimal("0.00")),
        "atrasadas": len(atrasadas),
        "dias_atraso": max((p.dias_atraso for p in atrasadas), default=0),
        "a_cobrar": sum((p.total for p in cobraveis), Decimal("0.00")),
        "juros": sum((p.juros for p in cobraveis), Decimal("0.00")),
        "proxima": abertas[0] if abertas else None,
        "quitado": not abertas and not a_gerar,
    }


def antes_e_depois(contrato, vencimento, valor, juros=Decimal("0.00"), data=None):
    """Retratos do contrato antes e depois da baixa.

    A baixa é feita de verdade, pela mesma regra do registro, dentro de uma transação desfeita em
    seguida: nada fica gravado e o quadro não repete (nem pode divergir de) as contas do registro.
    """
    hoje = timezone.localdate()
    antes = retrato_do_contrato(contrato, hoje)
    with transaction.atomic():
        Pagamento(
            contrato=type(contrato).objects.get(pk=contrato.pk),
            vencimento=Vencimento.objects.get(pk=vencimento.pk),
            data_pagamento=data or hoje, valor_pago=valor, juros_pago=juros,
        ).registrar()
        depois = retrato_do_contrato(type(contrato).objects.get(pk=contrato.pk), hoje)
        transaction.set_rollback(True)
    return {"antes": antes, "depois": depois}
