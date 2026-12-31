# Build from the project folder, because the benchmark results are outside backend/.
FROM python:3.13-slim

WORKDIR /nexus/backend

# The packages change rarely, so they come first: Docker reuses these steps when
# only our code has changed. This PyTorch is for processors only. The normal one
# brings several gigabytes for graphics cards, which we do not use.
RUN pip install --no-cache-dir torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ .
COPY evaluation/results /nexus/evaluation/results

# A user without special rights. The two folders are volumes, see the compose file.
RUN useradd --create-home nexus \
    && mkdir -p /nexus/storage /home/nexus/.cache/huggingface \
    && chown -R nexus /nexus/storage /home/nexus/.cache
USER nexus

EXPOSE 8000
# Update the tables, then start. "exec" lets the server receive the stop signal.
# Only one process, because each one starts an indexer.
CMD ["sh", "-c", "python -m alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
