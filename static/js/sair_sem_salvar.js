/* Cadastro ou edição com algo digitado e não salvo: o CellPage pergunta antes de sair da página,
   com a janela dele (static/js/confirmar.js). Vale para links, menu, busca, o botão Sair, o voltar do
   navegador e o F5. Fechar a aba, digitar outro endereço ou clicar no recarregar do navegador é o único
   caso em que nenhum site pode abrir a própria janela: ali fica a do navegador, para não perder tudo. */
(() => {
  const FORMULARIO = 'form.form-page[method="post"]';
  const comErro = document.querySelector(`${FORMULARIO} .form-erros`);
  let sujo = comErro ? comErro.closest("form") : null; // voltou com erro: nada foi salvo ainda
  let enviando = false;
  let liberado = false; // a pessoa já escolheu sair
  let vigiado = "";     // endereço em que o voltar do navegador está sendo vigiado

  const pendente = () => !!sujo && sujo.isConnected && !enviando && !liberado;

  const perguntar = (recarregar = false) => window.confirmarNoSite({
    titulo: recarregar ? "Recarregar sem salvar?" : "Sair sem salvar?",
    texto: `Suas alterações não foram salvas e serão perdidas caso ${recarregar ? "recarregue a" : "saia desta"} página.`,
    acao: recarregar ? "Recarregar sem salvar" : "Sair sem salvar", voltar: "Continuar editando", perigo: true,
  }).then((sair) => { liberado = sair; return sair; });

  /* Voltar do navegador (e o gesto de voltar do celular) não dá para impedir. Então, com algo digitado,
     a página ganha uma parada a mais no histórico: o primeiro voltar cai nela e abre a pergunta. */
  const vigiar = () => {
    if (vigiado || !pendente() || history.length < 2) return; // aba nova: não há para onde voltar
    history.pushState({ sairSemSalvar: true }, "");
    vigiado = location.href;
  };
  if (history.state && history.state.sairSemSalvar) history.back(); // sobrou da visita anterior
  window.addEventListener("popstate", async () => {
    if (!vigiado || vigiado !== location.href) return;
    vigiado = "";
    if (!pendente() || await perguntar()) history.back();
    else vigiar();
  });

  const mudou = (evento) => {
    const formulario = evento.isTrusted && evento.target.closest(FORMULARIO); // máscaras e prévias não contam
    if (!formulario) return;
    sujo = formulario;
    liberado = false;
    vigiar();
  };
  document.addEventListener("input", mudou);
  document.addEventListener("change", mudou);
  // Formulário que voltou com erro já está pendente: vigia a partir do primeiro toque na página.
  for (const nome of ["pointerdown", "keydown"]) document.addEventListener(nome, vigiar, true);

  document.addEventListener("click", async (evento) => {
    if (!pendente() || evento.button || evento.ctrlKey || evento.metaKey || evento.shiftKey || evento.altKey) return;
    const link = evento.target.closest("a[href]");
    if (!link || link.hasAttribute("download") || (link.target && link.target !== "_self")) return;
    const destino = new URL(link.href, location.href);
    if (!/^https?:$/.test(destino.protocol)) return; // telefone e e-mail não saem da página
    if (link.getAttribute("href").startsWith("#")) return;
    if (window.baixaArquivo && window.baixaArquivo(destino)) { // baixar não tira ninguém da página
      liberado = true;
      setTimeout(() => { liberado = false; }, 1000);
      return;
    }
    evento.preventDefault();
    evento.stopImmediatePropagation();
    if (await perguntar()) link.click();
  }, true);

  // Outro formulário da página (Sair, busca do topo) também leva embora o que foi digitado.
  document.addEventListener("submit", async (evento) => {
    const outro = evento.target;
    if (!pendente() || outro.matches(FORMULARIO) || outro.hasAttribute("data-ajax") || outro.target === "_blank") return;
    evento.preventDefault();
    evento.stopImmediatePropagation();
    if (await perguntar()) outro.requestSubmit(evento.submitter);
  }, true);

  document.addEventListener("keydown", async (evento) => {
    const recarregar = evento.key === "F5" || ((evento.ctrlKey || evento.metaKey) && evento.key.toLowerCase() === "r");
    if (!recarregar || !pendente()) return;
    evento.preventDefault();
    if (await perguntar(true)) location.replace(location.pathname + location.search);
  }, true);

  document.addEventListener("submit", (evento) => {
    if (!evento.target.matches(FORMULARIO)) return;
    enviando = true;
    setTimeout(() => { if (evento.defaultPrevented) enviando = false; }, 0);
  });

  window.addEventListener("pageshow", (evento) => {
    if (!evento.persisted) return;
    if (enviando) sujo = null; // foi salvo; a página só voltou da memória do navegador
    enviando = liberado = false;
    if (!sujo && vigiado) { vigiado = ""; history.back(); }
  });

  window.addEventListener("beforeunload", (evento) => {
    if (!pendente()) return;
    evento.preventDefault();
    // Se a pessoa escolher ficar, tira o esqueleto de carregamento de cima do formulário.
    setTimeout(() => window.pararCarregando && window.pararCarregando(), 0);
  });
})();
