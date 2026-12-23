"""Barra "x de y pagas" na tela do contrato."""

from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.contratos.models import Contrato
from apps.pagamentos.models import Vencimento


@pytest.mark.django_db
@pytest.mark.parametrize("num_parcelas, total", [(10, 10), (None, 2)])
def test_contrato_mostra_o_andamento_das_parcelas(auth_client, num_parcelas, total):
    cliente = Cliente.objects.create(nome="Ana Beatriz Nogueira", cpf="52998224725", telefone_whatsapp="+5583988887777")
    contrato = Contrato.objects.create(
        cliente=cliente, apelido="iPhone", valor_total=Decimal("1000"), valor_parcela=Decimal("100"),
        num_parcelas=num_parcelas, data_inicio=date(2026, 1, 1), estrutura="mensal",
    )
    for n, status in ((1, Vencimento.Status.PAGO), (2, Vencimento.Status.ABERTO)):
        Vencimento.objects.create(
            contrato=contrato, numero=n, data_vencimento=date(2026, 2, n), valor_previsto=Decimal("100"),
            valor_pago=Decimal("100") if status == Vencimento.Status.PAGO else Decimal("0"), status=status,
        )
    resposta = auth_client.get(reverse("contratos:detalhe", args=[contrato.pk]))
    assert resposta.context["parcelas_pagas"] == 1
    assert resposta.context["parcelas_total"] == total
    assert f"1 de {total}" in resposta.content.decode()


@pytest.mark.parametrize("nome, iniciais", [("Ana Beatriz Nogueira", "AN"), ("Maria", "MA"), ("josé  lima", "JL")])
def test_iniciais_do_cliente(nome, iniciais):
    assert Cliente(nome=nome).iniciais == iniciais
