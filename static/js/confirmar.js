/* Confirmação do próprio CellPage, no lugar da janela cinza do navegador.
   Nos templates, o formulário leva:
     data-confirmar         a pergunta (título)
     data-confirmar-texto   o que acontece se confirmar
     data-confirmar-botao   o nome da ação no botão ("Enviar cobrança", nunca "OK")
     data-confirmar-perigo  ação que apaga ou desfaz: botão vermelho, e o Enter não confirma sozinho
     data-confirmar-digitar o nome que a pessoa precisa digitar para o botão liberar. Só para o que
                            apaga histórico de pagamento (cliente e contrato): no dia a dia atrasaria.
   Nada de onsubmit="…" no HTML: a regra de segurança (CSP) bloqueia e o formulário sairia sem perguntar.
   Em outros scripts: if (await window.confirmarNoSite({ titulo, texto, acao, perigo })) … */
(() => {
  let aberta = false;

  const criar = (tag, classe, texto) => {
    const el = document.createElement(tag);
    if (classe) el.className = classe;
    if (texto) el.textContent = texto;
    return el;
  };

  // "José  Carlos" e "jose carlos" valem o mesmo: o que importa é a pessoa ver quem está apagando.
  const simples = (texto) => texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

  window.confirmarNoSite = ({ titulo, texto = "", acao = "Confirmar", voltar = "Voltar", perigo = false, digitar = "" }) => new Promise((responder) => {
    if (aberta) { responder(false); return; }
    aberta = true;
    const dialogo = criar("dialog", "dialog-confirmacao");
    dialogo.setAttribute("role", "alertdialog");
    dialogo.setAttribute("aria-labelledby", "confirmar-titulo");
    const conteudo = criar("div", "dialog-confirmacao__conteudo");
    const cabeca = criar("h2", "", titulo);
    cabeca.id = "confirmar-titulo";
    conteudo.append(cabeca);
    if (texto) {
      const explicacao = criar("p", "", texto);
      explicacao.id = "confirmar-texto";
      dialogo.setAttribute("aria-describedby", explicacao.id);
      conteudo.append(explicacao);
    }
    const ficar = criar("button", "btn cancelar", voltar);
    const seguir = criar("button", perigo ? "btn perigo" : "btn", acao);
    ficar.type = seguir.type = "button";
    const botoes = criar("div", "form-actions");
    botoes.append(ficar, seguir);

    let campo = null;
    if (digitar) {
      const linha = criar("div", "form-row confirmar-digitar");
      const rotulo = criar("label", "", "Para continuar, digite ");
      rotulo.append(criar("strong", "", digitar), ":");
      campo = criar("input");
      campo.type = "text";
      campo.id = rotulo.htmlFor = "confirmar-nome";
      campo.autocomplete = "off";
      campo.spellcheck = false;
      linha.append(rotulo, campo);
      conteudo.append(linha);
      seguir.disabled = true;
      const confere = () => simples(campo.value) === simples(digitar);
      campo.addEventListener("input", () => { seguir.disabled = !confere(); });
      campo.addEventListener("keydown", (evento) => {
        if (evento.key !== "Enter") return;
        evento.preventDefault();
        if (confere()) { fechar(true); return; }
        // O vermelho sai sozinho quando a pessoa volta a digitar (static/js/erros_formulario.js).
        linha.classList.add("form-row--erro");
        const erro = linha.querySelector(".errorlist") || criar("ul", "errorlist");
        erro.replaceChildren(criar("li", "", campo.value.trim() ? `O nome não confere. Digite ${digitar}.` : `Digite ${digitar} para continuar.`));
        linha.append(erro);
      });
    }
    conteudo.append(botoes);
    dialogo.append(conteudo);

    const fechar = (resposta) => {
      if (!dialogo.isConnected) return;
      dialogo.close(); // devolve o foco para onde a pessoa estava
      dialogo.remove();
      aberta = false;
      responder(resposta);
    };
    ficar.addEventListener("click", () => fechar(false));
    seguir.addEventListener("click", () => fechar(true));
    dialogo.addEventListener("click", (evento) => { if (evento.target === dialogo) fechar(false); }); // tocou fora
    dialogo.addEventListener("close", () => fechar(false)); // Esc e voltar do Android
    document.body.append(dialogo);
    dialogo.showModal();
    (campo || (perigo ? ficar : seguir)).focus();
  });

  // Escuta no documento, antes de qualquer outro tratamento do envio: vale também para os
  // formulários que chegam depois, quando um filtro troca a lista ao vivo.
  document.addEventListener("submit", async (evento) => {
    const formulario = evento.target;
    if (!formulario.matches("form[data-confirmar]") || formulario.dataset.confirmado) return;
    evento.preventDefault();
    evento.stopImmediatePropagation();
    const botao = evento.submitter;
    const { confirmar: titulo, confirmarTexto: texto, confirmarBotao, confirmarPerigo, confirmarDigitar: digitar } = formulario.dataset;
    const acao = confirmarBotao || (botao && botao.textContent.trim()) || "Confirmar";
    if (!await window.confirmarNoSite({ titulo, texto, acao, digitar, perigo: confirmarPerigo !== undefined })) return;
    if (!formulario.isConnected) {
      if (window.notificar) window.notificar(`A tela se atualizou enquanto a pergunta estava aberta. Toque de novo em “${acao}”.`, "warning");
      return;
    }
    formulario.dataset.confirmado = "1";
    formulario.requestSubmit(botao);
    delete formulario.dataset.confirmado;
  }, true);
})();
