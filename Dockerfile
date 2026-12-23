FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

COPY server/requirements.txt ./server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt

COPY server ./server
COPY uploads ./uploads
COPY scripts/quan_an_Gia_Lam_Ha_Noi_full.json ./scripts/quan_an_Gia_Lam_Ha_Noi_full.json

EXPOSE 8001

CMD ["uvicorn", "server.app.main:app", "--host", "0.0.0.0", "--port", "8001"]
