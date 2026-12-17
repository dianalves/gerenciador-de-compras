# Imagem da API do Gerenciador de Compras.
# Uma imagem é uma "foto" de um sistema de arquivos pronto para rodar: Python, bibliotecas e
# o nosso código. Cada instrução abaixo vira uma CAMADA; o Docker reaproveita (cache) as camadas
# que não mudaram, por isso a ordem importa: o que muda pouco vem primeiro.

# Base oficial e enxuta (Debian "slim" com Python 3.12): menos coisa = imagem menor e mais segura.
FROM python:3.12-slim

# Variáveis do Python: sem arquivos .pyc e com o log saindo na hora (importante em container,
# onde o log é lido por quem orquestra: docker logs, kubectl logs).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Pasta de trabalho dentro da imagem.
WORKDIR /app

# 1) Dependências primeiro. Copiamos só o pyproject.toml e um pacote "vazio" para instalar as
#    bibliotecas. Enquanto o pyproject não mudar, esta camada (a mais lenta) vem do cache,
#    mesmo que o código mude.
COPY pyproject.toml ./
RUN mkdir -p src/compras && touch src/compras/__init__.py \
    && pip install -e ".[api,ia,lmstudio]"

# 2) Agora o código, que muda o tempo todo (camadas rápidas). O -e acima instalou o pacote
#    "apontando" para /app/src, então o código copiado aqui é o que roda.
#    alembic.ini e migracoes/ vão junto: o container sabe atualizar o banco sozinho.
COPY alembic.ini ./
COPY migracoes ./migracoes
COPY src ./src

# Não rodar como root: se alguém explorar uma falha da API, não ganha poder total no container.
RUN useradd --create-home --uid 10001 compras \
    && mkdir -p /app/notas && chown -R compras /app/notas
USER compras

# Documenta a porta (quem publica de fato é o `docker run -p` ou o Service do Kubernetes).
EXPOSE 8000

# O que roda quando o container sobe. 0.0.0.0 = aceita conexões de fora do container.
# A configuração vem de variáveis de ambiente (DATABASE_URL etc.), não de um .env copiado:
# a mesma imagem serve para qualquer ambiente.
CMD ["uvicorn", "compras.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
