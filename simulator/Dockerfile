FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir "paho-mqtt>=2.0,<3"
COPY node_model.py simulator.py ./
ENV PYTHONUNBUFFERED=1 DATA_DIR=/data
ENTRYPOINT ["python", "simulator.py"]
