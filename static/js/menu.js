/* Menus suspensos (usuário e "Mais") e atalho de busca.
   - Clicar fora ou apertar Esc fecha os menus; abrir um fecha o outro.
   - A tecla "/" leva o cursor para a busca (fora de campos de texto). */
(function () {
  function menus() { return document.querySelectorAll("details.menu-pop, details.balao, details.prox-pendencia"); }

  document.addEventListener("click", function (ev) {
    menus().forEach(function (d) {
      if (d.open && !d.contains(ev.target)) d.open = false;
    });
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.key === "Escape") {
      menus().forEach(function (d) { d.open = false; });
      return;
    }
    if (ev.key !== "/" || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    var alvo = ev.target;
    var digitando = alvo && (alvo.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(alvo.tagName));
    if (digitando) return;
    var campo = document.querySelector("[data-busca-global]");
    if (campo && campo.offsetParent !== null) {
      ev.preventDefault();
      campo.focus();
      campo.select();
    }
  });

  menus().forEach(function (d) {
    d.addEventListener("toggle", function () {
      if (!d.open) return;
      menus().forEach(function (outro) { if (outro !== d) outro.open = false; });
    });
  });

  /* Menu "mais ações" dentro de tabela: a tabela tem rolagem própria e cortaria o painel.
     Ele abre solto na tela, ao lado do botão, e sobe quando falta espaço embaixo. */
  function encaixar(d) {
    var botao = d.querySelector("summary"), painel = d.querySelector(".menu-painel");
    if (!botao || !painel) return;
    var r = botao.getBoundingClientRect();
    var barra = document.querySelector(".tabbar");
    var chao = window.innerHeight - (barra && barra.offsetHeight ? barra.offsetHeight : 0) - 8;
    painel.style.position = "fixed";
    painel.style.right = Math.max(8, document.documentElement.clientWidth - r.right) + "px";
    var cabe = r.bottom + 6 + painel.offsetHeight <= chao;
    painel.style.top = (cabe ? r.bottom + 6 : r.top - 6 - painel.offsetHeight) + "px";
  }
  document.addEventListener("toggle", function (ev) {
    var d = ev.target;
    if (d.matches && d.matches("details.parcela-menu") && d.open) encaixar(d);
  }, true);
  function fecharSoltos() {
    document.querySelectorAll("details.parcela-menu[open]").forEach(function (d) { d.open = false; });
  }
  window.addEventListener("scroll", fecharSoltos, { passive: true, capture: true });
  window.addEventListener("resize", fecharSoltos);

  /* Barrinha do menu lateral: uma só, que desliza até a página atual.
     Ao clicar ela já corre para o item novo; na página seguinte ela parte de onde estava. */
  var nav = document.querySelector(".sidebar .nav");
  if (nav && nav.offsetParent !== null) { // no celular o menu lateral não existe
    var marcador = document.createElement("span");
    marcador.className = "nav-marcador";
    marcador.setAttribute("aria-hidden", "true");
    nav.insertBefore(marcador, nav.firstChild);

    var CHAVE_MARCADOR = "marcadorLateral";
    var guardado = function () { try { return sessionStorage.getItem(CHAVE_MARCADOR); } catch (e) { return null; } };
    var guardar = function (v) { try { sessionStorage.setItem(CHAVE_MARCADOR, String(v)); } catch (e) { /* sem armazenamento: só não parte do item anterior */ } };

    var posicao = function (link) {
      var h = Math.round(link.offsetHeight * 0.56);
      return { y: link.offsetTop + Math.round((link.offsetHeight - h) / 2), h: h };
    };
    var colocar = function (pos, animar) {
      if (!animar) marcador.classList.add("sem-transicao");
      marcador.style.height = pos.h + "px";
      marcador.style.transform = "translateY(" + pos.y + "px)";
      marcador.classList.add("visivel");
      if (!animar) {
        void marcador.offsetHeight; // aplica sem animar antes de religar a transição
        marcador.classList.remove("sem-transicao");
      }
    };

    var ativo = nav.querySelector("a.active");
    if (ativo) {
      var destino = posicao(ativo);
      var antes = parseFloat(guardado());
      if (!isNaN(antes) && Math.abs(antes - destino.y) > 1) {
        colocar({ y: antes, h: destino.h }, false);
        void marcador.offsetHeight; // fixa o ponto de partida antes de mandar deslizar
        colocar(destino, true);
      } else {
        colocar(destino, false);
      }
      guardar(destino.y);
      // Tela muito baixa, com a lista rolando: a página atual aparece sem precisar procurar.
      if (nav.scrollHeight > nav.clientHeight) nav.scrollTop = ativo.offsetTop - nav.clientHeight / 2;
      // O menu recolhe, abre ou a janela muda de altura, e os itens mudam de lugar: a barrinha acompanha sem animar à parte.
      if (window.ResizeObserver) {
        var ultima = destino;
        var observador = new ResizeObserver(function () {
          var atual = posicao(ativo);
          if (atual.y === ultima.y && atual.h === ultima.h) return; // a primeira chamada não muda nada: deixa a barrinha deslizar
          ultima = atual;
          colocar(atual, false);
        });
        observador.observe(nav);
        nav.querySelectorAll("a, .nav-grupo").forEach(function (item) { observador.observe(item); });
      }
    }

    nav.addEventListener("click", function (ev) {
      var link = ev.target.closest && ev.target.closest("a");
      if (!link || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.button) return;
      var pos = posicao(link);
      colocar(pos, true);
      guardar(pos.y);
    });
  }
})();
