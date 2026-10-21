from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import config
from app.api import chat, confirm, scenario

app = FastAPI(title="EcoDialogue API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[config.FRONTEND_ORIGIN],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(confirm.router)
app.include_router(scenario.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
