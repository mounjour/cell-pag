/* "+ Cadastrar cliente/aparelho" abre em outra aba. Ao voltar para o contrato, a lista busca o
   cadastro novo sozinha, sem recarregar a página nem perder o que já foi preenchido.
   Marque o link com data-recarrega="id_do_select". */
(() => {
  const esperando = new Set();
  let buscando = false;

  document.addEventListener("click", (evento) => {
    const link = evento.target.closest("a[data-recarrega]");
    if (link) esperando.add(link.dataset.recarrega);
  });

  function trocarOpcoes(lista, nova) {
    const conhecidas = new Set([...lista.options].map((o) => o.value));
    const escolhida = lista.value;
    lista.replaceChildren(...[...nova.options].map((o) => new Option(o.text, o.value)));
    const novas = [...lista.options].filter((o) => !conhecidas.has(o.value));
    lista.value = escolhida || (novas.length === 1 ? novas[0].value : "");
    if (lista.selectedIndex < 0) lista.value = ""; // a opção escolhida saiu da lista (ex.: aparelho já vendido)
    if (lista.value !== escolhida) lista.dispatchEvent(new Event("change", { bubbles: true }));
    if (lista.options.length > 1) {
      document.querySelectorAll(`[data-sem-opcoes="${lista.id}"]`).forEach((aviso) => { aviso.hidden = true; });
    }
    return novas.length > 0;
  }

  async function atualizar() {
    if (!esperando.size || buscando || document.hidden) return;
    buscando = true;
    try {
      const resposta = await fetch(location.href, { credentials: "same-origin" });
      if (!resposta.ok || resposta.redirected) return;
      const pagina = new DOMParser().parseFromString(await resposta.text(), "text/html");
      for (const id of [...esperando]) {
        const lista = document.getElementById(id), nova = pagina.getElementById(id);
        if (lista && nova && trocarOpcoes(lista, nova)) esperando.delete(id);
      }
    } catch (_) {
      // Sem conexão: a lista fica como está e tenta de novo na próxima volta à aba.
    } finally {
      buscando = false;
    }
  }
  window.addEventListener("focus", atualizar);
  document.addEventListener("visibilitychange", atualizar);
})();
