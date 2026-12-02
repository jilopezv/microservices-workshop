FROM python:3.13-slim

ARG RELEASE_SHA=local
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LAB_DATA_DIR=/data \
    LAB_TRACE_STDOUT=1 \
    WORKSHOP_RESET_ENABLED=1 \
    LAB_RELEASE=$RELEASE_SHA

WORKDIR /app
COPY workshop_core/__init__.py workshop_core/common.py workshop_core/inventory.py ./workshop_core/
COPY microservices/__init__.py ./microservices/
COPY microservices/inventory/*.py microservices/inventory/openapi.json ./microservices/inventory/

RUN mkdir /data && chown 10001:10001 /data
USER 10001:10001
EXPOSE 8766
CMD ["python", "-m", "microservices.inventory.app", "--host", "0.0.0.0"]
