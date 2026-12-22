"""Telas do contrato: ações das parcelas e formulário em blocos."""

from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.clientes.models import Cliente
from apps.contratos.models import Contrato
from apps.pagamentos.models import Vencimento


@pytest.mark.django_db
def test_so_a_proxima_parcela_tem_o_botao_em_destaque(auth_client):
    cliente = Cliente.objects.create(nome="Ana Beatriz", cpf="52998224725", telefone_whatsapp="+5583988887777")
    contrato = Contrato.objects.create(
        cliente=cliente, apelido="iPhone", valor_total=Decimal("300"), valor_parcela=Decimal("100"),
        num_parcelas=3, data_inicio=date(2026, 1, 1),
    )
    parcelas = [
        Vencimento.objects.create(
            contrato=contrato, numero=n, data_vencimento=date(2026, 2, n), valor_previsto=Decimal("100"),
            valor_pago=Decimal("100") if n == 1 else Decimal("0"),
            status=Vencimento.Status.PAGO if n == 1 else Vencimento.Status.ABERTO,
        )
        for n in (1, 2, 3)
    ]
    html = auth_client.get(reverse("contratos:detalhe", args=[contrato.pk])).content.decode()
    assert html.count("btn-mini--primario") == 1
    # editar e negociar continuam disponíveis, no menu de cada parcela em aberto
    assert html.count('class="menu-pop parcela-menu"') == 2
    for parcela in parcelas[1:]:
        assert reverse("pagamentos:parcela_editar", args=[parcela.pk]) in html
        assert reverse("pagamentos:acordo", args=[parcela.pk]) in html
    assert reverse("pagamentos:acordo", args=[parcelas[0].pk]) not in html


@pytest.mark.django_db
def test_mais_opcoes_abre_quando_o_formulario_volta_com_erro(auth_client):
    url = reverse("contratos:novo")
    assert '<details class="cf-mais">' in auth_client.get(url).content.decode()
    com_erro = auth_client.post(url, {"apelido": "iPhone"}).content.decode()
    assert '<details class="cf-mais" open>' in com_erro
