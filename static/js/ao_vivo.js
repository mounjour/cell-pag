/* Atualização ao vivo: pesquisas e filtros trocam só os resultados, sem recarregar a página.
   - Uma tela marca a sua área com [data-ao-vivo]. Dentro dela:
       · o campo [data-ao-vivo-campo] busca enquanto se digita (espera de 300 ms);
       · um formulário GET é enviado sem recarregar (Enter ou botão);
       · os links [data-ao-vivo-nav] (abas, filtros, paginação) também trocam só a área.
   - O servidor devolve só o trecho da tela quando recebe o cabeçalho X-Ao-Vivo: 1.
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

  // Troca só o conteúdo da área. O campo que o usuário digita é o mesmo nó (foco e texto ficam).
  function trocarArea(raiz, html) {
    var campo = raiz.querySelector("[data-ao-vivo-campo]");
    var focado = campo && document.activeElement === campo;
    var inicio = campo ? campo.selectionStart : 0;
    var fim = campo ? campo.selectionEnd : 0;

    raiz.innerHTML = html;

    var novo = raiz.querySelector("[data-ao-vivo-campo]");
    if (campo && novo) novo.replaceWith(campo);
    if (focado && campo) {
      campo.focus({ preventScroll: true });
      campo.setSelectionRange(inicio, fim);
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
        trocarArea(raiz, html);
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
        if (!nova || !atual) throw new Error("página sem área principal");
        atual.className = nova.className;
        atual.innerHTML = nova.innerHTML;
        document.title = doc.title;
        if (!voltando) window.history.pushState({ aoVivo: true }, "", url);
        caminhoAtual = new URL(url, window.location.href).pathname;
        window.scrollTo(0, 0);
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
    if (!(form instanceof HTMLFormElement)) return;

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

    var raiz = raizDe(form);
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
    atualizar(raiz, link.href, "novo");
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
