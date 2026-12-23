"""Formulário de baixa de pagamento (Fase 3)."""

import datetime
import json
from decimal import Decimal

from django import forms
from django.utils import timezone

from apps.contratos.forms import moeda_para_decimal
from apps.validadores import ATRIBUTOS_UPLOAD, MENSAGEM_TIPO_DE_ARQUIVO

from .models import ContatoDeCobranca, Pagamento, Vencimento


class PagamentoForm(forms.ModelForm):
    # Dinheiro entra como texto para aceitar vírgula decimal (mesmo padrão do
    # ContratoForm); convertido em clean_valor_pago / clean_juros_pago.
    valor_pago = forms.CharField(
        label="Valor da parcela recebido",
        error_messages={"required": "Digite o valor que o cliente pagou."},
        widget=forms.TextInput(
            attrs={"inputmode": "decimal", "placeholder": "0,00", "class": "money"}
        ),
    )
    juros_pago = forms.CharField(
        label="Juros recebidos",
        required=False,
        widget=forms.TextInput(
            attrs={"inputmode": "decimal", "placeholder": "0,00", "class": "money"}
        ),
        help_text=(
            "Já vem com o cálculo de hoje e não abate a parcela. "
            "Deixe 0,00 só se o combinado for outro."
        ),
    )

    # Só ajuda a preencher o valor: a baixa continua sendo uma, na parcela escolhida; o que passa dela
    # abate e quita as seguintes sozinho (ver Pagamento.registrar).
    quantidade = forms.TypedChoiceField(
        label="Quantas parcelas este pagamento quita?", required=False, coerce=int, empty_value=None, choices=[],
    )
    recebido = forms.IntegerField(required=False, widget=forms.HiddenInput)  # entrada do extrato da Cora que originou o pagamento
    field_order = ["recebido", "vencimento", "quantidade", "data_pagamento", "forma", "valor_pago", "juros_pago", "comprovante", "observacao"]

    class Meta:
        model = Pagamento
        fields = [
            "vencimento",
            "data_pagamento",
            "valor_pago",
            "juros_pago",
            "forma",
            "comprovante",
            "observacao",
        ]
        widgets = {
            "data_pagamento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "observacao": forms.Textarea(attrs={"rows": 2, "placeholder": "Ex.: pagou metade em dinheiro"}),
            "comprovante": forms.ClearableFileInput(attrs=ATRIBUTOS_UPLOAD),
        }
        error_messages = {
            "vencimento": {
                "required": "Escolha a parcela que foi paga.",
                "invalid_choice": "Esta parcela não está mais em aberto. Escolha outra.",
            },
            "data_pagamento": {"required": "Escolha a data do pagamento.", "invalid": "Esta data não existe. Confira o dia, o mês e o ano."},
            "forma": {"required": "Escolha a forma de pagamento."},
            "comprovante": {
                "invalid_extension": MENSAGEM_TIPO_DE_ARQUIVO, "empty": "Este arquivo está vazio. Escolha outro.",
            },
        }

    def __init__(self, *args, contrato=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.contrato = contrato
        self.fields["data_pagamento"].input_formats = ["%Y-%m-%d"]
        self.fields["data_pagamento"].widget.attrs["max"] = timezone.localdate().isoformat()

        abertas = (
            contrato.vencimentos.em_aberto().order_by("numero")  # parcela com pagamento parcial segue aqui, até quitar
            if contrato is not None
            else Vencimento.objects.none()
        )
        self.fields["vencimento"].queryset = abertas
        self.fields["vencimento"].label = "Parcela"
        self.fields["comprovante"].label = "Comprovante (opcional)"
        self.fields["observacao"].label = "Observação (opcional)"
        self.fields["vencimento"].empty_label = None
        self.fields["vencimento"].label_from_instance = self._rotulo_parcela

        self._configurar_quantidade(abertas, contrato)
        if not self.is_bound and abertas:
            primeira = abertas.first()
            self.initial.setdefault("vencimento", primeira.pk)
            from .agenda import parcelas_a_cobrar

            parcelas = parcelas_a_cobrar(contrato, timezone.localdate())
            # Sugere só a parcela mais antiga, mesmo com outras vencidas: quem recebeu mais escolhe a quantidade.
            valor = primeira.saldo
            juros = next((p.juros for p in parcelas if p.numero == primeira.numero), Decimal("0.00"))
            if "quantidade" in self.fields:
                self.initial.setdefault("quantidade", 1)
            self.initial.setdefault("valor_pago", _formata_moeda(valor))
            self.initial.setdefault("juros_pago", _formata_moeda(juros))
            self.initial.setdefault("data_pagamento", timezone.localdate())

    def _configurar_quantidade(self, abertas, contrato):
        """Escolha de quantas parcelas o pagamento quita: o valor e o juros sugeridos passam a ser a soma delas."""
        lista = list(abertas[:24]) if contrato is not None else []
        if len(lista) < 2:
            del self.fields["quantidade"]
            return
        from .agenda import parcelas_a_cobrar

        juros = {p.numero: p.juros for p in parcelas_a_cobrar(contrato, timezone.localdate())}
        campo = self.fields["quantidade"]
        campo.choices = [(i, f"{i} parcela{'s' if i > 1 else ''}") for i in range(1, len(lista) + 1)]
        campo.help_text = (
            "A partir da parcela escolhida. O valor e o juros são somados sozinhos, e dá para ajustar."
        )
        campo.widget.attrs["data-parcelas"] = json.dumps([
            {"id": v.pk, "saldo": f"{v.saldo:.2f}", "juros": f"{juros.get(v.numero, Decimal('0.00')):.2f}"} for v in lista
        ])

    @staticmethod
    def _rotulo_parcela(venc: Vencimento) -> str:
        # Curto para caber no campo sem cortar o valor.
        return f"Nº {venc.numero}, {venc.data_vencimento:%d/%m/%Y}, falta R$ {_formata_moeda(venc.saldo)}"

    def clean_valor_pago(self):
        valor = moeda_para_decimal(self.cleaned_data.get("valor_pago"))
        if valor is None or valor <= 0:
            raise forms.ValidationError("O valor recebido precisa ser maior que zero.")
        return valor

    def clean_juros_pago(self):
        bruto = self.cleaned_data.get("juros_pago")
        if not bruto:
            return Decimal("0.00")
        valor = moeda_para_decimal(bruto)
        if valor is None or valor < 0:
            raise forms.ValidationError("O juros não pode ser negativo. Sem juros, deixe em branco.")
        return valor

    def clean_data_pagamento(self):
        data = self.cleaned_data.get("data_pagamento")
        if data and data > timezone.localdate():
            raise forms.ValidationError(f"A data do pagamento não pode ser no futuro. Hoje é {timezone.localdate():%d/%m/%Y}.")
        return data

    def clean(self):
        dados = super().clean()
        venc, valor, data = dados.get("vencimento"), dados.get("valor_pago"), dados.get("data_pagamento")
        if venc is not None and valor and data and pagamento_repetido(
            venc, valor, dados.get("juros_pago") or Decimal("0.00"), data, dados.get("forma")
        ):
            self.add_error(
                "valor_pago",
                f"Um pagamento igual ({_formata_moeda(valor)}) acabou de ser registrado na parcela {venc.numero}. "
                "Se foi por engano, não precisa lançar de novo; se o cliente pagou duas vezes, espere alguns minutos.",
            )
        return dados


JANELA_DE_PAGAMENTO_REPETIDO = datetime.timedelta(minutes=10)


def pagamento_repetido(vencimento, valor, juros, data, forma) -> bool:
    """Já existe, na mesma parcela, um pagamento idêntico lançado há poucos minutos (clique duplo, tela reenviada)."""
    return vencimento.pagamentos.filter(
        valor_pago=valor, juros_pago=juros, data_pagamento=data, forma=forma,
        criado_em__gte=timezone.now() - JANELA_DE_PAGAMENTO_REPETIDO,
    ).exists()


def _formata_moeda(valor) -> str:
    return f"{valor:.2f}".replace(".", ",")


MENSAGENS_DO_CONTATO = {
    "promessa_para": "Informe até quando o cliente prometeu pagar.",
    "nota": "Escreva o que aconteceu neste contato.",
}


class ContatoDeCobrancaForm(forms.ModelForm):
    """Anota um contato de cobrança; quem prometeu pagar informa até quando."""

    class Meta:
        model = ContatoDeCobranca
        fields = ["tipo", "resultado", "promessa_para", "nota"]
        widgets = {
            "promessa_para": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "nota": forms.Textarea(attrs={"rows": 2, "maxlength": "500", "placeholder": "O que foi combinado? (opcional)"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["promessa_para"].input_formats = ["%Y-%m-%d"]
        self.fields["promessa_para"].widget.attrs["min"] = timezone.localdate().isoformat()
        # Estes dois só são obrigatórios conforme o resultado (static/js/contato_cobranca.js).
        for campo, mensagem in MENSAGENS_DO_CONTATO.items():
            self.fields[campo].widget.attrs["data-erro-vazio"] = mensagem

    def clean(self):
        dados = super().clean()
        resultado = dados.get("resultado")
        data = dados.get("promessa_para")
        if resultado == ContatoDeCobranca.Resultado.PROMESSA:
            if not data:
                self.add_error("promessa_para", MENSAGENS_DO_CONTATO["promessa_para"])
            elif data < timezone.localdate():
                self.add_error("promessa_para", f"A data prometida não pode estar no passado. Hoje é {timezone.localdate():%d/%m/%Y}.")
        else:
            dados["promessa_para"] = None  # só a promessa tem data
            if resultado == ContatoDeCobranca.Resultado.OUTRO and not (dados.get("nota") or "").strip():
                self.add_error("nota", MENSAGENS_DO_CONTATO["nota"])
        return dados


class ParcelaEditarForm(forms.Form):
    """Editar data, valor e "valor a mais" de uma parcela."""

    data_vencimento = forms.DateField(
        label="Data de cobrança", input_formats=["%Y-%m-%d"],
        error_messages={"required": "Escolha a data de cobrança.", "invalid": "Esta data não existe. Confira o dia, o mês e o ano."},
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    valor_base = forms.CharField(
        label="Valor da parcela", error_messages={"required": "Digite o valor da parcela."},
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,00", "class": "money"}),
    )
    acrescimo = forms.CharField(
        label="Valor a mais (opcional)", required=False,
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,00", "class": "money"}),
        help_text="Somado à parcela na cobrança. Use negativo para dar desconto.",
    )
    motivo = forms.CharField(
        label="Motivo do ajuste (opcional)", required=False, max_length=120,
        widget=forms.TextInput(attrs={"placeholder": "Ex.: acessório, troca de tela"}),
    )

    def clean_valor_base(self):
        return moeda_para_decimal(self.cleaned_data["valor_base"])

    def clean_acrescimo(self):
        return moeda_para_decimal(self.cleaned_data.get("acrescimo")) or Decimal("0.00")


class AcordoPerdaoForm(forms.Form):
    """Perdoar (parte d)o juros do atraso de uma parcela."""

    juros = forms.CharField(
        label="Juros a perdoar", error_messages={"required": "Digite quanto de juros quer perdoar."},
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,00", "class": "money"}),
    )
    nota = forms.CharField(
        label="Anotação (opcional)", required=False, max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "Ex.: cliente em dia há 6 meses"}),
    )

    def clean_juros(self):
        valor = moeda_para_decimal(self.cleaned_data["juros"])
        if valor <= 0:
            raise forms.ValidationError("O valor a perdoar precisa ser maior que zero.")
        return valor


class DispensarJurosForm(forms.Form):
    """Dispensar juros de várias parcelas. Sem ``valor``, zera os juros das marcadas."""

    parcelas = forms.TypedMultipleChoiceField(
        coerce=int, required=False, widget=forms.CheckboxSelectMultiple, label="Parcelas",
    )
    valor = forms.CharField(
        label="Valor a dispensar (opcional)", required=False,
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "todo o juros", "class": "money"}),
        help_text="Em branco, dispensa todo o juros das parcelas marcadas. Com valor, abate das mais antigas.",
    )
    nota = forms.CharField(
        label="Anotação (opcional)", required=False, max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "Ex.: acordo por telefone"}),
    )

    def __init__(self, *args, com_juros=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["parcelas"].choices = [
            (v.numero, f"Parcela {v.numero} · {v.data_vencimento:%d/%m/%Y} · juros R$ {f'{juros:.2f}'.replace('.', ',')}")
            for v, juros in com_juros
        ]

    def clean_valor(self):
        texto = (self.cleaned_data.get("valor") or "").strip()
        if not texto:
            return None
        valor = moeda_para_decimal(texto)
        if valor <= 0:
            raise forms.ValidationError("O valor a dispensar precisa ser maior que zero. Em branco, dispensa tudo.")
        return valor


class AcordoNovaDataForm(forms.Form):
    """Marcar uma nova data de cobrança para a parcela."""

    nova_data = forms.DateField(
        label="Nova data de cobrança", input_formats=["%Y-%m-%d"],
        error_messages={"required": "Escolha a nova data de cobrança.", "invalid": "Esta data não existe. Confira o dia, o mês e o ano."},
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    nota = forms.CharField(
        label="Anotação (opcional)", required=False, max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "Ex.: recebe o salário dia 20"}),
    )


class PagamentoEdicaoForm(forms.ModelForm):
    """Corrige uma baixa já lançada: data, juros, forma e observação (o valor da parcela não muda aqui)."""

    juros_pago = forms.CharField(
        label="Juros recebidos", required=False,
        widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,00", "class": "money"}),
        help_text="Fica registrado à parte; não altera o valor da parcela nem o da próxima.",
    )

    class Meta:
        model = Pagamento
        fields = ["data_pagamento", "juros_pago", "forma", "observacao"]
        widgets = {
            "data_pagamento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "observacao": forms.Textarea(attrs={"rows": 2, "placeholder": "Ex.: pagou metade em dinheiro"}),
        }
        labels = {"observacao": "Observação (opcional)"}
        error_messages = {campo: PagamentoForm.Meta.error_messages[campo] for campo in ("data_pagamento", "forma")}

    clean_juros_pago = PagamentoForm.clean_juros_pago
    clean_data_pagamento = PagamentoForm.clean_data_pagamento
