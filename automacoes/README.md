# Automações com n8n

O n8n roda no Docker junto com o banco (`docker compose up -d`) e fica em
http://localhost:5678. Ele conversa com a API do projeto (`compras api`) pelo endereço
`http://host.docker.internal:8000`.

## Fluxos

| Fluxo | Gatilho | O que faz |
|---|---|---|
| `aviso-essenciais.json` | Todo dia às 8h | Consulta `GET /essenciais/alertas` e, se algum essencial acabou ou está acabando, manda a lista no Telegram |

Para importar um fluxo: no n8n, **Workflows → Import from File** e escolha o `.json`.
As credenciais (token do bot do Telegram) não ficam no arquivo: cadastre a sua no n8n.
