from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from app.routers import optimize, tasks, results

app = FastAPI(
    title="Smart Grocery Optimizer",
    version="1.0.0",
    description="High-performance grocery optimization API with async task queue.",
    docs_url=None,    # disable default Swagger UI
    redoc_url=None,   # disable default ReDoc
)

app.include_router(optimize.router)
app.include_router(tasks.router)
app.include_router(results.router)


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}


@app.get("/docs", include_in_schema=False)
def scalar_docs():
    return HTMLResponse("""
<!doctype html>
<html>
  <head>
    <title>Smart Grocery Optimizer — API Docs</title>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
  </head>
  <body>
    <script
      id="api-reference"
      data-url="/openapi.json"
      data-configuration='{
        "theme": "purple",
        "layout": "modern",
        "defaultHttpClient": { "targetKey": "python", "clientKey": "requests" }
      }'
    ></script>
    <script src="https://cdn.jsdelivr.net/npm/@scalar/api-reference"></script>
  </body>
</html>
""")
