# Manual de uso do CellPage

Guia para quem usa o sistema no dia a dia (financeiro e dono). Explica cada
página, o que fazer em cada uma e as regras por trás dos números.

> Instalação, deploy e integrações ficam em `README.md` e na pasta `docs/`. Este manual é só de
> **operação**. Dentro do sistema há também a página **Ajuda**.

---

## Sumário

1. [Regras que valem em toda tela](#1-regras-que-valem-em-toda-tela)
2. [Entrar, convites e conta](#2-entrar-convites-e-conta)
3. [Menu, busca e notificações](#3-menu-busca-e-notificações)
4. [Início](#4-início)
5. [Cobrar hoje](#5-cobrar-hoje)
6. [Próximas cobranças](#6-próximas-cobranças)
7. [Bloqueios](#7-bloqueios)
8. [Pix](#8-pix)
9. [Mensagens](#9-mensagens)
10. [Histórico de pagamentos](#10-histórico-de-pagamentos)
11. [Clientes](#11-clientes)
12. [Contratos](#12-contratos)
13. [Registrar, editar e estornar pagamento](#13-registrar-editar-e-estornar-pagamento)
14. [Editar parcela, acordos e contatos](#14-editar-parcela-acordos-e-contatos)
15. [Aparelhos](#15-aparelhos)
16. [Conexões](#16-conexões)
17. [Claude Desktop](#17-claude-desktop)
18. [Financeiro e Juros (só dono)](#18-financeiro-e-juros-só-dono)
19. [Admin (só equipe técnica)](#19-admin-só-equipe-técnica)
20. [Automações](#20-automações)
21. [Rotina do dia sugerida](#21-rotina-do-dia-sugerida)
22. [Perguntas frequentes](#22-perguntas-frequentes)

---

## 1. Regras que valem em toda tela

### Perfis de acesso

| Perfil | O que enxerga |
|---|---|
| **Financeiro** | Todo o dia a dia: cobranças, bloqueios, Pix, mensagens, histórico, cadastros, conexões |
| **Dono** | Tudo do financeiro, mais **Financeiro**, **Juros** e **Convidar usuário** |
| **Equipe técnica (staff)** | Também o **Admin** |

### Frequência e dia de cobrança

As frequências são **diária, semanal, quinzenal e mensal**.

| Frequência | Dia de cobrança | Como vencem as parcelas |
|---|---|---|
| **Diária** | não tem: cobra todo dia, domingo incluído | uma parcela por dia; a primeira é o dia seguinte à compra (dá para alterar) |
| **Semanal** | um dia da semana | toda semana nesse dia; o atraso só começa na segunda-feira depois do domingo que fecha a semana |
| **Quinzenal a cada 15 dias** | dia da semana da primeira cobrança | de 15 em 15 dias |
| **Quinzenal em dois dias do mês** | dois dias (ex.: 5 e 20) | todo mês nesses dois dias |
| **Mensal** | um dia do mês | todo mês nesse dia; mês curto cai no último dia |

Ao escolher o dia, o sistema sugere a **primeira cobrança**. Você pode alterar a data. Contratos
antigos, sem dia de cobrança, contam a partir da data da compra.

### Status

O status é recalculado quando a tela abre, a partir da parcela em aberto mais antiga.

| Status | Significado |
|---|---|
| **Em dia** | sem parcela vencida |
| **Atrasado** | 1 ou 2 dias de atraso |
| **Inadimplente** | 3 dias de atraso ou mais |
| **Quitado** | contrato encerrado; não cobra mais |

### Juros

O valor padrão é **R$ 5,00** e fica gravado em cada contrato (campo **Juros diário**). Não há multa.

- **Diária:** o valor é somado **uma única vez** por diária vencida. Ex.: diária de R$ 27,50 vencida
  fica em R$ 32,50; duas vencidas somam R$ 65,00. O número de dias de atraso continua valendo para
  o status e o bloqueio.
- **Semanal, quinzenal e mensal:** o valor é cobrado **por dia** de atraso, em cada parcela.
- Vencer hoje ainda não é atraso.
- A cobrança é **parcela mais juros**: a mensagem de WhatsApp mostra a conta e o Pix já vem com o
  total. Na baixa, o juros fica registrado à parte e não abate a parcela.

### Alerta de bloqueio

No **8º dia de atraso** o sistema avisa para bloquear o aparelho. Quem bloqueia é a equipe, no
próprio celular; o sistema só registra (ver [Bloqueios](#7-bloqueios)).

### Parcela e pagamento

- **Parcela** é o que o cliente deve numa data. O sistema gera sozinho, até cerca de 60 dias à frente.
- **Pagamento** (baixa) é o registro do dinheiro que entrou.
- Uma parcela pode receber **vários pagamentos** até ser quitada.

### Dinheiro e anexos

- Valores aceitam vírgula ou ponto decimal (`1.234,56`, `1234,56`, `1234.56`).
- Comprovantes e documentos: **PDF, JPG, JPEG, PNG ou WEBP**, até **10 MB**. O download exige login.

---

## 2. Entrar, convites e conta

**Entrar** (`/entrar/`): usuário ou e-mail e senha. **Manter conectado** guarda a sessão por 30 dias;
sem marcar, ela expira depois de 12 horas sem uso.

- No primeiro acesso (e quando os termos mudam), é preciso aceitar os **Termos de uso e privacidade**.
- Não há recuperação de senha por e-mail. Peça a quem administra o sistema (Admin, em Usuários).
- Muitas tentativas erradas seguidas bloqueiam o acesso por cerca de 1 hora.

**Convidar usuário** (menu da conta, só dono): escolha o perfil e gere um código. Envie o link ou o
código (dá para copiar ou mandar por WhatsApp). A pessoa cria o próprio usuário e já entra. Cada
código vale **uma vez** e expira em **48 horas**; pode ser cancelado antes de usado. Quem recebeu o
código usa **Criar meu usuário** na tela de entrada.

---

## 3. Menu, busca e notificações

**Menu lateral** (computador), que pode ser recolhido:

| Grupo | Itens |
|---|---|
| **Dia a dia** | Início, Cobrar hoje, Próximas cobranças, Bloqueios, Pix, Mensagens, Histórico |
| **Cadastros** | Clientes, Contratos, Aparelhos |
| **Conexões** | Conexões |
| **Análise** (só dono) | Financeiro, Juros |

No celular há uma barra inferior (Início, Cobrar, Clientes, Contratos e **Mais**).

**Barra do topo:**
- **Busca** por cliente (nome, CPF ou telefone) e contrato (nome, modelo, IMEI ou cliente), com sugestões
  enquanto digita. A tecla `/` leva direto ao campo.
- **Ajuda**, com explicações e o contato do suporte.
- **Tema** claro ou escuro, salvo na sua conta.
- **Sino de notificações:** pendências de importação, alertas do Pix, WhatsApp desconectado,
  cobranças do dia com erro, aparelhos para bloquear ou desbloquear, promessas a retornar,
  contratos com parcelas não geradas, tarefas automáticas com problema e cobranças desligadas.
- **Conta:** convites, Admin, Ajuda, Termos e **Sair**.

Nas listas (Clientes, Contratos, Aparelhos, Mensagens, Cobrar hoje, Próximas cobranças, Histórico) e
no período do Financeiro e dos Juros, trocar o filtro atualiza só os resultados, sem recarregar a página.

---

## 4. Início

Tela que abre depois do login.

- **Indicadores:** a cobrar hoje, recebido hoje, em atraso, parcelas dos próximos 7 dias,
  contratos ativos e **Recebido do dia** (percentual do que era do dia, com juros).
- **Cliente mais atrasado**, com os atalhos para registrar pagamento, falar com ele e registrar o
  bloqueio.
- **Parcelas de hoje** (todas, pendentes ou pagas).
- **Resumo do dia**, **contratos por situação** e **status dos serviços** (Pix e WhatsApp).
- **Recebido e previsto na semana**, **próximos 7 dias**, **últimos pagamentos** e o
  **resumo financeiro** da carteira.

---

## 5. Cobrar hoje

Lista os contratos atrasados ou com cobrança hoje, do mais atrasado ao menos. Quitados não aparecem.

### Cobranças automáticas

No alto da tela:
- **Começar cobranças** (primeira vez): exige marcar que tudo foi conferido (WhatsApp conectado,
  cadastros importados, Pix testado).
- **Pausar / Retomar:** pausadas, a rotina não gera Pix nem manda mensagem. Pagamentos continuam
  recebendo baixa.

### A lista

- Resumo: para cobrar, atrasados, alerta de bloqueio e total previsto (parcela mais juros).
- Filtro por frequência.
- Cada cliente mostra situação, valor a cobrar com a composição, estado do **Pix** e da
  **mensagem** do dia e a promessa de pagamento, se houver.
- Ações: **Registrar pagamento**, ligar, abrir o WhatsApp, **Enviar cobrança** (ou **Reenviar**,
  quando já saiu hoje; a mensagem sai de verdade) e **Abrir cliente**.
- O cartão **Promessas de pagamento** reúne quem prometeu pagar até hoje e ainda não pagou.

---

## 6. Próximas cobranças

O que a rotina das 8h30 vai cobrar **de amanhã em diante**, por dia, nos próximos **7, 14 ou 30
dias**. As atrasadas e as de hoje ficam em Cobrar hoje. Cada linha tem **Editar** e **Negociar** e
mostra a promessa de pagamento. Se algum contrato tiver parcelas ainda não geradas na janela, um
aviso lista os clientes: abra o contrato e clique em **Gerar parcelas seguintes**.

---

## 7. Bloqueios

| Lista | Quando o contrato aparece | O que fazer |
|---|---|---|
| **Para bloquear** | 8 dias de atraso ou mais, sem bloqueio registrado | bloqueie o celular e clique em **Bloqueei** |
| **Bloqueados agora** | bloqueado e ainda devendo | acompanhar |
| **Para desbloquear** | bloqueado, mas o cliente regularizou ou quitou | libere o celular e clique em **Desbloqueei** |

Fica registrado quem bloqueou ou liberou e quando. O mesmo botão existe na tela do contrato.

---

## 8. Pix

### Como funciona (modo estático)

O sistema não cria nem cancela nada na Cora. Para cada cobrança ele monta o código Pix **copia e
cola** com a chave da conta, o valor (parcelas vencidas e a de hoje, mais juros) e uma referência da
parcela. Quando o juros muda, sai um código novo.

A Cora serve para avisar que o dinheiro entrou: o sistema lê o extrato (só leitura), reconhece o
cliente pelo **CPF de quem pagou** e dá a **baixa sozinho** quando o valor casa com um só contrato.
Com várias parcelas vencidas, a soma exata (com juros) das mais antigas quita essas parcelas; também
vale o que fica entre o principal e o total do dia, o que cobre quem pagou o código de ontem.

- Quando o Pix quita tudo o que estava atrasado, o cliente recebe a confirmação por WhatsApp.
- Quando quita só parte, no lugar da confirmação vai uma mensagem com o que foi pago e o que falta,
  seguida do novo código. Ela conta como a cobrança do dia e não sai com as cobranças pausadas ou a
  parcela suspensa.
- Ficam para a equipe: pagamento feito por outra pessoa, valor que não fecha parcelas, dois
  contratos com o mesmo valor e entradas com mais de 36 horas.
- O código antigo continua valendo (não existe cancelar). O sistema registra o que entrou.

Configuração do servidor e teste do código: ver `docs/integracoes/CORA.md`.

### Painel Pix

- **Precisa da sua atenção:** comprovantes mandados pelo WhatsApp sem Pix confirmado (conferir na
  Cora ou descartar; o arquivo não prova o pagamento) e Pix para revisão manual (duplicidade ou
  divergência).
- Indicadores: pagos hoje, aguardando, não pagos e com erro.
- Por cobrança: valor, status do Pix, situação da mensagem, **Copiar código** e cancelamento.

### Pix recebidos sem baixa

Entradas do extrato (últimos 30 dias) que ainda não viraram pagamento. O sistema sugere o cliente
pelo CPF ou pelo nome. O botão de cada contrato abre **Registrar pagamento** já preenchido; confira a
parcela e o juros. **Ignorar** tira da lista o que não é parcela.

### Conferir com a Cora

Compara o extrato com o sistema, **sem alterar nada**: dinheiro não registrado, baixa Pix sem
crédito, códigos Pix com valor diferente da parcela, taxas, mensalidade e faturas abertas.

---

## 9. Mensagens

O que saiu pelo WhatsApp em cada dia, com o filtro Todas, Enviadas, Com erro e Pendentes. Mostra se
foi **no grupo** ou **no privado**, o horário, as tentativas e o motivo da falha. Dá para
**Enviar agora**, **Tentar de novo** ou **Reenviar**. Erro `Connection Closed`: reinicie em
**Conexões**.

---

## 10. Histórico de pagamentos

Todos os pagamentos, do mais recente ao mais antigo, agrupados por dia, 50 por página. Mostra forma,
juros incluído e quem deu a baixa. Pela ficha do cliente (**ver histórico**) abre já filtrado;
**Ver todos** limpa o filtro.

---

## 11. Clientes

### Lista

Busca por nome, CPF ou telefone e abas **Todos, Em atraso, Em dia e Sem contrato**. Cada linha mostra a
situação, o valor a receber e os atalhos de contato. Há **Ver arquivados**, **Importar CSV** (com
prévia antes de gravar) e **Novo cliente**.

### Cadastro

| Campo | Observação |
|---|---|
| **Nome completo** | obrigatório |
| **CPF** | obrigatório, válido e sem repetir |
| **Telefone / WhatsApp** | obrigatório |
| **Grupo do WhatsApp** | opcional; com grupo, as mensagens do sistema vão para ele. Dá para escolher na lista ou colar o identificador |
| **Endereço** | opcional |

No grupo, deixe só o cliente e a equipe: a cobrança mostra valores.

### Ficha do cliente

Dados, contratos, contatos de cobrança, cobranças enviadas no WhatsApp e pagamentos (os 50 mais
recentes). Botões **Editar** e **Novo contrato**.

- **Arquivar:** oferecido quando todos os contratos estão quitados. Some da lista, o histórico fica.
  **Reativar** traz de volta.
- **Excluir cliente** (fim da página): apaga para sempre o cadastro, contratos, parcelas e
  pagamentos. Os aparelhos voltam ao estoque. Não dá para desfazer.

---

## 12. Contratos

### Lista

Busca por nome do contrato ou do cliente, abas por **frequência** e por **status**, 20 por página.
Botões **Novo contrato**, **Importar planilha** e **Pendências de importação** (quando houver).

### Cadastro

| Campo | Observação |
|---|---|
| **Cliente** | obrigatório |
| **Nome do contrato** | diferencia contratos do mesmo cliente |
| **Aparelho do estoque** | contrato novo parte de um aparelho disponível; modelo e IMEI vêm dele |
| **Valor total** e **quantidade de parcelas** | o valor da parcela é calculado (total ÷ quantidade, arredondado para R$ 0,10) |
| **Juros diário** | padrão R$ 5,00 |
| **Data da compra**, **frequência**, **dia de cobrança**, **primeira cobrança** | ver [seção 1](#1-regras-que-valem-em-toda-tela) |
| **Parcelas já pagas antes do cadastro** | para contrato em andamento. Não dá para marcar parcela que ainda vai vencer |
| **Entrada** e forma | valor recebido no fechamento; não é parcela |
| **Observações** | texto livre |

O resumo da cobrança aparece enquanto você digita. Antes de salvar há uma **conferência em passos**,
com declaração de que os dados foram conferidos. Nada é criado até confirmar, e a confirmação não
envia mensagem na hora.

**Ao editar:** parcelas sem pagamento recebem o novo valor e as novas datas; parcelas pagas ou com
pagamento não mudam. Também dá para corrigir a entrada e marcar parcelas já pagas.

### Importar por planilha

Envie `.xlsx` ou `.csv`. O que não puder virar contrato vira **pendência**: use **Resolver** ou
**Descartar** (uma ou todas). Com a coluna IMEI, o aparelho é criado ou reaproveitado no estoque. Se
você cadastrar o mesmo contrato à mão, a pendência sai sozinha quando o sistema consegue ligar os
dois.

### Tela do contrato

- Indicadores: a cobrar hoje, próxima cobrança, parcelas e valor total.
- Aparelho, cliente, valores, datas, bloqueio e **Situação hoje**.
- **Marcar como quitado** aparece quando todas as parcelas estão pagas. A baixa nunca quita sozinha.
- **Parcelas:** previsto, pago, saldo, juros e status, com **Registrar pagamento**, **Editar** e
  **Negociar**. **Dispensar juros** aparece quando há juros. **Gerar parcelas seguintes** cria as que
  faltam (clicar de novo não duplica).
- Acordos, Pix cancelados, pagamentos (com **Editar** e **Estornar**), contatos de cobrança e
  documentos.
- **Excluir contrato:** apaga parcelas, pagamentos e cobranças dele para sempre; o aparelho volta ao
  estoque. Pede confirmação.

---

## 13. Registrar, editar e estornar pagamento

### Registrar

| Campo | Preenchimento |
|---|---|
| **Parcela** | vem a mais antiga em aberto |
| **Quantas parcelas este pagamento quita?** | aparece quando há mais de uma; o padrão é 1. Ao mudar, soma valor e juros |
| **Data do pagamento** | hoje; não pode ser no futuro |
| **Forma** | Pix, Dinheiro ou Outro |
| **Valor da parcela recebido** | o saldo da parcela |
| **Juros recebidos** | o juros de hoje; fica à parte |
| **Comprovante** e **Observação** | opcionais |

O quadro **Como ficará este pagamento** mostra o contrato antes e depois.

- **Valor menor:** abate a parcela e o saldo continua sendo cobrado **nela**. A mensagem antiga do
  dia é apagada e uma nova pode sair com o saldo.
- **Valor maior:** quita a parcela e o que sobra abate as seguintes; sem parcela seguinte, vira
  **saldo transportado** e entra na próxima gerada.
- Um pagamento idêntico lançado há menos de 10 minutos é recusado, para evitar lançamento em dobro.

Quando o cliente paga por fora e já havia cobrança enviada, o sistema tenta apagar a mensagem do
WhatsApp (dentro do prazo permitido).

### Editar e estornar

- **Editar** um pagamento muda data, juros, forma e observação. Para mudar o valor, estorne e
  registre de novo.
- **Estornar** pede confirmação, tira o valor da parcela e a reabre. Se o pagamento tinha abatido
  parcelas seguintes, elas voltam ao valor original. Se aparecer o aviso de conferência, confira os
  valores à mão.

---

## 14. Editar parcela, acordos e contatos

### Editar parcela

Muda a data, o valor e um **valor a mais** (positivo soma, negativo desconta, com motivo). Em
contratos **diários, semanais e quinzenais de 15 em 15 dias**, mudar a data leva as parcelas
seguintes junto (menos as pagas, as que receberam pagamento e as adiadas em acordo). Nos mensais e
quinzenais em dias fixos, muda só aquela.

### Acordo (botão **Negociar**)

| Acordo | Efeito |
|---|---|
| **Perdoar juros** | tira todo o juros de hoje ou parte dele |
| **Nova data de cobrança** | a parcela passa a vencer na nova data e o juros recomeça |

A mensagem, o Pix e as telas passam a usar o combinado. Cada acordo fica registrado e pode ser
**desfeito** (do mais recente para o mais antigo) enquanto a parcela não tiver nenhum pagamento.

### Dispensar juros de várias parcelas

Na tela do contrato, **Dispensar juros**. Todas vêm marcadas; desmarque o que não for dispensar.
Valor em branco zera os juros das marcadas; valor preenchido abate das mais antigas.

### Contatos de cobrança e promessas

Na tela do contrato, anote como foi o contato (ligação, WhatsApp, pessoalmente), o resultado e uma
observação. Quem **prometeu pagar** informa até quando. A promessa é dada como cumprida quando entra
um pagamento do contrato. Anotar contato não envia nada nem muda valores.

---

## 15. Aparelhos

Estoque com busca por modelo ou IMEI e a situação de cada um (disponível, alocado ou vendido),
cliente e custo. No cadastro, o modelo é escolhido numa lista de iPhones (11 em diante), o IMEI é
obrigatório e custo, fornecedor e data da compra são opcionais.

**Importar CSV:** colunas `modelo` e `imei` (opcionais: `custo`, `fornecedor`, `data da compra`,
`observações`). Só entram IMEIs válidos de 15 dígitos e ainda não cadastrados. Nada é gravado até
clicar em **Cadastrar**.

---

## 16. Conexões

- **WhatsApp:** conectado, desconectado ou modo simulação. **Reiniciar a conexão** resolve
  `Connection Closed` sem QR. **Gerar QR Code** quando estiver desconectado. **Desconectar e ler o
  QR de novo** é o último recurso.
- **Cora:** modo, webhook e último evento recebido.
- **Outras ferramentas:** Claude Desktop, Grupos do WhatsApp, Mensagens enviadas e
  **Tarefas automáticas** (se cada rotina rodou e qual versão está publicada).

---

## 17. Claude Desktop

Liga o Claude Desktop ao sistema para consultar e registrar por conversa. Entre em **Conexões**,
**Claude Desktop** e siga os quatro passos: criar a sua chave, baixar e abrir o instalador (Windows,
precisa de Python), fechar e abrir o Claude Desktop e colar as instruções num Projeto.

**O que ele faz:** consultar clientes, contratos, atrasos, próximas cobranças, relatórios, extrato e
tarefas automáticas; registrar, corrigir e estornar pagamentos; ajustar parcelas, perdoar juros,
adiar e desfazer acordos; cadastrar e editar clientes (com o grupo), aparelhos e contratos;
arquivar, quitar e excluir; anotar contatos e bloqueios; tratar pendências do Pix; pausar ou retomar
cobranças e enviar uma cobrança por WhatsApp.

**O que fica só nas telas:** usuários, convites, chaves do conector, conexão do WhatsApp, o primeiro
começo das cobranças automáticas.

**Segurança:**
- Antes de cada gravação, clique em **Permitir uma vez**. Nunca em **Sempre permitir**.
- Excluir cliente, contrato ou aparelho exige que o Claude informe também o nome, e não dá para
  desfazer.
- A tela lista o que o Claude gravou, com o nome de quem pediu. Quem registrou um pagamento por
  ele pode usar **Desfazer** (estorna a baixa).
- Cada chave pode ser **revogada**.

---

## 18. Financeiro e Juros (só dono)

**Financeiro:** escolha o período no calendário. Mostra o que entrou, o percentual realizado e o
atraso, comparado com o período anterior; a carteira; a evolução de previsto e recebido; quem está
devendo por faixa de atraso; quem mais pagou; formas de pagamento; agenda dos próximos dias; alertas;
Pix e extrato; aparelhos. **Baixar Excel** e **Baixar PDF** usam o período da tela.

**Juros:** juros em aberto hoje, por contrato, e juros recebidos no período escolhido.

---

## 19. Admin (só equipe técnica)

`/admin/`: usuários (perfil, senha, ativar e desativar), importação e exportação de clientes e
contratos e correções pontuais. Alterações aqui não passam pelos avisos das telas normais.

---

## 20. Automações

| Quando | O que acontece |
|---|---|
| **8h30** | gera parcelas, manda o resumo do dia para o financeiro e envia as cobranças |
| **12h30 e 16h30** | nova tentativa das cobranças que não saíram |
| **A cada poucos minutos** (se agendado) | lê o extrato da Cora e dá baixa nos Pix reconhecidos |

O resumo do dia traz quem cobrar, as promessas, quantos aparelhos bloquear e as cobranças dos
próximos 3 dias. A tela **Tarefas automáticas** mostra se cada rotina rodou.

---

## 21. Rotina do dia sugerida

1. **Sino** e **Início**: veja o que precisa de atenção.
2. **Cobrar hoje**: fale com os clientes e registre os pagamentos feitos por fora.
3. **Pix**: comprovantes, revisões manuais, não pagos e erros; confira os recebidos sem baixa.
4. **Mensagens**: reenvie o que falhou.
5. **Bloqueios**: bloqueie e libere o que for preciso.
6. Contrato com todas as parcelas pagas: **Marcar como quitado**.

---

## 22. Perguntas frequentes

**Lancei um pagamento errado.** Na tela do contrato, **Editar** (data, juros, forma) ou
**Estornar**.

**O cliente pagou só uma parte.** Registre. O saldo continua sendo cobrado na mesma parcela.

**A baixa quitou o contrato?** Não. Quitar é sempre manual.

**Um cliente não aparece em Próximas cobranças.** Faltam parcelas geradas: abra o contrato e clique
em **Gerar parcelas seguintes**.

**As mensagens não estão saindo.** Veja se as cobranças estão pausadas (Cobrar hoje), se o WhatsApp
está conectado (Conexões) e o erro na tela Mensagens.

**Como cadastro um novo usuário?** O dono usa **Convidar usuário** no menu da conta.

**Errei a senha várias vezes e travou.** Espere cerca de 1 hora ou peça à equipe técnica.
