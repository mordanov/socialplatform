FROM python:3.11-slim

WORKDIR /app

COPY services/content/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY shared ./shared
COPY services/content ./services/content

WORKDIR /app/services/content

EXPOSE 8003

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003", "--workers", "2"]
