import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Supported providers — must match keys in ai_catalog.CATALOG
PROVIDER_VALUES = ("openai", "anthropic", "groq", "gemini", "grok", "qwen")


class ApiKey(Base):
    """Stores a user's encrypted API key for a given AI provider."""

    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # future-proofed for auth: nullable until user system is implemented
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    provider: Mapped[str] = mapped_column(
        String(50), nullable=False, index=True
    )
    alias: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    encrypted_key: Mapped[str] = mapped_column(
        String(1024), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    preference: Mapped["UserAiPreference | None"] = relationship(
        "UserAiPreference", back_populates="api_key", uselist=False, cascade="all, delete-orphan"
    )


class UserAiPreference(Base):
    """
    Stores which api_key + model the user has selected as active
    for AI analysis jobs.

    One preference row per api_key — the active one is resolved
    at query time by filtering is_active on the parent ApiKey.
    """

    __tablename__ = "user_ai_preferences"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    api_key_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("api_keys.id", ondelete="CASCADE", name="fk_user_ai_preferences_api_key"),
        nullable=False,
        unique=True,   # one preference per api_key
        index=True,
    )
    selected_model_id: Mapped[str] = mapped_column(
        String(150), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    api_key: Mapped["ApiKey"] = relationship("ApiKey", back_populates="preference")
