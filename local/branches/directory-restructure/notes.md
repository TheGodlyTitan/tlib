# Directory Restructure


```text
src/scrydex/
|
├── clients/
|   ├── unified.py      # `Scrydex()` the unified client to access all scrydex features
|   ├── local.py        # `LocalScrydex()` a local client, without API connections
|   ├── domain.py       # `DomainClient()` a generic client for single domain features
|   └── base.py         # `BaseClient()` a generic client for client shared infrastructure
|
├── images/
|   ├── client.py       # `ImageClient()` Retrieve and download images from HTTP links
|   ├── image.py        # `Image()` Model for all Scrydex API images
|   └── types.py        # `ImageSize()` & `ImageType()` enum/typing
|
├── api/
|   ├── http.py         # `ScrydexHTTP()` HTTP communication with the Scrydex API
|   ├── response.py     # `Envelope()`, `StoredResponse()` & `ScrydexResponse()` models for 
|   |                   # representing, parsing, and storing Scrydex API responses.
|   ├── usage.py        # `AccountUsage()` & `DailyUsage()` to track and parse from the scrydex
|   |                   # account usage endpoint.
|
├── entities/
|   ├── card.py
|   ├── expansion.py
|   ├── product.py
|   └── listing.py
|
├── resources/
|   ├── cards.py
|   ├── expansions.py
|   ├── products.py
|   └── listings.py
|
├── storage/
|   ├── storage.py
|   ├── repositories/
|   |   ├── 
|   |   ├── 
|   |   └──
|
├── images/
├── account/
├── pokemon/
├── lorcana/
├── one_piece/
├── gundam/
├── mtg/
├── riftbound/

```
