FROM python:3.11-slim

WORKDIR /app

COPY services/comment/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY shared ./shared
COPY services/comment ./services/comment

WORKDIR /app/services/comment

EXPOSE 8004

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8004", "--workers", "2"]
