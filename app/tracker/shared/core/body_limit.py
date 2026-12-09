from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# 5 MB of PDF plus room for the multipart boundaries and the "name" field
MAX_BODY_BYTES = 6 * 1024 * 1024


class BodyTooLarge(Exception):
    pass


class BodySizeLimitMiddleware:
    """Stops a request once its body passes MAX_BODY_BYTES, before FastAPI parses (and spools to
    disk) the whole upload. The curriculum service still checks the exact 5 MB and the PDF."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        too_large = JSONResponse({"detail": "REQUEST_TOO_LARGE"}, status_code=413)

        # Declared size: rejected without reading a byte of the body
        length = dict(scope["headers"]).get(b"content-length", b"")
        if length.isdigit() and int(length) > MAX_BODY_BYTES:
            return await too_large(scope, receive, send)

        # Undeclared size (chunked): count bytes as they arrive
        received = 0
        exceeded = False
        replied = False

        async def limited_receive() -> Message:
            nonlocal received, exceeded
            message = await receive()
            received += len(message.get("body", b""))
            if received > MAX_BODY_BYTES:
                exceeded = True
                raise BodyTooLarge()
            return message

        async def guarded_send(message: Message):
            nonlocal replied
            # FastAPI turns errors while parsing a form into a 400; answer 413 instead
            if exceeded:
                if not replied:
                    replied = True
                    await too_large(scope, receive, send)
                return
            replied = replied or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except BodyTooLarge:
            if not replied:
                await too_large(scope, receive, send)
