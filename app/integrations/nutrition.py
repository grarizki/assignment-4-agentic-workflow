"""
Nutrition Client — Edamam / Nutritionix

To use real API: set EDAMAM_APP_ID and EDAMAM_APP_KEY in .env.
Mock mode is active when keys are empty.
"""

import logging

import httpx

from app import config

logger = logging.getLogger(__name__)

# Mock nutrition data (per 100g unless noted)
_MOCK_NUTRITION: dict[str, dict] = {
    "chicken breast":  {"calories": 165, "protein": 31, "fat": 3.6,  "carbs": 0,    "fiber": 0},
    "eggs":            {"calories": 155, "protein": 13, "fat": 11,   "carbs": 1.1,  "fiber": 0},
    "milk":            {"calories": 61,  "protein": 3.2,"fat": 3.3,  "carbs": 4.8,  "fiber": 0},
    "bread":           {"calories": 265, "protein": 9,  "fat": 3.2,  "carbs": 49,   "fiber": 2.7},
    "rice":            {"calories": 130, "protein": 2.7,"fat": 0.3,  "carbs": 28,   "fiber": 0.4},
    "pasta":           {"calories": 131, "protein": 5,  "fat": 1.1,  "carbs": 25,   "fiber": 1.8},
    "canned tomatoes": {"calories": 32,  "protein": 1.6,"fat": 0.2,  "carbs": 5.8,  "fiber": 1.5},
    "olive oil":       {"calories": 884, "protein": 0,  "fat": 100,  "carbs": 0,    "fiber": 0},
    "onions":          {"calories": 40,  "protein": 1.1,"fat": 0.1,  "carbs": 9.3,  "fiber": 1.7},
    "garlic":          {"calories": 149, "protein": 6.4,"fat": 0.5,  "carbs": 33,   "fiber": 2.1},
    "spinach":         {"calories": 23,  "protein": 2.9,"fat": 0.4,  "carbs": 3.6,  "fiber": 2.2},
    "broccoli":        {"calories": 34,  "protein": 2.8,"fat": 0.4,  "carbs": 7,    "fiber": 2.6},
    "carrots":         {"calories": 41,  "protein": 0.9,"fat": 0.2,  "carbs": 10,   "fiber": 2.8},
    "potatoes":        {"calories": 77,  "protein": 2,  "fat": 0.1,  "carbs": 17,   "fiber": 2.2},
    "apples":          {"calories": 52,  "protein": 0.3,"fat": 0.2,  "carbs": 14,   "fiber": 2.4},
    "bananas":         {"calories": 89,  "protein": 1.1,"fat": 0.3,  "carbs": 23,   "fiber": 2.6},
    "greek yogurt":    {"calories": 59,  "protein": 10, "fat": 0.4,  "carbs": 3.6,  "fiber": 0},
    "cheddar cheese":  {"calories": 403, "protein": 25, "fat": 33,   "carbs": 1.3,  "fiber": 0},
    "butter":          {"calories": 717, "protein": 0.9,"fat": 81,   "carbs": 0.1,  "fiber": 0},
    "tofu":            {"calories": 76,  "protein": 8,  "fat": 4.8,  "carbs": 1.9,  "fiber": 0.3},
    "lentils":         {"calories": 116, "protein": 9,  "fat": 0.4,  "carbs": 20,   "fiber": 7.9},
    "chickpeas":       {"calories": 164, "protein": 8.9,"fat": 2.6,  "carbs": 27,   "fiber": 7.6},
    "black beans":     {"calories": 132, "protein": 8.9,"fat": 0.5,  "carbs": 24,   "fiber": 8.7},
    "quinoa":          {"calories": 120, "protein": 4.4,"fat": 1.9,  "carbs": 22,   "fiber": 2.8},
    "oat milk":        {"calories": 47,  "protein": 1,  "fat": 1.5,  "carbs": 7.5,  "fiber": 0.8},
    "nutritional yeast":{"calories": 325,"protein": 50, "fat": 5.9,  "carbs": 37,   "fiber": 28},
    "tempeh":          {"calories": 195, "protein": 19, "fat": 11,   "carbs": 9.4,  "fiber": 5.1},
    "avocado":         {"calories": 160, "protein": 2,  "fat": 15,   "carbs": 9,    "fiber": 6.7},
    "bacon":           {"calories": 541, "protein": 37, "fat": 42,   "carbs": 1.4,  "fiber": 0},
    "heavy cream":     {"calories": 345, "protein": 2.1,"fat": 37,   "carbs": 2.8,  "fiber": 0},
    "almonds":         {"calories": 579, "protein": 21, "fat": 50,   "carbs": 22,   "fiber": 12.5},
    "salmon":          {"calories": 208, "protein": 20, "fat": 13,   "carbs": 0,    "fiber": 0},
}


class NutritionClient:
    """Validates nutritional data via Edamam (falls back to mock data)."""

    def validate(self, items: list[str]) -> dict[str, dict]:
        if not (config.EDAMAM_APP_ID and config.EDAMAM_APP_KEY):
            logger.warning("Edamam credentials not set — using mock nutrition data")
            return {item: _MOCK_NUTRITION.get(item, self._default_nutrition()) for item in items}

        result = {}
        with httpx.Client(timeout=config.HTTP_TIMEOUT) as client:
            for item in items:
                result[item] = self._fetch_nutrition(client, item)
        return result

    # ── Private ───────────────────────────────────────────────────────────────

    def _fetch_nutrition(self, client: httpx.Client, item: str) -> dict:
        params = {
            "app_id": config.EDAMAM_APP_ID,
            "app_key": config.EDAMAM_APP_KEY,
            "ingr": f"100g {item}",
        }
        try:
            resp = client.get(config.EDAMAM_BASE_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
            nutrients = data.get("totalNutrients", {})
            return {
                "calories": round(data.get("calories", 0), 1),
                "protein":  round(nutrients.get("PROCNT", {}).get("quantity", 0), 1),
                "fat":      round(nutrients.get("FAT",   {}).get("quantity", 0), 1),
                "carbs":    round(nutrients.get("CHOCDF",{}).get("quantity", 0), 1),
                "fiber":    round(nutrients.get("FIBTG", {}).get("quantity", 0), 1),
            }
        except Exception as exc:
            logger.warning("Nutrition fetch failed for '%s': %s", item, exc)
            return _MOCK_NUTRITION.get(item, self._default_nutrition())

    @staticmethod
    def _default_nutrition() -> dict:
        return {"calories": 100, "protein": 5, "fat": 3, "carbs": 15, "fiber": 2}
