import re

from django.core.exceptions import ValidationError
from django.db import models
from phonenumber_field.modelfields import PhoneNumberField
from validate_docbr import CPF as CPFValidator


def valida_cpf(valor: str) -> None:
    """Valida dígitos verificadores do CPF (via validate-docbr)."""
    digitos = so_digitos(valor)
    if len(digitos) != 11:
        raise ValidationError(f"O CPF tem 11 números e você digitou {len(digitos)}.", code="cpf_invalido")
    if not CPFValidator().validate(digitos):
        raise ValidationError("Este CPF não existe. Confira se algum número foi trocado.", code="cpf_invalido")


def so_digitos(valor: str) -> str:
    return re.sub(r"\D", "", valor or "")


def valida_grupo_whatsapp(valor: str) -> None:
    """O identificador de um grupo do WhatsApp termina em ``@g.us`` (ex.: ``120363012345678901@g.us``)."""
    if valor and not re.fullmatch(r"\d{8,20}(-\d{5,15})?@g\.us", valor):
        raise ValidationError("Este identificador de grupo não está certo. Ele tem só números e termina em @g.us.", code="grupo_invalido")


class Cliente(models.Model):
    """Cliente que comprou um ou mais aparelhos a prazo.

    Campos conforme resposta R5 do roteiro: nome, CPF e telefone obrigatórios;
    endereço opcional. Um cliente pode ter vários contratos (ver app `contratos`).
    """

    nome = models.CharField("nome completo", max_length=150)
    cpf = models.CharField(
        "CPF",
        max_length=11,
        unique=True,
        validators=[valida_cpf],
        help_text="Somente números (11 dígitos).",
    )
    telefone_whatsapp = PhoneNumberField("telefone / WhatsApp", region="BR")
    endereco = models.CharField("endereço", max_length=255, blank=True)
    grupo_whatsapp = models.CharField(
        "grupo do WhatsApp", max_length=60, blank=True, validators=[valida_grupo_whatsapp],
        help_text=(
            "Opcional. Grupo em que o cliente está junto com a equipe: as mensagens do sistema vão para ele em vez "
            "do telefone do cliente. Use só grupos com o cliente e a equipe: a cobrança mostra valores e juros."
        ),
    )
    grupo_whatsapp_nome = models.CharField("nome do grupo", max_length=120, blank=True)
    ativo = models.BooleanField(
        "ativo",
        default=True,
        help_text=(
            "Desmarcado = arquivado (some da lista principal, mas o cadastro e o "
            "histórico de contratos/pagamentos continuam intactos)."
        ),
    )

    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("atualizado em", auto_now=True)

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        ordering = ["nome"]

    def __str__(self) -> str:
        return self.nome

    def clean_fields(self, exclude=None) -> None:
        # Normaliza o CPF para dígitos ANTES de rodar os validadores de campo
        # (max_length e dígito verificador), então "000.000.000-00" é aceito.
        if self.cpf:
            self.cpf = so_digitos(self.cpf)
        super().clean_fields(exclude=exclude)

    @property
    def iniciais(self) -> str:
        """Primeira letra do primeiro e do último nome (``Ana Beatriz Nogueira`` → ``AN``)."""
        nomes = self.nome.split()
        if len(nomes) < 2:
            return self.nome.strip()[:2].upper()
        return (nomes[0][0] + nomes[-1][0]).upper()

    @property
    def cpf_formatado(self) -> str:
        c = self.cpf
        return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}" if len(c) == 11 else c

    @property
    def telefone_exibicao(self) -> str:
        """Telefone legível: ``(83) 98888-7777`` para BR, E.164 para o resto."""
        tel = self.telefone_whatsapp
        if not tel:
            return ""
        try:
            return tel.as_national if tel.country_code == 55 else tel.as_international
        except Exception:
            return str(tel)

    @property
    def destino_whatsapp(self) -> str:
        """Para onde vão as mensagens do sistema: o grupo (com o cliente e a equipe), se houver; senão, o telefone."""
        if self.grupo_whatsapp:
            return self.grupo_whatsapp
        try:
            return so_digitos(self.telefone_whatsapp.as_e164)
        except AttributeError:
            return so_digitos(str(self.telefone_whatsapp or ""))

    @property
    def whatsapp_url(self) -> str:
        """Link ``wa.me`` a partir do telefone (só dígitos do E.164)."""
        tel = self.telefone_whatsapp
        if not tel:
            return ""
        try:
            return f"https://wa.me/{so_digitos(tel.as_e164)}"
        except Exception:
            return ""

    @property
    def contratos_ativos(self):
        return self.contratos.exclude(status=self.contratos.model.Status.QUITADO)

    @property
    def pode_ser_excluido(self) -> bool:
        """Só dá para apagar de vez um cliente sem nenhum contrato — com
        contrato (mesmo quitado) o banco protege o histórico financeiro
        (``on_delete=PROTECT`` em Contrato → Cliente). Para esses casos, a
        ação correta é arquivar (ver `ativo`), não excluir."""
        return not self.contratos.exists()

    @property
    def todos_contratos_quitados(self) -> bool:
        """True quando o cliente tem pelo menos 1 contrato e todos estão
        quitados — momento de avisar que dá pra arquivar o cadastro."""
        contratos = list(self.contratos.all())
        return bool(contratos) and all(ct.quitado for ct in contratos)
