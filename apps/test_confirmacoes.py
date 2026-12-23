"""Toda confirmação é uma janela do próprio CellPage (static/js/confirmar.js), nunca a do navegador."""

import re
from decimal import Decimal
from html import unescape
from pathlib import Path

import pytest
from django.conf import settings
from django.urls import reverse
from django.utils import timezone

from apps.aparelhos.models import Aparelho
from apps.clientes.models import Cliente
from apps.contratos.models import Contrato

RAIZ = Path(settings.BASE_DIR)
TEMPLATES = sorted((RAIZ / "templates").glob("**/*.html"))
SCRIPTS = sorted((RAIZ / "static" / "js").glob("*.js"))


def _sem_comentarios(codigo):
    return re.sub(r"/\*.*?\*/|(?<!:)//[^\n]*", "", codigo, flags=re.S)


def test_nenhum_script_abre_janela_do_navegador():
    achados = [f.name for f in SCRIPTS if re.search(r"\b(?:confirm|alert|prompt)\(", _sem_comentarios(f.read_text(encoding="utf-8")))]
    assert achados == []


def test_nenhum_template_tem_codigo_embutido():
    """A CSP bloqueia onsubmit/onclick: o formulário sairia sem perguntar nada."""
    achados = [f.name for f in TEMPLATES if re.search(r"<[^>]*\son[a-z]+\s*=\s*[\"']", f.read_text(encoding="utf-8"))]
    assert achados == []


def test_toda_confirmacao_diz_o_que_acontece_e_nomeia_a_acao():
    formularios = [
        (f.name, tag) for f in TEMPLATES
        for tag in re.findall(r"<form\b(?:\{%.*?%\}|\{\{.*?\}\}|[^>])*>", f.read_text(encoding="utf-8"), re.S) if "data-confirmar" in tag
    ]
    assert len(formularios) >= 15
    faltando = [nome for nome, tag in formularios if not all(
        f"{atributo}=" in tag for atributo in ("data-confirmar", "data-confirmar-texto", "data-confirmar-botao"))]
    assert faltando == []


@pytest.mark.django_db
def test_excluir_do_estoque_pergunta_antes(auth_client):
    aparelho = Aparelho.objects.create(modelo="iPhone 12", imei="353247104812905")
    html = auth_client.get(reverse("aparelhos:detalhe", args=[aparelho.pk])).content.decode()
    assert 'data-confirmar="Excluir iPhone 12 do estoque?"' in html and "js/confirmar.js" in html and "js/sair_sem_salvar.js" in html


@pytest.mark.django_db
def test_excluir_cliente_e_contrato_pede_para_digitar_o_nome(auth_client):
    cliente = Cliente.objects.create(nome="José D'Ávila", cpf="52998224725", telefone_whatsapp="+5583988887777")
    contrato = Contrato.objects.create(
        cliente=cliente, apelido="iPhone 13", valor_total=Decimal("400"), valor_parcela=Decimal("100"), num_parcelas=4,
        estrutura="mensal", data_inicio=timezone.localdate(),
    )
    for rota, pk in (("clientes", cliente.pk), ("contratos", contrato.pk)):
        html = unescape(auth_client.get(reverse(f"{rota}:detalhe", args=[pk])).content.decode())
        formulario = html[html.index(f'action="{reverse(f"{rota}:excluir", args=[pk])}"'):]
        formulario = formulario[:formulario.index("</form>")]
        assert '''data-confirmar-digitar="José D'Ávila"''' in formulario and 'type="submit"' in formulario
