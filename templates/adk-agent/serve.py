"""Production FastAPI server using ADK's get_fast_api_app.

Provides full ADK HTTP API + web UI.

Start: uvicorn serve:app --host 0.0.0.0 --port 8080
Dev:   adk web  (uses ADK CLI, simpler for local dev)
"""
import os
from dotenv import load_dotenv

load_dotenv()

from google.adk.cli.fast_api import get_fast_api_app  # noqa: E402

# Select session backend based on environment
_env = os.environ.get("APP_ENV", "local")

if _env == "production":
    # PostgreSQL via asyncpg driver (required for async ADK sessions)
    _session_uri = (
        f"postgresql+asyncpg://"
        f"{os.environ['DB_USER']}:{os.environ['DB_PASSWORD']}"
        f"@{os.environ['DB_HOST']}/{os.environ['DB_NAME']}"
    )
elif _env == "staging":
    _session_uri = os.environ.get(
        "SESSION_SERVICE_URI", "sqlite+aiosqlite:///./sessions_staging.db"
    )
else:
    # SQLite with aiosqlite driver for async local dev
    _session_uri = "sqlite+aiosqlite:///./sessions.db"

app = get_fast_api_app(
    agents_dir="agents",
    session_service_uri=_session_uri,   # was session_db_url in older ADK versions
    allow_origins=os.environ.get("ALLOWED_ORIGINS", "*").split(","),
    web=(_env != "production"),         # Disable web UI in production
    trace_to_cloud=(_env == "production"),
)

# ── Custom endpoints (add your own below) ────────────────────────────────────

@app.get("/health")
async def health():
    """Health check endpoint for load balancers."""
    return {"status": "healthy", "env": _env}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "serve:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8080")),
        reload=(_env == "local"),
        log_level="info",
    )
