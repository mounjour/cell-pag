"""Validadores compartilhados de upload de arquivo.

Aplicados nos ``FileField`` (comprovante de pagamento, documento de contrato).
Rodam na validação do ModelForm — que é o único caminho de upload (formulário
web e admin).
"""

from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator

EXTENSOES_UPLOAD = ["pdf", "jpg", "jpeg", "png", "webp"]
TAMANHO_MAX_UPLOAD = 10 * 1024 * 1024  # 10 MB

MENSAGEM_TIPO_DE_ARQUIVO = "Este tipo de arquivo não é aceito. Envie PDF, JPG, PNG ou WEBP."
#: Atributos do campo de arquivo: o navegador já avisa antes de enviar (static/js/erros_formulario.js).
ATRIBUTOS_UPLOAD = {
    "accept": ",".join(f".{e}" for e in EXTENSOES_UPLOAD), "data-max-mb": str(TAMANHO_MAX_UPLOAD // (1024 * 1024)),
    "data-erro-tipo": MENSAGEM_TIPO_DE_ARQUIVO,
}

validar_extensao_upload = FileExtensionValidator(allowed_extensions=EXTENSOES_UPLOAD)


def validar_tamanho_upload(arquivo):
    tamanho = getattr(arquivo, "size", None)
    if tamanho and tamanho > TAMANHO_MAX_UPLOAD:
        raise ValidationError(
            f"Este arquivo tem {tamanho / 1048576:.1f} MB e o limite é {TAMANHO_MAX_UPLOAD // 1048576} MB.".replace(".", ",", 1)
        )
