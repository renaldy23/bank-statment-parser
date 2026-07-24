from pathlib import Path

from fastapi import FastAPI
from app.api.main import api_router

app = FastAPI(
    title="Allocately PDF Parser",
    description="Allocately PDF Parser",
    version="1.0.0",
)
app.include_router(api_router)

@app.get("/")
async def root():
    return {"message": "Service is Working"}

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=5001, reload=True)
