from django.urls import path

from . import views
from .webhooks import WhatsAppWebhookView
from .cora_webhooks import CoraWebhookView

app_name = "pagamentos"

urlpatterns = [
    path("contrato/<int:contrato_pk>/previsao/", views.PagamentoPrevisaoView.as_view(), name="previsao"),
    path("cobrar-hoje/", views.CobrarHojeView.as_view(), name="cobrar_hoje"),
    path("recebidos/", views.RecebidosView.as_view(), name="recebidos"),
    path("rotinas/", views.RotinasView.as_view(), name="rotinas"),
    path("mensagens/", views.MensagensView.as_view(), name="mensagens"),
    path("conferencia-cora/", views.ConferenciaCoraView.as_view(), name="conferencia_cora"),
    path("recebidos/<int:pk>/ignorar/", views.RecebidoIgnorarView.as_view(), name="recebido_ignorar"),
    path("proximas-cobrancas/", views.ProximasCobrancasView.as_view(), name="proximas_cobrancas"),
    path("cobrar-hoje/pausa/", views.CobrancasPausaView.as_view(), name="cobrancas_pausa"),
    path("contrato/<int:contrato_pk>/contatos/novo/", views.ContatoCriarView.as_view(), name="contato_novo"),
    path("contatos/<int:pk>/excluir/", views.ContatoExcluirView.as_view(), name="contato_excluir"),
    path("parcela/<int:pk>/acordo/", views.AcordoView.as_view(), name="acordo"),
    path("contrato/<int:contrato_pk>/dispensar-juros/", views.DispensarJurosView.as_view(), name="dispensar_juros"),
    path("parcela/<int:pk>/editar/", views.ParcelaEditarView.as_view(), name="parcela_editar"),
    path("acordos/<int:pk>/desfazer/", views.AcordoDesfazerView.as_view(), name="acordo_desfazer"),
    path("pix/", views.PixPainelView.as_view(), name="pix_painel"),
    path("pix/<int:pk>/cancelar/", views.PixCancelarView.as_view(), name="pix_cancelar"),
    path(
        "parcela/<int:vencimento_pk>/suspender/",
        views.CobrancaSuspenderView.as_view(),
        name="cobranca_suspender",
    ),
    path("pix/<int:pk>/retomar/", views.CobrancaRetomarView.as_view(), name="cobranca_retomar"),
    path("comprovantes/<int:pk>/conferir/", views.ComprovanteConferirView.as_view(), name="comprovante_conferir"),
    path("comprovantes/<int:pk>/descartar/", views.ComprovanteDescartarView.as_view(), name="comprovante_descartar"),
    path(
        "pix/<int:pk>/duplicidade-resolvida/",
        views.PixDuplicidadeResolvidaView.as_view(),
        name="pix_duplicidade_resolvida",
    ),
    path("historico/", views.HistoricoPagamentosView.as_view(), name="historico"),
    path("conexoes/", views.ConexoesView.as_view(), name="conexoes"),
    path("conexoes/status/", views.ConexoesStatusView.as_view(), name="conexoes_status"),
    path("conexoes/gerar-qr/", views.ConexoesGerarQrView.as_view(), name="conexoes_gerar_qr"),
    path("conexoes/qr/", views.ConexoesQrView.as_view(), name="conexoes_qr"),
    path("conexoes/grupos/", views.GruposWhatsAppView.as_view(), name="grupos_whatsapp"),
    path("conexoes/reiniciar/", views.ConexoesReiniciarView.as_view(), name="conexoes_reiniciar"),
    path("conexoes/desconectar/", views.ConexoesDesconectarView.as_view(), name="conexoes_desconectar"),
    path("contrato/<int:contrato_pk>/cobranca/enviar/", views.CobrancaEnviarView.as_view(), name="cobranca_enviar"),
    path(
        "comprovante/<int:pk>/",
        views.ComprovanteDownloadView.as_view(),
        name="comprovante",
    ),
    path("webhooks/whatsapp/", WhatsAppWebhookView.as_view(), name="whatsapp_webhook"),
    path("webhooks/cora/", CoraWebhookView.as_view(), name="cora_webhook"),
    path(
        "contrato/<int:contrato_pk>/novo/",
        views.PagamentoCreateView.as_view(),
        name="novo",
    ),
    path(
        "contrato/<int:contrato_pk>/<int:pk>/editar/",
        views.PagamentoEditarView.as_view(),
        name="pagamento_editar",
    ),
    path(
        "contrato/<int:contrato_pk>/<int:pk>/estornar/",
        views.PagamentoEstornarView.as_view(),
        name="estornar",
    ),
]
