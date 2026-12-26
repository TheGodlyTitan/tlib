# Images

Models hold image URLs. `client.images` downloads them. Images cost no credits
and are sent no credentials.

```python
from scrydex import ImageSize

card = await client.pokemon.get_card("base1-4")
url  = card.images[0].get_url(ImageSize.SMALL)

data = await client.images.get_bytes(url)
path = await client.images.download(url, "card.png")
```

- Only `https` URLs on `images.scrydex.com` are fetched, redirects included.
- An image over 32 MiB is refused.
- Downloads are cached on disk. `await client.images.prune(max_bytes)` removes
  the oldest.
- If the cache cannot be written, you still get the image, with a warning in the
  log. `download` raises `OSError` if your own file cannot be written.

You can use the image client alone:

```python
from scrydex import ImageClient

images = ImageClient()
await images.aclose()
```

A client's `transport=` covers its images too, and closing the client closes it.
If you pass a transport to `ImageClient` yourself, you close it.
