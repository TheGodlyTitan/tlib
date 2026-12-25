import asyncio, sys
import pytest
from tests.probe.test_probe import *
for n in [k for k in globals() if k.startswith("test_")]: del globals()[n]

async def test_public_cancel():
    bad=0; N=60
    for i in range(N):
        api=mk(100); c=api.client(PokemonClient); await c._runtime.storage.connection()
        t=asyncio.create_task(c.get_expansion_cards(E)) if i%2 else asyncio.create_task(c.get_card(CARD["id"]))
        await asyncio.sleep(0)
        for _ in range(i//2): await asyncio.sleep(0.0002)
        t.cancel()
        try: await t
        except BaseException: pass
        await asyncio.sleep(.01)
        try: await c.get_card("card-x") 
        except Exception as e:
            if "transaction" in str(e): bad+=1
        try:
            await c.get_card(CARD["id"])
        except Exception as e: bad+=1000 if "transaction" not in str(e) else 0
        await c.close()
    show("wedged after a single public cancel:",bad,"of",N)

async def test_public_cancel_contended():
    # a second reader cancelled right as it gets the lock
    api=mk(100); c=api.client(PokemonClient); await c._runtime.storage.connection()
    wedged=None
    for turn in range(1,400):
        t=asyncio.create_task(c._cards.buy(CARD["id"]))
        for _ in range(turn): await asyncio.sleep(0)
        t.cancel()
        try: await t
        except asyncio.CancelledError: pass
        await asyncio.sleep(.005)
        if (await c._runtime.storage.connection()).in_transaction: wedged=turn; break
    show("buy() cancelled wedges at loop turn",wedged)
    c2=await c._runtime.storage.connection(); await c2.rollback(); await c.close()

async def test_clear_mid_walk():
    api=mk(250); c=api.client(PokemonClient); w=c.get_all_cards(); await anext(w)
    await c.storage.clear(); n=1+len(await ids(w))
    show("clear mid walk: given",n,"coverage",[(x.record_count,x.held,x.complete) for x in await c.storage.coverage()])
    for i in range(300,400): api.served[f"{CARDS}/card-{i:04}"]=cards(1,i)[0]
    for i in range(300,400): await c.get_card(f"card-{i:04}")
    g=await ids(c.get_all_cards()); show("then after 100 unrelated buys:",len(g),"has card-0000:","card-0000" in g); await c.close()

async def test_changed_stored_mismatch():
    api=mk(250); c=api.client(PokemonClient); w=c.get_all_cards(); await anext(w)
    api.served[CARDS]=cards(251); await ids(w); api.requests.clear()
    print("cov",[(x.record_count,x.held) for x in await c.storage.coverage()])
    st=c._runtime.storage
    async with st.transaction(): await st.execute("DELETE FROM scrydex_coverage")
    await ids(c.get_all_cards()); show("stored totals differ: pages bought",api.pages); await c.close()

async def test_no_id_restart():
    api=mk(250); noid={k:v for k,v in cards(1)[0].items() if k!="id"}
    api.served[f"{B}/expansions"]=[]
    api.served[CARDS]=[{**CARD,"id":"\ud800"},*cards(249)]
    c=api.client(PokemonClient); w=c.get_all_cards(); await anext(w); await w.aclose()
    api.served[CARDS]=[*api.served[CARDS],*cards(1,900)]; g=await ids(c.get_all_cards()); show("unrowable id restart",len(g),len(set(g))); await c.close()

async def test_asyncio_run_shutdown(tmp_path):
    pass

async def test_offline_expired():
    pass
def test_ctrl_c(tmp_path):
    api=mk(3); s={"db_path":tmp_path/"a.db"}
    async def main():
        c=api.client(PokemonClient,storage=s); st=c._runtime.storage; up=st.responses.upsert; ev=asyncio.Event()
        async def slow(r): ev.set(); await asyncio.sleep(.02); await up(r)
        st.responses.upsert=slow
        asyncio.create_task(c.get_card(CARD["id"])); await ev.wait()
        main.c=c
    import warnings; warnings.simplefilter("ignore")
    asyncio.run(main())
    import sqlite3; show("loop shutdown: bodies", sqlite3.connect(tmp_path/"a.db").execute("select count(*) from scrydex_responses").fetchone())
    main.c._runtime.storage._conn.stop()

async def test_cancel_while_locked(tmp_path):
    api=mk(3); s={"db_path":tmp_path/"a.db"}; c=api.client(PokemonClient,storage=s); d=api.client(PokemonClient,storage=s)
    await c.get_card(CARD["id"]); await d._runtime.storage.connection()
    n=len(api.requests)
    async with d._runtime.storage.transaction():
        t=asyncio.create_task(c.storage.reindex()); await asyncio.sleep(.1); t.cancel()
        try: await t
        except asyncio.CancelledError: pass
    await asyncio.sleep(.2)
    for _ in range(2):
        try: await c.get_expansion_cards(E); show("ok after cancel")
        except Exception as e: show("after a cancel during a lock wait:",type(e),e,"billed",len(api.requests)-n)
    await c.close(); await d.close()
