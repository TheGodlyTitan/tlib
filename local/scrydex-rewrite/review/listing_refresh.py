import asyncio, sys, copy
sys.path.insert(0,"c:/Users/albie/OneDrive/Documents/Playground/scrydex/tests")
from support.fakes import FakeHTTP, fake_namespace
from support.payloads import payload
from scrydex.pokemon import PokemonNamespace
from scrydex.storage import ScrydexStorage
from scrydex.errors import *
L=payload("listing")
async def main():
    s=ScrydexStorage(":memory:")
    P="/pokemon/v1/cards/%s/listings"
    h=FakeHTTP(collections={P%"a":[{**L,"id":None,"price":"zz"}],P%"b":[L]})
    n=fake_namespace(PokemonNamespace,s,h)
    await n.discover_listings("a"); await n.discover_listings("b")
    try: print("refresh:", await n.refresh_listings())
    except Exception as e: print("bad stored listing:", type(e).__name__, h.paths)
    async with s.transaction(): await s.execute("DELETE FROM scrydex_pokemon_listings")
    h.collections[P%"a"]=[L]; await n.discover_listings("a"); await n.discover_listings("b")
    del h.collections[P%"a"]; h.paths.clear()
    for _ in range(2):
        try: print("refresh:", await n.refresh_listings())
        except Exception as e: print("card gone:", type(e).__name__, h.paths)
    await s.close()
asyncio.run(main())
