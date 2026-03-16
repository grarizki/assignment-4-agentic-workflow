import json
import os
import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app import config

router = APIRouter(prefix="/result", tags=["Results"])

_UUID_RE = re.compile(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
)


def _validate_task_id(task_id: str) -> None:
    if not _UUID_RE.match(task_id):
        raise HTTPException(status_code=400, detail="Invalid task_id")


def _artifact_path(task_id: str, filename: str) -> str:
    artifacts_root = os.path.realpath(config.ARTIFACTS_DIR)
    path = os.path.realpath(os.path.join(artifacts_root, task_id, filename))
    if not path.startswith(artifacts_root + os.sep):
        raise HTTPException(status_code=400, detail="Invalid task_id")
    return path


def _require_file(path: str) -> None:
    if not os.path.exists(path):
        raise HTTPException(
            status_code=404,
            detail="Artifact not found. Task may still be running.",
        )


@router.get("/{task_id}/shopping-list")
def download_shopping_list(task_id: str):
    """Download the generated shopping list as PDF."""
    _validate_task_id(task_id)
    path = _artifact_path(task_id, "shopping_list.pdf")
    _require_file(path)
    return FileResponse(path, media_type="application/pdf", filename="shopping_list.pdf")


@router.get("/{task_id}/meal-plan")
def download_meal_plan(task_id: str):
    """Download the generated meal plan as an ICS calendar."""
    _validate_task_id(task_id)
    path = _artifact_path(task_id, "meal_plan.ics")
    _require_file(path)
    return FileResponse(path, media_type="text/calendar", filename="meal_plan.ics")


@router.get("/{task_id}/json")
def get_result_json(task_id: str):
    """Return the shopping list as JSON."""
    _validate_task_id(task_id)
    path = _artifact_path(task_id, "shopping_list.json")
    _require_file(path)
    try:
        with open(path) as f:
            return json.load(f)
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Could not read artifact: {exc}") from exc
