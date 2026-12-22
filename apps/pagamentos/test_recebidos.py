import datetime
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.contratos.models import Contrato
from apps.contratos.tests import cliente, novo_contrato  # noqa: F401  (cliente é fixture)
from apps.pagamentos import cora_api
from apps.pagamentos.models import Pagamento, RecebimentoCora, Vencimento

pytestmark = pytest.mark.django_db


def _entrada(identificador, valor, nome="", documento=""):
    return {"id": identificador, "valor": Decimal(valor), "recebido_em": timezone.now(), "tipo": "PIX",
            "nome": nome, "documento": documento}


@pytest.fixture
def extrato(monkeypatch, settings):
    from django.core.cache import cache

    cache.clear()
    settings.CORA_PROVIDER = "cora"
    entradas = []
    monkeypatch.setattr(cora_api, "listar_extrato", lambda inicio, fim: list(entradas))
    return entradas


def test_pix_direto_vira_sugestao_pelo_cpf_e_a_baixa_liga_a_entrada(auth_client, cliente, extrato):
    ct = novo_contrato(cliente, estrutura=Contrato.Estrutura.MENSAL, valor_parcela="300.00", num_parcelas=3)
    venc = Vencimento.objects.create(contrato=ct, numero=1, valor_previsto=Decimal("300.00"), data_vencimento=timezone.localdate())
    extrato.append(_entrada("ent_1", "250.00", "OUTRO NOME NO BANCO", cliente.cpf))  # menos que a parcela: só a equipe resolve
    extrato.append(_entrada("ent_2", "50.00", "Desconhecido Total"))

    html = auth_client.get(reverse("pagamentos:recebidos")).content.decode()
    assert RecebimentoCora.objects.count() == 2
    assert cliente.nome in html and "mesmo CPF" in html and "Cliente não identificado" in html
    entrada = RecebimentoCora.objects.get(entrada_id="ent_1")

    pagina = auth_client.get(reverse("pagamentos:novo", args=[ct.pk]) + f"?recebido={entrada.pk}")
    assert pagina.context["form"].initial["valor_pago"] == "250,00" and pagina.context["form"].initial["forma"] == "pix"

    resposta = auth_client.post(reverse("pagamentos:novo", args=[ct.pk]), {
        "recebido": entrada.pk, "vencimento": venc.pk, "data_pagamento": timezone.localdate().isoformat(),
        "valor_pago": "250,00", "juros_pago": "0,00", "forma": "pix"})
    assert resposta.status_code == 302
    entrada.refresh_from_db()
    assert entrada.situacao == RecebimentoCora.Situacao.VINCULADO and entrada.pagamento == Pagamento.objects.get()

    ignorada = RecebimentoCora.objects.get(entrada_id="ent_2")
    auth_client.post(reverse("pagamentos:recebido_ignorar", args=[ignorada.pk]))
    ignorada.refresh_from_db()
    assert ignorada.situacao == RecebimentoCora.Situacao.IGNORADO


def test_pagamento_de_qr_do_sistema_nao_vira_pendencia(auth_client, cliente, extrato):
    from apps.pagamentos.models import CobrancaCora

    ct = novo_contrato(cliente, estrutura=Contrato.Estrutura.MENSAL, valor_parcela="300.00", num_parcelas=3)
    venc = Vencimento.objects.create(contrato=ct, numero=1, valor_previsto=Decimal("300.00"), data_vencimento=timezone.localdate())
    _qr_pago_pelo_webhook(ct, venc, "300.00")
    extrato.append(_entrada("ent_qr", "300.00", "Fulano", "00000000000"))  # parente pagando o QR
    auth_client.get(reverse("pagamentos:recebidos"))
    assert RecebimentoCora.objects.get().situacao == RecebimentoCora.Situacao.VINCULADO


def _qr_pago_pelo_webhook(contrato, vencimento, valor, cora_id="inv_qr"):
    from apps.pagamentos.models import CobrancaCora

    CobrancaCora.objects.create(vencimento=vencimento, cora_id=cora_id, valor=Decimal(valor),
                                data_vencimento=vencimento.data_vencimento, status=CobrancaCora.Status.PAGO,
                                total_pago=Decimal(valor), pago_em=timezone.now())
    Pagamento(contrato=contrato, vencimento=vencimento, valor_pago=Decimal(valor),
              data_pagamento=timezone.localdate(), forma="pix",
              observacao=f"Baixa automática pela Cora ({cora_id}).").registrar()


def test_um_qr_pago_absorve_uma_unica_entrada(cliente, extrato):
    from apps.pagamentos import recebidos

    ct, venc = _contrato_com_parcela(cliente)
    _qr_pago_pelo_webhook(ct, venc, "300.00")
    extrato.append(_entrada("ent_1", "300.00", "Fulano", cliente.cpf))
    recebidos.sincronizar(forcar=True)
    extrato.append(_entrada("ent_2", "300.00", "Fulano", cliente.cpf))
    recebidos.sincronizar(forcar=True)
    situacoes = dict(RecebimentoCora.objects.values_list("entrada_id", "situacao"))
    assert situacoes == {"ent_1": RecebimentoCora.Situacao.VINCULADO, "ent_2": RecebimentoCora.Situacao.NOVO}


def test_qr_pago_de_um_cliente_nao_esconde_o_pix_de_outro(cliente, extrato):
    from apps.clientes.models import Cliente
    from apps.pagamentos import recebidos

    ct, venc = _contrato_com_parcela(cliente)
    _qr_pago_pelo_webhook(ct, venc, "300.00")
    outro = Cliente.objects.create(nome="Outro Cliente", cpf="11144477735")
    extrato.append(_entrada("ent_outro", "300.00", "Outro", outro.cpf))
    recebidos.sincronizar(forcar=True)
    assert RecebimentoCora.objects.get().situacao == RecebimentoCora.Situacao.NOVO


def _contrato_com_parcela(cliente, dias_de_atraso=0, valor="300.00"):
    import datetime

    ct = novo_contrato(cliente, estrutura=Contrato.Estrutura.MENSAL, valor_parcela=valor, num_parcelas=3)
    venc = Vencimento.objects.create(
        contrato=ct, numero=1, valor_previsto=Decimal(valor),
        data_vencimento=timezone.localdate() - datetime.timedelta(days=dias_de_atraso))
    return ct, venc


def test_pix_com_cpf_e_valor_certos_da_baixa_sozinho(auth_client, cliente, extrato):
    ct, venc = _contrato_com_parcela(cliente, dias_de_atraso=2)  # parcela 300 + 2 dias de juros = 310
    extrato.append(_entrada("ent_ok", "310.00", "Fulano", cliente.cpf))
    auth_client.get(reverse("pagamentos:recebidos"))
    pagamento = Pagamento.objects.get()
    assert pagamento.vencimento == venc and pagamento.valor_pago == Decimal("300.00") and pagamento.juros_pago == Decimal("10.00")
    assert "extrato da Cora" in pagamento.observacao
    venc.refresh_from_db()
    assert venc.status == Vencimento.Status.PAGO
    assert RecebimentoCora.objects.get().situacao == RecebimentoCora.Situacao.VINCULADO


def test_quem_pagou_o_codigo_de_ontem_tambem_e_reconhecido(auth_client, cliente, extrato):
    _contrato_com_parcela(cliente, dias_de_atraso=3)  # hoje seria 315; ontem eram 310
    extrato.append(_entrada("ent_ontem", "310.00", "Fulano", cliente.cpf))
    auth_client.get(reverse("pagamentos:recebidos"))
    assert Pagamento.objects.get().juros_pago == Decimal("10.00")


def test_nao_da_baixa_sozinho_quando_e_duvidoso(auth_client, cliente, extrato):
    import datetime

    _contrato_com_parcela(cliente)  # parcela 300
    novo_contrato(cliente, estrutura=Contrato.Estrutura.MENSAL, valor_parcela="300.00", num_parcelas=3)  # sem parcela: ignorado
    outro, v2 = _contrato_com_parcela(cliente)  # segunda parcela de 300: o mesmo valor casa com os dois contratos
    extrato.append(_entrada("ent_duvida", "300.00", "Fulano", cliente.cpf))
    antiga = _entrada("ent_antiga", "300.00", "Fulano", cliente.cpf)
    antiga["recebido_em"] = timezone.now() - datetime.timedelta(days=5)  # velha demais para baixa automática
    extrato.append(antiga)
    auth_client.get(reverse("pagamentos:recebidos"))
    assert not Pagamento.objects.exists()
    assert RecebimentoCora.objects.filter(situacao=RecebimentoCora.Situacao.NOVO).count() == 2


def test_pagamento_ja_registrado_a_mao_nao_e_duplicado(auth_client, cliente, extrato):
    ct, venc = _contrato_com_parcela(cliente)
    Pagamento.objects.create(contrato=ct, vencimento=venc, valor_pago=Decimal("300.00"),
                             data_pagamento=timezone.localdate(), forma="pix")
    ct2, venc2 = _contrato_com_parcela(cliente)
    extrato.append(_entrada("ent_manual", "300.00", "Fulano", cliente.cpf))
    auth_client.get(reverse("pagamentos:recebidos"))
    assert Pagamento.objects.count() == 1  # a entrada foi ligada ao pagamento existente, sem baixar a outra parcela
    assert RecebimentoCora.objects.get().situacao == RecebimentoCora.Situacao.VINCULADO


@pytest.mark.django_db
def test_conferir_recebidos_pode_ignorar_as_entradas_anteriores_a_uma_data(monkeypatch):
    import datetime
    from decimal import Decimal
    from io import StringIO

    from django.core.management import call_command
    from django.utils import timezone

    from apps.pagamentos import recebidos
    from apps.pagamentos.models import RecebimentoCora

    monkeypatch.setattr(recebidos, "sincronizar", lambda forcar=False: "")
    for numero, dia in enumerate((10, 12, 14), start=1):
        RecebimentoCora.objects.create(
            entrada_id=f"ent_{numero}", valor=Decimal("20.00"), tipo="PIX", nome="Fulano", documento="",
            recebido_em=timezone.make_aware(datetime.datetime(2026, 10, dia, 12, 0)),
        )
    saida = StringIO()
    call_command("conferir_recebidos", "--ignorar-antes", "2026-10-13", stdout=saida)
    assert "2 entrada(s) anteriores a 13/10/2026" in saida.getvalue()
    assert RecebimentoCora.objects.filter(situacao=RecebimentoCora.Situacao.NOVO).count() == 1
    assert RecebimentoCora.objects.filter(situacao=RecebimentoCora.Situacao.IGNORADO).count() == 2


def test_pix_com_juros_abre_a_baixa_com_o_juros_separado(auth_client, cliente):
    ct = novo_contrato(cliente, estrutura=Contrato.Estrutura.MENSAL, valor_parcela="300.00", num_parcelas=3,
                       juros_diario=Decimal("5.00"))
    Vencimento.objects.create(contrato=ct, numero=1, valor_previsto=Decimal("300.00"),
                              data_vencimento=timezone.localdate() - datetime.timedelta(days=1))
    entrada = RecebimentoCora.objects.create(entrada_id="ent_j", valor=Decimal("305.00"), recebido_em=timezone.now(),
                                             tipo="PIX", nome="Cliente", documento=cliente.cpf)

    inicial = auth_client.get(reverse("pagamentos:novo", args=[ct.pk]) + f"?recebido={entrada.pk}").context["form"].initial
    assert inicial["valor_pago"] == "300,00" and inicial["juros_pago"] == "5,00"


def _contrato_diario(cliente, atrasos, **kwargs):
    """Contrato diário de 33,50 (+ 5,00 de juros por diária vencida); uma parcela para cada item de ``atrasos``."""
    ct = novo_contrato(cliente, valor_parcela="33.50", num_parcelas=30, juros_diario=Decimal("5.00"), **kwargs)
    parcelas = [
        Vencimento.objects.create(contrato=ct, numero=numero, valor_previsto=Decimal("33.50"),
                                  data_vencimento=timezone.localdate() - datetime.timedelta(days=dias))
        for numero, dias in enumerate(atrasos, start=1)
    ]
    return ct, parcelas


def test_segundo_pix_de_mesmo_valor_nao_some_como_se_fosse_de_um_qr(cliente, extrato):
    from apps.pagamentos import recebidos
    from apps.pagamentos.models import CobrancaCora

    _, (parcela,) = _contrato_diario(cliente, atrasos=[1])
    CobrancaCora.objects.create(vencimento=parcela, cora_id="inv_a", valor=Decimal("38.50"), juros=Decimal("5.00"),
                                data_vencimento=parcela.data_vencimento, status=CobrancaCora.Status.ABERTO)
    extrato.append(_entrada("ent_a", "38.50", "Fulano", cliente.cpf))
    recebidos.sincronizar(forcar=True)
    assert Pagamento.objects.count() == 1

    _contrato_diario(cliente, atrasos=[1])  # nova dívida do mesmo valor
    extrato.append(_entrada("ent_b", "38.50", "Fulano", cliente.cpf))
    recebidos.sincronizar(forcar=True)
    segunda = RecebimentoCora.objects.get(entrada_id="ent_b")
    assert segunda.situacao != RecebimentoCora.Situacao.VINCULADO or segunda.pagamento is not None


@pytest.mark.parametrize("valor, principal, juros, quitadas", [
    ("38.50", "33.50", "5.00", 1),
    ("77.00", "67.00", "10.00", 2),
    ("115.50", "100.50", "15.00", 3),
])
def test_pix_quita_as_parcelas_vencidas_mais_antigas(cliente, extrato, valor, principal, juros, quitadas):
    from apps.pagamentos import recebidos

    _, parcelas = _contrato_diario(cliente, atrasos=[3, 2, 1])
    extrato.append(_entrada("ent_n", valor, "Fulano", cliente.cpf))
    recebidos.sincronizar(forcar=True)
    pagamento = Pagamento.objects.get()
    assert pagamento.vencimento == parcelas[0]
    assert (pagamento.valor_pago, pagamento.juros_pago) == (Decimal(principal), Decimal(juros))
    for parcela in parcelas:
        parcela.refresh_from_db()
    assert [p.status == Vencimento.Status.PAGO for p in parcelas] == [n < quitadas for n in range(3)]
    assert RecebimentoCora.objects.get().pagamento == pagamento


@pytest.mark.parametrize("valor", ["33.50", "50.00", "80.00"])
def test_valor_que_nao_fecha_parcelas_fica_para_a_equipe(cliente, extrato, valor):
    from apps.pagamentos import recebidos

    _contrato_diario(cliente, atrasos=[3, 2, 1])
    extrato.append(_entrada("ent_x", valor, "Fulano", cliente.cpf))
    recebidos.sincronizar(forcar=True)
    assert not Pagamento.objects.exists()
    assert RecebimentoCora.objects.get().situacao == RecebimentoCora.Situacao.NOVO


def test_varios_pix_seguidos_vao_quitando_o_atraso(cliente, extrato):
    """Caso real: 38,50, depois 77,00 e depois 38,50, com o QR gerado cobrando o total de todas."""
    from apps.pagamentos import recebidos
    from apps.pagamentos.models import CobrancaCora

    _, parcelas = _contrato_diario(cliente, atrasos=[4, 3, 2, 1])
    qr = CobrancaCora.objects.create(vencimento=parcelas[0], cora_id="inv_total", valor=Decimal("154.00"),
                                     juros=Decimal("20.00"), data_vencimento=parcelas[0].data_vencimento,
                                     status=CobrancaCora.Status.ABERTO)
    for identificador, valor in (("ent_a", "38.50"), ("ent_b", "77.00"), ("ent_c", "38.50")):
        extrato.append(_entrada(identificador, valor, "Fulano", cliente.cpf))
        recebidos.sincronizar(forcar=True)
    assert Pagamento.objects.count() == 3
    assert not Vencimento.objects.em_aberto().exists()
    assert not RecebimentoCora.objects.filter(pagamento__isnull=True).exists()
    qr.refresh_from_db()
    assert (qr.total_pago, qr.juros) == (Decimal("38.50"), Decimal("5.00"))


@pytest.fixture
def mensagens(monkeypatch, settings):
    """Troca o envio do WhatsApp por uma lista: nenhuma mensagem real sai dos testes."""
    from apps.pagamentos import cobranca, comprovantes

    settings.PIX_MODO = "estatico"
    settings.PIX_CHAVE = "pix@exemplo.com"
    settings.PIX_RECEBEDOR_NOME = "Loja Teste"
    settings.PIX_RECEBEDOR_CIDADE = "Fortaleza"
    enviadas = []

    def enviar(*, destinatario, texto):
        enviadas.append(texto)
        return {"simulado": False, "id": f"msg_{len(enviadas)}"}

    monkeypatch.setattr(cobranca, "enviar_mensagem", enviar)
    monkeypatch.setattr(comprovantes, "enviar_mensagem", enviar)
    return enviadas


def _receber(extrato, cliente, django_capture_on_commit_callbacks, valor, identificador="ent_r"):
    from apps.pagamentos import recebidos

    extrato.append(_entrada(identificador, valor, "Fulano", cliente.cpf))
    with django_capture_on_commit_callbacks(execute=True):
        recebidos.sincronizar(forcar=True)


def test_pix_que_nao_cobre_o_atraso_cobra_o_restante_uma_vez(cliente, extrato, mensagens, django_capture_on_commit_callbacks):
    from apps.pagamentos import recebidos
    from apps.pagamentos.models import Cobranca, CobrancaCora

    ct, parcelas = _contrato_diario(cliente, atrasos=[3, 2, 1])
    _receber(extrato, cliente, django_capture_on_commit_callbacks, "38.50")
    with django_capture_on_commit_callbacks(execute=True):
        recebidos.sincronizar(forcar=True)  # a mesma entrada de novo não repete a mensagem

    texto, codigo = mensagens
    assert "Recebemos seu Pix de R$ 38,50" in texto
    assert f"1 parcela(s): parcela 1 (venc. {parcelas[0].data_vencimento:%d/%m})" in texto
    assert "Ainda faltam 2 parcela(s) vencidas:" in texto
    assert "Parcelas: R$ 67,00\nJuros por atraso: R$ 10,00\nTotal: R$ 77,00" in texto
    qr = CobrancaCora.objects.get(vencimento=parcelas[1])
    assert codigo == qr.pix_copia_e_cola and qr.valor == Decimal("77.00")
    do_dia = Cobranca.objects.get(contrato=ct)
    assert do_dia.status == Cobranca.Status.ENVIADO and do_dia.vencimento == parcelas[1]


def test_cobranca_do_restante_substitui_a_confirmacao(cliente, extrato, mensagens, django_capture_on_commit_callbacks):
    from apps.pagamentos.models import CobrancaCora

    _, parcelas = _contrato_diario(cliente, atrasos=[3, 2, 1])
    CobrancaCora.objects.create(vencimento=parcelas[0], valor=Decimal("115.50"), juros=Decimal("15.00"),
                                data_vencimento=parcelas[0].data_vencimento, status=CobrancaCora.Status.ABERTO)
    _receber(extrato, cliente, django_capture_on_commit_callbacks, "77.00")
    assert len(mensagens) == 2 and "Ainda faltam 1 parcela(s)" in mensagens[0]


@pytest.mark.parametrize("motivo", ["quitou_tudo", "pausada", "suspensa"])
def test_sem_cobranca_do_restante_vai_so_a_confirmacao(cliente, extrato, mensagens, django_capture_on_commit_callbacks, motivo):
    from apps.pagamentos.models import CobrancaCora, ConfiguracaoCobranca

    _, parcelas = _contrato_diario(cliente, atrasos=[2, 1])
    CobrancaCora.objects.create(
        vencimento=parcelas[0], valor=Decimal("77.00"), data_vencimento=parcelas[0].data_vencimento,
        status=CobrancaCora.Status.CANCELADO if motivo == "suspensa" else CobrancaCora.Status.ABERTO)
    if motivo == "pausada":
        ConfiguracaoCobranca.definir(True)
    _receber(extrato, cliente, django_capture_on_commit_callbacks, "77.00" if motivo == "quitou_tudo" else "38.50")
    assert Pagamento.objects.count() == 1
    assert len(mensagens) == 1 and "Recebemos o seu pagamento" in mensagens[0]


def test_valores_da_cobranca_usam_separador_de_milhar():
    from apps.pagamentos.cobranca import _reais

    assert _reais(Decimal("1234.56")) == "R$ 1.234,56"
