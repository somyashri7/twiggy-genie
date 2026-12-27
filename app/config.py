import os
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


class AgentConfig:
    jwt_secret_key = os.getenv("JWT_SECRET_KEY")
    llm_base_url = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
    llm_api_key = os.getenv("LLM_API_KEY")
    llm_model = os.getenv("LLM_MODEL", "openai/gpt-4o-mini")
    mcp_url = os.getenv("MCP_URL", "http://127.0.0.1:8001/mcp")
    llm_timeout_seconds = float(os.getenv("LLM_TIMEOUT_SECONDS", "60"))
    mcp_timeout_seconds = float(os.getenv("MCP_TIMEOUT_SECONDS", "30"))
    mcp_connect_timeout_seconds = float(os.getenv("MCP_CONNECT_TIMEOUT_SECONDS", "5"))
    mcp_sse_read_timeout_seconds = float(os.getenv("MCP_SSE_READ_TIMEOUT_SECONDS", "300"))


config = AgentConfig()
