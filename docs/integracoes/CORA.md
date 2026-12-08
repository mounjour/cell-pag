# Cobrança Pix com a Cora

O sistema tem dois modos, escolhidos por `PIX_MODO`:

| Modo | O que faz | Como a baixa acontece |
|---|---|---|
| `estatico` (usado em produção) | monta o copia e cola no próprio sistema | pela leitura do extrato |
| `fatura` (padrão do código) | cria uma fatura Pix na Cora por parcela | pelo webhook ou pela reconciliação |

## Modo estático

Cada cobrança leva um código montado em `apps/pagamentos/brcode.py` (chave, valor e referência
`CP<id da parcela>`). Nada é criado na Cora. O extrato (`GET /bank-statement/statement`, só leitura)
é lido por `apps/pagamentos/recebidos.py`, que reconhece o cliente pelo CPF de quem pagou. As regras
de baixa estão no [manual](../uso/MANUAL.md#8-pix). Motivo da escolha: a Cora cobra R$ 0,30 por
fatura cancelada via API e o juros obrigava a cancelar e recriar faturas.

Para ligar, defina no servidor `PIX_MODO=estatico`, `PIX_CHAVE` (vazio usa `WHATSAPP_PIX_CHAVE`),
`PIX_RECEBEDOR_NOME` e `PIX_RECEBEDOR_CIDADE`. Antes, rode `python manage.py pix_teste` e pague o Pix
de R$ 0,01. Agende `python manage.py conferir_recebidos` (ver
[DEPLOY-VPS](../deploy/DEPLOY-VPS.md)). No primeiro uso,
`conferir_recebidos --ignorar-antes AAAA-MM-DD` evita revisar o extrato antigo.

As credenciais mTLS abaixo valem para os dois modos.

## Modo fatura

O fluxo cria **uma fatura Cora por parcela, só com Pix**
(`payment_forms: ["PIX"]`), envia o copia e cola pelo WhatsApp, consulta o
estado da fatura e registra a baixa automática somente depois que a API
autenticada da Cora confirma o pagamento. Boleto e cartão não são emitidos por
aqui — decisão do projeto (as cobranças são feitas em Pix).

O modelo local chama-se `CobrancaCora` (renomeado de `CobrancaPix`) por ser o
registro da integração com a Cora.

## Modo seguro

O padrão é:

```env
CORA_PROVIDER=log
```

Nesse modo são criados registros locais com estado "Aguardando geração", sem
chamar a Cora e sem movimentar dinheiro. Para ativar a integração, solicite no
aplicativo ou Cora Web as credenciais de Integração Direta do ambiente Stage.

## Configuração de Stage

Guarde o certificado e a chave fora do repositório e preencha o `.env`:

```env
CORA_PROVIDER=cora
CORA_CLIENT_ID=
CORA_CERT_PATH=C:\caminho-seguro\certificate.pem
CORA_KEY_PATH=C:\caminho-seguro\private-key.key
CORA_TOKEN_URL=https://matls-clients.api.stage.cora.com.br/token
CORA_API_BASE_URL=https://matls-clients.api.stage.cora.com.br
```

Nunca envie o certificado, a chave privada ou o `.env` ao GitHub.

## Configuração de Produção

O `client-id` é o mesmo nos dois ambientes — só o certificado/chave e as URLs
mudam. Guarde os arquivos de cada ambiente em subpastas separadas para não
misturar (`secrets/cora/stage/` e `secrets/cora/producao/` neste projeto):

```env
CORA_PROVIDER=cora
CORA_CLIENT_ID=int-xxxxxxxxxxxxxxxxxxxx  # veja o valor real em secrets/cora/LEIA-ME.txt (não versionado)
CORA_CERT_PATH=C:\...\secrets\cora\producao\certificate.pem
CORA_KEY_PATH=C:\...\secrets\cora\producao\private-key.key
CORA_TOKEN_URL=https://matls-clients.api.cora.com.br/token
CORA_API_BASE_URL=https://matls-clients.api.cora.com.br
```

Credencial de produção emitida em 15/09/2026, vence em 15/09/2027 — pedir uma
nova antes disso (Conta > Integrações via APIs > Integração Direta).

### Validação feita em 15/09/2026

- Autenticação mTLS + client-id: OK (token obtido).
- `customer.email` **não é obrigatório** — o payload sem esse campo foi aceito
  normalmente (a doc da Cora é inconsistente nesse ponto: a tabela descreve
  como opcional, mas o schema OpenAPI lista como obrigatório; na prática a API
  aceitou sem o campo).
- Fatura de teste criada com sucesso em produção: `inv_JMhPWZRARZeeR1HyRidqew`,
  R$5,00, CPF de teste genérico (`111.444.777-35`), **não paga de propósito**
  (só validação de criação). Vai expirar sozinha após o vencimento.
- Conta de produção já tinha chave Pix cadastrada — não houve o erro
  `REC-0030` (Bank slip not registered in CIP) que apareceu no Stage por falta
  de chave Pix na conta de teste.

## Rotina

Depois de gerar os vencimentos, execute:

```bash
python manage.py gerar_vencimentos
python manage.py enviar_cobrancas_clientes
```

O segundo comando primeiro reconcilia cobranças conhecidas, depois cria o Pix
que falta e prepara/envia a mensagem do dia. Uma chamada adicional pode rodar
periodicamente:

```bash
python manage.py reconciliar_cora
```

## Webhook

Cadastre na Cora:

```text
https://SEU-DOMINIO/pagamentos/webhooks/cora/?token=<CORA_WEBHOOK_TOKEN>
```

Recursos: `invoice`; gatilhos: `paid`, `overdue` e `canceled`.

O webhook exige o token, só aceita faturas que já existem no sistema e não confia no conteúdo do
evento: ele dispara uma consulta autenticada (mTLS) à Cora e só então dá a baixa, na hora. Se a
consulta falhar, a reconciliação cobre depois.

## Regras aplicadas

- Uma cobrança Pix por parcela, protegida por UUID de idempotência.
- O valor do QR é **parcela + juros de atraso**: o cliente não tem a opção de
  pagar só a parcela. Com mais de uma parcela vencida, o QR cobre todas elas mais
  os juros de cada uma. Quando o total muda, a rotina diária troca o QR (cancela o
  antigo e cria um novo).
- Na baixa automática (`PAID`), o principal abate a parcela e o juros fica em
  `Pagamento.juros_pago` (a parte do juros é guardada em `CobrancaCora.juros`). Se
  o cliente pagar o QR do dia anterior antes de a rotina refazê-lo, a baixa é
  aceita: a conferência compara só o principal, que não muda com os dias.
- Se uma cobrança atrasada precisar ser criada após o vencimento, a API recebe
  o dia atual porque a Cora não aceita uma nova fatura com data passada. A data
  original da parcela permanece registrada no sistema.
- `PAID` cria uma baixa automática com usuário vazio e observação contendo o ID
  Cora; pagamentos já lançados manualmente não são duplicados.
- A tela `/pagamentos/pix/` mostra pagos, aguardando, não pagos e erros.

Documentação oficial:

- https://developers.cora.com.br/docs/client-credentials-int-direta
- https://developers.cora.com.br/reference/qr-code-pix-v2
- https://developers.cora.com.br/reference/consultar-detalhes-de-um-boleto-v2
- https://developers.cora.com.br/reference/exemplo-de-post-da-notifica%C3%A7%C3%A3o
