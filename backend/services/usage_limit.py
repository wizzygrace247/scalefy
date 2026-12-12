from datetime import date
from fastapi import HTTPException
from services.auth import supabase

FREE_DAILY_LIMIT = 3
PRO_DAILY_LIMIT = 10

def _get_or_create_profile(user_id: str) -> dict:
    result = supabase.table("profiles").select("*").eq("user_id", user_id).execute()
    if result.data:
        return result.data[0]
    insert_result = supabase.table("profiles").insert({"user_id": user_id, "tier": "free"}).execute()
    return insert_result.data[0]

def check_usage_limit(user_id: str) -> None:
    profile = _get_or_create_profile(user_id)
    tier = profile.get("tier", "free")
    limit = PRO_DAILY_LIMIT if tier == "pro" else FREE_DAILY_LIMIT

    today = date.today().isoformat()
    result = (
        supabase.table("usage_counters").select("scan_count")
        .eq("user_id", user_id).eq("scan_date", today).execute()
    )
    count = result.data[0]["scan_count"] if result.data else 0
    if count >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"Daily scan limit reached ({limit}/{tier}). Resets at midnight UTC.",
        )

def increment_usage(user_id: str) -> None:
    today = date.today().isoformat()
    result = (
        supabase.table("usage_counters").select("scan_count")
        .eq("user_id", user_id).eq("scan_date", today).execute()
    )
    if result.data:
        supabase.table("usage_counters").update(
            {"scan_count": result.data[0]["scan_count"] + 1}
        ).eq("user_id", user_id).eq("scan_date", today).execute()
    else:
        supabase.table("usage_counters").insert(
            {"user_id": user_id, "scan_date": today, "scan_count": 1}
        ).execute()