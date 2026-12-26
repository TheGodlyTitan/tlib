import sys,asyncio,os,socket; R=sys.argv[1]; sys.path[:0]=[R+"/tests",R+"/src"]
from scrydex.events import WebhookReceiver
from support.deliveries import *
import logging; logging.disable(50)
async def main():
  for mode in ("cancel during prepare","peer waits"):
    log=[]
    async def disp(e): log.append("handler start"); await asyncio.sleep(.3); log.append("handler end")
    async def prep(e): log.append("prepare"); await asyncio.sleep(.5); log.append("prepared")
    r=WebhookReceiver(SECRET,"/s",disp,prep)
    p=socket.socket(); p.bind(("127.0.0.1",0)); n=p.getsockname()[1]; p.close()
    up=asyncio.Event()
    async def ready(): up.set()
    t=asyncio.create_task(r.serve("127.0.0.1",n,ready)); await up.wait()
    rd,w=await asyncio.open_connection("127.0.0.1",n); b=delivery()
    h={**sign(b),"Content-Length":str(len(b))}
    w.write(("POST /s HTTP/1.1\r\n"+"".join(f"{k}: {v}\r\n" for k,v in h.items())+"\r\n").encode()+b)
    await asyncio.sleep(.2); t.cancel()
    try: await t
    except asyncio.CancelledError: log.append("SERVE RETURNED")
    try: log.append(("answer",await rd.read()))
    except OSError as e: log.append(repr(e))
    await asyncio.sleep(1); print(mode,log)
async def g():
    try: await asyncio.wait_for(main(),20)
    except BaseException as e: print(repr(e))
    sys.stdout.flush(); os._exit(0)
asyncio.run(g())
