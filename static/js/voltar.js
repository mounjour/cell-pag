/* O botão "Voltar" é um link comum: vai sempre para a tela de cima definida em cada página
   (contrato → cliente, edição → contrato...), nunca para o histórico do navegador. */

/* Ao voltar, o navegador pode restaurar a página da memória (bfcache) sem
   recarregar — e a animação de entrada do conteúdo não roda. Reinicia-a. */
window.addEventListener("pageshow", function (ev) {
  if (!ev.persisted) return;
  var main = document.querySelector("main.wrap");
  if (!main) return;
  main.style.animation = "none";
  void main.offsetWidth; // força o reflow para a animação reiniciar
  main.style.animation = "";
});
