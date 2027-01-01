from fastapi import FastAPI

from app.api.router import api_router

app = FastAPI(
    title="Clarident API",
    version="0.1.0",
    description="Dental pre-assessment, cost estimation and specialist matching.",
)
app.include_router(api_router)


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
