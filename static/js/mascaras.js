/* Máscaras de digitação: CPF (000.000.000-00), telefone ((83) 99999-0000) e IMEI (só números).
   Marque o campo com data-mascara="cpf", "telefone" ou "imei". O servidor
   continua aceitando só números, com ou sem pontuação; isto é só para o operador
   ver o valor "do jeitinho certo" enquanto digita (e ao editar um cadastro). */
(() => {
  const soDigitos = (texto) => texto.replace(/\D/g, "");

  const cpf = (d) => {
    d = d.slice(0, 11);
    if (d.length <= 3) return d;
    if (d.length <= 6) return `${d.slice(0, 3)}.${d.slice(3)}`;
    if (d.length <= 9) return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6)}`;
    return `${d.slice(0, 3)}.${d.slice(3, 6)}.${d.slice(6, 9)}-${d.slice(9)}`;
  };

  const telefone = (d) => {
    // Valor vindo do banco (+5583...): tira o 55 do país para exibir só DDD + número.
    if (d.length > 11 && d.startsWith("55")) d = d.slice(2);
    d = d.slice(0, 11);
    if (d.length === 0) return "";
    if (d.length <= 2) return `(${d}`;
    if (d.length <= 6) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
    if (d.length <= 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
    return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
  };

  const FORMATADORES = { cpf, telefone, imei: (d) => d };

  const formatar = (campo) => {
    const formatador = FORMATADORES[campo.dataset.mascara];
    if (!formatador) return;
    const posicao = campo.selectionStart;
    const digitosAntes = soDigitos((campo.value || "").slice(0, posicao ?? 0)).length;
    const novo = formatador(soDigitos(campo.value || ""));
    if (novo === campo.value) return;
    campo.value = novo;
    if (posicao === null || document.activeElement !== campo) return;
    // Mantém o cursor depois do mesmo número de dígitos de antes.
    let contados = 0, lugar = 0;
    while (lugar < novo.length && contados < digitosAntes) {
      if (/\d/.test(novo[lugar])) contados++;
      lugar++;
    }
    campo.setSelectionRange(lugar, lugar);
  };

  document.addEventListener("input", (evento) => {
    if (evento.target instanceof HTMLInputElement && evento.target.dataset.mascara) formatar(evento.target);
  });
  for (const campo of document.querySelectorAll("input[data-mascara]")) formatar(campo);

  // Campo com número certo de dígitos (IMEI): enquanto não fecha a conta, a ajuda mostra quantos faltam.
  document.addEventListener("input", (evento) => {
    const campo = evento.target;
    const total = campo instanceof HTMLInputElement ? Number(campo.dataset.digitos) : 0;
    const ajuda = total && document.getElementById(`${campo.id}_helptext`);
    if (!ajuda) return;
    ajuda.dataset.original ??= ajuda.textContent;
    const digitados = soDigitos(campo.value).length;
    ajuda.textContent = !digitados || digitados === total ? ajuda.dataset.original : `${digitados} de ${total} dígitos`;
  });

  // CPF ou telefone pela metade: diz ao sair do campo (static/js/erros_formulario.js mostra).
  // Se o CPF existe mesmo, quem confere é o servidor.
  const incompleto = {
    cpf: (n) => (n !== 11 ? `O CPF tem 11 números e você digitou ${n}.` : ""),
    telefone: (n) => (n < 10 ? "Este telefone não está certo. Digite o DDD e o número, como (83) 99999-0000." : ""),
  };
  document.addEventListener("focusout", (evento) => {
    const campo = evento.target;
    const conferir = campo instanceof HTMLInputElement && incompleto[campo.dataset.mascara];
    if (conferir) campo.setCustomValidity(campo.value ? conferir(soDigitos(campo.value).length) : "");
  });

  // Dinheiro: ao sair do campo, "1500" e "1.500" viram "1.500,00" (a mesma leitura do servidor,
  // moeda_para_decimal). O que não for um valor fica como está, com o aviso no campo.
  const dinheiro = (texto) => {
    let t = texto.replace(/[R$\s]/g, "");
    if (t.includes(",")) t = t.replace(/\./g, "").replace(",", ".");
    else if (/^-?[1-9]\d{0,2}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, "");
    if (!/^-?\d+(\.\d{1,2})?$/.test(t)) return texto;
    const [inteiro, centavos = ""] = t.split(".");
    return `${inteiro.replace(/\B(?=(\d{3})+$)/g, ".")},${centavos.padEnd(2, "0")}`;
  };
  const arrumarDinheiro = (campo) => {
    campo.value = dinheiro(campo.value.trim());
    const certo = !campo.value || /^-?[\d.]+,\d{2}$/.test(campo.value);
    campo.setCustomValidity(certo ? "" : `“${campo.value.slice(0, 20)}” não é um valor em reais. Digite só números, como 1.500,00.`);
  };
  document.addEventListener("focusout", (evento) => {
    if (evento.target instanceof HTMLInputElement && evento.target.matches(".money-wrap input")) arrumarDinheiro(evento.target);
  });
  document.querySelectorAll(".money-wrap input").forEach(arrumarDinheiro);
})();
