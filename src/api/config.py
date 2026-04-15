import os
from functools import lru_cache
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class Settings(BaseModel):
    database_url: Optional[str] = Field(default=None, alias="DATABASE_URL")
    host: Optional[str] = Field(default=None, alias="HOST")
    host_scheme: str = Field(default="http", alias="HOST_SCHEME")
    host_port: Optional[str] = Field(default=None, alias="HOST_PORT")
    cors_origins: str = Field(default="", alias="CORS_ORIGINS")

    @field_validator("database_url", "host", "host_scheme", "host_port", "cors_origins")
    @classmethod
    def strip_string_values(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        return value.strip().strip('"').strip("'")

    @property
    def allowed_origins(self) -> list[str]:
        origins = {
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        }

        if self.host:
            if self.host_port:
                origins.add(f"{self.host_scheme}://{self.host}:{self.host_port}")
            origins.add(f"{self.host_scheme}://{self.host}")

        return sorted(origins)

    def require_database_url(self) -> str:
        if not self.database_url:
            raise RuntimeError(
                "DATABASE_URL is required. Set it to a PostgreSQL/TimescaleDB URL, "
                "for example postgresql+psycopg://user:password@host:5432/database."
            )
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings.model_validate(os.environ)
