FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LAB_DATA_DIR=/data \
    LAB_TRACE_STDOUT=1 \
    WORKSHOP_RESET_ENABLED=1

WORKDIR /app
COPY workshop_core/__init__.py workshop_core/common.py workshop_core/orders.py ./workshop_core/
COPY microservices/__init__.py ./microservices/
COPY microservices/orders/*.py microservices/orders/openapi.json ./microservices/orders/
COPY inventory-lab/lab.py ./inventory-lab/

RUN mkdir /data && chown 10001:10001 /data
USER 10001:10001
EXPOSE 8765
CMD ["python", "-m", "microservices.orders.app", "--host", "0.0.0.0", "--inventory-url", "http://inventory:8766", "--checkpoint"]
