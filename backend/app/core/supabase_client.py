"""
Supabase client wrapper.

Used for:
  - Storage (uploading generated PDF reports / satellite thumbnails)
  - Admin auth operations (e.g. looking up a user by id when only the
    JWT sub claim is available)

Row Level Security is enforced at the Postgres level (see
scripts/supabase_rls.sql) - this client uses the service role key, so
callers here must respect ownership checks manually (see
services/report_service.py for the pattern).
"""
from functools import lru_cache

from supabase import Client, create_client

from app.config.settings import settings


@lru_cache
def get_supabase_admin_client() -> Client:
    """Service-role client: bypasses RLS, server-side use only, never expose to frontend."""
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)


def upload_file_to_storage(path: str, file_bytes: bytes, content_type: str = "application/pdf") -> str:
    """
    Uploads bytes to the configured storage bucket and returns a public
    (or signed, if the bucket is private) URL.
    """
    client = get_supabase_admin_client()
    bucket = settings.SUPABASE_STORAGE_BUCKET
    client.storage.from_(bucket).upload(
        path,
        file_bytes,
        {"content-type": content_type, "upsert": "true"},
    )
    return client.storage.from_(bucket).get_public_url(path)
