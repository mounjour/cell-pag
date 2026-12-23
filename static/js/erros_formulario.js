/* Erro de formulário dito com clareza: o campo fica vermelho, a mensagem embaixo dele diz o que
   está errado e o aviso do topo lista campo por campo. Vale para o que o servidor devolveu e para o
   que dá para ver antes de enviar (campo vazio, data que não existe, arquivo grande demais): em vez
   do balão do navegador, que some e não marca o campo. Sem JavaScript, o balão continua valendo.
   A mensagem de campo vazio vem do servidor em data-erro-vazio (templates/_field.html). */
(() => {
  const CAIXA = ".check-linha, .login-check";
  const linhaDe = (campo) => (campo.closest ? campo.closest(".form-row, .login-field") || campo.closest(CAIXA) : null);
  const campoDe = (linha) => linha.querySelector("input:not([type=hidden]), select, textarea");
  // Na caixa de marcar a mensagem fica depois do rótulo; nos outros campos, dentro da linha.
  const listaDe = (linha) => {
    if (!linha.matches(CAIXA)) return linha.querySelector(".errorlist");
    const seguinte = linha.nextElementSibling;
    return seguinte && seguinte.matches(".errorlist") ? seguinte : null;
  };
  const nomeDe = (linha) => {
    const rotulo = linha.matches(CAIXA) ? null : linha.querySelector("label, legend");
    return rotulo ? rotulo.textContent.replace("(opcional)", "").trim().replace(/:$/, "") : "";
  };
  const dataBr = (iso) => iso.split("-").reverse().join("/");

  function motivo(campo, linha) {
    const v = campo.validity;
    if (v.customError) return campo.validationMessage;
    if (v.badInput) return campo.type === "date" ? "Esta data não existe. Confira o dia, o mês e o ano." : "Digite só números.";
    if (v.valueMissing) {
      return campo.dataset.erroVazio || linha.dataset.erroVazio
        || (campo.type === "checkbox" ? "Marque esta caixa para continuar." : "Este campo não pode ficar vazio.");
    }
    if (v.rangeUnderflow) return campo.type === "date" ? `A data não pode ser antes de ${dataBr(campo.min)}.` : `O menor número aceito é ${campo.min}.`;
    if (v.rangeOverflow) return campo.type === "date" ? `A data não pode ser depois de ${dataBr(campo.max)}.` : `O maior número aceito é ${campo.max}.`;
    if (v.typeMismatch && campo.type === "email") return "Este e-mail não está completo. Digite como nome@exemplo.com.";
    if (v.stepMismatch) return "Digite um número inteiro, sem vírgula.";
    return campo.validationMessage;
  }

  const abrirBlocos = (campo) => {
    for (let d = campo.closest("details:not([open])"); d; d = d.parentElement.closest("details:not([open])")) d.open = true;
  };

  function mostrar(campo, texto) {
    const linha = linhaDe(campo);
    abrirBlocos(campo); // erro dentro de um bloco fechado não apareceria
    linha.dataset.erroLocal = "";
    let lista = listaDe(linha);
    if (!lista) {
      lista = document.createElement("ul");
      lista.className = "errorlist";
      lista.id = `${campo.id || campo.name}_error`;
      if (linha.matches(CAIXA)) linha.after(lista);
      else linha.insertBefore(lista, linha.querySelector(":scope > .helptext"));
    }
    const item = document.createElement("li");
    item.textContent = texto;
    lista.replaceChildren(item);
    linha.classList.remove("form-row--erro");
    void linha.offsetWidth; // o campo treme de novo a cada tentativa
    linha.classList.add("form-row--erro");
    campo.setAttribute("aria-invalid", "true");
    const descricoes = new Set((campo.getAttribute("aria-describedby") || "").split(" ").filter(Boolean));
    campo.setAttribute("aria-describedby", [...descricoes.add(lista.id)].join(" "));
  }

  function limpar(campo) {
    const linha = linhaDe(campo);
    const lista = listaDe(linha);
    linha.classList.remove("form-row--erro");
    delete linha.dataset.erroLocal;
    campo.removeAttribute("aria-invalid");
    if (lista) {
      const restantes = (campo.getAttribute("aria-describedby") || "").split(" ").filter((id) => id && id !== lista.id);
      if (restantes.length) campo.setAttribute("aria-describedby", restantes.join(" "));
      else campo.removeAttribute("aria-describedby");
      lista.remove();
    }
    if (campo.form) atualizarAviso(campo.form, false);
  }

  /* Aviso do topo: um item por campo errado, com link para ele. Some quando tudo foi corrigido. */
  function atualizarAviso(formulario, criar) {
    let aviso = formulario.querySelector(".form-erros");
    if (!aviso && !criar) return;
    const gerais = aviso ? [...aviso.querySelectorAll("li:not([data-campo])")] : [];
    const itens = [...formulario.querySelectorAll(".form-row--erro")].flatMap((linha) => {
      const campo = campoDe(linha) || linha.querySelector("input");
      const lista = listaDe(linha);
      if (!campo || !lista) return [];
      const item = document.createElement("li");
      item.dataset.campo = "";
      const link = document.createElement("a");
      link.href = `#${campo.id}`;
      const nome = nomeDe(linha);
      link.textContent = nome || lista.textContent.trim();
      item.append(link, nome ? `: ${lista.textContent.trim()}` : "");
      return [item];
    });
    if (!gerais.length && !itens.length) { if (aviso) aviso.remove(); return; }
    if (!aviso) {
      aviso = document.createElement("div");
      aviso.className = "form-erros";
      aviso.setAttribute("role", "alert");
      const titulo = document.createElement("p");
      titulo.append(Object.assign(document.createElement("strong"), { textContent: "Corrija para continuar:" }));
      aviso.append(titulo, document.createElement("ul"));
      formulario.prepend(aviso);
    }
    aviso.querySelector("ul").replaceChildren(...gerais, ...itens);
  }

  function irPara(campo) {
    abrirBlocos(campo);
    campo.focus({ preventScroll: true });
    (linhaDe(campo) || campo).scrollIntoView({ block: "center" });
  }

  // Formulário que voltou do servidor com erro: leva direto ao primeiro campo errado.
  const primeiraLinha = document.querySelector(".form-row--erro");
  if (primeiraLinha && campoDe(primeiraLinha)) irPara(campoDe(primeiraLinha));

  // Tentou enviar com algo faltando: marca todos os campos de uma vez, em vez do balão do navegador.
  let primeiro = null;
  document.addEventListener("invalid", (evento) => {
    const campo = evento.target;
    const linha = linhaDe(campo);
    if (!linha || !campo.form) return;
    evento.preventDefault();
    mostrar(campo, motivo(campo, linha));
    if (primeiro) return;
    primeiro = campo;
    setTimeout(() => {
      if (primeiro.form && primeiro.form.matches(".form-page")) atualizarAviso(primeiro.form, true);
      irPara(primeiro);
      primeiro = null;
    });
  }, true);

  // Saiu do campo com algo errado dentro: avisa na hora. Campo vazio só é cobrado ao enviar.
  // Com o botão do mouse apertado espera soltar, senão a mensagem empurra o botão no meio do clique.
  let apertando = false;
  document.addEventListener("pointerdown", () => { apertando = true; }, true);
  for (const nome of ["pointerup", "pointercancel"]) document.addEventListener(nome, () => { apertando = false; }, true);
  document.addEventListener("focusout", (evento) => {
    const campo = evento.target;
    if (!campo.validity || !linhaDe(campo)) return;
    const conferir = () => {
      const v = campo.validity;
      if (!campo.isConnected || v.valid || (v.valueMissing && !v.badInput)) return;
      const linha = linhaDe(campo);
      const lista = listaDe(linha);
      if (lista && lista.textContent.trim() === motivo(campo, linha)) return;
      mostrar(campo, motivo(campo, linha));
      atualizarAviso(campo.form, false);
    };
    if (apertando) document.addEventListener("pointerup", () => setTimeout(conferir), { once: true, capture: true });
    else setTimeout(conferir);
  });

  // Mexeu no campo errado: o vermelho sai assim que o valor pode estar certo.
  const corrigir = (evento) => {
    const campo = evento.target;
    if (!campo.validity || campo.type === "file") return;
    if (evento.type === "input" && campo.validity.customError) campo.setCustomValidity("");
    const linha = linhaDe(campo);
    if (linha && linha.classList.contains("form-row--erro") && campo.validity.valid) limpar(campo);
  };
  document.addEventListener("input", corrigir);
  document.addEventListener("change", corrigir);

  // Uma escolha pode dispensar outro campo ("Prometeu pagar" pede a data, "Outro" não): o erro dele sai junto.
  // Erro que veio do servidor em campo visível fica até a pessoa mexer nele.
  document.addEventListener("change", (evento) => {
    const formulario = evento.target.form;
    if (!formulario) return;
    for (const linha of formulario.querySelectorAll(".form-row--erro")) {
      const campo = campoDe(linha);
      if (campo && ((linha.dataset.erroLocal !== undefined && campo.validity.valid) || linha.closest("[hidden]"))) limpar(campo);
    }
  });

  // Arquivo do tipo errado ou grande demais: avisa ao escolher, antes de gastar o envio.
  document.addEventListener("change", (evento) => {
    const campo = evento.target;
    if (!(campo instanceof HTMLInputElement) || campo.type !== "file" || !linhaDe(campo)) return;
    const arquivo = campo.files[0];
    const aceitos = campo.accept.split(",").map((tipo) => tipo.trim().toLowerCase()).filter((tipo) => tipo.startsWith("."));
    const limite = Number(campo.dataset.maxMb);
    let texto = "";
    if (arquivo && aceitos.length && !aceitos.some((tipo) => arquivo.name.toLowerCase().endsWith(tipo))) {
      texto = campo.dataset.erroTipo || "Este tipo de arquivo não é aceito.";
    } else if (arquivo && limite && arquivo.size > limite * 1048576) {
      texto = `Este arquivo tem ${(arquivo.size / 1048576).toFixed(1).replace(".", ",")} MB e o limite é ${limite} MB.`;
    }
    campo.setCustomValidity(texto);
    if (texto) mostrar(campo, texto);
    else if (linhaDe(campo).classList.contains("form-row--erro")) limpar(campo);
  });

  document.addEventListener("click", (evento) => {
    const link = evento.target.closest('.form-erros a[href^="#"]');
    const alvo = link && document.getElementById(link.getAttribute("href").slice(1));
    if (!alvo) return;
    evento.preventDefault();
    irPara(alvo.matches("input, select, textarea") ? alvo : campoDe(alvo) || alvo);
  });
})();
