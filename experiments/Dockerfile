FROM python:3.12-slim
WORKDIR /repo
RUN pip install --no-cache-dir "numpy>=1.26" "pandas>=2.2" "matplotlib>=3.8" "paho-mqtt>=2.0,<3" ai-edge-litert
ENV PYTHONUNBUFFERED=1 MPLBACKEND=Agg
