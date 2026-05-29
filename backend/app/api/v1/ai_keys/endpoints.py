import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_catalog import CATALOG
from app.core.dependencies import get_db
from app.schemas.api_key import (
    ApiKeyCreate,
    ApiKeyList,
    ApiKeyRead,
    ApiKeyUpdate,
    CatalogResponse,
    ModelSchema,
    ProviderSchema,
    SetPreferenceRequest,
)
from app.services.ai_key_service import AIKeyService

router = APIRouter()


# ── Catalog ───────────────────────────────────────────────────────────────────

@router.get("/catalog", response_model=CatalogResponse)
async def get_catalog() -> CatalogResponse:
    """
    Return the full list of supported AI providers and their available models.

    No authentication required — used by the frontend to populate dropdowns.
    """
    providers = [
        ProviderSchema(
            id=provider_id,
            display_name=entry["display_name"],
            models=[ModelSchema(**m) for m in entry["models"]],
        )
        for provider_id, entry in CATALOG.items()
    ]
    return CatalogResponse(providers=providers)


# ── API Key CRUD ──────────────────────────────────────────────────────────────

@router.post("", response_model=ApiKeyRead, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    body: ApiKeyCreate,
    db: AsyncSession = Depends(get_db),
) -> ApiKeyRead:
    """
    Store a new API key (encrypted at rest).

    The raw key is **never** returned — only a masked version (`sk-****...xxxx`).
    """
    service = AIKeyService(db)
    return await service.create(body)


@router.get("", response_model=list[ApiKeyList])
async def list_api_keys(
    db: AsyncSession = Depends(get_db),
) -> list[ApiKeyList]:
    """List all stored API keys with masked values and their selected model."""
    service = AIKeyService(db)
    return await service.list_all()  # type: ignore[return-value]


@router.get("/{key_id}", response_model=ApiKeyRead)
async def get_api_key(
    key_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ApiKeyRead:
    """Get a single API key by ID (masked key + preference)."""
    service = AIKeyService(db)
    return await service.get(key_id)


@router.patch("/{key_id}", response_model=ApiKeyRead)
async def update_api_key(
    key_id: uuid.UUID,
    body: ApiKeyUpdate,
    db: AsyncSession = Depends(get_db),
) -> ApiKeyRead:
    """Update alias or active status of an API key."""
    service = AIKeyService(db)
    return await service.update(key_id, body)


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_key(
    key_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> None:
    """
    Permanently delete an API key and its model preference.

    The encrypted key is removed from the database — this cannot be undone.
    """
    service = AIKeyService(db)
    await service.delete(key_id)


# ── Model preference ──────────────────────────────────────────────────────────

@router.put("/{key_id}/preference", response_model=ApiKeyRead)
async def set_model_preference(
    key_id: uuid.UUID,
    body: SetPreferenceRequest,
    db: AsyncSession = Depends(get_db),
) -> ApiKeyRead:
    """
    Select which model to use for this API key.

    `model_id` must be a valid model for the key's provider
    (see `GET /api/v1/ai-keys/catalog`).
    """
    service = AIKeyService(db)
    return await service.set_preference(key_id, body.model_id)
