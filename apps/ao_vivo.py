"""Atualização ao vivo: a tela troca só os resultados, sem recarregar a página.

O JavaScript (static/js/ao_vivo.js) pede a mesma URL com o cabeçalho X-Ao-Vivo: 1.
Quando ele vem, a view devolve só o trecho da tela (template_ao_vivo). Sem o
cabeçalho, ou sem JavaScript, a página inteira volta como sempre.
"""

from django.utils.cache import patch_vary_headers

CABECALHO = "X-Ao-Vivo"


class AoVivoMixin:
    template_ao_vivo = None

    def pede_ao_vivo(self) -> bool:
        return bool(self.template_ao_vivo) and self.request.headers.get(CABECALHO) == "1"

    def get_template_names(self):
        if self.pede_ao_vivo():
            return [self.template_ao_vivo]
        return super().get_template_names()

    def render_to_response(self, context, **kwargs):
        resposta = super().render_to_response(context, **kwargs)
        # Mesma URL, duas respostas: o cache não pode misturar a parte com a página inteira.
        patch_vary_headers(resposta, [CABECALHO])
        return resposta
