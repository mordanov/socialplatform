FROM python:3.11-slim

WORKDIR /app

COPY services/like/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY shared ./shared
COPY services/like ./services/like

WORKDIR /app/services/like

EXPOSE 8005

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005", "--workers", "2"]
