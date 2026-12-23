/* Formulário de contrato, ao escolher um aparelho do estoque. O texto da <option> já vem como
   "modelo · IMEI xxx" (Aparelho.__str__), então não precisa de dado extra vindo do servidor.
   - contrato novo (data-sugere-apelido): usa o modelo como nome do contrato, se ele não foi digitado;
   - contrato antigo sem vínculo (data-preenche-aparelho): preenche modelo e IMEI. */
(function () {
  var select = document.getElementById("id_aparelho");
  if (!select) return;
  var apelido = document.getElementById("id_apelido");
  var modelo = document.getElementById("id_aparelho_modelo");
  var imei = document.getElementById("id_imei");
  var sugerido = "";

  select.addEventListener("change", function () {
    var opcao = select.options[select.selectedIndex];
    if (!opcao || !opcao.value) return; // nenhum: não mexe no que já tinha
    var partes = (opcao.textContent || "").split(" · IMEI ");
    var nome = partes[0].trim();
    if (select.hasAttribute("data-preenche-aparelho") && modelo && imei) {
      modelo.value = nome;
      imei.value = partes.length > 1 ? partes[1].trim() : "";
    }
    if (select.hasAttribute("data-sugere-apelido") && apelido && (!apelido.value.trim() || apelido.value === sugerido)) {
      sugerido = apelido.maxLength > 0 ? nome.slice(0, apelido.maxLength) : nome;
      apelido.value = sugerido;
    }
  });
})();
