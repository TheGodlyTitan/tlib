import asyncio,sys,time,os,traceback,sqlite3,pathlib,tempfile
R=sys.argv[1]; sys.path[:0]=[R+"/tests",R+"/src"] if len(sys.argv)<3 else [R+"/tests",sys.argv[2]]
from support.fake_api import FakeAPI
from tests_conf import *
from scrydex import PokemonClient, StorageError
from scrydex.errors import ScrydexException
import logging; logging.disable(50)
P="/pokemon/v1"
def api(): return FakeAPI({f"{P}/cards":cards(250),f"{P}/cards/c":{**CARD,"id":"c"},f"{P}/expansions/{EXPANSION['id']}/cards":cards(250)})
def slow(a,secs):
    send=a.transport.send
    async def s(r):
        await asyncio.sleep(secs); return await send(r)
    a.transport.send=s
async def serial():
    a=api(); slow(a,.1); c=a.client(PokemonClient)
    t=time.perf_counter(); r=await asyncio.gather(*(c.get_card("nope") for _ in range(30)),return_exceptions=True)
    print("30 tasks, 404, 0.1s each:",round(time.perf_counter()-t,2),"s; requests",len(a.requests),{type(x).__name__ for x in r}); await c.close()
async def swallow():
    a=api(); c=a.client(PokemonClient); up=c._runtime.storage.responses.upsert; n=[]; ev=asyncio.Event()
    async def bad(r):
        n.append(1); ev.set()
        if len(n)==1: await asyncio.sleep(5)
        raise StorageError("locked")
    c._runtime.storage.responses.upsert=bad
    async def user():
        for _ in range(3):
            try: await c.get_card("c")
            except ScrydexException as e: print("  user loop saw",type(e).__name__)
        return "finished although cancelled"
    t=asyncio.create_task(user()); await ev.wait(); t.cancel()
    try: print("swallow:",await t)
    except asyncio.CancelledError: print("swallow: cancelled ok")
    await c.close()
async def grown():
    a=api(); c=a.client(PokemonClient); w=c.get_all_cards(); await anext(w); await w.aclose()
    a.served[f"{P}/cards"]=cards(251); a.requests.clear()
    n=len([1 async for _ in c.get_all_cards()]); print("grown: ",n,a.pages); await c.close()
async def closing():
    for delay in (0,1):
      for k in range(0,9):
        a=api(); d=tempfile.mkdtemp(dir=os.path.dirname(__file__)); c=a.client(PokemonClient,storage={"db_path":d+"/x.db"}); await c._runtime.storage.connection(); await c._runtime.storage.fetchone("select 1")
        t=asyncio.create_task(c.get_card("c"))
        while not a.requests: await asyncio.sleep(0)
        for _ in range(k): await asyncio.sleep(0)
        await c.close()
        try: await t; res="ok"
        except BaseException as e: res=type(e).__name__
        n=sqlite3.connect(d+"/x.db").execute("select count(*) from scrydex_responses").fetchone()[0]
        print("  close",k,"turns after billed: stored",n,res)
async def shutdown():
    from scrydex.events import receiver as r
    from support.deliveries import RAW_PRICES, delivery
    a=api(); c=a.client(PokemonClient,webhook={"secret":"s","port":0} )
    log=[]
    st=c._runtime.storage; om=st.mark_stale
    async def slowmark(*x):
        log.append("prepare"); await asyncio.sleep(.5); await om(*x); log.append("prepared")
    st.mark_stale=slowmark
    @c.event
    async def on_event(e):
        log.append("handler start")
        try: await c.get_card("c"); log.append("handler ok")
        except Exception as x: log.append(type(x).__name__)
    rec=c._events.receiver if hasattr(c,"_events") else None
    print([k for k in vars(c)])
    return c,rec,log
async def corrupt():
    d=pathlib.Path(tempfile.mkdtemp(dir=os.path.dirname(__file__))); f=d/"x.db"; a=api(); c=a.client(PokemonClient,storage={"db_path":f})
    [1 async for _ in c.get_all_cards()]; await c.close()
    b=bytearray(f.read_bytes()); 
    for i in range(8192,len(b)): b[i]=0x5a
    f.write_bytes(b); c=a.client(PokemonClient,storage={"db_path":f})
    try: await c.get_card("card-0001"); print("corrupt: none")
    except Exception as e: print("corrupt:",type(e).__module__,type(e).__name__,e)
    await c.close()
async def blockread():
    d=tempfile.mkdtemp(dir=os.path.dirname(__file__)); a=api(); c=a.client(PokemonClient,storage={"db_path":d+"/x.db"}); await c.get_card("c")
    o=sqlite3.connect(d+"/x.db",isolation_level=None); o.execute("BEGIN IMMEDIATE")
    t=asyncio.create_task(c.get_card("card")) ; a.served[f"{P}/cards/card"]={**CARD,"id":"card"}; await asyncio.sleep(.2)
    async def rel(): await asyncio.sleep(3); o.execute("COMMIT")
    r=asyncio.create_task(rel()); s=time.perf_counter(); await c.get_card("c"); print("held card read while another process writes for 3 s:",round(time.perf_counter()-s,2),"s"); await t; await r; await c.close()
async def g():
    for f in (closing,shutdown):
        try: await asyncio.wait_for(f(),25)
        except BaseException as e: print(f.__name__,"!!",repr(e)[:200])
    sys.stdout.flush(); os._exit(0)
asyncio.run(g())
