"""Vue SSE : GET /api/events/ (text/event-stream)."""
import json

from django.http import StreamingHttpResponse

from .broker import broker


async def events(request):
    async def stream():
        yield ": connected to Baladiya-Trust\n\n"
        async for message in broker.subscribe():
            if message.get("type") == "ping":
                yield ": ping\n\n"
            else:
                event = message.get("type", "message")
                yield f"event: {event}\ndata: {json.dumps(message, default=str)}\n\n"

    response = StreamingHttpResponse(stream(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    response["Connection"] = "keep-alive"
    return response
