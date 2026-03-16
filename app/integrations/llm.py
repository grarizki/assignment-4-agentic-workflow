"""
LLM Agent — OpenRouter API (agentic tool-calling loop)

The LLM acts as an orchestrator: it decides which tools to call (price lookup,
nutrition lookup), iterates based on results, and produces the final meal plan.

Tool-calling loop pattern:
  1. Send system prompt + user goal + tool definitions
  2. If the model returns tool_calls → execute each, append results, go to 1
  3. If no tool_calls → parse final JSON meal plan and validate schema

Mock mode is active when OPENROUTER_API_KEY is empty.
"""

import json
import logging
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from app import config
from app.integrations.scraper import PriceScraper
from app.integrations.nutrition import NutritionClient

logger = logging.getLogger(__name__)

# ── Tool definitions (passed to the LLM) ──────────────────────────────────────

_TOOLS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "get_grocery_prices",
            "description": (
                "Look up current grocery prices for a list of items. "
                "Returns a dict mapping item name to price in USD."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of grocery item names to price-check.",
                    }
                },
                "required": ["items"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_nutrition_data",
            "description": (
                "Fetch nutritional information (calories, protein, fat, carbs, fiber) "
                "for a list of grocery items. Returns a dict mapping item name to "
                "nutrition facts per 100g."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of grocery item names to look up.",
                    }
                },
                "required": ["items"],
            },
        },
    },
]

# ── Output schema (Pydantic validation) ───────────────────────────────────────

class Ingredient(BaseModel):
    name: str
    quantity: float
    unit: str

class Meal(BaseModel):
    name: str
    description: str
    ingredients: list[Ingredient]

class Day(BaseModel):
    day: str
    meals: list[Meal]

class MealPlan(BaseModel):
    days: list[Day]

# ── Mock fallback ─────────────────────────────────────────────────────────────

_MOCK_MEAL_PLAN = {
    "days": [
        {
            "day": "Monday",
            "meals": [
                {
                    "name": "Breakfast",
                    "description": "Greek yogurt with banana",
                    "ingredients": [
                        {"name": "greek yogurt", "quantity": 1, "unit": "cup"},
                        {"name": "bananas", "quantity": 1, "unit": "piece"},
                    ],
                },
                {
                    "name": "Lunch",
                    "description": "Chicken & rice bowl",
                    "ingredients": [
                        {"name": "chicken breast", "quantity": 0.5, "unit": "lb"},
                        {"name": "rice", "quantity": 1, "unit": "cup"},
                        {"name": "broccoli", "quantity": 1, "unit": "cup"},
                    ],
                },
                {
                    "name": "Dinner",
                    "description": "Pasta with tomato sauce",
                    "ingredients": [
                        {"name": "pasta", "quantity": 2, "unit": "oz"},
                        {"name": "canned tomatoes", "quantity": 1, "unit": "can"},
                        {"name": "garlic", "quantity": 2, "unit": "cloves"},
                        {"name": "olive oil", "quantity": 1, "unit": "tbsp"},
                    ],
                },
            ],
        },
        {
            "day": "Tuesday",
            "meals": [
                {
                    "name": "Breakfast",
                    "description": "Scrambled eggs on toast",
                    "ingredients": [
                        {"name": "eggs", "quantity": 2, "unit": "piece"},
                        {"name": "bread", "quantity": 2, "unit": "slice"},
                        {"name": "butter", "quantity": 1, "unit": "tsp"},
                    ],
                },
                {
                    "name": "Lunch",
                    "description": "Lentil soup",
                    "ingredients": [
                        {"name": "lentils", "quantity": 0.5, "unit": "cup"},
                        {"name": "carrots", "quantity": 1, "unit": "piece"},
                        {"name": "onions", "quantity": 0.5, "unit": "piece"},
                    ],
                },
                {
                    "name": "Dinner",
                    "description": "Stir-fried vegetables with rice",
                    "ingredients": [
                        {"name": "spinach", "quantity": 2, "unit": "cup"},
                        {"name": "broccoli", "quantity": 1, "unit": "cup"},
                        {"name": "rice", "quantity": 1, "unit": "cup"},
                        {"name": "olive oil", "quantity": 1, "unit": "tbsp"},
                    ],
                },
            ],
        },
    ]
}


# ── Tool executor ─────────────────────────────────────────────────────────────

def _execute_tool(name: str, arguments: dict) -> Any:
    """Execute a tool call made by the LLM and return the result."""
    if name == "get_grocery_prices":
        items = arguments.get("items", [])
        prices = PriceScraper().get_prices(items)
        logger.info("Tool get_grocery_prices called for %d items", len(items))
        return prices
    elif name == "get_nutrition_data":
        items = arguments.get("items", [])
        nutrition = NutritionClient().validate(items)
        logger.info("Tool get_nutrition_data called for %d items", len(items))
        return nutrition
    else:
        raise ValueError(f"Unknown tool: {name!r}")


# ── LLM Planner ───────────────────────────────────────────────────────────────

class LLMPlanner:
    """
    Agentic meal planner.

    The LLM drives the loop: it calls get_grocery_prices and get_nutrition_data
    as needed, then returns a validated JSON meal plan.
    """

    MAX_ITERATIONS = 10  # safety cap on the tool-calling loop

    def plan_meals(
        self,
        budget: float,
        user_profile: dict,
    ) -> dict:
        if not config.OPENROUTER_API_KEY:
            logger.warning("OPENROUTER_API_KEY not set — using mock meal plan")
            return self._scale_mock_to_budget(budget)

        messages = self._build_initial_messages(budget, user_profile)
        return self._run_agent_loop(messages)

    # ── Private ───────────────────────────────────────────────────────────────

    def _scale_mock_to_budget(self, budget: float) -> dict:
        """Scale mock meal plan quantities so total cost fits within budget."""
        import copy
        from app.integrations.scraper import PriceScraper

        plan = copy.deepcopy(_MOCK_MEAL_PLAN)
        prices = PriceScraper().get_prices([
            item["name"]
            for day in plan["days"]
            for meal in day["meals"]
            for item in meal["ingredients"]
        ])

        total = sum(
            prices.get(item["name"], 2.99) * item["quantity"]
            for day in plan["days"]
            for meal in day["meals"]
            for item in meal["ingredients"]
        )

        if total > budget:
            scale = budget / total
            for day in plan["days"]:
                for meal in day["meals"]:
                    for item in meal["ingredients"]:
                        item["quantity"] = round(item["quantity"] * scale, 2)

        return plan

    def _build_initial_messages(self, budget: float, user_profile: dict) -> list[dict]:
        diet = user_profile.get("diet", "omnivore")
        servings = user_profile.get("servings", 2)
        prefs = ", ".join(user_profile.get("preferences", [])) or "none"

        system = (
            "You are a professional nutritionist and meal planner. "
            "Your goal is to create a 7-day meal plan (breakfast, lunch, dinner) "
            "that fits within the user's budget and dietary requirements.\n\n"
            f"STRICT BUDGET CONSTRAINT: The total cost of ALL ingredients across ALL 7 days "
            f"MUST NOT exceed ${budget:.2f}. This is a hard limit — do NOT return a plan that exceeds it.\n\n"
            "Use the available tools to:\n"
            "1. Call get_grocery_prices with your planned ingredients to check costs\n"
            "2. Sum up the total cost. If it exceeds the budget, reduce quantities or swap for cheaper ingredients and re-check prices\n"
            "3. Call get_nutrition_data to verify the nutritional balance of your plan\n"
            "4. Only return the final plan when total_cost <= budget\n\n"
            "When you are satisfied the plan is nutritionally balanced and within budget, "
            "respond with ONLY a JSON object (no markdown) matching this exact schema:\n"
            '{"days": [{"day": "Monday", "meals": [{"name": "Breakfast", '
            '"description": "...", "ingredients": [{"name": "...", "quantity": 1, "unit": "cup"}]}]}]}'
        )

        user = (
            f"Create a 7-day meal plan for {servings} people.\n"
            f"Weekly grocery budget: ${budget:.2f} — total ingredient cost MUST stay at or below this amount.\n"
            f"Diet type: {diet}\n"
            f"Special preferences: {prefs}\n\n"
            "Start by checking prices for the ingredients you plan to use. "
            "Sum the costs — if over budget, adjust and re-check. "
            "Then verify nutrition, then return the final meal plan JSON."
        )

        return [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]

    def _run_agent_loop(self, messages: list[dict]) -> dict:
        headers = {
            "Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": config.APP_URL,
        }

        with httpx.Client(timeout=config.HTTP_TIMEOUT) as client:
            for iteration in range(self.MAX_ITERATIONS):
                body = {
                    "model": config.OPENROUTER_MODEL,
                    "messages": messages,
                    "tools": _TOOLS,
                    "tool_choice": "auto",
                }

                resp = client.post(
                    f"{config.OPENROUTER_BASE_URL}/chat/completions",
                    headers=headers,
                    json=body,
                )
                resp.raise_for_status()

                choices = resp.json().get("choices", [])
                if not choices:
                    raise RuntimeError("OpenRouter returned empty choices — possible content policy rejection")
                response_message = choices[0]["message"]
                messages.append(response_message)

                tool_calls = response_message.get("tool_calls")
                if not tool_calls:
                    # No tool calls → LLM is done, parse final answer
                    content = response_message.get("content", "")
                    logger.info("Agent finished after %d iteration(s)", iteration + 1)
                    return self._parse_and_validate(content)

                # Execute each tool call and append results
                for tool_call in tool_calls:
                    tool_name = tool_call["function"]["name"]
                    try:
                        arguments = json.loads(tool_call["function"]["arguments"])
                        result = _execute_tool(tool_name, arguments)
                    except Exception as exc:
                        logger.warning("Tool %r failed: %s", tool_name, exc)
                        result = {"error": str(exc)}

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call["id"],
                        "content": json.dumps(result),
                    })

        raise RuntimeError(
            f"Agent did not produce a final answer within {self.MAX_ITERATIONS} iterations"
        )

    def _parse_and_validate(self, content: str) -> dict:
        """Parse LLM output as JSON and validate against the MealPlan schema."""
        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(f"LLM returned non-JSON content: {exc}") from exc

        try:
            MealPlan.model_validate(data)
        except ValidationError as exc:
            raise ValueError(f"LLM meal plan failed schema validation: {exc}") from exc

        return data
