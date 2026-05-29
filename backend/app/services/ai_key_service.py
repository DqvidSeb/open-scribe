"""Business logic for managing user API keys and model preferences."""
from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_catalog import validate_provider_model
from app.core.exceptions import ConflictError, NotFoundError
from app.models.api_key import ApiKey, UserAiPreference
from app.repositories.api_key_repository import ApiKeyRepository
from app.schemas.api_key import ApiKeyCreate, ApiKeyRead, ApiKeyUpdate
from app.utils.encryption import decrypt_key, encrypt_key, mask_key


class AIKeyService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = ApiKeyRepository(session)

    async def create(self, data: ApiKeyCreate) -> ApiKeyRead:
        encrypted = encrypt_key(data.key)
        api_key = await self._repo.create(
            provider=data.provider,
            alias=data.alias,
            encrypted_key=encrypted,
        )
        return self._to_read(api_key, data.key)

    async def list_all(self) -> list[ApiKeyRead]:
        keys = await self._repo.list_all()
        result = []
        for k in keys:
            plain = decrypt_key(k.encrypted_key)
            result.append(self._to_read(k, plain))
        return result

    async def get(self, key_id: uuid.UUID) -> ApiKeyRead:
        api_key = await self._repo.get_by_id(key_id)
        if not api_key:
            raise NotFoundError(f"API key {key_id} not found")
        plain = decrypt_key(api_key.encrypted_key)
        return self._to_read(api_key, plain)

    async def update(self, key_id: uuid.UUID, data: ApiKeyUpdate) -> ApiKeyRead:
        api_key = await self._repo.update(
            key_id,
            alias=data.alias,
            is_active=data.is_active,
        )
        if not api_key:
            raise NotFoundError(f"API key {key_id} not found")
        plain = decrypt_key(api_key.encrypted_key)
        return self._to_read(api_key, plain)

    async def delete(self, key_id: uuid.UUID) -> None:
        deleted = await self._repo.delete(key_id)
        if not deleted:
            raise NotFoundError(f"API key {key_id} not found")

    async def set_preference(self, key_id: uuid.UUID, model_id: str) -> ApiKeyRead:
        """
        Set the selected model for an API key.
        Validates that model_id belongs to the key's provider in the catalog.
        """
        api_key = await self._repo.get_by_id(key_id)
        if not api_key:
            raise NotFoundError(f"API key {key_id} not found")

        try:
            validate_provider_model(api_key.provider, model_id)
        except ValueError as exc:
            raise ConflictError(str(exc)) from exc

        await self._repo.set_preference(key_id, model_id)

        # re-fetch to get updated preference
        api_key = await self._repo.get_by_id(key_id)
        plain = decrypt_key(api_key.encrypted_key)  # type: ignore[union-attr]
        return self._to_read(api_key, plain)  # type: ignore[arg-type]

    async def get_active_client_config(self) -> dict[str, str]:
        """
        Return the decrypted key + model for the active preference.
        Used internally by the analysis service to instantiate AI clients.

        Returns dict with: provider, api_key, model_id, base_url
        """
        from app.core.ai_catalog import get_provider

        result = await self._repo.get_active_preference()
        if not result:
            raise NotFoundError(
                "No active API key with a model selected. "
                "Please add an API key and choose a model first."
            )
        api_key, preference = result
        provider_entry = get_provider(api_key.provider)

        return {
            "provider": api_key.provider,
            "api_key": decrypt_key(api_key.encrypted_key),
            "model_id": preference.selected_model_id,
            "base_url": provider_entry["base_url"] or "",
        }

    # ── Private ───────────────────────────────────────────────────────────────

    @staticmethod
    def _to_read(api_key: ApiKey, plain_key: str) -> ApiKeyRead:
        return ApiKeyRead(
            id=api_key.id,
            provider=api_key.provider,
            alias=api_key.alias,
            masked_key=mask_key(plain_key),
            is_active=api_key.is_active,
            created_at=api_key.created_at,
            selected_model_id=(
                api_key.preference.selected_model_id if api_key.preference else None
            ),
        )
