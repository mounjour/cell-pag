/* Prévia somente leitura. Nunca envia anexos nem dispara o formulário de gravação. */
(function () {
  document.querySelectorAll('form[data-previsao-url]').forEach(function (form) {
    var destino = form.querySelector('[data-previsao-texto]');
    var card = document.querySelector('[data-previsao-card]');
    var timer, controller, versao = 0;
    // Cartão de espera (Novo contrato): lista os dados que faltam e marca os já preenchidos.
    var espera = card && card.querySelector('[data-resumo-campo]') ? card.firstElementChild.cloneNode(true) : null;
    function valorDigitado(nome) {
      var campo = form.elements[nome];
      if (!campo || !campo.value || !campo.validity.valid) return '';
      if (campo.tagName === 'SELECT') return campo.options[campo.selectedIndex].text;
      if (campo.type === 'date') return campo.value.split('-').reverse().join('/');
      return (campo.classList.contains('money') ? 'R$ ' : '') + campo.value;
    }
    function mostrarEspera(texto) {
      var secao = espera.cloneNode(true);
      secao.querySelector('[data-resumo-texto]').textContent = texto;
      secao.querySelectorAll('[data-resumo-campo]').forEach(function (linha) {
        var valor = valorDigitado(linha.dataset.resumoCampo);
        linha.classList.toggle('preenchido', !!valor);
        if (valor) linha.querySelector('dd').textContent = valor;
      });
      card.replaceChildren(secao);
    }
    function mostrarMensagem(texto) {
      card.classList.remove('carregando');
      if (espera) { mostrarEspera(texto); return; }
      var secao = document.createElement('section');
      secao.className = 'card resumo-cobranca';
      var titulo = document.createElement('h2');
      titulo.textContent = 'Resumo da cobrança';
      var p = document.createElement('p');
      p.className = 'resumo-vazio';
      p.textContent = texto;
      secao.append(titulo, p);
      card.replaceChildren(secao);
    }
    function mostrarCard(conteudo) {
      card.classList.remove('carregando');
      if (conteudo.html) card.innerHTML = conteudo.html; // HTML montado e escapado no servidor
      else mostrarMensagem(conteudo.texto);
    }
    async function atualizar(atual) {
      controller = new AbortController();
      var dados = new URLSearchParams();
      var campos = form.dataset.previsaoCampos ? form.dataset.previsaoCampos.split(',') :
        ['vencimento', 'data_pagamento', 'valor_pago', 'juros_pago', 'forma'];
      campos.forEach(function (nome) {
        if (form.elements[nome]) dados.set(nome, form.elements[nome].value);
      });
      try {
        var resposta = await fetch(form.dataset.previsaoUrl, {
          method: 'POST', credentials: 'same-origin', signal: controller.signal,
          headers: {'X-CSRFToken': form.elements.csrfmiddlewaretoken.value}, body: dados
        });
        if (!resposta.ok || resposta.redirected) throw new Error('Prévia indisponível');
        var conteudo = await resposta.json();
        if (atual === versao) {
          if (destino) {
            destino.textContent = conteudo.texto;
            destino.classList.add('previa-atualizada');
          }
          if (card) mostrarCard(conteudo);
        }
      } catch (erro) {
        if (erro.name !== 'AbortError' && atual === versao) {
          var aviso = 'O resumo não carregou por falta de conexão com o sistema. O que você digitou continua aqui.';
          if (destino) destino.textContent = aviso;
          if (card && destino) { card.classList.remove('carregando'); card.replaceChildren(); } // o aviso já está no texto acima
          else if (card) mostrarMensagem(aviso);
        }
      }
    }
    function agendar() {
      clearTimeout(timer);
      if (controller) controller.abort();
      var atual = ++versao;
      if (destino) {
        destino.classList.remove('previa-atualizada');
        destino.textContent = 'Atualizando prévia…';
      }
      if (card) card.classList.add('carregando');
      timer = setTimeout(function () { atualizar(atual); }, 250);
    }
    form.addEventListener('input', agendar);
    form.addEventListener('change', agendar);
    agendar();
  });
})();
