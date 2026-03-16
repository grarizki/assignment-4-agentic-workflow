"""
Price Scraper — SerpApi / Brandfetch

To use real API: set SERPAPI_KEY in .env.
Mock mode is active when the key is empty.
"""

import logging

import httpx

from app import config

logger = logging.getLogger(__name__)

# Realistic mock prices (USD per common unit)
_MOCK_PRICES: dict[str, float] = {
    "chicken breast": 4.99,
    "eggs": 3.49,
    "milk": 2.99,
    "bread": 2.49,
    "rice": 1.79,
    "pasta": 1.29,
    "canned tomatoes": 1.19,
    "olive oil": 5.99,
    "onions": 0.99,
    "garlic": 0.79,
    "spinach": 2.49,
    "broccoli": 1.99,
    "carrots": 1.29,
    "potatoes": 1.99,
    "apples": 3.99,
    "bananas": 0.59,
    "greek yogurt": 4.49,
    "cheddar cheese": 4.99,
    "butter": 3.99,
    "tofu": 2.99,
    "lentils": 1.99,
    "chickpeas": 1.49,
    "black beans": 1.29,
    "quinoa": 4.99,
    "oat milk": 3.99,
    "nutritional yeast": 6.99,
    "tempeh": 3.49,
    "avocado": 1.49,
    "bacon": 5.99,
    "heavy cream": 3.49,
    "almonds": 7.99,
    "salmon": 8.99,
}


class PriceScraper:
    """Fetches grocery prices via SerpApi (falls back to mock data)."""

    def get_prices(self, items: list[str]) -> dict[str, float]:
        if not config.SERPAPI_KEY:
            logger.warning("SERPAPI_KEY not set — using mock prices")
            return {item: _MOCK_PRICES.get(item, 2.99) for item in items}

        prices = {}
        with httpx.Client(timeout=config.HTTP_TIMEOUT) as client:
            for item in items:
                price = self._fetch_price(client, item)
                prices[item] = price
        return prices

    # ── Private ───────────────────────────────────────────────────────────────

    def _fetch_price(self, client: httpx.Client, item: str) -> float:
        params = {
            "engine": "google_shopping",
            "q": f"{item} grocery",
            "api_key": config.SERPAPI_KEY,
            "num": 3,
        }
        try:
            resp = client.get(config.SERPAPI_BASE_URL, params=params)
            resp.raise_for_status()
            results = resp.json().get("shopping_results", [])
            if results:
                # Average the top results
                prices = [r["price"] for r in results if "price" in r]
                numeric = [
                    float(p.replace("$", "").replace(",", "").split()[0])
                    for p in prices
                    if p
                ]
                if numeric:
                    return round(sum(numeric) / len(numeric), 2)
        except Exception as exc:
            logger.warning("Price fetch failed for '%s': %s", item, exc)

        # Fallback to mock if API call fails
        return _MOCK_PRICES.get(item, 2.99)
