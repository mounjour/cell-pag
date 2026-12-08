/* Abas que são links (cada uma abre outra página): o fundo azul desliza até a aba clicada
   e, na página seguinte, parte de onde estava. Uso: <nav data-segmentos="nome"> com links e a ativa com .ativo.
   Com data-segmentos-alvo="id" e data-segmentos-param="nome do filtro na URL", a página não recarrega:
   só o conteúdo do alvo (e o dos elementos com data-segmentos-atualiza) é trocado, deslizando. */
(() => {
  const aoVivo = Array.from(document.querySelectorAll("[data-segmentos-alvo]"));
  const grupos = new Map(); // grupo -> marcar(link), devolve para que lado a escolha andou
  let pedido = 0;

  const valorDe = (url, grupo) => new URL(url).searchParams.get(grupo.dataset.segmentosParam) || "";
  const definir = (url, nome, valor) => { if (valor) url.searchParams.set(nome, valor); else url.searchParams.delete(nome); };

  // Cada aba mantém os outros filtros já escolhidos (vale também para "abrir em nova guia").
  const acertarLinks = () => aoVivo.forEach((grupo) => grupo.querySelectorAll("a").forEach((a) => {
    const url = new URL(window.location.href);
    url.searchParams.delete("page");
    definir(url, grupo.dataset.segmentosParam, valorDe(a.href, grupo));
    a.href = url.search || url.pathname;
  }));

  // A busca precisa lembrar o filtro escolhido sem a página ter recarregado.
  const lembrarNaBusca = () => {
    const formulario = document.querySelector('form[role="search"]');
    if (!formulario) return;
    aoVivo.forEach((grupo) => {
      const nome = grupo.dataset.segmentosParam;
      const valor = valorDe(window.location.href, grupo);
      let campo = formulario.querySelector(`input[name="${nome}"]`);
      if (!valor) { if (campo) campo.remove(); return; }
      if (!campo) {
        campo = Object.assign(document.createElement("input"), { type: "hidden", name: nome });
        formulario.prepend(campo);
      }
      campo.value = valor;
    });
  };

  // Busca a página do filtro e troca só os resultados. Se algo falhar, abre a página normalmente.
  const trocar = async (alvo, sentido) => {
    const meu = ++pedido;
    const url = window.location.href;
    try {
      const resposta = await fetch(url, { credentials: "same-origin" });
      if (!resposta.ok || resposta.redirected) throw new Error("resposta inesperada");
      const pagina = new DOMParser().parseFromString(await resposta.text(), "text/html");
      if (meu !== pedido) return; // outra aba foi clicada nesse meio tempo
      const novo = pagina.getElementById(alvo.id);
      if (!novo) throw new Error("sem resultados na resposta");
      alvo.innerHTML = novo.innerHTML;
      document.querySelectorAll("[data-segmentos-atualiza]").forEach((el) => {
        const atual = el.id && pagina.getElementById(el.id);
        if (atual) el.innerHTML = atual.innerHTML;
      });
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      // A lista nova não repete a animação de entrada da página: ela só desliza.
      alvo.querySelectorAll("ul").forEach((lista) => { lista.style.animation = "none"; });
      alvo.parentElement.style.overflowX = "clip";
      const animacao = alvo.animate(
        [{ opacity: 0, transform: `translateX(${sentido < 0 ? -32 : 32}px)` }, { opacity: 1, transform: "none" }],
        { duration: 280, easing: "cubic-bezier(.2, .8, .2, 1)" },
      );
      animacao.onfinish = () => { alvo.parentElement.style.overflowX = ""; }; // não cortar os balões depois
    } catch (e) {
      if (meu === pedido) window.location.assign(url);
    }
  };

  document.querySelectorAll("[data-segmentos]").forEach((grupo) => {
    const chave = "segmentos:" + grupo.dataset.segmentos;
    const fundo = document.createElement("span");
    fundo.className = "segmentos-fundo";
    fundo.setAttribute("aria-hidden", "true");
    grupo.prepend(fundo);
    grupo.classList.add("segmentos-pronto");

    const medir = (el) => ({ x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight });
    const pintar = (m, animar) => {
      if (!animar) fundo.classList.add("sem-transicao");
      fundo.style.width = m.w + "px";
      fundo.style.height = m.h + "px";
      fundo.style.transform = `translate(${m.x}px, ${m.y}px)`;
      if (!animar) { void fundo.offsetWidth; fundo.classList.remove("sem-transicao"); }
    };
    const guardar = (m) => { try { sessionStorage.setItem(chave, JSON.stringify(m)); } catch (e) { /* sem armazenamento: só não desliza entre páginas */ } };

    const ativo = grupo.querySelector(".ativo");
    if (!ativo) return;
    const destino = medir(ativo);
    let antes = null;
    try { antes = JSON.parse(sessionStorage.getItem(chave) || "null"); } catch (e) { /* idem */ }
    if (antes && (antes.x !== destino.x || antes.w !== destino.w)) {
      pintar(antes, false);
      pintar(destino, true);
    } else {
      pintar(destino, false);
    }
    guardar(destino);

    const links = Array.from(grupo.querySelectorAll("a"));
    const marcar = (link) => {
      const sentido = links.indexOf(link) - links.indexOf(grupo.querySelector(".ativo"));
      const m = medir(link);
      links.forEach((a) => {
        a.classList.toggle("ativo", a === link);
        if (a === link) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
      });
      pintar(m, true);
      guardar(m);
      return sentido;
    };
    grupos.set(grupo, marcar);

    grupo.addEventListener("click", (ev) => {
      const link = ev.target.closest("a");
      if (!link || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.button) return;
      const sentido = marcar(link);
      const alvo = document.getElementById(grupo.dataset.segmentosAlvo || "");
      if (!alvo) return;
      ev.preventDefault();
      if (!sentido) return;
      history.pushState(null, "", link.href);
      acertarLinks();
      lembrarNaBusca();
      trocar(alvo, sentido);
    });
    window.addEventListener("resize", () => {
      const atual = grupo.querySelector(".ativo");
      if (atual) pintar(medir(atual), false);
    });
    // A fonte pode terminar de carregar depois: aí a largura das abas muda e o fundo acompanha.
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => {
        const atual = grupo.querySelector(".ativo");
        if (atual) { const m = medir(atual); pintar(m, true); guardar(m); }
      });
    }
  });

  // Voltar e avançar do navegador: remarca as abas e traz a lista daquele endereço.
  if (aoVivo.length) {
    window.addEventListener("popstate", () => {
      let sentido = 0;
      aoVivo.forEach((grupo) => {
        const valor = valorDe(window.location.href, grupo);
        const link = Array.from(grupo.querySelectorAll("a")).find((a) => valorDe(a.href, grupo) === valor);
        if (link && grupos.has(grupo)) sentido = grupos.get(grupo)(link) || sentido;
      });
      acertarLinks();
      lembrarNaBusca();
      const alvo = document.getElementById(aoVivo[0].dataset.segmentosAlvo);
      if (alvo) trocar(alvo, sentido);
    });
  }
})();
