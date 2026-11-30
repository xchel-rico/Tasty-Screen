FROM python:3.12.16-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    RF_HOME=/tmp/roboflow HF_HUB_OFFLINE=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
COPY inference/requirements.txt /opt/inference/requirements.txt
RUN python -m pip install --no-cache-dir -r /opt/inference/requirements.txt \
    && python -m pip check
WORKDIR /workspace
