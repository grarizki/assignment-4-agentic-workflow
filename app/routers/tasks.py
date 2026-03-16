from typing import Any

from fastapi import APIRouter
from app.tasks import celery_app

router = APIRouter(prefix="/status", tags=["Tasks"])


@router.get("/{task_id}")
def get_status(task_id: str) -> dict[str, Any]:
    """Poll task state: PENDING | STARTED | SUCCESS | FAILURE"""
    result = celery_app.AsyncResult(task_id)
    response: dict[str, Any] = {"task_id": task_id, "status": result.status}
    if result.status == "FAILURE":
        response["error"] = str(result.result)
    elif result.status == "SUCCESS":
        response["result"] = result.result
    return response
