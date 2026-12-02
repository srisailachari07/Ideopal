FROM python:3.12-slim

# Graphviz lets the project book draw its diagrams as pictures.
RUN apt-get update && apt-get install -y --no-install-recommends graphviz curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Student data (accounts, progress, drafts) lives in /data. Mount a persistent disk or volume there.
RUN useradd --create-home appuser && mkdir -p /data && chown -R appuser /data /app
USER appuser
ENV PMAI_DB=/data/pmai.db \
    PYTHONUNBUFFERED=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
  CMD curl -fsS http://localhost:${PORT:-8501}/_stcore/health || exit 1

# Hosts such as Render give the port in $PORT; otherwise 8501 is used.
CMD ["sh", "-c", "streamlit run app.py --server.address=0.0.0.0 --server.port=${PORT:-8501} --server.headless=true"]
