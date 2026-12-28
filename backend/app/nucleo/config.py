"""Configuración del backend, leída de variables de entorno.

Las claves son las del `.env` de la raíz (ver `.env.example`). Los secretos se
guardan como `SecretStr`: si alguien imprime la configuración por error, salen
como `**********`.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator

Entorno = Literal["desarrollo", "pruebas", "produccion"]


class Config(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    entorno: Entorno = "desarrollo"
    database_url: str = Field(min_length=1)
    database_url_reportes: SecretStr | None = None
    zona_horaria: str = "America/La_Paz"
    secreto_sesion: SecretStr
    log_formato: Literal["json", "texto"] = "json"
    log_nivel: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    sesion_horas: int = Field(default=12, ge=1, le=72)

    gemini_api_key: SecretStr | None = None
    meta_app_secret: SecretStr | None = None
    meta_verify_token: SecretStr | None = None
    meta_whatsapp_token: SecretStr | None = None
    meta_whatsapp_phone_number_id: str | None = None
    meta_api_version: str = Field(default="v25.0", pattern=r"^v\d+\.\d+$")

    @field_validator("zona_horaria")
    @classmethod
    def _zona_valida(cls, valor: str) -> str:
        try:
            ZoneInfo(valor)
        except ZoneInfoNotFoundError as error:
            raise ValueError(f"zona horaria desconocida: {valor}") from error
        return valor

    @field_validator("log_nivel", mode="before")
    @classmethod
    def _nivel_en_mayusculas(cls, valor: object) -> object:
        return valor.upper() if isinstance(valor, str) else valor

    @model_validator(mode="after")
    def _exigencias_de_produccion(self) -> Config:
        if self.entorno == "produccion":
            if len(self.secreto_sesion.get_secret_value()) < 32:
                raise ValueError("en producción, SECRETO_SESION debe tener al menos 32 caracteres")
            if self.secreto_sesion.get_secret_value().startswith("cambiar"):
                raise ValueError("en producción, SECRETO_SESION no puede ser el valor de ejemplo")
        return self

    @property
    def zona(self) -> ZoneInfo:
        return ZoneInfo(self.zona_horaria)

    @property
    def es_produccion(self) -> bool:
        return self.entorno == "produccion"


# Nombre de la variable de entorno → campo de Config
_VARIABLES = {
    "ENTORNO": "entorno",
    "DATABASE_URL": "database_url",
    "DATABASE_URL_REPORTES": "database_url_reportes",
    "ZONA_HORARIA": "zona_horaria",
    "SECRETO_SESION": "secreto_sesion",
    "LOG_FORMATO": "log_formato",
    "LOG_NIVEL": "log_nivel",
    "SESION_HORAS": "sesion_horas",
    "GEMINI_API_KEY": "gemini_api_key",
    "META_APP_SECRET": "meta_app_secret",
    "META_VERIFY_TOKEN": "meta_verify_token",
    "META_WHATSAPP_TOKEN": "meta_whatsapp_token",
    "META_WHATSAPP_PHONE_NUMBER_ID": "meta_whatsapp_phone_number_id",
    "META_API_VERSION": "meta_api_version",
}


def leer_config(entorno: dict[str, str] | None = None) -> Config:
    """Arma la configuración desde un diccionario (por defecto, `os.environ`).

    Las variables vacías cuentan como no definidas, igual que en Compose con `${X:-}`.
    """
    origen = os.environ if entorno is None else entorno
    valores = {campo: origen[var] for var, campo in _VARIABLES.items() if origen.get(var, "") != ""}
    return Config(**valores)


@lru_cache
def obtener_config() -> Config:
    """Configuración de la aplicación, leída una sola vez."""
    return leer_config()
