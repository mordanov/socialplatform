FROM python:3.11-slim

WORKDIR /app

COPY services/search/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY shared ./shared
COPY services/search ./services/search

WORKDIR /app/services/search

EXPOSE 8007

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8007", "--workers", "2"]
