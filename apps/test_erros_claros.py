"""Todo erro de formulário diz qual campo e o que está errado, e o campo volta marcado."""

import datetime
import re
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.aparelhos.forms import AparelhoForm, ImportarAparelhosForm
from apps.aparelhos.models import Aparelho
from apps.clientes.forms import ClienteForm, ImportarClientesForm
from apps.clientes.models import Cliente
from apps.contratos.forms import ContratoForm, DocumentoContratoForm, PlanilhaPreviaForm, ResolverImportacaoForm
from apps.contratos.models import Contrato, ImportacaoContratoPendente
from apps.pagamentos.forms import (
    AcordoNovaDataForm, AcordoPerdaoForm, PagamentoEdicaoForm, PagamentoForm, ParcelaEditarForm,
)
from apps.usuarios.forms import CadastroPorConviteForm

pytestmark = pytest.mark.django_db
GENERICA = "Este campo é obrigatório."


@pytest.fixture
def contrato():
    cliente = Cliente.objects.create(nome="Maria Souza", cpf="52998224725", telefone_whatsapp="+5583988887777")
    contrato = Contrato.objects.create(
        cliente=cliente, apelido="iPhone 13", valor_total=Decimal("400"), valor_parcela=Decimal("100"), num_parcelas=4,
        estrutura="mensal", data_inicio=timezone.localdate() - datetime.timedelta(days=40), juros_diario=Decimal("5"),
    )
    contrato.gerar_vencimentos(dias_a_frente=200)
    return contrato


def linha_do_campo(html, nome):
    """O trecho do campo na tela: a linha marcada com erro que contém o ``name`` pedido."""
    linhas = re.split(r'(?=<(?:div|fieldset)[^>]*class="form-row)', html)
    return next((t for t in linhas if f'name="{nome}"' in t and "form-row--erro" in t.split(">")[0]), "")


@pytest.mark.parametrize("form_class", [
    ClienteForm, AparelhoForm, ContratoForm, DocumentoContratoForm, PagamentoForm, PagamentoEdicaoForm, ParcelaEditarForm,
    AcordoPerdaoForm, AcordoNovaDataForm, ResolverImportacaoForm, CadastroPorConviteForm, ImportarClientesForm,
    ImportarAparelhosForm, PlanilhaPreviaForm,
])
def test_campo_obrigatorio_tem_mensagem_propria(form_class):
    genericos = [n for n, c in form_class().fields.items() if c.required and str(c.error_messages["required"]) == GENERICA]
    assert genericos == []


def test_aviso_do_topo_lista_o_campo_e_o_motivo(auth_client):
    html = auth_client.post(reverse("clientes:novo"), {"nome": "", "cpf": "111", "telefone_whatsapp": "9"}).content.decode()
    aviso = html[html.index('class="form-erros"'):html.index("form-section")]
    assert "Digite o nome completo do cliente." in aviso and 'href="#id_cpf"' in aviso
    assert "O CPF tem 11 números e você digitou 3." in aviso and "Digite o DDD e o número" in aviso
    for campo in ("nome", "cpf", "telefone_whatsapp"):
        assert linha_do_campo(html, campo), campo
    assert GENERICA not in html and "Ainda não foi salvo" not in html


def test_cpf_e_imei_repetidos_dizem_de_quem_sao(auth_client, contrato):
    html = auth_client.post(reverse("clientes:novo"), {
        "nome": "Outra", "cpf": "529.982.247-25", "telefone_whatsapp": "(83) 98888-7777"}).content.decode()
    assert "Este CPF já está cadastrado para Maria Souza." in linha_do_campo(html, "cpf")
    Aparelho.objects.create(modelo="iPhone 12", imei="353247104812905")
    form = AparelhoForm({"modelo": "iPhone 13", "imei": "353247104812905"})
    assert form.errors["imei"] == ["Este IMEI já está cadastrado no aparelho iPhone 12."]


def test_editar_o_proprio_cliente_nao_acusa_cpf_repetido(auth_client, contrato):
    resposta = auth_client.post(reverse("clientes:editar", args=[contrato.cliente_id]), {
        "nome": "Maria S. Souza", "cpf": "529.982.247-25", "telefone_whatsapp": "(83) 98888-7777"})
    assert resposta.status_code == 302


@pytest.mark.parametrize("texto", ["abc", "nan", "infinity", "12,3,4"])
def test_valor_que_nao_e_dinheiro_mostra_o_que_foi_digitado(auth_client, texto):
    html = auth_client.post(reverse("contratos:novo"), {"valor_total": texto}).content.decode()
    assert f"“{texto}” não é um valor em reais." in linha_do_campo(html, "valor_total")


def test_acordo_invalido_marca_o_campo(auth_client, contrato):
    parcela = contrato.vencimentos.order_by("numero").first()
    url = reverse("pagamentos:acordo", args=[parcela.pk])
    html = auth_client.post(url, {"tipo": "perdao_juros", "juros": "9999"}).content.decode()
    assert "O valor precisa ficar entre R$ 0,01 e" in linha_do_campo(html, "juros")
    html = auth_client.post(url, {"tipo": "nova_data", "nova_data": "2020-01-01"}).content.decode()
    assert "A nova data precisa ser depois" in linha_do_campo(html, "nova_data")


def test_dispensar_juros_sem_parcela_marca_as_parcelas(auth_client, contrato):
    html = auth_client.post(reverse("pagamentos:dispensar_juros", args=[contrato.pk]), {}).content.decode()
    assert "Escolha ao menos uma parcela." in linha_do_campo(html, "parcelas")


def test_parcela_invalida_marca_o_campo(auth_client, contrato):
    parcela = contrato.vencimentos.order_by("numero").first()
    url = reverse("pagamentos:parcela_editar", args=[parcela.pk])
    dados = {"data_vencimento": parcela.data_vencimento.isoformat(), "valor_base": "100,00", "acrescimo": "-150,00"}
    assert "parcela fica zerada ou negativa" in linha_do_campo(auth_client.post(url, dados).content.decode(), "acrescimo")
    dados.update(valor_base="0", acrescimo="")
    assert "precisa ser maior que zero" in linha_do_campo(auth_client.post(url, dados).content.decode(), "valor_base")


def test_previa_da_baixa_diz_o_campo_errado(auth_client, contrato):
    parcela = contrato.vencimentos.order_by("numero").first()
    texto = auth_client.post(reverse("pagamentos:previsao", args=[contrato.pk]), {
        "vencimento": parcela.pk, "valor_pago": "abc", "forma": "pix", "data_pagamento": timezone.localdate().isoformat(),
    }).json()["texto"]
    assert "Valor da parcela recebido: “abc” não é um valor em reais." in texto


def _pendencia(**dados):
    return ImportacaoContratoPendente.objects.create(linha_origem=2, dados={
        "cliente": "Maria Souza", "modelo": "iPhone 11", "estrutura": "mensal", "inicio": "2026-01-10",
        "vencimento": "2026-02-10", "parcelas": 5, "valor": "100", "juros": "5", **dados,
    })


def test_importacao_aponta_o_campo_sem_texto_de_programa(auth_client):
    url = reverse("contratos:resolver_importacao", args=[_pendencia().pk])
    dados = {"cpf": "529.982.247-25", "telefone": "9", "valor_total": "500", "parcelas_ja_pagas": "0"}
    html = auth_client.post(url, dados).content.decode()
    assert "telefone" in linha_do_campo(html, "telefone").lower() and "{&#x27;" not in html and "[&#x27;" not in html
    html = auth_client.post(url, {**dados, "telefone": "(83) 98888-7777", "parcelas_ja_pagas": "9"}).content.decode()
    assert "Você digitou 9 parcelas pagas, mas o contrato só tem 5." in linha_do_campo(html, "parcelas_ja_pagas")


def test_importacao_reconhece_cliente_existente_com_cpf_pontuado(auth_client, contrato):
    """A tela manda o CPF com pontos; antes ele não era encontrado e o cadastro falhava como repetido."""
    resposta = auth_client.post(reverse("contratos:resolver_importacao", args=[_pendencia().pk]), {
        "cpf": "529.982.247-25", "telefone": "(83) 98888-7777", "valor_total": "500,00", "parcelas_ja_pagas": "0"})
    assert resposta.status_code == 302 and contrato.cliente.contratos.count() == 2


def test_planilha_diz_a_linha_a_coluna_e_o_valor():
    from apps.contratos.importacao import analisar

    cabecalho = "Cliente;Modelo;Data da compra;Frequência de pagamento;Total de parcelas;Valor da parcela;Vencimento da parcela\n"
    linhas, _ = analisar(SimpleUploadedFile("c.csv", (
        cabecalho + "Ana;iPhone 11;31/02/2026;Mensal;10;100,00;10/03/2026\nBia;iPhone 11;01/02/2026;Mensal;dez;100,00;10/03/2026\n"
        "Cai;iPhone 11;01/02/2026;Anual;10;100,00;10/03/2026\n").encode()))
    assert linhas[0]["erros"] == ["Data da compra: “31/02/2026” não serve, use uma data como 25/12/2026."]
    assert linhas[1]["erros"] == ["Total de parcelas: “dez” não serve, use um número inteiro."]
    assert "Frequência de pagamento: “Anual”" in linhas[2]["erros"][0]
    assert analisar(SimpleUploadedFile("c.csv", b"Cliente;Modelo\nAna;iPhone 11\n"))[1][0].startswith(
        "Faltam colunas na planilha: Data da compra, Frequência de pagamento")


def test_documento_recusado_diz_o_motivo(auth_client, contrato):
    resposta = auth_client.post(reverse("contratos:documento_novo", args=[contrato.pk]), {
        "tipo": "contrato", "arquivo": SimpleUploadedFile("virus.exe", b"x")}, follow=True)
    assert "Arquivo: Este tipo de arquivo não é aceito. Envie PDF, JPG, PNG ou WEBP." in " ".join(map(str, resposta.context["messages"]))


def test_resumo_do_contrato_diz_o_campo_errado_e_nao_cobra_o_que_falta(auth_client):
    url = reverse("contratos:previsao")
    texto = auth_client.post(url, {"valor_total": "abc", "num_parcelas": "10"}).json()["texto"]
    assert texto == "Para ver o resumo, corrija: Valor total do contrato: “abc” não é um valor em reais. Digite só números, como 1.500,00."
    assert auth_client.post(url, {}).json()["texto"].startswith("Informe os valores")
