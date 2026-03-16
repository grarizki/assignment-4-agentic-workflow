"""
Optimization Engine

Orchestrates the pipeline:
  1. LLM agent → agentic loop: calls get_grocery_prices and get_nutrition_data
                 tools itself, then returns a validated meal plan
  2. Budget guard → final post-check using prices the agent already fetched
  3. Outputs     → produce PDF shopping list + ICS calendar

The LLM is the orchestrator. It decides which items to price-check and which
nutritional data to fetch, iterates until satisfied, then returns the plan.
"""

import os
import logging

from app import config
from app.integrations.llm import LLMPlanner
from app.integrations.scraper import PriceScraper
from app.outputs.pdf_gen import generate_pdf_and_json
from app.outputs.calendar import generate_ics

logger = logging.getLogger(__name__)


class OutOfBudgetError(Exception):
    """Raised when the optimized plan exceeds the user's budget."""


class OptimizationEngine:
    def __init__(self, task_id: str, budget: float, user_profile: dict):
        self.task_id = task_id
        self.budget = budget
        self.user_profile = user_profile
        self.artifact_dir = os.path.join(config.ARTIFACTS_DIR, task_id)
        os.makedirs(self.artifact_dir, exist_ok=True)

    def run(self) -> dict:
        logger.info("[%s] Starting agentic optimization (budget=%.2f)", self.task_id, self.budget)

        # ── Step 1: Run LLM agent (tool-calling loop) ─────────────────────────
        # The agent calls get_grocery_prices and get_nutrition_data itself,
        # reasons over the results, and returns a validated meal plan.
        planner = LLMPlanner()
        meal_plan = planner.plan_meals(
            budget=self.budget,
            user_profile=self.user_profile,
        )
        logger.info("[%s] Agent produced meal plan", self.task_id)

        # ── Step 2: Budget guard ──────────────────────────────────────────────
        # Re-fetch prices for the exact ingredients the agent chose so the
        # guard uses real prices rather than trusting the agent's cost estimate.
        all_ingredient_names = list({
            item["name"]
            for day in meal_plan.get("days", [])
            for meal in day.get("meals", [])
            for item in meal.get("ingredients", [])
        })
        prices = PriceScraper().get_prices(all_ingredient_names)

        total_cost = sum(
            prices.get(item["name"], 0) * item.get("quantity", 1)
            for day in meal_plan.get("days", [])
            for meal in day.get("meals", [])
            for item in meal.get("ingredients", [])
        )
        if total_cost > self.budget:
            raise OutOfBudgetError(
                f"Plan cost ${total_cost:.2f} exceeds budget ${self.budget:.2f}"
            )
        logger.info("[%s] Budget check passed (cost=%.2f)", self.task_id, total_cost)

        # ── Step 3: Generate artifacts ────────────────────────────────────────
        pdf_path, json_path = generate_pdf_and_json(
            meal_plan=meal_plan,
            prices=prices,
            artifact_dir=self.artifact_dir,
        )
        ics_path = generate_ics(
            meal_plan=meal_plan,
            artifact_dir=self.artifact_dir,
        )
        logger.info("[%s] Artifacts written: PDF, JSON, ICS", self.task_id)

        return {
            "task_id": self.task_id,
            "total_cost": round(total_cost, 2),
            "budget": self.budget,
            "artifacts": {
                "shopping_list_pdf": pdf_path,
                "shopping_list_json": json_path,
                "meal_plan_ics": ics_path,
            },
        }
