# Sistema de Acompanhamento de Pagamentos de Celulares

Controle dos pagamentos de aparelhos vendidos ou alugados a prazo (parcelas semanais,
quinzenais e mensais). Uso diário do financeiro (Yslane) e do dono (Alisson): cobrança
automática por WhatsApp, Pix com conferência pelo extrato da Cora, baixa de pagamentos,
bloqueio de aparelhos, relatórios e um conector para registrar tudo pelo Claude Desktop.

Na interface o sistema se chama **CellPage**. Documentação de uso, deploy, integrações e
segurança: [`docs/`](docs/README.md). Histórico de escopo e decisões:
[`PLANO-DO-PROJETO.md`](PLANO-DO-PROJETO.md).

## O que o sistema faz

- **Clientes, contratos e aparelhos:** cadastro, importação por planilha (com fila de pendências),
  conferência antes de iniciar a cobrança, geração automática das parcelas (`Vencimento`),
  estoque de aparelhos e exclusão com confirmação.
- **Cobrança:** "Cobrar hoje", próximas cobranças, pausa geral, promessas de pagamento, contatos
  registrados e acordos (perdoar juros, inclusive de várias parcelas, ou mudar a data). Sem multa:
  no regime diário, acréscimo único por diária vencida; nos demais, juros por dia de atraso
  (padrão R$ 5,00, configurável por contrato). Alerta de bloqueio no 8º dia de atraso.
- **Pagamentos:** baixa manual (parcial, com juros à parte, ou de várias parcelas) com prévia,
  edição, estorno e histórico.
- **WhatsApp (Evolution API):** cobranças e confirmações para o número ou o grupo do cliente,
  estados de entrega, retentativas, reenvio manual e recuperação da conexão.
- **Pix e Cora:** modo `estatico` (copia e cola montado no sistema) ou `fatura` (fatura criada na
  Cora). A baixa automática vem do extrato ou do webhook; há a lista de Pix recebidos sem baixa e a
  conferência com a Cora.
- **Bloqueios:** aparelhos a bloquear e desbloquear, com registro de quem fez.
- **Análise (dono):** Financeiro (com Excel e PDF) e Juros.
- **Interface:** busca no topo com sugestões, notificações, filtros que trocam a lista sem
  recarregar, tema claro e escuro, página de Ajuda e uso no celular.
- **Usuários:** perfis financeiro e dono, convite por código e aceite dos termos.
- **Claude Desktop:** conector (MCP) que dá ao Claude acesso às funções do dia a dia (ver abaixo).

## Requisitos

- Python 3.12+ (produção usa 3.12; o CI testa 3.12 nos PRs e também 3.13 na `main`)
- SQLite no desenvolvimento; PostgreSQL em produção

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (PowerShell: .venv\Scripts\Activate.ps1)
# source .venv/bin/activate       # Linux/Mac
pip install -r requirements-dev.txt   # runtime + ferramentas de teste
copy .env.example .env            # cp .env.example .env  (Linux/Mac); depois ajuste
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Acesse `http://127.0.0.1:8000/`: a raiz abre a tela **Início** (exige login em `/entrar/`).
Para dados de demonstração: `python manage.py seed_demo`.

## Testes

```bash
pytest
```

O `pytest` roda em paralelo (`pytest-xdist`). O CI (GitHub Actions) roda em todo PR: `manage.py check`
(inclusive `--deploy`), conferência de migrações pendentes, `pytest` e varredura de segredos (gitleaks).

## Estrutura

```
config/            configuração do projeto (settings, urls, wsgi/asgi)
apps/
  usuarios/        usuário customizado (perfil: financeiro | dono), login, convites, termos e ajuda
  clientes/        cadastro de clientes, grupo do WhatsApp, busca global e importação
  aparelhos/       estoque, catálogo e bloqueios de aparelhos
  contratos/       contratos, documentos anexos, importação e pendências, seed de demonstração
  pagamentos/      parcelas, baixas, atraso/juros, cobrança, WhatsApp, Pix/Cora, rotinas
  relatorios/      Início, Financeiro e Juros, com Excel/PDF
  assistente/      conector do Claude Desktop (API por chave, ferramentas, instalador)
  arquivos.py, paginacao.py, validadores.py   utilitários compartilhados entre os apps
templates/         templates HTML (base, componentes reutilizáveis e telas de cada app)
static/            CSS, JS e imagens
docs/              uso, deploy, integrações e segurança
deploy/            entrypoint do contêiner
Dockerfile         imagem de produção (Python 3.12)
Procfile           processo web (gunicorn) e migrações no release
render.yaml        configuração antiga do Render (não está em uso)
```

## Configuração

Tudo vem de variáveis de ambiente (veja `.env.example`). As integrações têm padrões seguros:

| Variável | Padrão | Para quê |
|---|---|---|
| `WHATSAPP_PROVIDER` | `log` | `log` só cria a fila; `evolution` envia de verdade |
| `CORA_PROVIDER` | `log` | `log` não fala com a Cora; use a configuração de Stage antes da produção |
| `PIX_MODO` | `fatura` | `estatico` monta o Pix no sistema (usado em produção) |
| `PIX_CHAVE` | usa `WHATSAPP_PIX_CHAVE` | chave do Pix estático |
| `PIX_RECEBEDOR_NOME`, `PIX_RECEBEDOR_CIDADE` | valores do `settings.py` | aparecem para quem paga |
| `YSLANE_WHATSAPP_NUMERO` | vazio | destino do resumo diário |
| `SUPORTE_WHATSAPP` | vazio | botão de suporte da página Ajuda |
| `ROTINA_HEALTHCHECK_URL` | vazio | monitor externo da rotina diária |
| `EVOLUTION_*` | vazio | URL, chave, instância e token do webhook da Evolution |
| `CORA_*` | vazio | credenciais, certificado e token do webhook da Cora |

Chaves e certificados ficam só no ambiente de produção (Coolify) e nunca no repositório.
Os passos de ativação estão em `docs/integracoes/` (`WHATSAPP.md`, `CORA.md`).

## Rotinas agendadas

```bash
python manage.py rotina_diaria            # gera vencimentos, lembrete diário e cobranças
python manage.py gerar_vencimentos        # só gera as parcelas e sincroniza os status
python manage.py enviar_lembrete_diario   # só o resumo do dia
python manage.py enviar_cobrancas_clientes # envia as cobranças do dia (roda de novo mais tarde como retentativa)
python manage.py conferir_recebidos       # lê o extrato da Cora e baixa os Pix reconhecidos
python manage.py reconciliar_cora         # confere as cobranças Pix abertas na Cora e registra baixas confirmadas
```

Em produção rodam como Scheduled Tasks do Coolify (servidor em UTC); horários e comandos em
`docs/deploy/DEPLOY-VPS.md`. A tela **Tarefas automáticas** (em Conexões) mostra se cada uma rodou
e qual versão está publicada.

## Deploy

Produção roda numa VPS da **KingHost** com **Coolify**, a partir do `Dockerfile` (o `deploy/entrypoint.sh`
aplica as migrações na subida). Todo merge na `main` publica automaticamente pelo webhook do
GitHub. O guia em uso é [`docs/deploy/DEPLOY-VPS.md`](docs/deploy/DEPLOY-VPS.md). O guia do Render
([`DEPLOY.md`](docs/deploy/DEPLOY.md)) está obsoleto e fica só como referência histórica.

## Claude Desktop

Cada pessoa entra em **Conexões → Claude Desktop**, cria a chave, baixa o instalador (`.cmd`,
Windows, precisa de Python) e segue o passo a passo da tela. O instalador baixa o conector, ajusta a
configuração do Claude Desktop e testa a ligação. As instruções do Projeto saem de
`apps/assistente/conector/instrucoes.md`. A API fica em `/assistente/api/` e só aceita a chave
(guardada apenas como hash). As ferramentas estão em `apps/assistente/ferramentas.py`:

- **Consultas:** clientes, contratos, atrasos, próximas cobranças, mensagens do dia, estoque, grupos
  do WhatsApp, pagamentos, relatório do período, juros em aberto (dono), pendências do Pix,
  importações pendentes e saúde das rotinas.
- **Gravações:** pagamentos (registrar, corrigir, estornar), parcelas e acordos, clientes, aparelhos,
  contratos (inclusive arquivar, quitar e gerar parcelas), contatos, bloqueios, Pix, extrato,
  comprovantes, pausa das cobranças e envio de cobrança por WhatsApp.
- **Exclusões:** definitivas; as de cliente, contrato e aparelho exigem também o nome.
- **Fora do conector, de propósito:** usuários, convites, chaves e a conexão do WhatsApp.

O Claude Desktop pede permissão antes de cada gravação, a tela lista o que foi gravado e o conector
avisa quando ganha ferramentas novas.

## Segurança e privacidade

Os dados são de clientes e pagamentos, então há regras próprias: login com bloqueio por tentativas
(django-axes), Content-Security-Policy, trilha de auditoria das baixas (django-auditlog), segredos só
no ambiente de produção e termos aceitos por cada usuário. Detalhes em
[`SEGURANCA.md`](docs/seguranca/SEGURANCA.md) (revisão do código),
[`SEGURANCA-OPERACIONAL.md`](docs/seguranca/SEGURANCA-OPERACIONAL.md) (runbook) e
[`LGPD.md`](docs/seguranca/LGPD.md).

## Comandos úteis

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
python manage.py check
python manage.py rotina_diaria --hoje 2026-10-01 --sem-cobrancas
python manage.py pix_teste              # código Pix de R$ 0,01 para conferir chave, nome e cidade
python manage.py criar_cobranca_teste   # fatura de teste na Cora
python manage.py cancelar_pix --help    # cancela faturas Pix da Cora
```
