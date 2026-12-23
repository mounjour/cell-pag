/* Contatos de cobrança: a data da promessa só aparece quando o resultado é "Prometeu pagar". */
(function () {
  document.querySelectorAll('[data-contato-form]').forEach(function (form) {
    var resultado = form.querySelector('select[name="resultado"]');
    var bloco = form.querySelector('[data-contato-promessa]');
    var data = form.querySelector('input[name="promessa_para"]');
    var nota = form.querySelector('textarea[name="nota"]');
    if (!resultado || !bloco) return;
    function atualizar() {
      var promessa = resultado.value === 'promessa';
      bloco.hidden = !promessa;
      if (data) data.required = promessa;
      if (nota) nota.required = resultado.value === 'outro'; // "Outro" sem explicação não diz nada
    }
    resultado.addEventListener('change', atualizar);
    atualizar();
  });
})();
