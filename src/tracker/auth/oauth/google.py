from httpx_oauth.clients.google import GoogleOAuth2

from tracker.shared.core.config import settings


google_oauth_client = GoogleOAuth2(
    settings.GOOGLE_CLIENT_ID, 
    settings.GOOGLE_CLIENT_SECRET
)
