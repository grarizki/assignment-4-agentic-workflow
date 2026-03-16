import os
from dotenv import load_dotenv

load_dotenv()

# Redis / Celery
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL

# OpenRouter (LLM)
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
APP_URL = os.getenv("APP_URL", "http://localhost:8000")

# SerpApi (price scraping)
SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
SERPAPI_BASE_URL = "https://serpapi.com/search"

# Edamam (nutrition)
EDAMAM_APP_ID = os.getenv("EDAMAM_APP_ID", "")
EDAMAM_APP_KEY = os.getenv("EDAMAM_APP_KEY", "")
EDAMAM_BASE_URL = "https://api.edamam.com/api/nutrition-data"

# Artifacts
ARTIFACTS_DIR = os.getenv("ARTIFACTS_DIR", "./artifacts")

# Request timeout (seconds)
HTTP_TIMEOUT = 10
