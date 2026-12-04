from __future__ import annotations

import argparse
from pathlib import Path
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select

from app.core.config import get_settings
from app.core.db import SessionLocal, get_engine
from app.core.security import sanitize_text
from app.models import Customer, Device, EvaluationRun, Issue, SupportTicket
from app.schemas.evaluations import EvaluationRunCreateRequest
from app.scripts.seed import DEFAULT_SEED, reset_and_seed_database
from app.services.evaluation_service import EvaluationService


def run_alembic_migrations() -> None:
    backend_dir = Path(__file__).resolve().parents[2]
    alembic_ini = backend_dir / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    command.upgrade(cfg, "head")


def init_demo_environment(
    seed: int = DEFAULT_SEED,
    skip_migrations: bool = False,
    skip_baseline_eval: bool = False,
) -> dict[str, object]:
    settings = get_settings()
    safe_db_url = sanitize_text(settings.normalized_database_url)
    print(f"[ProofDesk Init] Database target: {safe_db_url}")

    if not skip_migrations:
        print("[ProofDesk Init] Step 1/3: Running Alembic migrations -> head ...")
        run_alembic_migrations()
    else:
        print("[ProofDesk Init] Step 1/3: Skipping Alembic migrations (--skip-migrations)")

    engine = get_engine(settings.normalized_database_url)
    SessionMaker = SessionLocal
    SessionMaker.configure(bind=engine)

    with SessionMaker() as db:
        print(f"[ProofDesk Init] Step 2/3: Resetting and seeding deterministic data (SEED={seed}) ...")
        seed_counts = reset_and_seed_database(db, seed=seed)

        eval_summary: dict[str, object] | None = None
        if not skip_baseline_eval:
            print("[ProofDesk Init] Step 3/3: Running deterministic Mock Golden Set baseline (20 cases) ...")
            eval_run = EvaluationService.run_golden_set(
                db,
                req=EvaluationRunCreateRequest(mode="mock", prompt_version="v1.0.0"),
                actor_role="reviewer",
            )
            eval_summary = {
                "eval_run_id": eval_run.id,
                "auto_pass_count": eval_run.auto_pass_count,
                "total_cases": eval_run.total_cases,
                "release_gate_status": eval_run.release_gate_status,
            }
        else:
            print("[ProofDesk Init] Step 3/3: Skipping baseline evaluation (--skip-baseline-eval)")

        verified = {
            "customers": int(db.execute(select(func.count(Customer.id))).scalar_one()),
            "devices": int(db.execute(select(func.count(Device.id))).scalar_one()),
            "tickets": int(db.execute(select(func.count(SupportTicket.id))).scalar_one()),
            "issues": int(db.execute(select(func.count(Issue.id))).scalar_one()),
            "evaluation_runs": int(db.execute(select(func.count(EvaluationRun.id))).scalar_one()),
        }

    result = {
        "seed": seed,
        "seed_counts": seed_counts,
        "verified_db_counts": verified,
        "baseline_evaluation": eval_summary,
    }
    print(f"[ProofDesk Init] Completed successfully: {result}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="One-click ProofDesk demo initializer (Alembic migrate + deterministic seed + Mock baseline eval)"
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--skip-migrations", action="store_true")
    parser.add_argument("--skip-baseline-eval", action="store_true")
    args = parser.parse_args()
    init_demo_environment(
        seed=args.seed,
        skip_migrations=args.skip_migrations,
        skip_baseline_eval=args.skip_baseline_eval,
    )


if __name__ == "__main__":
    main()
