from celery import Celery
from app import config

# ── Celery app ────────────────────────────────────────────────────────────────

celery_app = Celery(
    "grocery_optimizer",
    broker=config.CELERY_BROKER_URL,
    backend=config.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,           # re-queue if worker dies mid-task
    worker_prefetch_multiplier=1,  # one task at a time per worker slot
)


# ── Tasks ─────────────────────────────────────────────────────────────────────

@celery_app.task(
    bind=True,
    name="app.tasks.optimization_task",
    max_retries=2,
    default_retry_delay=5,
)
def optimization_task(self, payload: dict) -> dict:
    """
    Entry point for the optimization pipeline.

    payload = {
        "task_id": str,
        "budget": float,
        "user_profile": { diet, servings, preferences }
    }

    Returns summary dict stored in Celery result backend.
    """
    from app.engine import OptimizationEngine, OutOfBudgetError

    try:
        task_id: str = payload["task_id"]
        budget: float = payload["budget"]
        user_profile: dict = payload["user_profile"]
    except KeyError as exc:
        raise ValueError(f"Malformed task payload — missing field: {exc}") from exc

    try:
        engine = OptimizationEngine(task_id=task_id, budget=budget, user_profile=user_profile)
        result = engine.run()
        return result

    except (OutOfBudgetError, ValueError):
        # Do NOT retry budget or validation errors — surface immediately
        raise

    except Exception as exc:
        # Retry transient failures (timeouts, network errors)
        raise self.retry(exc=exc)
