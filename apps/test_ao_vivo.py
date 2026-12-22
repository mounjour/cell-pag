"""Atualização ao vivo: com o cabeçalho X-Ao-Vivo a tela devolve só o trecho; sem ele, a página inteira."""

import pytest
from django.urls import reverse
from validate_docbr import CPF as CPFGen

from apps.aparelhos.models import Aparelho
from apps.clientes.models import Cliente


def novo_cliente(nome):
    c = Cliente(nome=nome, cpf=CPFGen().generate(), telefone_whatsapp="+5583999990000")
    c.full_clean()
    c.save()
    return c


@pytest.mark.django_db
def test_lista_de_clientes_com_cabecalho_devolve_so_o_trecho(auth_client):
    novo_cliente("Maria Aparecida")
    novo_cliente("João Pedro")

    resp = auth_client.get(reverse("clientes:lista") + "?q=Maria", **{"HTTP_X_AO_VIVO": "1"})

    assert resp.status_code == 200
    corpo = resp.content.decode()
    assert "<html" not in corpo and "<main" not in corpo  # nada de página inteira
    assert 'class="cli"' in corpo
    assert "Maria Aparecida" in corpo and "João Pedro" not in corpo
    assert "X-Ao-Vivo" in resp["Vary"]


@pytest.mark.django_db
def test_lista_de_clientes_sem_cabecalho_continua_pagina_inteira(auth_client):
    novo_cliente("Maria Aparecida")

    resp = auth_client.get(reverse("clientes:lista") + "?q=Maria")

    corpo = resp.content.decode()
    assert "<html" in corpo and "<main" in corpo
    assert "Maria Aparecida" in corpo
    assert "X-Ao-Vivo" in resp["Vary"]  # o cache não confunde as duas respostas


@pytest.mark.django_db
def test_busca_global_ao_vivo_por_pessoa(auth_client):
    novo_cliente("Carlos Eduardo")

    resp = auth_client.get(reverse("buscar") + "?q=Carlos", **{"HTTP_X_AO_VIVO": "1"})

    corpo = resp.content.decode()
    assert "<html" not in corpo
    assert "Carlos Eduardo" in corpo
    assert 'data-titulo="Busca: Carlos"' in corpo


@pytest.mark.django_db
def test_lista_de_aparelhos_ao_vivo_filtra_por_imei(auth_client):
    Aparelho.objects.create(modelo="iPhone 11", imei="359999000000001")
    Aparelho.objects.create(modelo="Galaxy A10", imei="354444000000002")

    resp = auth_client.get(reverse("aparelhos:lista") + "?q=359999", **{"HTTP_X_AO_VIVO": "1"})

    corpo = resp.content.decode()
    assert "<html" not in corpo
    assert "iPhone 11" in corpo and "Galaxy A10" not in corpo


@pytest.mark.django_db
def test_ao_vivo_sem_login_nao_devolve_dados(client):
    resp = client.get(reverse("clientes:lista"), **{"HTTP_X_AO_VIVO": "1"})

    assert resp.status_code == 302  # manda para o login, sem trecho de dados
