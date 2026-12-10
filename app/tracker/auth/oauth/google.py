from httpx_oauth.clients.google import GoogleOAuth2
from tracker.shared.core.config import settings

google_oauth_client = GoogleOAuth2(settings.GOOGLE_CLIENT_ID, settings.GOOGLE_CLIENT_SECRET)

PEOPLE_ME = "https://people.googleapis.com/v1/people/me"


async def get_google_names(access_token: str) -> tuple[str | None, str | None]:
    """First and last name of the Google profile. httpx-oauth's get_profile only asks for emails."""
    async with google_oauth_client.get_httpx_client() as client:
        response = await client.get(
            PEOPLE_ME,
            params={"personFields": "names"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=5,
        )
        response.raise_for_status()
    names = response.json().get("names", [])
    # Several names can come back; the primary one is the profile's
    primary = next((n for n in names if n.get("metadata", {}).get("primary")), None)
    name = primary or (names[0] if names else {})
    return name.get("givenName"), name.get("familyName")
