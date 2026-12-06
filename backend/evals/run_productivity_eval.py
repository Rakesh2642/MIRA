import asyncio
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./eval_productivity.db")

from app.core.database import Base, engine
from app.models.core import User
from app.modules.integrations.google_mcp import parse_ics_events
from app.modules.productivity.capture import create_note, list_notes, process_capture
from app.modules.productivity.planner import (
    build_daily_report,
    generate_daily_plan,
    toggle_block_lock,
)


async def _run_eval() -> int:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    import app.models.core  # noqa: F401

    db_path = Path("eval_productivity.db")
    if db_path.exists():
        db_path.unlink()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    checks: list[tuple[str, bool, str]] = []

    async with session_factory() as db:
        u = User(id=str(uuid.uuid4()), email="eval-prod@mira.local", hashed_password="x")
        db.add(u)
        await db.commit()

        # 1. Multi-item capture & scope separation (Section 3.1)
        cap = await process_capture(
            db,
            u.id,
            "Tomorrow finish the client report, call the clinic, and buy groceries. Groceries are personal.",
        )
        scopes = {t.title.lower(): t.scope for t in cap["created_tasks"]}  # type: ignore[attr-defined]
        checks.append(
            (
                "multi_item_capture_scopes",
                any("client report" in k and v == "WORK" for k, v in scopes.items())
                and any("groceries" in k and v == "PERSONAL" for k, v in scopes.items())
                and any("clinic" in k and v == "UNCLASSIFIED" for k, v in scopes.items()),
                str(scopes),
            )
        )

        # 2. Cross-scope leakage guard on notes & daily report (Section 18)
        await create_note(db, u.id, "Personal medical doctor note", scope="PERSONAL")
        await create_note(db, u.id, "Q4 architecture sprint note", scope="WORK")
        work_notes = await list_notes(db, u.id, scope="WORK")
        checks.append(
            (
                "zero_personal_leakage_in_work_notes",
                all(n.scope in {"WORK", "SHARED"} for n in work_notes) and len(work_notes) == 1,
                f"work_notes={len(work_notes)}",
            )
        )
        work_report = await build_daily_report(db, u.id, scope="WORK")
        checks.append(
            (
                "zero_personal_leakage_in_work_report",
                not any("groceries" in str(t).lower() for t in work_report["open_titles"]),  # type: ignore[attr-defined]
                str(work_report["open_titles"]),
            )
        )

        # 3. Planner non-overlap & locked block preservation (Section 6.3 & 6.4)
        p1 = await generate_daily_plan(db, u.id, plan_date="2026-12-07")
        no_overlap = True
        blocks_sorted = sorted(p1.blocks, key=lambda b: b.start_at)
        for i in range(len(blocks_sorted) - 1):
            if blocks_sorted[i].end_at > blocks_sorted[i + 1].start_at:
                no_overlap = False
        checks.append(("planner_no_overlaps", no_overlap and len(p1.blocks) >= 2, f"blocks={len(p1.blocks)}"))

        first_block = blocks_sorted[0]
        await toggle_block_lock(db, u.id, first_block.id, locked=True)
        orig_start = first_block.start_at
        p2 = await generate_daily_plan(db, u.id, plan_date="2026-12-07")
        preserved = any(
            b.locked and b.task_id == first_block.task_id and b.start_at == orig_start
            for b in p2.blocks
        )
        checks.append(("planner_preserves_locked_block", preserved, f"v={p2.version}"))

        # 4. RFC 5545 ICS parser check
        ics_sample = (
            "BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Team Standup\n"
            f"DTSTART:{datetime.now(UTC).strftime('%Y%m%dT093000Z')}\n"
            f"DTEND:{datetime.now(UTC).strftime('%Y%m%dT100000Z')}\nEND:VEVENT\nEND:VCALENDAR"
        )
        parsed_ics = parse_ics_events(ics_sample)
        checks.append(("ics_parser", len(parsed_ics) == 1 and parsed_ics[0]["summary"] == "Team Standup", str(parsed_ics)))

    await engine.dispose()
    if db_path.exists():
        try:
            db_path.unlink()
        except PermissionError:
            pass

    passed = sum(1 for _, ok, _ in checks if ok)
    print(f"MIRA Productivity & MCP Eval Suite: {passed}/{len(checks)} gates passed")
    for name, ok, detail in checks:
        if not ok:
            print(f"FAIL [{name}]: {detail}")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_run_eval()))
