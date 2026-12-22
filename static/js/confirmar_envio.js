/* Formulários que mandam algo ao cliente (ou derrubam o WhatsApp) pedem confirmação antes.
   Escuta no documento (fase de captura): vale também para os formulários que chegam depois,
   quando um filtro troca a lista ao vivo, e roda antes de qualquer outro tratamento do envio. */
(function () {
  // Escuta no documento para valer também nas listas trocadas sem recarregar (segmentos.js).
  document.addEventListener("submit", function (evento) {
    var form = evento.target;
    if (!form.matches("form[data-confirmar-envio]")) return;
    if (!window.confirm(form.dataset.confirmarEnvio)) evento.preventDefault();
  }, true);
})();
