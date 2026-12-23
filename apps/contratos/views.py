import datetime
import logging
import uuid

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.core import signing
from django.http import JsonResponse
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.arquivos import servir_anexo
from apps.clientes.models import Cliente

from .forms import ContratoForm, DocumentoContratoForm, PlanilhaPreviaForm, PrevisaoContratoForm, ResolverImportacaoForm, moeda_para_decimal, erro_de_parcela_paga_no_futuro
from . import importacao as importacao_contratos
from .exclusao import excluir_contrato
from .models import Contrato, DocumentoContrato, ImportacaoContratoPendente
from .resumo import resumo_do_cadastro


def _avisar_se_parcela_nao_bate(request, contrato):
    """Aviso não-bloqueante quando ``valor_parcela × num_parcelas`` diverge do
    valor total (a parcela é arredondada para R$ 0,10; só passa daí se o contrato veio de importação)."""
    if contrato.parcelas_conferem is False:
        soma = f"{contrato.total_das_parcelas:.2f}".replace(".", ",")
        total = f"{contrato.valor_total:.2f}".replace(".", ",")
        messages.warning(
            request,
            f"Parcela × quantidade de parcelas dá R$ {soma}, "
            f"diferente do valor total (R$ {total}). Confira os números.",
        )


def _gerar_parcelas_ao_salvar(request, contrato):
    """Gera/atualiza os `Vencimento` logo ao salvar o contrato pela web.

    Faz o mesmo que o botão "Gerar parcelas" e o job diário fazem por contrato
    (idempotente): cria as parcelas que faltam até ~60 dias à frente, recalcula
    a data prevista de quitação e sincroniza o status. Sem `valor_parcela` não
    há o que gerar — nesse caso o aviso do formulário já orienta o usuário e o
    botão na tela de detalhe continua disponível para depois.
    """
    if contrato.quitado or contrato.valor_parcela is None:
        return
    novos = contrato.gerar_vencimentos()
    removidas = contrato.podar_vencimentos_excedentes()
    contrato.atualizar_data_prevista_quitacao()
    contrato.sincronizar_status()
    if novos:
        messages.info(request, f"{len(novos)} parcela(s) gerada(s) automaticamente.")
    if removidas:
        messages.info(
            request,
            f"Quantidade de parcelas reduzida: {len(removidas)} parcela(s) além do novo "
            f"total ({contrato.num_parcelas}) foram removidas automaticamente.",
        )
    elif removidas is None:
        messages.warning(
            request,
            "A quantidade de parcelas foi reduzida, mas há parcela além dele com pagamento "
            "ou Pix já gerado — nada foi apagado. Revise as parcelas na mão.",
        )


LIMITE_PARCELAS_NO_CONTRATO = 24
LIMITE_PAGAMENTOS_NO_CONTRATO = 30


def _parcelas_relevantes(vencimentos, *, todas=False):
    """Parcelas mostradas na tela do contrato.

    Contrato longo: em vez das 24 primeiras (que escondiam as parcelas atuais
    depois do dia 24), mostra uma janela que começa um pouco antes da primeira
    parcela ainda não paga — o que a Yslane precisa ver para cobrar.
    """
    if todas or len(vencimentos) <= LIMITE_PARCELAS_NO_CONTRATO:
        return vencimentos
    primeira_aberta = next(
        (i for i, v in enumerate(vencimentos) if v.status != v.Status.PAGO),
        len(vencimentos) - 1,
    )
    inicio = min(
        max(0, primeira_aberta - 3), len(vencimentos) - LIMITE_PARCELAS_NO_CONTRATO
    )
    return vencimentos[inicio : inicio + LIMITE_PARCELAS_NO_CONTRATO]


class ContratoPrevisaoView(LoginRequiredMixin, View):
    def post(self, request):
        from apps.pagamentos.previsao import moeda

        form = PrevisaoContratoForm(request.POST)
        if not form.is_valid():
            # O que foi preenchido errado vem com o nome do campo; o que falta preencher ainda não é erro.
            errados = [
                f"{ContratoForm.base_fields[campo].label}: {erros[0]}" for campo, erros in form.errors.items()
                if campo in ContratoForm.base_fields and request.POST.get(campo)
            ]
            if errados:
                return JsonResponse({"texto": "Para ver o resumo, corrija: " + " ".join(errados)})
            gerais = form.non_field_errors()
            return JsonResponse({"texto": gerais[0] if gerais else
                                 "Informe os valores, a frequência, a data da compra e o dia de cobrança para visualizar o plano."})
        dados = dict(form.cleaned_data)
        pagas = dados.pop("parcelas_ja_pagas") or 0
        entrada = dados.pop("entrada")
        cliente = dados.pop("cliente")
        contrato = Contrato(**dados)
        if cliente:
            contrato.cliente = cliente
        try:
            primeira = contrato.data_da_parcela(1)
            ultima = contrato.data_da_parcela(contrato.num_parcelas)
        except (ValueError, OverflowError):
            return JsonResponse({"texto": "São parcelas demais: a última cobrança cairia longe demais no calendário. Diminua a quantidade."})
        texto = (
            f"{contrato.num_parcelas} parcelas de {moeda(contrato.valor_parcela)} · {contrato.get_estrutura_display()} ({contrato.dia_de_cobranca.lower()}).\n"
            f"Primeira cobrança: {primeira:%d/%m/%Y}. Última: {ultima:%d/%m/%Y}.\n"
            f"Total das parcelas: {moeda(contrato.total_das_parcelas)}. Valor do contrato: {moeda(contrato.valor_total)}."
        )
        if not contrato.parcelas_conferem:
            texto += "\nAtenção: os totais são diferentes. Ajuste os valores ou a quantidade."
        resumo = resumo_do_cadastro(contrato, pagas, timezone.localdate())
        html = ""
        if resumo:
            from django.template.loader import render_to_string
            from apps.pagamentos.models import ConfiguracaoCobranca

            html = render_to_string("contratos/_resumo_cobranca.html", {
                "resumo": resumo, "contrato": contrato, "entrada": entrada,
                "cobrancas_desligadas": ConfiguracaoCobranca.esta_pausada(),
            }, request=request)
        return JsonResponse({"texto": texto, "html": html})


class PlanilhaPreviaView(LoginRequiredMixin, View):
    template_name = "contratos/importar_previa.html"

    def get(self, request):
        return self._resposta(request, PlanilhaPreviaForm())

    def post(self, request):
        form = PlanilhaPreviaForm(request.POST, request.FILES)
        linhas = avisos = None
        if form.is_valid():
            from .importacao import analisar
            try:
                linhas, avisos = analisar(form.cleaned_data["arquivo"])
            except Exception:
                form.add_error("arquivo", "Não consegui abrir esta planilha. Abra no Excel, salve de novo como .xlsx e envie outra vez.")
            else:
                request.session["previsao_importacao"] = [
                    {**linha, "inicio": linha.get("inicio").isoformat() if linha.get("inicio") else None,
                     "vencimento": linha.get("vencimento").isoformat() if linha.get("vencimento") else None,
                     "valor": str(linha["valor"]) if linha.get("valor") is not None else None,
                     "juros": str(linha["juros"]) if linha.get("juros") is not None else None}
                    for linha in linhas
                ]
        return self._resposta(request, form, linhas, avisos)

    def _resposta(self, request, form, linhas=None, avisos=None):
        resumo = None
        if linhas is not None:
            from .importacao import contar_por_cliente

            clientes, validas = contar_por_cliente(linhas)
            resumo = {
                "total": len(linhas),
                "clientes": clientes,
                "contratos_extras": validas - clientes,
                "com_erro": sum(bool(linha.get("erros")) for linha in linhas),
                "revisao": sum(not linha.get("erros") and bool(linha.get("alertas")) for linha in linhas),
            }
        return render(request, self.template_name, {"form": form, "linhas": linhas, "avisos": avisos, "resumo": resumo})


class ImportarPendenciasView(LoginRequiredMixin, View):
    def post(self, request):
        linhas = request.session.pop("previsao_importacao", [])
        criadas = 0
        for linha in linhas:
            if linha.get("erros"):
                continue
            problemas = linha.get("alertas", [])
            ImportacaoContratoPendente.objects.create(
                dados=linha, problemas=problemas, linha_origem=linha["linha"]
            )
            criadas += 1
        messages.success(request, f"{criadas} linha(s) enviada(s) para revisão. Nenhum contrato foi criado ainda.")
        return redirect("contratos:importacao_pendencias")


class ImportacaoPendenciasView(LoginRequiredMixin, ListView):
    model = ImportacaoContratoPendente
    template_name = "contratos/importacao_pendencias.html"
    context_object_name = "pendencias"

    def get_queryset(self):
        return super().get_queryset().filter(resolvida_em__isnull=True)


class DescartarImportacaoView(LoginRequiredMixin, View):
    """Tira pendências da lista sem criar contrato (já resolvidas por fora). Sem pk, descarta todas as abertas."""

    def post(self, request, pk=None):
        from django.utils import timezone

        abertas = ImportacaoContratoPendente.objects.filter(resolvida_em__isnull=True)
        if pk is not None:
            abertas = abertas.filter(pk=pk)
        n = abertas.update(resolvida_em=timezone.now())
        messages.success(request, f"{n} pendência{'s' if n != 1 else ''} de importação descartada{'s' if n != 1 else ''}.")
        return redirect("contratos:importacao_pendencias")


class ResolverImportacaoView(LoginRequiredMixin, View):
    template_name = "contratos/resolver_importacao.html"

    def dispatch(self, request, *args, **kwargs):
        self.pendencia = get_object_or_404(ImportacaoContratoPendente, pk=kwargs["pk"], resolvida_em__isnull=True)
        return super().dispatch(request, *args, **kwargs)

    @staticmethod
    def _aparelho_do_estoque(dados):
        """Aparelho do estoque para o IMEI da planilha: reaproveita o que já existe ou cria um novo.

        Sem IMEI na linha o contrato fica sem vínculo (como os contratos antigos). Um IMEI que já
        pertence a outro contrato não passa: seria vender o mesmo aparelho duas vezes.
        """
        from apps.aparelhos.models import Aparelho

        imei = dados.get("imei") or ""
        if not imei:
            return None
        aparelho = Aparelho.objects.filter(imei=imei).first()
        if aparelho is None:
            return Aparelho.objects.create(modelo=dados["modelo"], imei=imei)
        if hasattr(aparelho, "contrato"):
            raise ValueError("Este IMEI já pertence a um aparelho com contrato.")
        return aparelho

    def get(self, request, pk):
        dados = self.pendencia.dados
        return render(request, self.template_name, {"pendencia": self.pendencia, "form": ResolverImportacaoForm(initial={"cpf": dados.get("cpf", ""), "telefone": dados.get("telefone", ""), "parcelas_ja_pagas": dados.get("parcela_atual", 0)})})

    def post(self, request, pk):
        form = ResolverImportacaoForm(request.POST)
        if not form.is_valid():
            return render(request, self.template_name, {"pendencia": self.pendencia, "form": form})
        dados = self.pendencia.dados
        try:
            with transaction.atomic():
                cliente = Cliente.objects.filter(cpf=form.cleaned_data["cpf"]).first()
                if cliente and cliente.nome != dados["cliente"]:
                    raise ValidationError({"cpf": f"Este CPF já está cadastrado para {cliente.nome}."})
                if cliente is None:
                    cliente = Cliente(nome=dados["cliente"], cpf=form.cleaned_data["cpf"], telefone_whatsapp=form.cleaned_data["telefone"])
                    cliente.full_clean()
                    cliente.save()
                total = form.cleaned_data["valor_total"]
                pagas = form.cleaned_data.get("parcelas_ja_pagas") or 0
                if pagas > int(dados["parcelas"]):
                    raise ValidationError({"parcelas_ja_pagas": f"Você digitou {pagas} parcelas pagas, mas o contrato só tem {dados['parcelas']}."})
                aparelho = self._aparelho_do_estoque(dados)
                from apps.pagamentos.recorrencia import primeira_cobranca_para_vencimento

                dias_mes = dados.get("dias_mes", "")
                primeira = primeira_cobranca_para_vencimento(
                    datetime.date.fromisoformat(dados["vencimento"]), pagas, dados["estrutura"], dias_mes)
                calendario = Contrato(
                    estrutura=dados["estrutura"], data_inicio=datetime.date.fromisoformat(dados["inicio"]),
                    primeira_cobranca=primeira, dias_cobranca_mes=dias_mes,
                )
                if erro := erro_de_parcela_paga_no_futuro(calendario, pagas):
                    raise ValidationError({"parcelas_ja_pagas": erro})
                contrato = Contrato.objects.create(primeira_cobranca=primeira, dias_cobranca_mes=dias_mes, cliente=cliente, aparelho=aparelho, imei=(dados.get("imei") or ""), apelido=dados["modelo"], aparelho_modelo=dados["modelo"], valor_total=total, valor_parcela=moeda_para_decimal(dados["valor"]), juros_diario=moeda_para_decimal(dados["juros"]), num_parcelas=int(dados["parcelas"]), estrutura=dados["estrutura"], data_inicio=datetime.date.fromisoformat(dados["inicio"]), proximo_vencimento=datetime.date.fromisoformat(dados["vencimento"]), observacoes=dados.get("observacoes", ""))
                _gerar_parcelas_ao_salvar(request, contrato)
                _registrar_parcelas_ja_pagas(request, contrato, pagas)
                self.pendencia.resolvida_em = timezone.now()
                self.pendencia.save(update_fields=["resolvida_em"])
        except (ValueError, ValidationError) as exc:
            # Cada erro vai para o campo que o causou; o que não é de um campo fica no aviso do topo.
            por_campo = exc.message_dict if hasattr(exc, "error_dict") else {None: getattr(exc, "messages", [str(exc)])}
            for campo, erros in por_campo.items():
                campo = {"telefone_whatsapp": "telefone"}.get(campo, campo)
                form.add_error(campo if campo in form.fields else None, erros)
            return render(request, self.template_name, {"pendencia": self.pendencia, "form": form})
        messages.success(request, f"Contrato de {cliente.nome} criado e liberado para cobrança automática.")
        return redirect("contratos:detalhe", pk=contrato.pk)


class ContratoListView(LoginRequiredMixin, ListView):
    model = Contrato
    template_name = "contratos/lista.html"
    context_object_name = "contratos"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().select_related("cliente").order_by("cliente__nome", "apelido")
        self.busca = self.request.GET.get("q", "").strip()
        if self.busca:
            qs = qs.filter(Q(apelido__icontains=self.busca) | Q(cliente__nome__icontains=self.busca))
        self.estrutura = self.request.GET.get("estrutura", "").strip()
        if self.estrutura:
            qs = qs.filter(estrutura=self.estrutura)
        self.status = self.request.GET.get("status", "").strip()
        if not self.status:
            return qs
        # O filtro trabalha com o status CALCULADO hoje (status_efetivo), o
        # mesmo que a tela mostra — não com o `status` salvo, que só é
        # atualizado quando o job diário da Fase 2 rodar `sincronizar_status`.
        # São poucos contratos; filtrar em memória é aceitável por enquanto.
        return [ct for ct in qs if ct.status_efetivo == self.status]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["status_atual"] = self.status
        ctx["busca_atual"] = self.busca
        ctx["status_opcoes"] = Contrato.Status.choices
        ctx["estrutura_atual"] = self.estrutura
        ctx["estrutura_opcoes"] = Contrato.ESTRUTURAS_ATIVAS
        return ctx


class ContratoDetailView(LoginRequiredMixin, DetailView):
    model = Contrato
    template_name = "contratos/detalhe.html"
    context_object_name = "contrato"

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .select_related("cliente")
            .prefetch_related(
                "documentos",
                "vencimentos",
                "pagamentos__vencimento",
                "pagamentos__usuario_baixa",
            )
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["form_documento"] = DocumentoContratoForm()
        contrato = self.object
        from apps.pagamentos.agenda import resumo_cobranca
        ctx["resumo_cobranca"] = resumo_cobranca(contrato)
        ctx["bloqueio_ativo"] = contrato.bloqueios.filter(desbloqueado_em__isnull=True).first()
        from apps.pagamentos.contatos import promessas_em_aberto
        from apps.pagamentos.forms import ContatoDeCobrancaForm

        from apps.pagamentos import acordos as servico_acordos

        lista_acordos = list(contrato.acordos.select_related("vencimento", "autor")[:10])
        for item in lista_acordos:
            item.pode_desfazer = servico_acordos.pode_desfazer(item)
        ctx["acordos"] = lista_acordos
        ctx["pix_cancelados"] = list(contrato.pix_cancelados.select_related("vencimento", "autor")[:10])
        ctx["form_contato"] = ContatoDeCobrancaForm()
        ctx["contatos"] = contrato.contatos_de_cobranca.select_related("autor")[:10]
        ctx["promessa"] = promessas_em_aberto(contrato_ids=[contrato.pk]).get(contrato.pk)
        # Entrada: Pagamento sem parcela vinculada (ver _registrar_entrada) —
        # já veio no prefetch de "pagamentos", sem consulta extra.
        ctx["entradas"] = [p for p in contrato.pagamentos.all() if p.vencimento_id is None]
        vencimentos = list(contrato.vencimentos.all())
        # Última baixa de cada parcela (como e quando foi paga), sem consulta extra: usa o prefetch.
        ultimas_baixas = {}
        for pg in contrato.pagamentos.all():
            if pg.vencimento_id and (pg.vencimento_id not in ultimas_baixas
                                     or (pg.data_pagamento, pg.pk) > (ultimas_baixas[pg.vencimento_id].data_pagamento, ultimas_baixas[pg.vencimento_id].pk)):
                ultimas_baixas[pg.vencimento_id] = pg
        for v in vencimentos:
            v.ultima_baixa = ultimas_baixas.get(v.pk)
        pagas = sum(1 for v in vencimentos if v.status == v.Status.PAGO)
        ctx["pode_quitar"] = (
            not contrato.quitado
            and bool(contrato.num_parcelas)
            and pagas >= contrato.num_parcelas
        )
        # Andamento: sobre o total combinado; sem total definido, sobre as parcelas já geradas.
        total_parcelas = max(contrato.num_parcelas or 0, len(vencimentos))
        ctx["parcelas_pagas"] = pagas
        ctx["parcelas_total"] = total_parcelas
        ctx["parcelas_pct"] = round(pagas * 100 / total_parcelas) if total_parcelas else 0
        ver_todas = self.request.GET.get("todas") == "1"
        ctx["ver_todas"] = ver_todas
        ctx["total_venc"] = len(vencimentos)
        ctx["vencimentos_exibidos"] = _parcelas_relevantes(vencimentos, todas=ver_todas)
        # Juros de atraso de cada parcela vencida e o total a cobrar hoje (mesma conta do Cobrar hoje e da mensagem).
        from apps.pagamentos import acordos

        hoje_local = timezone.localdate()
        for v in ctx["vencimentos_exibidos"]:
            v.juros_hoje = acordos.juros_a_cobrar(v, hoje_local) if v.status != v.Status.PAGO and v.data_vencimento < hoje_local else 0
            v.total_hoje = v.saldo + v.juros_hoje
        ctx["parcela_proxima"] = contrato.parcela_em_aberto()  # a próxima a pagar: ganha destaque na tabela
        ctx["hoje"] = timezone.localdate()
        pagamentos = list(contrato.pagamentos.all())
        ctx["total_pagamentos"] = len(pagamentos)
        ctx["pagamentos_exibidos"] = (
            pagamentos if ver_todas else pagamentos[:LIMITE_PAGAMENTOS_NO_CONTRATO]
        )
        return ctx


def _registrar_parcelas_ja_pagas(request, contrato, quantidade):
    """Marca como pagas as primeiras ``quantidade`` parcelas, para um contrato
    que já estava em andamento antes de entrar no sistema.

    Usa a própria data de vencimento como data do pagamento (não temos a data
    real) e o valor previsto como valor pago — se algum desses detalhes
    estiver errado, dá para estornar e refazer pela tela do contrato depois.
    Parcela que já tem baixa (não deveria acontecer num contrato recém-criado)
    é pulada, não duplicada.
    """
    if not quantidade:
        return
    from apps.pagamentos.models import Pagamento, Vencimento

    pendentes = (
        contrato.vencimentos.filter(numero__lte=quantidade)
        .exclude(status=Vencimento.Status.PAGO)
        .order_by("numero")
    )
    registradas = 0
    for venc in pendentes:
        Pagamento(
            contrato=contrato,
            vencimento=venc,
            data_pagamento=venc.data_vencimento,
            valor_pago=venc.saldo if venc.saldo > 0 else venc.valor_previsto,
            forma=Pagamento.Forma.OUTRO,
            usuario_baixa=request.user if request.user.is_authenticated else None,
            observacao="Pagamento anterior ao cadastro no sistema (registrado na migração).",
        ).registrar()
        registradas += 1
    if registradas:
        messages.success(
            request, f"{registradas} parcela(s) anterior(es) marcada(s) como paga(s)."
        )
    faltam = quantidade - registradas
    if faltam > 0:
        messages.warning(
            request,
            f"Só {registradas} parcela(s) estavam geradas até agora — as outras "
            f"{faltam} não foram marcadas. Gere mais parcelas e registre-as pela "
            "tela do contrato, se for o caso.",
        )


def _registrar_entrada(request, contrato, valor, forma):
    """Registra a entrada como um `Pagamento` sem parcela vinculada.

    ``Pagamento.vencimento`` é opcional — mesmo mecanismo usado pra um
    registro avulso. A entrada não é uma parcela: não aparece na lista de
    vencimentos, não pode ser confundida com uma baixa de parcela, mas entra
    normalmente nos relatórios e no histórico do cliente/contrato (o `—` na
    coluna "Parcela" é intencional).
    """
    if not valor:
        return
    from apps.pagamentos.models import Pagamento

    Pagamento(
        contrato=contrato,
        vencimento=None,
        data_pagamento=contrato.data_inicio,
        valor_pago=valor,
        forma=forma,
        usuario_baixa=request.user if request.user.is_authenticated else None,
        observacao="Entrada do contrato.",
    ).registrar()
    valor_fmt = f"{valor:.2f}".replace(".", ",")
    messages.success(request, f"Entrada de R$ {valor_fmt} registrada.")


def _atualizar_entrada(request, contrato, form):
    """Aplica na entrada do contrato o que foi digitado ao editar: corrige, cria ou remove.

    A entrada é o `Pagamento` sem parcela. Valor vazio remove; valor ou forma diferentes corrigem;
    sem lançamento anterior, um valor cria. Sem mudança, não toca em nada.
    """
    if "entrada" not in form.fields:
        return
    novo = form.cleaned_data.get("entrada")
    forma = form.cleaned_data.get("entrada_forma")
    atual = form.entradas_existentes[0] if form.entradas_existentes else None
    if atual is None:
        if novo:
            _registrar_entrada(request, contrato, novo, forma)
        return
    if not novo:
        atual.delete()
        messages.success(request, "Entrada removida.")
    elif atual.valor_pago != novo or atual.forma != forma:
        atual.valor_pago, atual.forma = novo, forma
        atual.save(update_fields=["valor_pago", "forma"])
        messages.success(request, f"Entrada corrigida para R$ {novo:.2f}.".replace(".", ","))


class ContratoCreateView(LoginRequiredMixin, CreateView):
    model = Contrato
    form_class = ContratoForm
    template_name = "contratos/form.html"

    def post(self, request, *args, **kwargs):
        self.revisao = None
        token = request.POST.get("revisao")
        if token:
            try:
                self.revisao = signing.loads(token, salt="revisao-contrato", max_age=3600)
                if self.revisao["usuario"] != request.user.pk:
                    raise signing.BadSignature
            except (signing.BadSignature, KeyError, TypeError):
                messages.error(request, "O resumo expirou ou foi alterado. Preencha o cadastro novamente.")
                return redirect("contratos:novo")
            confirmado = Contrato.objects.filter(cadastro_confirmacao=self.revisao["id"]).values_list("pk", flat=True).first()
            if confirmado:
                return redirect("contratos:detalhe", pk=confirmado)
        return super().post(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if getattr(self, "revisao", None):
            kwargs["data"] = self.revisao["dados"]
        return kwargs

    @staticmethod
    def _dados_cliente(cliente):
        return [cliente.nome, cliente.cpf, str(cliente.telefone_whatsapp), cliente.endereco]

    def _resumo(self, form):
        contrato = form.instance
        try:
            contrato.atualizar_data_prevista_quitacao(salvar=False)
            primeira = contrato.data_da_parcela((form.cleaned_data.get("parcelas_ja_pagas") or 0) + 1)
        except (ValueError, OverflowError):
            form.add_error("num_parcelas", "São parcelas demais: a última cobrança cairia longe demais no calendário. Diminua a quantidade.")
            return self.form_invalid(form)
        quantidade = form.cleaned_data.get("parcelas_ja_pagas") or 0
        if contrato.num_parcelas and quantidade > contrato.num_parcelas:
            form.add_error("parcelas_ja_pagas", f"Você digitou {quantidade} parcelas pagas, mas o contrato só tem {contrato.num_parcelas}.")
            return self.form_invalid(form)
        dados = self.revisao["dados"] if self.revisao else {
            nome: self.request.POST.get(nome, "") for nome in form.fields
        }
        token = signing.dumps({
            "id": uuid.uuid4().hex, "usuario": self.request.user.pk,
            "dados": dados, "cliente": self._dados_cliente(contrato.cliente),
        }, salt="revisao-contrato", compress=True)
        from apps.pagamentos.models import ConfiguracaoCobranca

        hoje = timezone.localdate()
        return render(self.request, "contratos/confirmar.html", {
            "contrato": contrato, "revisao": token, "primeira": primeira,
            "resumo": resumo_do_cadastro(contrato, quantidade, hoje),
            # Depois de tentar confirmar (ex.: esqueceu o aceite), volta já no último passo.
            "passo_inicial": 4 if self.request.POST.get("acao") == "confirmar" else 1,
            "cobrancas_desligadas": ConfiguracaoCobranca.esta_pausada(),
            "parcelas_ja_pagas": quantidade,
            "todas_pagas": bool(contrato.num_parcelas and quantidade >= contrato.num_parcelas),
            "entrada": form.cleaned_data.get("entrada"),
            "entrada_forma": dict(form.fields["entrada_forma"].choices).get(form.cleaned_data.get("entrada_forma")),
            "hoje": hoje,
        })

    def get_initial(self):
        initial = super().get_initial()
        cliente_id = self.request.GET.get("cliente")
        if cliente_id:
            initial["cliente"] = get_object_or_404(Cliente, pk=cliente_id)
        return initial

    def form_valid(self, form):
        if self.request.POST.get("acao") == "corrigir":
            return self.render_to_response(self.get_context_data(form=form))
        if not self.revisao or self.request.POST.get("acao") != "confirmar":
            return self._resumo(form)
        if self.revisao["cliente"] != self._dados_cliente(form.instance.cliente):
            messages.warning(self.request, "Os dados do cliente mudaram. Confira o novo resumo antes de confirmar.")
            return self._resumo(form)
        if self.request.POST.get("conferido") != "1":
            messages.error(self.request, "Marque que conferiu os dados antes de iniciar a cobrança.")
            return self._resumo(form)
        # O contrato só fica visível para o job após todas as parcelas e baixas
        # anteriores estarem gravadas. Uma falha desfaz o cadastro inteiro.
        try:
            return self._confirmar(form)
        except IntegrityError:
            confirmado = Contrato.objects.filter(cadastro_confirmacao=self.revisao["id"]).first()
            if confirmado:
                return redirect("contratos:detalhe", pk=confirmado.pk)
            aparelho = form.cleaned_data.get("aparelho")
            if aparelho and Contrato.objects.filter(aparelho=aparelho).exists():
                form.add_error("aparelho", "Este aparelho acabou de entrar em outro contrato. Escolha outro.")
            else:
                form.add_error(None, "Outro cadastro foi salvo ao mesmo tempo que este, e este não foi gravado. Revise e confirme de novo.")
            return self.form_invalid(form)

    def _confirmar(self, form):
        with transaction.atomic():
            form.instance.cadastro_confirmacao = self.revisao["id"]
            quantidade = form.cleaned_data.get("parcelas_ja_pagas") or 0
            if form.instance.num_parcelas and quantidade > form.instance.num_parcelas:
                form.add_error("parcelas_ja_pagas", f"Você digitou {quantidade} parcelas pagas, mas o contrato só tem {form.instance.num_parcelas}.")
                return self.form_invalid(form)
            response = super().form_valid(form)
            _avisar_se_parcela_nao_bate(self.request, self.object)
            _gerar_parcelas_ao_salvar(self.request, self.object)
            if quantidade:
                ultima_paga = self.object.data_da_parcela(quantidade)
                self.object.gerar_vencimentos(dias_a_frente=max(60, (ultima_paga - timezone.localdate()).days))
                _registrar_parcelas_ja_pagas(self.request, self.object, quantidade)
            entrada = form.cleaned_data.get("entrada")
            if entrada:
                _registrar_entrada(self.request, self.object, entrada, form.cleaned_data.get("entrada_forma"))
            resolvidas = importacao_contratos.resolver_pendencias_do_contrato(self.object)
        if resolvidas:
            linhas = ", ".join(str(p.linha_origem) for p in resolvidas)
            messages.info(
                self.request,
                f"Pendência de importação resolvida: linha {linhas} da planilha saiu da lista de pendências."
                if len(resolvidas) == 1 else
                f"{len(resolvidas)} pendências de importação resolvidas (linhas {linhas} da planilha).",
            )
        messages.success(self.request, "Cadastro confirmado. A cobrança seguirá as datas do contrato na rotina automática.")
        return response

    def get_success_url(self):
        return reverse("contratos:detalhe", args=[self.object.pk])


class ContratoUpdateView(LoginRequiredMixin, UpdateView):
    model = Contrato
    form_class = ContratoForm
    template_name = "contratos/form.html"

    def form_valid(self, form):
        from apps.pagamentos.parcelas import realinhar_calendario, ressincronizar_parcelas_em_aberto

        quantidade = form.cleaned_data.get("parcelas_ja_pagas")
        with transaction.atomic():
            anterior = Contrato.objects.get(pk=form.instance.pk)  # o form já alterou a instância; o banco ainda não
            response = super().form_valid(form)
            _atualizar_entrada(self.request, self.object, form)
            if not quantidade:  # declarando parcelas já pagas, o calendário informado vale desde a parcela 1
                realinhar_calendario(self.object, anterior)
        messages.success(self.request, "Contrato atualizado.")
        _avisar_se_parcela_nao_bate(self.request, self.object)
        _gerar_parcelas_ao_salvar(self.request, self.object)

        n = ressincronizar_parcelas_em_aberto(self.object)
        if quantidade:
            ultima = self.object.data_da_parcela(quantidade)
            self.object.gerar_vencimentos(dias_a_frente=max(60, (ultima - timezone.localdate()).days))
            _registrar_parcelas_ja_pagas(self.request, self.object, quantidade)
            self.object.sincronizar_status()
        if n:
            messages.info(
                self.request,
                f"{n} parcela(s) em aberto atualizada(s) com o valor e as datas novas. "
                "O valor a mais de cada parcela foi mantido.",
            )
        return response

    def get_success_url(self):
        return reverse("contratos:detalhe", args=[self.object.pk])


class ContratoQuitarView(LoginRequiredMixin, View):
    """Marca o contrato como quitado (ação manual da Yslane — POST).

    A baixa nunca quita sozinha (decisão do Alisson); aqui o contrato passa a
    `quitado`, para de cobrar e ganha a data prevista de quitação calculada.
    """

    def post(self, request, pk):
        contrato = get_object_or_404(Contrato, pk=pk)
        if contrato.quitado:
            messages.info(request, "Este contrato já estava quitado.")
        else:
            contrato.status = Contrato.Status.QUITADO
            contrato.quitado_em = timezone.localdate()
            contrato.save(update_fields=["status", "quitado_em", "atualizado_em"])
            contrato.atualizar_data_prevista_quitacao()
            messages.success(request, "Contrato marcado como quitado. A cobrança para aqui.")
        return redirect("contratos:detalhe", pk=pk)


class ContratoExcluirView(LoginRequiredMixin, View):
    """Apaga o contrato de vez (POST), com parcelas, pagamentos e cobranças. O aparelho volta ao estoque."""

    def post(self, request, pk):
        contrato = get_object_or_404(Contrato, pk=pk)
        cliente_pk, nome = contrato.cliente_id, contrato.apelido
        try:
            excluir_contrato(contrato)
        except Exception:
            logging.getLogger(__name__).exception("Falha ao excluir contrato %s", pk)
            messages.error(
                request, "O contrato não foi excluído por uma falha no sistema e continua cadastrado. Aguarde um minuto e tente novamente."
            )
            return redirect("contratos:detalhe", pk=pk)
        messages.success(request, f"Contrato {nome} excluído.")
        return redirect("clientes:detalhe", pk=cliente_pk)


class ContratoGerarVencimentosView(LoginRequiredMixin, View):
    """Gera os `Vencimento` do contrato pela web (POST).

    Faz o mesmo que o job ``manage.py gerar_vencimentos`` faz por contrato:
    cria as parcelas que faltam até ~60 dias à frente (a partir de
    `data_inicio` + estrutura + `valor_parcela`), recalcula a data prevista de
    quitação e roda `sincronizar_status()`. Enquanto o cron do provedor não
    roda (Fase 2 / deploy), este botão é a forma de gerar parcelas sem abrir o
    terminal. Idempotente — pode ser clicado de novo depois para gerar as
    parcelas seguintes.
    """

    def post(self, request, pk):
        contrato = get_object_or_404(Contrato, pk=pk)
        if contrato.quitado:
            messages.info(request, "Contrato quitado — não há parcelas novas a gerar.")
        elif contrato.valor_parcela is None:
            messages.error(
                request,
                "Informe o valor da parcela no contrato antes de gerar as parcelas.",
            )
        else:
            novos = contrato.gerar_vencimentos()
            contrato.atualizar_data_prevista_quitacao()
            contrato.sincronizar_status()
            if novos:
                messages.success(
                    request, f"{len(novos)} nova(s) parcela(s) gerada(s)."
                )
            else:
                messages.info(
                    request,
                    "Nenhuma parcela nova — as parcelas já cobrem o horizonte de 60 dias.",
                )
        return redirect("contratos:detalhe", pk=pk)


class DocumentoCreateView(LoginRequiredMixin, CreateView):
    form_class = DocumentoContratoForm
    http_method_names = ["post"]

    def dispatch(self, request, *args, **kwargs):
        self.contrato = get_object_or_404(Contrato, pk=kwargs["contrato_pk"])
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.contrato = self.contrato
        form.instance.enviado_por = self.request.user
        form.save()
        messages.success(self.request, "Documento anexado.")
        return redirect("contratos:detalhe", pk=self.contrato.pk)

    def form_invalid(self, form):
        for campo, erros in form.errors.items():
            rotulo = form.fields[campo].label if campo in form.fields else "Documento"
            messages.error(self.request, f"O documento não foi anexado. {rotulo}: {' '.join(erros)}")
        return redirect("contratos:detalhe", pk=self.contrato.pk)


class DocumentoDownloadView(LoginRequiredMixin, View):
    """Baixa autenticada de um documento anexo (nunca por URL pública)."""

    def get(self, request, pk):
        documento = get_object_or_404(DocumentoContrato, pk=pk)
        return servir_anexo(documento.arquivo)
