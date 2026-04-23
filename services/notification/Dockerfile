FROM python:3.11-slim

WORKDIR /app

COPY services/notification/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY shared ./shared
COPY services/notification ./services/notification

WORKDIR /app/services/notification

EXPOSE 8008

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8008", "--workers", "2"]
