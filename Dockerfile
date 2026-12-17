FROM python:3.13.3-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUTF8=1 PYTHONHASHSEED=0 MPLBACKEND=Agg
WORKDIR /study
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates fonts-liberation \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml README.md ./
COPY src/ src/
RUN python -m pip install --no-cache-dir ".[dev]" matplotlib==3.10.3
COPY config/ config/
COPY tests/ tests/
COPY data/manifests/ data/manifests/
COPY outputs/tables/ outputs/tables/
COPY scripts/ scripts/
COPY paper/ paper/
ENTRYPOINT ["python", "scripts/executar_pacote.py"]
