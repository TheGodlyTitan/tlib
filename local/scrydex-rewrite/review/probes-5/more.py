import sys,asyncio,os,tempfile,traceback; R=sys.argv[1]; sys.path[:0]=[R+"/tests",R+"/src"]
from tests_conf import *
from support.fake_api import FakeAPI
from support.deliveries import *
from scrydex import PokemonClient
from scrydex.query import *
from scrydex.events import parse_event
import logging; logging.disable(50)
P="/pokemon/v1"
async def cross():
    d=tempfile.mkdtemp(dir=os.path.dirname(os.path.abspath(__file__)))+"/x.db"; a=FakeAPI({f"{P}/cards/c":{**CARD,"id":"c"}})
    A,B=(a.client(PokemonClient,storage={"db_path":d}) for _ in "ab"); ev=parse_event(delivery(RAW_PRICES,EXPANSION["id"]))
    send=a.transport.send
    async def over(r):
        x=await send(r); a.transport.send=send; await B.dispatch(ev); return x
    a.transport.send=over
    await A.get_card("c",raw_prices=True); a.requests.clear(); await A.get_card("c",raw_prices=True)
    print("event received by another client on the same file; next read bought:",len(a.requests)); await A.close(); await B.close()
async def unwritable():
    for drop in ("expansion_sort_order","expansion"):
        x={**CARD,"id":"u"}; x.pop(drop,None); a=FakeAPI({f"{P}/cards":[*cards(2),x]}); c=a.client(PokemonClient)
        r=c.search_cards(local=False,name="x")
        try: l=await r.to_list(); print(drop,len(l),r.total_count,"complete",r.complete)
        except Exception as e: print(drop,type(e).__name__)
        await c.close()
async def stops():
    a=FakeAPI({f"{P}/cards":cards(250)}); c=a.client(PokemonClient)
    r=c.search_cards(name="x"); print(r.source,r.as_of,r.total_count,r.complete); f=await r.first(); print(f.id,a.pages,r.source,r.total_count,r.complete,await r.to_list(),await r.first())
    r=c.search_cards(name="x")
    async for _ in r: break
    print(r.complete,await r.to_list(),a.pages)
    a.requests.clear(); r=c.search_cards(name="y",rarity=""); await r.first(); print(a.requests[0][1]["q"])
    a.requests.clear(); r=c.search_cards(name="",hp=">5",artist="OR"); await r.first(); print(a.requests[0][1]["q"])
    await c.close()
async def g():
    for f in (cross,unwritable,stops):
        try: await asyncio.wait_for(f(),20)
        except BaseException: traceback.print_exc()
    sys.stdout.flush(); os._exit(0)
asyncio.run(g())
