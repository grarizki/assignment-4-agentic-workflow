import uuid

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.tasks import optimization_task

router = APIRouter(prefix="/optimize-grocery", tags=["Optimize"])


class UserProfile(BaseModel):
    diet: str = "omnivore"        # vegetarian, vegan, keto, omnivore
    servings: int = 2
    preferences: list[str] = []  # e.g. ["no-nuts", "low-sodium"]


class OptimizeRequest(BaseModel):
    budget: float = Field(..., gt=0, description="Weekly grocery budget in USD")
    user_profile: UserProfile = Field(default_factory=UserProfile)


class TaskResponse(BaseModel):
    task_id: str
    status: str


@router.post("", response_model=TaskResponse, status_code=202)
def optimize_grocery(request: OptimizeRequest):
    """Enqueue an optimization task and immediately return a task_id."""
    task_id = str(uuid.uuid4())
    payload = {
        "task_id": task_id,
        "budget": request.budget,
        "user_profile": request.user_profile.model_dump(),
    }
    optimization_task.apply_async(args=[payload], task_id=task_id)
    return TaskResponse(task_id=task_id, status="queued")
