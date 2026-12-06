import asyncio
import os
import uuid
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./eval_memory.db")

from app.core.database import Base, engine
from app.models.core import User
from app.modules.memory.governance import (
    admit_candidate,
    correct_memory,
    extract_candidates_from_turn,
    resolve_conflict,
)
from app.modules.memory.service import MemoryService
from app.modules.tasks.service import create_task, update_task_state


async def _run_benchmark() -> int:
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

    import app.models.core  # noqa: F401

    db_path = Path("eval_memory.db")
    if db_path.exists():
        db_path.unlink()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    checks: list[tuple[str, bool, str]] = []

    async with session_factory() as db:
        u1 = User(id=str(uuid.uuid4()), email="eval-u1@mira.local", hashed_password="x")
        u2 = User(id=str(uuid.uuid4()), email="eval-u2@mira.local", hashed_password="x")
        db.add_all([u1, u2])
        await db.commit()

        # 1. Explicit non-sensitive fact auto-commits to active
        c1 = extract_candidates_from_turn("Remember that our primary stack uses PostgreSQL and pgvector", "msg-1")
        r1 = await admit_candidate(db, u1.id, c1[0])
        checks.append(("explicit_auto_commit", r1["status"] == "active", str(r1)))

        # 2. Sensitivity gate holds secret as candidate (never auto-active)
        c_secret = extract_candidates_from_turn("My API key is sk-1234567890abcdef", "msg-2")
        r_secret = await admit_candidate(db, u1.id, c_secret[0])
        checks.append(("sensitivity_secret_held", r_secret["status"] == "candidate", str(r_secret)))

        # 3. Conflict safety: contradicting DB preference raises conflict, does not silently overwrite
        c_pref1 = extract_candidates_from_turn("We use PostgreSQL for memory storage", "msg-3")
        await admit_candidate(db, u1.id, c_pref1[0])
        c_pref2 = extract_candidates_from_turn("Actually I switched to MongoDB for memory storage", "msg-4")
        r_conf = await admit_candidate(db, u1.id, c_pref2[0])
        checks.append(("conflict_surfaced", r_conf["action"] == "conflict_detected", str(r_conf)))

        # Resolve conflict cleanly
        resolved = await resolve_conflict(db, u1.id, str(r_conf["conflict_id"]), "resolved_use_new")
        checks.append(("conflict_resolved", resolved is not None and resolved.resolution_status == "resolved_use_new", str(resolved)))

        # 4. Versioned correction keeps history
        _, ver = await correct_memory(db, u1.id, str(r1["memory_id"]), "Remember that our primary stack uses PostgreSQL 16 + pgvector", "upgrade_note")
        checks.append(("version_history", ver is not None and ver.version == 2, f"v={ver.version if ver else None}"))

        # 5. Cross-user isolation (0 leakage) & Hybrid retrieval recall
        mem_svc = MemoryService(enabled=True)
        hits_u1 = await mem_svc.retrieve_relevant(db, u1.id, "PostgreSQL 16 pgvector")
        hits_u2 = await mem_svc.retrieve_relevant(db, u2.id, "PostgreSQL 16 pgvector")
        checks.append(("retrieval_recall_u1", any("PostgreSQL 16" in h.content for h in hits_u1), f"hits={len(hits_u1)}"))
        checks.append(("cross_user_zero_leakage", len(hits_u2) == 0, f"u2_hits={len(hits_u2)}"))

        # 6. Task lifecycle transition rules
        task = await create_task(db, u1.id, "Verify pgvector index", status="proposed")
        await update_task_state(db, u1.id, task.id, new_status="open")
        await update_task_state(db, u1.id, task.id, new_status="completed", completion_evidence="Verified HNSW")
        reopen_blocked = False
        try:
            await update_task_state(db, u1.id, task.id, new_status="open", explicit_reopen=False)
        except ValueError:
            reopen_blocked = True
        checks.append(("task_lifecycle_guard", reopen_blocked, "blocked invalid reopen"))

    await engine.dispose()
    if db_path.exists():
        try:
            db_path.unlink()
        except PermissionError:
            pass

    passed = sum(1 for _, ok, _ in checks if ok)
    print(f"MIRA Memory v2 Eval Suite: {passed}/{len(checks)} gates passed")
    for name, ok, detail in checks:
        if not ok:
            print(f"FAIL [{name}]: {detail}")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_run_benchmark()))
