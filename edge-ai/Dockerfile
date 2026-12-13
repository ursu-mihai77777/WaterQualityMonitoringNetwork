FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY baseline.py edge_model.py detector.py service.py replay.py ./
ENV PYTHONUNBUFFERED=1 MODEL_DIR=/model
ENTRYPOINT ["python", "service.py"]
