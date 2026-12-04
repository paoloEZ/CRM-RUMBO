FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Imagen de desarrollo: incluye las herramientas de pruebas. La de producción llega en T-27.
COPY requirements.txt requirements-dev.txt requirements.lock ./
# requirements.lock fija las versiones exactas: el entorno no cambia solo de un día para otro.
RUN pip install -r requirements-dev.txt -c requirements.lock

COPY . .

# Usuario sin privilegios
RUN useradd --create-home --uid 1000 rumbo
USER rumbo

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
