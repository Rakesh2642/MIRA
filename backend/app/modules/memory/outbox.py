import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import OutboxEvent


async def enqueue_outbox_event(
    db: AsyncSession,
    user_id: str,
    event_type: str,
    payload: dict[str, object],
    idempotency_key: str,
) -> OutboxEvent:
    """Idempotent transactional outbox record (Whitepaper Section 18.1)."""
    existing = (
        await db.execute(select(OutboxEvent).where(OutboxEvent.idempotency_key == idempotency_key))
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    evt = OutboxEvent(
        user_id=user_id,
        event_type=event_type,
        payload_json=json.dumps(payload),
        idempotency_key=idempotency_key,
        status="pending",
    )
    db.add(evt)
    await db.commit()
    await db.refresh(evt)
    return evt


async def mark_outbox_processed(
    db: AsyncSession,
    event_id: str,
    error: str | None = None,
) -> None:
    evt = (await db.execute(select(OutboxEvent).where(OutboxEvent.id == event_id))).scalar_one_or_none()
    if evt is None:
        return
    evt.attempts += 1
    if error:
        evt.last_error = error
        evt.status = "dead_letter" if evt.attempts >= 3 else "pending"
    else:
        evt.status = "processed"
        evt.processed_at = datetime.now(UTC)
    await db.commit()
