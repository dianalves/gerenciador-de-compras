# 🛒 Gerenciador de Compras

**Controle das compras de mercado da casa a partir do QR code da nota fiscal (NFC-e).**
Você escaneia o cupom, o app importa os itens com os valores oficiais da SEFAZ, e a partir
daí sabe para onde vai o dinheiro, compara preços entre mercados, acompanha o estoque de casa,
recebe aviso do que está acabando e pergunta sobre as compras em linguagem natural.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![React Native](https://img.shields.io/badge/React_Native-Expo-000020?logo=expo&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agente_com_ferramentas-1C3C3C)
![n8n](https://img.shields.io/badge/n8n-automação-EA4B71?logo=n8n&logoColor=white)
![Testes](https://img.shields.io/badge/testes-78_passando-2E7D32)

## 📱 Telas

| Início | Lista de compras | Preços | Estoque | Perguntar (IA) |
|---|---|---|---|---|
| ![Início](docs/imagens/Inicio.jpeg) | ![Lista](docs/imagens/Lista.jpeg) | ![Preços](docs/imagens/Precos.jpeg) | ![Estoque](docs/imagens/Estoque.jpeg) | ![Perguntar](docs/imagens/Perguntar.jpeg) |

## ✨ O que o app faz

- **Importa a nota pelo QR code**: a câmera lê o QR, a consulta oficial da SEFAZ abre dentro
  do app, o usuário resolve o captcha e a nota é capturada sozinha. Valores exatos, sem digitação.
- **Escaneia em qualquer lugar, importa em casa**: o QR lido no mercado vai para uma **fila**;
  no Wi-Fi de casa, o app consulta a SEFAZ uma nota por vez, com intervalo, para não ser bloqueado.
- **Mostra para onde vai o dinheiro**: gasto por mês e por categoria (carnes, bebidas,
  hortifrúti...), classificados automaticamente.
- **Compara preços**: reconhece o mesmo produto escrito de jeitos diferentes em mercados
  diferentes (`REFR.COCA COLA 2L` = `REFRI.COCA COLA 2LT`) e mostra onde saiu mais barato e o
  histórico de preço.
- **Controla o estoque de casa**: cada nota soma; o usuário marca o que usou ou acabou, e pode
  lançar o que já tinha antes de usar o app.
- **Avisa o que está acabando**: o usuário define os itens essenciais da casa ("compro 5 kg de
  arroz e dura um mês"); o app prevê quando cada um acaba e monta uma **lista de compras
  editável**, que se marca sozinha quando a próxima nota traz o item.
- **Responde perguntas**: "quanto gastei com carne em outubro?", "o que ficou mais caro?",
  "tem bebida em casa?" — um agente de IA que consulta os dados reais.
- **Notifica pelo Telegram**: um fluxo no **n8n** manda todo dia a lista do que está acabando.

## 🏗️ Arquitetura

```mermaid
flowchart LR
    subgraph Celular["📱 App (React Native + Expo)"]
        QR[Câmera lê o QR] --> WV[WebView da SEFAZ<br/>usuário resolve o captcha]
        Telas[Início · Lista · Preços<br/>Estoque · Perguntar]
    end

    WV -- HTML da nota --> API
    Telas <-- JSON --> API

    subgraph Mac["🖥️ Backend (Python)"]
        API[FastAPI] --> Dominio[Regras de negócio<br/>parser · produtos · estoque<br/>reposição · lista]
        Dominio --> DB[(PostgreSQL<br/>Alembic)]
        API --> Agente[Agente LangGraph<br/>9 ferramentas só leitura]
        Agente --> LLM[LM Studio local<br/>ou OpenAI]
        Agente --> Dominio
    end

    N8N[n8n] -- GET /essenciais/alertas --> API
    N8N -- mensagem --> TG[Telegram]
```

O servidor **nunca acessa a SEFAZ**: quem abre a consulta é o celular do usuário. Isso evita o
bloqueio por IP do firewall da SEFAZ e mantém o captcha com quem deve resolvê-lo.

## 💡 Decisões técnicas (e por quê)

**1. QR code + SEFAZ em vez de OCR.** A primeira versão lia a foto do cupom com modelos
multimodais. Funcionava, mas um modelo local de 8B confundia dígitos (6 × 8) e errava totais.
A consulta oficial da SEFAZ traz os valores exatos, então virou o caminho principal. A leitura
por foto continua como alternativa, com proteções: confere se a soma dos itens fecha com o
total, relê o cupom em fatias ampliadas quando não fecha, e só aceita uma correção se ela fizer
a conta fechar **exatamente** (para um erro não "compensar" outro).

**2. Provedores de IA intercambiáveis.** Claude, Gemini, OpenAI e LM Studio (modelo local) ficam
atrás do mesmo contrato (`visao/base.py`); trocar é uma linha no `.env`.

**3. Regras antes de IA.** Categorias e normalização de produtos são feitas por regras
determinísticas e testadas (palavras-chave, abreviações de cupom, tamanhos em g/ml/unidades).
Testei classificar tudo com o LLM local e ele errou o que as regras acertavam (alho em
mercearia, bala em padaria) — então o modelo só entra para o que nenhuma regra reconhece.
Nomes só *parecidos* nunca são juntados sozinhos: viram sugestões que o usuário confirma.

**4. Agente com ferramentas, não com SQL livre.** O agente (um `StateGraph` do LangGraph:
nó *pensar* ⇄ nó *ferramentas*) só enxerga os dados por 9 consultas prontas, somente leitura.
Todo número da resposta vem do banco. Guarda-corpos: recusa assuntos fora de compras, erros de
parâmetro voltam ao modelo para ele corrigir, e uma resposta que cita valor em R$ sem ter
consultado nenhuma ferramenta é bloqueada em código.

**5. Estoque como livro de movimentos.** Nada é sobrescrito: compra (+), consumo (−), "acabou",
ajuste e lançamento manual viram registros com data. O saldo é a soma — dá para auditar, e
cada correção do usuário vira dado para o aprendizado de consumo.

**6. Fila com intervalo controlado pelo servidor.** O firewall da SEFAZ bloqueia o IP quando
vê consultas pelos dados móveis ou em sequência. Ler o QR não acessa a SEFAZ, então ele pode
acontecer em qualquer lugar: a nota entra numa fila, e a API só libera a próxima consulta depois
do intervalo (responde `429` antes disso). Os horários comparados são todos gravados pelo mesmo
relógio — o banco no Docker grava em UTC, e misturar os dois travaria a fila por 3 horas.

**7. Previsão de reposição explicável.** Consumo diário = o que a casa costuma comprar ÷ quanto
dura, ajustado pelos moradores. A estimativa conta a partir da **data do cupom**, e o usuário
corrige com um toque ("ainda tenho 1 kg"), o que vira nova referência. Ao importar uma nota
com o item ainda em estoque, o app pergunta *"o anterior acabou?"* — o sinal mais valioso para
a próxima fase (aprender o ritmo real da casa).

## 🧰 Stack

| Camada | Tecnologias |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2, Typer (CLI) |
| Banco | PostgreSQL 16 (Docker), migrações com Alembic |
| IA | LangGraph, LangChain, LM Studio (Qwen3-VL 8B local), Claude / Gemini / OpenAI |
| Coleta | Parser do HTML da NFC-e (BeautifulSoup), leitura de QR (OpenCV), Playwright |
| App | React Native + Expo (SDK 58), TypeScript, expo-camera, react-native-webview |
| Automação | n8n auto-hospedado (Docker) + Telegram |
| Qualidade | pytest (78 testes), SQLite em memória para testes de API, modelo falso para o agente |

## 📂 Estrutura

```
├── src/compras/
│   ├── api/          # FastAPI: rotas de notas, compras, produtos, estoque, essenciais, lista, IA
│   ├── sefaz/        # QR code, parser do HTML da NFC-e, navegador (CLI)
│   ├── nota/         # esquema da nota, categorias por regras, leitura por foto
│   ├── visao/        # provedores de modelo multimodal (Claude, Gemini, OpenAI, LM Studio)
│   ├── produtos/     # normalização, junção de produtos, histórico e comparação de preços
│   ├── estoque/      # livro de movimentos e saldo
│   ├── reposicao/    # casa, essenciais, previsão, lista de compras, "o anterior acabou?"
│   ├── ia/           # agente LangGraph e suas ferramentas
│   ├── banco/        # modelos SQLAlchemy e migrações
│   └── cli.py        # comando `compras`
├── migracoes/        # Alembic (0001 → 0007)
├── app/              # app React Native (Expo)
├── automacoes/       # fluxos do n8n exportados
└── testes/           # pytest
```

## 🚀 Como rodar

**Pré-requisitos:** Python 3.10+, Docker (ou OrbStack), Node 20+ e o app Expo Go no celular.

```bash
# 1. Backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[lmstudio,sefaz,api,ia,dev]"
cp .env.exemplo .env              # provedor de IA, chaves, modelo local
docker compose up -d              # PostgreSQL + n8n
compras iniciar-banco             # aplica as migrações
compras api                       # http://localhost:8000/docs

# 2. App (em outro terminal)
cd app
cp .env.exemplo .env.local        # EXPO_PUBLIC_API_URL=http://IP-DO-COMPUTADOR:8000
npx expo start                    # escaneie o QR com o Expo Go

# 3. Testes
pytest
```

O n8n fica em http://localhost:5678; o fluxo de aviso está em
[`automacoes/`](automacoes/README.md) (importe o `.json` e cadastre o token do seu bot).

## 🔌 API

Documentação interativa em `/docs` (gerada pelo FastAPI).

| Área | Rotas |
|---|---|
| Notas | `POST /notas/sefaz` (HTML da consulta) · `POST /notas/foto` (alternativa) |
| Fila | `GET/POST /fila` · `POST /fila/{id}/tentativa` (429 se ainda não passou o intervalo) · `DELETE /fila/{id}` |
| Compras | `GET /compras` · `GET /compras/{id}` · `GET /compras/chave/{chave}` · `DELETE /compras/{id}` |
| Relatórios | `GET /relatorios/gastos-mensais` · `/categorias` · `/produtos` |
| Produtos | `GET /produtos` · `/produtos/{id}/precos` · `/produtos/comparar-mercados` |
| Estoque | `GET /estoque` · `POST /estoque/manual` · `/{id}/consumir` · `/{id}/acabou` · `PUT /estoque/{id}` · `POST /estoque/anterior-acabou` |
| Reposição | `GET/PUT /casa` · `GET/POST/PATCH/DELETE /essenciais` · `/essenciais/previa` · `/essenciais/previsao` · `/essenciais/alertas` · `POST /essenciais/{id}/ainda-tenho` |
| Lista | `GET/POST /lista` · `PATCH/DELETE /lista/{id}` · `POST /lista/limpar-comprados` |
| IA | `POST /perguntas` |

Uma nota só é salva se a soma dos itens fechar com o total (senão a resposta traz as
divergências e pede confirmação), e a mesma nota nunca entra duas vezes (chave de acesso única).

<details>
<summary><b>⌨️ Linha de comando (<code>compras --help</code>)</b></summary>

```bash
compras sefaz FOTO_DO_QR|LINK|PAGINA.html [--salvar]   # importa pela SEFAZ
compras importar-salvas                                # reimporta páginas já baixadas
compras ler|importar FOTO                              # leitura por foto (modelo de visão)
compras gastos | categorias ANO MES | top
compras produtos vincular|listar|sugerir --perguntar|juntar|precos|comparar
compras estoque [iniciar|usar ID QTD|acabou ID]
compras casa --adultos 2 | compras essenciais
compras recategorizar [--sem-modelo]
compras perguntar "quanto gastei com carne em outubro?" --detalhes
```
</details>

## 🧪 Testes

78 testes cobrindo o parser da SEFAZ, categorias e normalização com **descrições reais de
cupons**, migrações (inclusive um banco criado antes do Alembic), API, estoque, previsão,
lista de compras e o agente (com um modelo falso, que prova que o número da resposta vem do
banco). Vários testes nasceram de erros encontrados no uso real — cerveja classificada como
limpeza porque "CERVEJA" contém "VEJA", ovo "acabado" porque a caixa tinha 10 unidades.

## 📚 Aprendizados

- **O firewall da SEFAZ-SP** bloqueia o IP por 30–60 minutos diante de acesso que parece robô:
  disfarçar o navegador da WebView, reconsultar a mesma nota ou consultar várias notas em
  sequência dispararam o bloqueio. A WebView padrão funciona — e o app verifica na API se a
  nota já existe *antes* de abrir a SEFAZ.
- **Quando o agente errava, a culpa era da ferramenta**, não do modelo: busca que não aceitava
  hífen ("coca-cola"), estoque sem filtro por categoria ("tem bebida?"). Ver quais ferramentas
  ele chamou (`--detalhes`) resolveu todos os casos.
- **Regras simples e testadas** superaram o LLM local em tarefas de classificação; IA funciona
  melhor explicando e conversando sobre números que vêm de código determinístico.

## 🗺️ Próximos passos

- [ ] Aprender o consumo real da casa (a partir de "acabou", correções e intervalos entre compras)
- [ ] Bot do Telegram que responde (`/lista`, `/add`, perguntas ao agente) via webhooks no n8n
- [ ] API na nuvem (Render + Neon) com login (hoje o acesso de fora é por VPN, com Tailscale)
- [ ] Versão iOS
