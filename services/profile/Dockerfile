FROM python:3.11-slim
WORKDIR /app
COPY services/profile/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY ../../../shared /app/shared
COPY services/profile/ .
EXPOSE 8002
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002", "--workers", "2"]
