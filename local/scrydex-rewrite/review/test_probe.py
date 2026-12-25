import asyncio, json, gc, traceback
from datetime import timedelta
import pytest
from scrydex import PokemonClient, LibraryError
from scrydex.account import Feature, Plan
from scrydex.lib import TCG
from support.fake_api import FakeAPI
from support.cases import with_includes, without_includes
from support.payloads import payload
CARD=with_includes(payload("card")); EXP=CARD["expansion"]; E=EXP["id"]
B="/pokemon/v1"; CARDS=B+"/cards"; EC=f"{B}/expansions/{E}/cards"
def cards(n,s=0): return [{**CARD,"id":f"card-{i:04}","expansion_sort_order":i} for i in range(s,s+n)]
def mk(n=250):
    h=cards(n); return FakeAPI({CARDS:h,EC:list(h),f"{CARDS}/{CARD['id']}":CARD,f"{B}/expansions":[{**EXP,"id":f"s{i}"} for i in range(3)],f"{B}/expansions/{E}":EXP})
async def ids(it): return [r.id async for r in it]
def show(*a): print("PROBE",*a)

async def test_cancel_begin():
    api=mk(); c=api.client(PokemonClient); st=c._runtime.storage
    await st.connection()
    hits=0
    for k in range(1,12):
        async def t():
            async with st.transaction():
                await st.execute("DELETE FROM scrydex_coverage")
        task=asyncio.create_task(t())
        for _ in range(k): await asyncio.sleep(0)
        task.cancel()
        try: await task
        except asyncio.CancelledError: pass
        conn=await st.connection(); await asyncio.sleep(.02)
        if conn.in_transaction:
            hits+=1; show("in_transaction left open after cancel at turn",k); break
    for _ in range(3):
        try: show("get_card ->",(await c.get_card(CARD["id"])).id)
        except BaseException as e: show("get_card raises",type(e),e)
    show("billed",len(api.requests)); await c.close()

async def test_double_cancel(monkeypatch):
    api=mk(); c=api.client(PokemonClient); st=c._runtime.storage; up=st.responses.upsert; ev=asyncio.Event()
    async def slow(r): ev.set(); await asyncio.sleep(.05); await up(r)
    monkeypatch.setattr(st.responses,"upsert",slow)
    t=asyncio.create_task(c.get_card(CARD["id"])); await ev.wait(); t.cancel(); await asyncio.sleep(0.01); t.cancel()
    try: await t
    except asyncio.CancelledError: pass
    await asyncio.sleep(.1)
    show("double cancel: bodies held",await st.responses.totals()); await c.close()

async def test_concurrent_same():
    api=mk(); c=api.client(PokemonClient)
    await asyncio.gather(*(c.get_card(CARD["id"]) for _ in range(5)))
    show("5 concurrent same get_card billed",len(api.requests))
    api.requests.clear()
    await asyncio.gather(*(c.get_expansion_cards(E) for _ in range(3)))
    show("3 concurrent same expansion (3 pages) billed",len(api.requests)); await c.close()

async def test_ttl_padding():
    api=mk(3)
    for i in range(10,13): api.served[f"{CARDS}/card-{i:04}"]=cards(1,i)[0]
    c=api.client(PokemonClient,storage={"enabled":False,"entity_ttl":0.6})
    show(await ids(c.get_all_cards())); await asyncio.sleep(.7)
    api.served[CARDS]=cards(3)+cards(3,10)
    for i in range(10,13): await c.get_card(f"card-{i:04}")
    n=len(api.requests)
    show("TTL padding get_all ->",await ids(c.get_all_cards()),"new requests",len(api.requests)-n,"expected 6 cards")
    await c.close()

async def test_empty_ttl():
    api=mk(3); api.served[EC]=[]
    c=api.client(PokemonClient,storage={"enabled":False,"entity_ttl":0.1})
    show(await c.get_expansion_cards(E)); await asyncio.sleep(.2); api.served[EC]=cards(3)
    show("empty after TTL ->",len(await c.get_expansion_cards(E)),"billed",len(api.requests)); await c.close()

async def test_unrowable_ttl():
    api=mk(3); p=f"{CARDS}/{CARD['id']}"; api.served[p]={**CARD,"id":"\ud800"}
    c=api.client(PokemonClient,storage={"enabled":False,"entity_ttl":0.1})
    await c.get_card(CARD["id"]); await asyncio.sleep(.2); api.served[p]={**CARD,"name":"New"}
    show("unrowable after TTL name",(await c.get_card(CARD["id"])).name,"billed",len(api.requests)); await c.close()

async def test_downgrade():
    api=mk(3)
    c=api.client(PokemonClient,storage={"enabled":False,"entity_ttl":0.3})
    await ids(c.get_all_cards()); await asyncio.sleep(.4)
    c._runtime.access.plan=Plan.STARTER
    api.served[CARDS]=[without_includes(x) for x in cards(3)]
    await ids(c.get_all_cards())
    try:
        r=[x async for x in c.get_all_cards(graded_prices=True)]
        show("downgraded: graded read answered, prices:",[len(v.prices) for v in r[0].variants])
    except Exception as e: show("downgrade raises",type(e).__name__)
    cov=(await c.storage.coverage())[0]; show("coverage claims",cov.features)
    show("rows", await c._cards._repository.count(features=[Feature.GRADED_PRICES])); await c.close()

async def test_row_stale_coverage_not():
    # one row lacking a feature while coverage claims it
    api=mk(3); c=api.client(PokemonClient)
    await ids(c.get_all_cards())
    c._runtime.access.plan=Plan.STARTER
    api.served[CARDS+"/card-0000"]=without_includes(cards(1)[0]); await c._cards.buy("card-0000")
    c._runtime.access.plan=Plan.GROWTH
    n=len(api.requests)
    r=[x async for x in c.get_all_cards(graded_prices=True)]
    show("all graded ->",[sum(len(v.prices) for v in x.variants) for x in r],"req",len(api.requests)-n)
    r=await c.get_card("card-0000",graded_prices=True) if False else None
    await c.close()

async def test_event_between_save_and_rows():
    api=mk(3); c=api.client(PokemonClient); st=c._runtime.storage
    up=st.responses.upsert; fired=[]
    async def event():
        async with st.transaction():
            await c._cards._repository.mark_stale([E],[Feature.RAW_PRICES])
            await st.coverage.mark_stale(TCG.POKEMON,[E],[Feature.RAW_PRICES])
    async def u(r):
        if not fired: fired.append(asyncio.create_task(event())); await asyncio.sleep(0)
        await up(r)
    st.responses.upsert=u
    await c.get_card(CARD["id"],raw_prices=True); await fired[0]
    api.served[f"{CARDS}/{CARD['id']}"]={**CARD,"name":"NewPrice"}
    show("after event during save:",(await c.get_card(CARD["id"],raw_prices=True)).name,"billed",len(api.requests)); await c.close()

async def test_list_record():
    api=mk(3); c=api.client(PokemonClient)
    real=api.transport.fallback
    def f(req):
        return api._answer(req,200,{"data":cards(2)}) if req.url.endswith("/weird") else real(req)
    api.transport.fallback=f
    for _ in range(2):
        try: show(await c.get_card("weird"))
        except BaseException as e: show("list record:",type(e).__name__,str(e)[:80])
    await c.close()

async def test_same_total_swap():
    api=mk(250); c=api.client(PokemonClient)
    w=c.get_all_cards(); await anext(w)
    api.served[CARDS]=[*cards(99,1),*cards(151,100)]; await w.aclose() # card-0000 gone, card added at end; total 250; 0100 shifts to page1
    api.served[CARDS]=cards(251)[1:]
    for i in range(3):
        g=await ids(c.get_all_cards()); show("swap:",len(g),"has 0100:", "card-0100" in g,"billed",len(api.requests))
    await c.close()

async def test_close_during_stream():
    for first in ("rows","api"):
        api=mk(250); c=api.client(PokemonClient)
        if first=="rows": await ids(c.get_all_cards())
        it=c.get_all_cards(); await anext(it); await c.close(); n=1
        try:
            async for _ in it: n+=1
            show(first,"finished",n)
        except BaseException as e: show(first,"close mid walk:",n,type(e),e)
        # break case
        c=mk(250).client(PokemonClient)
        if first=="rows": await ids(c.get_all_cards())
        it=c.get_all_cards(); await anext(it); await c.close()
        try: await it.aclose(); show("aclose fine")
        except BaseException as e: show(first,"aclose:",type(e),e)

async def test_close_races():
    # writer waits behind close
    api=mk(250); c=api.client(PokemonClient); st=c._runtime.storage; await st.connection()
    gate=asyncio.Event()
    async def hold():
        async with st.transaction(): await gate.wait()
    async def write():
        async with st.transaction(): await st.execute("DELETE FROM scrydex_coverage")
    a=asyncio.create_task(hold()); await asyncio.sleep(.02)
    cl=asyncio.create_task(c.close()); await asyncio.sleep(.02)
    b=asyncio.create_task(write()); g=asyncio.create_task(c.get_card(CARD["id"])); await asyncio.sleep(.05); gate.set()
    r=await asyncio.gather(a,cl,b,g,return_exceptions=True); show("writer behind close:",[repr(x) for x in r],"billed",len(api.requests))
    out={}
    for k in range(0,60):
        api=mk(5); c=api.client(PokemonClient)
        t=[asyncio.create_task(c.get_card(CARD["id"])),asyncio.create_task(ids(c.get_all_cards())),asyncio.create_task(c.get_expansion_cards(E))]
        await asyncio.sleep(k*0.001); await c.close()
        for x in await asyncio.gather(*t,return_exceptions=True):
            if isinstance(x,BaseException): out.setdefault(f"{type(x).__module__}.{type(x).__name__}: {x}",[]).append(k)
    show("close races:",{k:len(v) for k,v in out.items()})

async def test_reenter():
    api=mk(3); c=api.client(PokemonClient); await c.close()
    try:
        async with c: show("closed client re-entered without error")
    except Exception as e: show("reenter",repr(e))
    try: await c.require(Feature.RAW_PRICES); show("require after close ok")
    except Exception as e: show(repr(e))

async def test_locked(tmp_path):
    api=mk(3); s={"db_path":tmp_path/"a.db"}; c=api.client(PokemonClient,storage=s); d=api.client(PokemonClient,storage=s)
    await c._runtime.storage.connection(); await d._runtime.storage.connection()
    async with d._runtime.storage.transaction():
        try: await c.get_card(CARD["id"])
        except BaseException as e: show("other process writing:",type(e),e,"billed",len(api.requests))
    show("bodies",await c._runtime.storage.responses.totals())
    # reader stream in other client
    api2=mk(250); c2=api2.client(PokemonClient,storage=s); await ids(c2.get_all_cards()); it=c2.get_all_cards(); await anext(it)
    try: await c.get_card(CARD["id"]); show("write while other client streams OK")
    except BaseException as e: show("write while other client streams:",type(e),e,"billed",len(api.requests))
    await it.aclose(); await c.close(); await d.close(); await c2.close()

async def test_stream_write_and_rollback():
    api=mk(250); 
    for x in cards(250): api.served[f"{CARDS}/{x['id']}"]={**x,"expansion_sort_order":x["expansion_sort_order"]+1000}
    c=api.client(PokemonClient); await ids(c.get_all_cards()); st=c._runtime.storage; got=[]
    try:
        async for r in c.get_all_cards():
            got.append(r.id)
            if len(got)%2: await c._cards.buy(r.id)
            if len(got)==50:
                try:
                    async with st.transaction(): await st.execute("DELETE FROM scrydex_coverage"); raise KeyError
                except KeyError: pass
            if len(got)>1500: break
    except BaseException as e: show("stream",type(e),e)
    show("stream w/ reorder writes: yielded",len(got),"distinct",len(set(got)))
    it=c.get_all_cards(); await anext(it)
    try: await c.storage.vacuum(); show("vacuum ok")
    except BaseException as e: show("vacuum during stream",type(e),e)
    await it.aclose(); await c.close()

async def test_nul_id():
    api=mk(3); api.served[CARDS]=[*cards(2),{**CARD,"id":"a\x00b"}]; c=api.client(PokemonClient)
    for _ in range(3): 
        r=await ids(c.get_all_cards())
    show("NUL id: billed",len(api.requests),r); await c.close()
