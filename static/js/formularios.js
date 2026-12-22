(() => {
  const originais = new WeakMap(); // ícone e texto de cada botão, para desfazer o "Salvando…"
  document.addEventListener("submit", (evento) => {
    const formulario = evento.target;
    if (!(formulario instanceof HTMLFormElement) || formulario.dataset.enviando) return;
    if (formulario.hasAttribute("data-ajax")) return; // enviado por fetch (ex.: balão do assistente): sem "Salvando…"
    if (evento.defaultPrevented) return; // cancelou a confirmação: o botão continua valendo
    if (!formulario.checkValidity()) return;
    formulario.dataset.enviando = "1";
    // Um botão desabilitado não envia o seu name/value. Muitos formulários dependem do botão
    // clicado (ex.: acao=confirmar), então o valor vai num campo oculto antes de desabilitar.
    const clicado = evento.submitter;
    if (clicado && clicado.name) {
      const oculto = document.createElement("input");
      oculto.type = "hidden";
      oculto.name = clicado.name;
      oculto.value = clicado.value;
      oculto.dataset.doBotao = "1";
      formulario.append(oculto);
    }
    for (const botao of formulario.querySelectorAll('button[type="submit"]')) {
      originais.set(botao, [...botao.childNodes]);
      botao.style.minWidth = `${botao.offsetWidth}px`; // não encolhe ao trocar o texto
      botao.disabled = true;
      botao.classList.add("enviando");
      const giro = document.createElement("span");
      giro.className = "giro";
      giro.setAttribute("aria-hidden", "true");
      botao.replaceChildren(giro, "Salvando…");
    }
  });

  // Voltar do navegador pode trazer a página da memória, ainda com o botão em "Salvando…".
  window.addEventListener("pageshow", (evento) => {
    if (!evento.persisted) return;
    for (const formulario of document.querySelectorAll("form[data-enviando]")) {
      delete formulario.dataset.enviando;
      formulario.querySelectorAll("[data-do-botao]").forEach((campo) => campo.remove());
      for (const botao of formulario.querySelectorAll("button.enviando")) {
        botao.replaceChildren(...(originais.get(botao) || []));
        botao.classList.remove("enviando");
        botao.style.minWidth = "";
        botao.disabled = false;
      }
    }
  });
})();

/* Campo numérico focado muda de valor com a roda do mouse (10 vira 9 ao rolar a página).
   Ao rolar com o cursor em cima dele, o campo perde o foco e a página rola normalmente. */
(() => {
  document.addEventListener("wheel", (evento) => {
    const campo = document.activeElement;
    if (campo instanceof HTMLInputElement && campo.type === "number" && campo === evento.target) campo.blur();
  }, { passive: true });
})();
