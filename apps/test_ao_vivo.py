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


@pytest.mark.django_db
@pytest.mark.parametrize("rota, consulta, filtros", [
    ("pagamentos:mensagens", "?grupo=erro", 4),
    ("pagamentos:proximas_cobrancas", "", 2),
    ("pagamentos:cobrar_hoje", "", 3),
    ("contratos:lista", "", 6),
])
def test_filtros_ficam_dentro_da_area_ao_vivo(auth_client, rota, consulta, filtros):
    """O filtro só troca a lista se o link estiver marcado e dentro da área; senão a página recarrega."""
    corpo = auth_client.get(reverse(rota) + consulta).content.decode()
    miolo = corpo.split("<main", 1)[1].split("</main>", 1)[0]
    area = miolo.split("data-ao-vivo>", 1)[1]
    assert area.count("data-ao-vivo-nav") >= filtros
    # nenhum filtro (?algo=...) escapou sem a marca
    links = [a.split(">", 1)[0] for a in area.split("<a ")[1:]]
    assert all("data-ao-vivo-nav" in a for a in links if 'href="?' in a)


@pytest.mark.django_db
@pytest.mark.parametrize("rota, areas", [("relatorios:painel", 1), ("relatorios:juros", 2), ("relatorios:financeiro", 1)])
def test_calendario_dos_relatorios_troca_so_o_resultado(auth_client, django_user_model, rota, areas):
    django_user_model.objects.update(is_superuser=True)
    resp = auth_client.get(reverse(rota) + "?periodo=personalizado&inicio=2026-01-01&fim=2026-01-31")
    assert resp.status_code == 200
    corpo = resp.content.decode()
    assert "data-ao-vivo-form" in corpo
    assert corpo.count("<div data-ao-vivo>") == areas
    assert 'data-periodo-inicio="2026-01-01" data-periodo-fim="2026-01-31"' in corpo
