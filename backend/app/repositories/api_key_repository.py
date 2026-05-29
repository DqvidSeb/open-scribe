import uuid
from typing import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.api_key import ApiKey, UserAiPreference


class ApiKeyRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        provider: str,
        alias: str,
        encrypted_key: str,
        user_id: uuid.UUID | None = None,
    ) -> ApiKey:
        api_key = ApiKey(
            provider=provider,
            alias=alias,
            encrypted_key=encrypted_key,
            user_id=user_id,
        )
        self._session.add(api_key)
        await self._session.flush()
        await self._session.refresh(api_key, ["preference"])
        return api_key

    async def get_by_id(self, key_id: uuid.UUID) -> ApiKey | None:
        result = await self._session.execute(
            select(ApiKey)
            .options(selectinload(ApiKey.preference))
            .where(ApiKey.id == key_id)
        )
        return result.scalar_one_or_none()

    async def list_all(self, user_id: uuid.UUID | None = None) -> Sequence[ApiKey]:
        stmt = (
            select(ApiKey)
            .options(selectinload(ApiKey.preference))
            .order_by(ApiKey.created_at.desc())
        )
        if user_id is not None:
            stmt = stmt.where(ApiKey.user_id == user_id)
        result = await self._session.execute(stmt)
        return result.scalars().all()

    async def update(
        self,
        key_id: uuid.UUID,
        alias: str | None = None,
        is_active: bool | None = None,
    ) -> ApiKey | None:
        api_key = await self.get_by_id(key_id)
        if not api_key:
            return None
        if alias is not None:
            api_key.alias = alias
        if is_active is not None:
            api_key.is_active = is_active
        await self._session.flush()
        return api_key

    async def delete(self, key_id: uuid.UUID) -> bool:
        api_key = await self.get_by_id(key_id)
        if not api_key:
            return False
        await self._session.delete(api_key)
        await self._session.flush()
        return True

    # ── Preferences ───────────────────────────────────────────────────────────

    async def set_preference(
        self, key_id: uuid.UUID, model_id: str
    ) -> UserAiPreference:
        api_key = await self.get_by_id(key_id)
        if not api_key:
            raise ValueError(f"ApiKey {key_id} not found")

        if api_key.preference:
            api_key.preference.selected_model_id = model_id
            pref = api_key.preference
        else:
            pref = UserAiPreference(api_key_id=key_id, selected_model_id=model_id)
            self._session.add(pref)

        await self._session.flush()
        return pref

    async def get_active_preference(
        self, user_id: uuid.UUID | None = None
    ) -> tuple[ApiKey, UserAiPreference] | None:
        """
        Return the active api_key + preference for a user.
        For now (no auth): returns the most recently created active key with a preference set.
        """
        result = await self._session.execute(
            select(ApiKey)
            .options(selectinload(ApiKey.preference))
            .where(ApiKey.is_active.is_(True))
            .order_by(ApiKey.created_at.desc())
        )
        for key in result.scalars():
            if key.preference:
                return key, key.preference
        return None
