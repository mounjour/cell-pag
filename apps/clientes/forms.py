from django import forms

from django.core.exceptions import ValidationError

from .models import Cliente, so_digitos, valida_grupo_whatsapp

TAMANHO_MAX_CSV = 1024 * 1024  # 1 MB


class ClienteForm(forms.ModelForm):
    # max_length maior que o do modelo para aceitar CPF com máscara; normalizado em clean_cpf.
    cpf = forms.CharField(
        label="CPF",
        max_length=14,
        error_messages={"required": "Digite o CPF do cliente."},
        widget=forms.TextInput(
            attrs={"inputmode": "numeric", "placeholder": "000.000.000-00", "data-mascara": "cpf", "autocomplete": "off"}
        ),
    )

    class Meta:
        model = Cliente
        fields = ["nome", "cpf", "telefone_whatsapp", "grupo_whatsapp", "endereco"]
        widgets = {
            "nome": forms.TextInput(attrs={"autocomplete": "off", "autocapitalize": "words"}),
            "telefone_whatsapp": forms.TextInput(
                attrs={"type": "tel", "inputmode": "tel", "placeholder": "(83) 99999-0000", "data-mascara": "telefone", "autocomplete": "off"}
            ),
            "endereco": forms.TextInput(attrs={"placeholder": "Rua, número, bairro e cidade", "autocomplete": "off"}),
        }
        labels = {"endereco": "Endereço (opcional)"}
        error_messages = {
            "nome": {"required": "Digite o nome completo do cliente."},
            "telefone_whatsapp": {
                "required": "Digite o telefone do cliente, com o DDD.",
                "invalid": "Este telefone não está certo. Digite o DDD e o número, como (83) 99999-0000.",
            },
        }

    def __init__(self, *args, **kwargs):
        self.grupos_assincronos = kwargs.pop("grupos_assincronos", False)
        super().__init__(*args, **kwargs)
        if not self.instance.pk:  # na edição não: no celular o teclado abriria por cima do cadastro
            self.fields["nome"].widget.attrs["autofocus"] = True
        self._nome_grupo_atual = self.instance.grupo_whatsapp_nome
        self._nomes_dos_grupos = {}
        if self.grupos_assincronos:
            from django.core.cache import cache

            self.fields["grupo_whatsapp_token"] = forms.CharField(required=False, widget=forms.HiddenInput)
            # O grupo é escolhido na lista (static/js/cliente_grupos.js); este campo é o caminho manual.
            self.fields["grupo_whatsapp"].label = "Identificador do grupo"
            self.fields["grupo_whatsapp"].help_text = "Termina em @g.us. Aparece em Conexões, em Grupos do WhatsApp."
            grupos = cache.get("whatsapp_grupos_antigo") or []
            self._nomes_dos_grupos = {g["id"]: g["nome"] for g in grupos}
            return  # GET e POST do cliente nunca esperam pela API.
        from apps.pagamentos.whatsapp import grupos_do_whatsapp

        grupos = grupos_do_whatsapp()
        self.grupos_indisponiveis = grupos is None
        if grupos is None:
            return  # sem lista (simulação ou Evolution fora do ar): fica o campo de texto
        atual = self.instance.grupo_whatsapp if self.instance and self.instance.pk else ""
        opcoes = [("", "Sem grupo: usar o telefone do cliente")]
        for g in grupos:
            self._nomes_dos_grupos[g["id"]] = g["nome"]
            opcoes.append((g["id"], f"{g['nome']} ({g['participantes']} participantes)"))
        if atual and atual not in self._nomes_dos_grupos:  # o grupo gravado não aparece mais na lista: mantém a escolha
            opcoes.append((atual, f"{self.instance.grupo_whatsapp_nome or atual} (não encontrado agora)"))
        campo = self.fields["grupo_whatsapp"]
        self.fields["grupo_whatsapp"] = forms.ChoiceField(
            label=campo.label, required=False, choices=opcoes, help_text=campo.help_text,
        )
        # A lista da Evolution pode não trazer o grupo: dá para colar o identificador (aparece em Conexões > Grupos do WhatsApp).
        self.fields["grupo_whatsapp_manual"] = forms.CharField(
            label="Ou cole o identificador do grupo", required=False, max_length=60,
            help_text="Use se o grupo não estiver na lista acima. Termina em @g.us.",
        )
        self.order_fields(["nome", "cpf", "telefone_whatsapp", "grupo_whatsapp", "grupo_whatsapp_manual", "endereco"])

    def clean_cpf(self) -> str:
        cpf = so_digitos(self.cleaned_data.get("cpf", ""))
        dono = Cliente.objects.filter(cpf=cpf).exclude(pk=self.instance.pk).first() if cpf else None
        if dono:
            raise forms.ValidationError(f"Este CPF já está cadastrado para {dono.nome}.")
        return cpf

    def clean(self):
        dados = super().clean()
        manual = (dados.get("grupo_whatsapp_manual") or "").strip()
        if manual:
            try:
                valida_grupo_whatsapp(manual)
            except ValidationError as exc:
                self.add_error("grupo_whatsapp_manual", exc)
            else:
                dados["grupo_whatsapp"] = manual
        return dados

    def save(self, commit=True):
        cliente = super().save(commit=False)
        grupo = self.cleaned_data.get("grupo_whatsapp") or ""
        if self.grupos_assincronos and self.cleaned_data.get("grupo_whatsapp_token"):
            from django.core import signing

            try:
                escolha = signing.loads(self.cleaned_data["grupo_whatsapp_token"], salt="cliente-grupo")
                if escolha["id"] == grupo:
                    self._nomes_dos_grupos[grupo] = escolha["nome"]
            except signing.BadSignature:
                pass
        if not grupo:
            cliente.grupo_whatsapp_nome = ""
        elif grupo in self._nomes_dos_grupos:
            cliente.grupo_whatsapp_nome = self._nomes_dos_grupos[grupo][:120]
        elif self.cleaned_data.get("grupo_whatsapp_manual") or self.grupos_assincronos:
            from apps.pagamentos.models import GrupoWhatsApp

            visto = GrupoWhatsApp.objects.filter(jid=grupo).first()
            cliente.grupo_whatsapp_nome = visto.nome if visto else (
                self._nome_grupo_atual
                if grupo == self.initial.get("grupo_whatsapp") else ""
            )
        if commit:
            cliente.save()
        return cliente


class ImportarClientesForm(forms.Form):
    arquivo = forms.FileField(
        label="Arquivo CSV de clientes",
        widget=forms.ClearableFileInput(attrs={
            "accept": ".csv", "data-max-mb": "1",
            "data-erro-tipo": "Este arquivo não é CSV. Na planilha, use “Salvar como” e escolha CSV.",
        }),
        error_messages={"required": "Escolha o arquivo CSV.", "empty": "Este arquivo está vazio. Escolha outro."},
        help_text="Colunas: nome, cpf e telefone (endereço é opcional). A prévia não cadastra nada.",
    )

    def clean_arquivo(self):
        arquivo = self.cleaned_data["arquivo"]
        if not arquivo.name.lower().endswith(".csv"):
            raise forms.ValidationError("Este arquivo não é CSV. Na planilha, use “Salvar como” e escolha CSV.")
        if arquivo.size > TAMANHO_MAX_CSV:
            raise forms.ValidationError(f"Este arquivo tem {arquivo.size / 1048576:.1f} MB e o limite é 1 MB.".replace(".", ",", 1))
        return arquivo
