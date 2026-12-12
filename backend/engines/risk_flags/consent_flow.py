import os
from engines.models import Finding

ANALYTICS_SIGNATURES = {
    "javascript": ["gtag(", "fbq(", "mixpanel.init(", "amplitude.init(",
                   "posthog.init(", "analytics.track(", "hotjar", "_hjSettings"],
    "typescript": ["gtag(", "fbq(", "mixpanel.init(", "amplitude.init(",
                   "posthog.init(", "analytics.track(", "hotjar", "_hjSettings"],
}

CONSENT_SIGNATURES = {
    "javascript": ["react-cookie-consent", "CookieConsent", "cookieconsent",
                   "CookieYes", "OneTrust", "Cookiebot", "vanilla-cookieconsent"],
    "typescript": ["react-cookie-consent", "CookieConsent", "cookieconsent",
                   "CookieYes", "OneTrust", "Cookiebot", "vanilla-cookieconsent"],
}

def check_consent_flow_presence(file_tree: list[dict], root_path: str) -> list[Finding]:
    analytics_hit = None  # (file, line)
    consent_found = False

    for entry in file_tree:
        language = entry["language"]
        analytics_sigs = ANALYTICS_SIGNATURES.get(language)
        consent_sigs = CONSENT_SIGNATURES.get(language)
        if not analytics_sigs:
            continue

        full_path = os.path.join(root_path, entry["path"])
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        for i, line in enumerate(lines, start=1):
            if analytics_hit is None and any(sig in line for sig in analytics_sigs):
                analytics_hit = (entry["path"], i)
            if any(sig in line for sig in consent_sigs):
                consent_found = True

    if analytics_hit and not consent_found:
        file, line = analytics_hit
        return [Finding(
            file=file, line=line,
            rule="no-consent-flow-detected", severity="high",
            message="Analytics/tracking call detected with no consent-management library or banner "
                    "pattern found anywhere in the codebase. Pattern detected only — this is not a "
                    "compliance determination. Worth reviewing whether user consent is captured "
                    "before tracking fires.",
        )]
    return []