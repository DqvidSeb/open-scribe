import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.ai_catalog import SUPPORTED_PROVIDERS, validate_provider_model
from app.models.api_key import PROVIDER_VALUES


class ApiKeyCreate(BaseModel):
    provider: str = Field(..., description=f"One of: {', '.join(sorted(SUPPORTED_PROVIDERS))}")
    alias: str = Field(..., min_length=1, max_length=100, description="Friendly name for this key")
    key: str = Field(..., min_length=8, description="The raw API key — stored encrypted")

    @field_validator("provider")
    @classmethod
    def provider_must_be_supported(cls, v: str) -> str:
        if v not in SUPPORTED_PROVIDERS:
            raise ValueError(f"Unsupported provider '{v}'. Supported: {sorted(SUPPORTED_PROVIDERS)}")
        return v


class ApiKeyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    alias: str
    masked_key: str          # never the real key
    is_active: bool
    created_at: datetime
    selected_model_id: str | None = None   # joined from preference


class ApiKeyList(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    provider: str
    alias: str
    masked_key: str
    is_active: bool
    selected_model_id: str | None = None


class ApiKeyUpdate(BaseModel):
    alias: str | None = Field(None, min_length=1, max_length=100)
    is_active: bool | None = None


class SetPreferenceRequest(BaseModel):
    """Select which model to use for this API key."""
    model_id: str = Field(..., description="Model ID as listed in the catalog for this provider")


# ── Catalog response schemas ──────────────────────────────────────────────────

class ModelSchema(BaseModel):
    id: str
    display_name: str
    context_window: int


class ProviderSchema(BaseModel):
    id: str
    display_name: str
    models: list[ModelSchema]


class CatalogResponse(BaseModel):
    providers: list[ProviderSchema]
