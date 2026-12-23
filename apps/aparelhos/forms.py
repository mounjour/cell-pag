import re

from django import forms

from apps.contratos.forms import moeda_para_decimal

from .models import Aparelho
from .catalogo import opcoes_modelos

TAMANHO_MAX_CSV = 1024 * 1024  # 1 MB


def _formata_moeda(valor) -> str:
    return f"{valor:.2f}".replace(".", ",")


class AparelhoForm(forms.ModelForm):
    modelo = forms.ChoiceField(
        label="Modelo do iPhone", choices=opcoes_modelos(), error_messages={"required": "Escolha o modelo do aparelho."}
    )
    # Mesmo padrão de dinheiro-como-texto do ContratoForm (aceita vírgula).
    custo = forms.CharField(
        label="Custo de compra (opcional)",
        required=False,
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,00", "class": "money"}),
    )

    class Meta:
        model = Aparelho
        fields = ["modelo", "imei", "custo", "fornecedor", "data_compra", "observacoes"]
        widgets = {
            "imei": forms.TextInput(attrs={"inputmode": "numeric", "maxlength": "20", "placeholder": "Só os números", "autocomplete": "off", "data-mascara": "imei", "data-digitos": "15"}),
            "fornecedor": forms.TextInput(attrs={"placeholder": "Loja ou pessoa de quem comprou"}),
            "data_compra": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "observacoes": forms.Textarea(attrs={"rows": 3, "placeholder": "Ex.: marcas de uso, acessórios que acompanham"}),
        }
        labels = {
            "fornecedor": "Fornecedor (opcional)", "data_compra": "Data da compra (opcional)",
            "observacoes": "Observações (opcional)",
        }
        error_messages = {
            "imei": {"required": "Digite o IMEI do aparelho."},
            "data_compra": {"invalid": "Esta data não existe. Confira o dia, o mês e o ano."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        atual = self.instance.modelo if self.instance and self.instance.pk else ""
        self.fields["modelo"].choices = opcoes_modelos(atual=atual)
        if not self.instance.pk:
            self.fields["modelo"].widget.attrs["autofocus"] = True
        self.fields["data_compra"].input_formats = ["%Y-%m-%d"]
        self.fields["imei"].required = True
        self.fields["imei"].help_text = "São 15 dígitos. No aparelho, digite *#06# para ver."
        if self.instance and self.instance.pk and self.instance.custo is not None:
            self.initial["custo"] = _formata_moeda(self.instance.custo)

    def clean_custo(self):
        return moeda_para_decimal(self.cleaned_data.get("custo"))

    def clean_imei(self):
        imei = re.sub(r"\D", "", self.cleaned_data.get("imei") or "")
        if not imei:
            raise forms.ValidationError("O IMEI só tem números. Digite *#06# no aparelho para ver.")
        dono = Aparelho.objects.filter(imei=imei).exclude(pk=self.instance.pk).first()
        if dono:
            raise forms.ValidationError(f"Este IMEI já está cadastrado no aparelho {dono.modelo}.")
        return imei


class ImportarAparelhosForm(forms.Form):
    arquivo = forms.FileField(
        label="Arquivo CSV de aparelhos",
        widget=forms.ClearableFileInput(attrs={
            "accept": ".csv", "data-max-mb": "1",
            "data-erro-tipo": "Este arquivo não é CSV. Na planilha, use “Salvar como” e escolha CSV.",
        }),
        error_messages={"required": "Escolha o arquivo CSV.", "empty": "Este arquivo está vazio. Escolha outro."},
        help_text="Colunas: modelo e imei (custo, fornecedor, data da compra e observações são opcionais). A prévia não cadastra nada.",
    )

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if not arquivo.name.lower().endswith(".csv"):
            raise forms.ValidationError("Este arquivo não é CSV. Na planilha, use “Salvar como” e escolha CSV.")
        if arquivo.size > TAMANHO_MAX_CSV:
            raise forms.ValidationError(f"Este arquivo tem {arquivo.size / 1048576:.1f} MB e o limite é 1 MB.".replace(".", ",", 1))
        return arquivo
