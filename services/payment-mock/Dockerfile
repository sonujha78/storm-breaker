FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
USER 1000
EXPOSE 8000
CMD ["opentelemetry-instrument", "--service_name", "payment-mock", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
