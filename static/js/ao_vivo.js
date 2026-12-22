/* Atualização ao vivo: pesquisas e filtros trocam só os resultados, sem recarregar a página.
   - Uma tela marca a sua área com [data-ao-vivo]. Dentro dela:
       · o campo [data-ao-vivo-campo] busca enquanto se digita (espera de 300 ms);
       · um formulário GET é enviado sem recarregar (Enter ou botão);
       · os links [data-ao-vivo-nav] (abas, filtros, paginação) também trocam só a área.
   - O servidor pode devolver só o trecho da tela (cabeçalho X-Ao-Vivo: 1) ou a página inteira:
     nesse caso cada área da tela recebe a área correspondente da página que chegou.
   - Um filtro fora da área (ex.: o calendário dos relatórios) usa <form data-ao-vivo-form>.
   - Link com [data-ao-vivo-topo] (paginação) leva de volta ao começo da lista.
   - O campo que o usuário está digitando não é recriado: segue com foco, texto e cursor.
   - Campo do topo: Enter leva à página de resultados sem recarregar o site inteiro.
   - Se a troca falhar (sem rede, sessão expirada), o navegador segue como página comum. */
(function () {
  "use strict";

  var CABECALHO = "X-Ao-Vivo";
  var ESPERA = 300;
  var espera = null;
  var controle = null;
  var sequencia = 0;

  function raizDe(el) {
    return el && el.closest ? el.closest("[data-ao-vivo]") : null;
  }

  function urlDoFormulario(form) {
    var url = new URL(form.getAttribute("action") || window.location.href, window.location.href);
    url.search = new URLSearchParams(new FormData(form)).toString();
    return url.href;
  }

  function pedir(url, aoVivo) {
    var cabecalhos = { Accept: "text/html" };
    if (aoVivo) cabecalhos[CABECALHO] = "1";
    return fetch(url, { credentials: "same-origin", headers: cabecalhos, signal: controle.signal })
      .then(function (r) {
        if (!r.ok || r.redirected) throw new Error("troca recusada: " + r.status);
        return r.text();
      });
  }

  // Página inteira: troca cada área pela correspondente. Trecho: troca só a área pedida.
  function aplicar(raiz, html) {
    if (!/<main[\s>]/i.test(html)) { trocarArea(raiz, html); return; }
    var doc = new DOMParser().parseFromString(html, "text/html");
    var atuais = document.querySelectorAll("[data-ao-vivo]");
    var novas = doc.querySelectorAll("[data-ao-vivo]");
    if (!novas.length || novas.length !== atuais.length) throw new Error("página sem a mesma área");
    atuais.forEach(function (area, i) { trocarArea(area, novas[i].innerHTML); });
    document.title = doc.title;
  }

  // Troca só o conteúdo da área. O campo que o usuário digita é o mesmo nó (foco e texto ficam).
  function trocarArea(raiz, html) {
    var campo = raiz.querySelector("[data-ao-vivo-campo]");
    var focado = campo && document.activeElement === campo;
    var inicio = campo ? campo.selectionStart : 0;
    var fim = campo ? campo.selectionEnd : 0;

    // Quem usa o teclado continua no mesmo filtro depois da troca.
    var link = !focado && raiz.contains(document.activeElement) ? document.activeElement.closest("a[href]") : null;
    var destino = link && link.getAttribute("href");

    document.dispatchEvent(new CustomEvent("ao-vivo:antes", { detail: { raiz: raiz } }));
    raiz.innerHTML = html;
    raiz.classList.add("ja-trocou"); // daqui em diante só a lista anima (animacoes.css)

    var novo = raiz.querySelector("[data-ao-vivo-campo]");
    if (campo && novo) novo.replaceWith(campo);
    if (focado && campo) {
      campo.focus({ preventScroll: true });
      campo.setSelectionRange(inicio, fim);
    }
    if (destino) {
      var mesmo = Array.prototype.find.call(raiz.querySelectorAll("a[href]"), function (a) {
        return a.getAttribute("href") === destino;
      });
      if (mesmo) mesmo.focus({ preventScroll: true });
    }

    var titulo = raiz.querySelector("[data-titulo]");
    if (titulo) document.title = titulo.getAttribute("data-titulo");
    document.dispatchEvent(new CustomEvent("ao-vivo:trocado", { detail: { raiz: raiz } }));
  }

  // historico: "novo" (empurra no histórico), "troca" (substitui) ou null (não mexe).
  function atualizar(raiz, url, historico) {
    if (controle) controle.abort();
    controle = new AbortController();
    var seq = ++sequencia;
    raiz.setAttribute("aria-busy", "true");

    return pedir(url, true)
      .then(function (html) {
        if (seq !== sequencia) return;
        aplicar(raiz, html);
        if (historico === "novo") window.history.pushState({ aoVivo: true }, "", url);
        else if (historico === "troca") window.history.replaceState({ aoVivo: true }, "", url);
        raiz.removeAttribute("aria-busy");
      })
      .catch(function (erro) {
        if (erro && erro.name === "AbortError") return;
        window.location.href = url; // falhou: segue como página comum
      });
  }

  // Vai para outra página (ex.: a busca, vinda de outra tela) trocando só o miolo do site.
  function irSemRecarregar(url, voltando) {
    if (controle) controle.abort();
    controle = new AbortController();
    var seq = ++sequencia;
    return pedir(url, false)
      .then(function (html) {
        if (seq !== sequencia) return;
        var doc = new DOMParser().parseFromString(html, "text/html");
        var nova = doc.querySelector("main#conteudo");
        var atual = document.querySelector("main#conteudo");
        if (!nova || !atual || nova.querySelector("#filtro-periodo")) throw new Error("página que precisa abrir por inteiro");
        atual.className = nova.className;
        atual.innerHTML = nova.innerHTML;
        document.title = doc.title;
        if (!voltando) window.history.pushState({ aoVivo: true }, "", url);
        caminhoAtual = new URL(url, window.location.href).pathname;
        window.scrollTo(0, 0);
        document.dispatchEvent(new CustomEvent("ao-vivo:trocado", { detail: { raiz: atual } }));
      })
      .catch(function (erro) {
        if (erro && erro.name === "AbortError") return;
        window.location.href = url;
      });
  }

  var caminhoAtual = window.location.pathname;

  // Digitando: busca depois de uma pequena espera. Troca o endereço sem empilhar no histórico.
  document.addEventListener("input", function (ev) {
    var campo = ev.target;
    if (!campo.matches || !campo.matches("[data-ao-vivo-campo]")) return;
    var raiz = raizDe(campo);
    if (!raiz || !campo.form) return;
    window.clearTimeout(espera);
    espera = window.setTimeout(function () {
      atualizar(raiz, urlDoFormulario(campo.form), "troca");
    }, ESPERA);
  });

  // Enter ou botão nos formulários de pesquisa da área ao vivo, e na barra do topo.
  document.addEventListener("submit", function (ev) {
    var form = ev.target;
    if (!(form instanceof HTMLFormElement) || ev.defaultPrevented) return;

    if (form.matches("form.busca[role='search']")) {
      ev.preventDefault();
      var q = (form.querySelector("input[name='q']") || {}).value || "";
      q = q.trim();
      var destino = new URL(form.getAttribute("action"), window.location.href);
      destino.search = q ? "?q=" + encodeURIComponent(q) : "";
      var raizAtual = document.querySelector("[data-ao-vivo]");
      if (raizAtual && destino.pathname === window.location.pathname) {
        var campoAtual = raizAtual.querySelector("[data-ao-vivo-campo]");
        if (campoAtual) campoAtual.value = q;
        atualizar(raizAtual, destino.href, "novo");
      } else {
        irSemRecarregar(destino.href, false);
      }
      return;
    }

    var raiz = raizDe(form) || (form.matches("[data-ao-vivo-form]") ? document.querySelector("[data-ao-vivo]") : null);
    if (!raiz || form.method.toLowerCase() !== "get") return;
    ev.preventDefault();
    atualizar(raiz, urlDoFormulario(form), "novo");
  });

  // Abas, filtros e paginação.
  document.addEventListener("click", function (ev) {
    var link = ev.target.closest ? ev.target.closest("a[data-ao-vivo-nav]") : null;
    if (!link || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey || ev.button) return;
    var raiz = raizDe(link);
    if (!raiz) return;
    ev.preventDefault();
    var voltarAoTopo = link.matches("[data-ao-vivo-topo]");
    atualizar(raiz, link.href, "novo").then(function () {
      if (!voltarAoTopo) return;
      var topo = raiz.getBoundingClientRect().top - 80;
      if (topo < 0) window.scrollBy(0, topo);
    });
  });

  // Voltar/avançar do navegador: a área (ou a página) volta ao que era.
  window.addEventListener("popstate", function () {
    if (window.location.pathname !== caminhoAtual) {
      irSemRecarregar(window.location.href, true);
      return;
    }
    var raiz = document.querySelector("[data-ao-vivo]");
    if (!raiz) return;
    var campo = raiz.querySelector("[data-ao-vivo-campo]");
    if (campo) campo.value = new URL(window.location.href).searchParams.get("q") || "";
    atualizar(raiz, window.location.href, null);
  });
})();
