
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.commerce_routes import router as commerce_router
from app.database import Base, engine
from app.routes import router as restaurant_router
from app.auth_routes import router as auth_router
from app.profile_routes import router as profile_router
from app.agent_routes import router as agent_router

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Twiggy Genie API",
    description="Food ordering API powered by MCP and AI",
    version="1.0.0"
)

_default_origins = "http://127.0.0.1:5173,http://localhost:5173"
ALLOWED_ORIGINS = [
    origin.strip().rstrip("/")
    for origin in os.getenv("CORS_ORIGINS", _default_origins).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(restaurant_router)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(commerce_router)
app.include_router(agent_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "status": "API is running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
