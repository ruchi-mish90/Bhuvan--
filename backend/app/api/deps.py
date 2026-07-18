from app.core.database import get_db

# Re-exported for convenience so routers only import from app.api.deps
__all__ = ["get_db"]
