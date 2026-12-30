FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Desarrollo instala las herramientas de prueba. La demo solo instala las dependencias de ejecución.
ARG REQUISITOS=requirements-dev.txt
COPY requirements.txt requirements-dev.txt requirements.lock ./
# requirements.lock fija las versiones exactas: el entorno no cambia solo de un día para otro.
RUN pip install -r "$REQUISITOS" -c requirements.lock

COPY . .

# Usuario sin privilegios
RUN useradd --create-home --uid 1000 rumbo
USER rumbo

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
