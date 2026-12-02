from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError


class JwtAuthMiddleware(BaseMiddleware):
    """Authenticates a WebSocket from a `?token=<access JWT>` query parameter.

    Browsers cannot set an Authorization header on a WebSocket, so the access
    token travels in the query string. Any missing, malformed or expired token
    leaves the user anonymous, and the consumer then refuses the connection.
    """

    async def __call__(self, scope, receive, send):
        scope["user"] = AnonymousUser()
        token = parse_qs(scope.get("query_string", b"").decode()).get("token", [None])[0]

        if token:
            auth = JWTAuthentication()
            try:
                validated_token = auth.get_validated_token(token)
                scope["user"] = await database_sync_to_async(auth.get_user)(validated_token)
            except (InvalidToken, TokenError, AuthenticationFailed):
                pass

        return await super().__call__(scope, receive, send)
