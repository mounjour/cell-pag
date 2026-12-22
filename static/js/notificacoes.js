(() => {
  const area = document.getElementById("mensagens");
  if (!area) return;
  area.classList.add("toast-area");
  // Avisos com a mesma "chave" não se acumulam: o novo substitui o antigo.
  const fecharPorChave = (chave) => {
    area.querySelectorAll(`[data-chave="${chave}"]`).forEach((el) => el.remove());
  };
  const adicionar = (texto, tipo = "info", opcoes = {}) => {
    if (opcoes.chave) fecharPorChave(opcoes.chave);
    const mensagem = document.createElement("li");
    mensagem.className = `msg ${tipo}`;
    if (opcoes.chave) mensagem.dataset.chave = opcoes.chave;
    mensagem.setAttribute("role", tipo === "error" ? "alert" : "status");
    mensagem.append(document.createTextNode(texto));
    if (opcoes.href) {
      const link = document.createElement("a");
      link.href = opcoes.href;
      link.className = "toast-link";
      link.textContent = opcoes.rotulo || "Abrir";
      mensagem.append(" ", link);
    }
    area.append(mensagem);
    preparar(mensagem);
  };
  window.notificar = adicionar;
  window.fecharNotificacao = fecharPorChave;
  const preparar = (mensagem) => {
    const remover = () => {
      if (mensagem.classList.contains("toast-saindo")) return;
      mensagem.classList.add("toast-saindo");
      // Fecha o espaço junto, para os outros avisos deslizarem em vez de pular.
      if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        const estilo = getComputedStyle(mensagem);
        mensagem.style.overflow = "hidden";
        mensagem.style.boxSizing = "border-box";
        mensagem.style.minHeight = "0";
        mensagem.animate([
          { height: `${mensagem.offsetHeight}px`, paddingTop: estilo.paddingTop, paddingBottom: estilo.paddingBottom, marginTop: estilo.marginTop, marginBottom: estilo.marginBottom },
          { height: "0px", paddingTop: "0px", paddingBottom: "0px", marginTop: "0px", marginBottom: "0px" },
        ], { duration: 240, easing: "ease-in", fill: "forwards" });
      }
      window.setTimeout(() => mensagem.remove(), 240);
    };
    if (mensagem.classList.contains("success")) {
      const ns = "http://www.w3.org/2000/svg";
      const feito = document.createElementNS(ns, "svg");
      feito.setAttribute("viewBox", "0 0 24 24");
      feito.setAttribute("class", "toast-feito");
      feito.setAttribute("aria-hidden", "true");
      const traco = document.createElementNS(ns, "path");
      for (const [nome, valor] of Object.entries({
        d: "M4 12.5l5.5 5.5L20 7", fill: "none", stroke: "currentColor",
        "stroke-width": "2.5", "stroke-linecap": "round", "stroke-linejoin": "round",
      })) traco.setAttribute(nome, valor);
      feito.append(traco);
      mensagem.prepend(feito);
    }
    const fechar = document.createElement("button");
    fechar.type = "button";
    fechar.className = "toast-fechar";
    fechar.setAttribute("aria-label", "Fechar notificação");
    fechar.textContent = "×";
    fechar.addEventListener("click", (evento) => {
      evento.preventDefault();
      evento.stopPropagation();
      remover();
    });
    mensagem.append(fechar);
    if (mensagem.classList.contains("success") || mensagem.classList.contains("info")) {
      window.setTimeout(remover, 5000);
    }
  };
  for (const mensagem of [...area.children]) preparar(mensagem);
})();
