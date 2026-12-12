from datetime import datetime, timezone
from fastapi import HTTPException
from postgrest.exceptions import APIError
from services.auth import supabase

FREE_DAILY_LIMIT = 3
PRO_DAILY_LIMIT = 10


def _utc_today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _get_or_create_profile(user_id: str) -> dict:
    try:
        result = supabase.table("profiles").select("*").eq("user_id", user_id).execute()
        if result.data:
            return result.data[0]
        try:
            insert_result = (
                supabase.table("profiles")
                .insert({"user_id": user_id, "tier": "free"})
                .execute()
            )
            if insert_result.data:
                return insert_result.data[0]
        except APIError:
            # Handle concurrent first-request insert race by re-reading.
            retry = supabase.table("profiles").select("*").eq("user_id", user_id).execute()
            if retry.data:
                return retry.data[0]
            raise
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not verify user profile: {exc}")

    raise HTTPException(
        status_code=503,
        detail="Could not load or initialize user profile (check Supabase RLS or service key).",
    )


def check_usage_limit(user_id: str) -> None:
    profile = _get_or_create_profile(user_id)
    tier = profile.get("tier", "free")
    limit = PRO_DAILY_LIMIT if tier == "pro" else FREE_DAILY_LIMIT

    today = _utc_today()
    try:
        result = (
            supabase.table("usage_counters")
            .select("scan_count")
            .eq("user_id", user_id)
            .eq("scan_date", today)
            .execute()
        )
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not check usage limit: {exc}")

    count = result.data[0]["scan_count"] if result.data else 0
    if count >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Daily scan limit reached ({limit}/{tier}). Resets at midnight UTC.",
        )


def increment_usage(user_id: str) -> None:
    today = _utc_today()
    try:
        result = (
            supabase.table("usage_counters")
            .select("scan_count")
            .eq("user_id", user_id)
            .eq("scan_date", today)
            .execute()
        )
        if result.data:
            supabase.table("usage_counters").update(
                {"scan_count": result.data[0]["scan_count"] + 1}
            ).eq("user_id", user_id).eq("scan_date", today).execute()
            return

        try:
            supabase.table("usage_counters").insert(
                {"user_id": user_id, "scan_date": today, "scan_count": 1}
            ).execute()
        except APIError:
            # Concurrent first scan of the day created the row; fetch and increment.
            retry = (
                supabase.table("usage_counters")
                .select("scan_count")
                .eq("user_id", user_id)
                .eq("scan_date", today)
                .execute()
            )
            if retry.data:
                supabase.table("usage_counters").update(
                    {"scan_count": retry.data[0]["scan_count"] + 1}
                ).eq("user_id", user_id).eq("scan_date", today).execute()
            else:
                raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not update usage counter: {exc}")