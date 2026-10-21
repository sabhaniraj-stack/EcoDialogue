"""Supabase access (Postgres + Storage). Uses the service role key, server side only."""
from app import config


def get_client():
    # TODO phase 2: pip install supabase, then create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_ROLE_KEY)
    raise NotImplementedError
