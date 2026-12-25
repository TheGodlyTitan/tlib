import asyncio, sys, tempfile
sys.path.insert(0, "src")
from endpoint import Response
from endpoint.testing import AsyncMockTransport
from scrydex.config import ImagesConfig
from scrydex.images import ImageClient

URL = "https://images.scrydex.com/pokemon/me1-1/large"

def redirect(request):
    return Response(302, {"location": "https://evil.example.com/a/b/c"}, b"", request)

def png(request):
    return Response(200, {"content-type": "image/png"}, b"png", request)

async def main():
    with tempfile.TemporaryDirectory() as folder:
        for handler in (png, redirect, png):
            transport = AsyncMockTransport(fallback=handler)
            client = ImageClient(ImagesConfig(enabled=False), transport=transport)
            try:
                print(await client.get_bytes(URL))
            except Exception as exc:
                print(type(exc).__name__, exc, exc.url)
            print(transport.paths(), dict(transport.last.headers))
            await client.aclose()
            try:
                await client.get_bytes(URL)
            except Exception as exc:
                print("closed:", type(exc).__name__, exc)

asyncio.run(main())
