import sys,asyncio,tempfile,os,gzip,zlib,time,tracemalloc,logging
from pathlib import Path
sys.path.insert(0,sys.argv[1]+"/src")
import httpx2
from endpoint import AsyncHTTPXTransport
import endpoint
from scrydex.config import ImagesConfig
from scrydex.errors import *
from scrydex.images import *
H="https://images.scrydex.com"
reqs=[]; sent={}; ended={}
IMG=b"Content-Type: image/png\r\n"
def head(st,extra=b""): return b"HTTP/1.1 "+st+b"\r\n"+extra+b"\r\n"
async def serve(r,w):
    try:
        while True:
            raw=await r.readuntil(b"\r\n\r\n"); reqs.append(raw.decode("latin1"))
            p=raw.split()[1].decode().split("/")[-1]; sent[p]=0
            async def out(b):
                w.write(b); await w.drain(); sent[p]+=len(b)
            if p=="ok": await out(head(b"200 OK",IMG+b"Set-Cookie: a=b; Path=/\r\nContent-Length: 3\r\n")+b"png")
            elif p=="empty": await out(head(b"200 OK",IMG+b"Content-Length: 0\r\n"))
            elif p in("big404","big302","bigjson","bigok"):
                st,ct={"big404":(b"404 NF",IMG),"big302":(b"302 F",IMG),"bigjson":(b"200 OK",b"Content-Type: text/html\r\n"),"bigok":(b"200 OK",IMG)}[p]
                await out(head(st,ct+b"Connection: close\r\n"))
                for _ in range(200): await out(b"x"*1048576)
                w.close(); return
            elif p in("bomb","truncgz","multibomb"):
                raw0=gzip.compress(b"\0"*(300*1048576),9) if p=="bomb" else gzip.compress(os.urandom(5000))
                if p=="multibomb": raw0=gzip.compress(raw0)
                if p=="truncgz": raw0=raw0[:2500]
                await out(head(b"200 OK",IMG+b"Content-Encoding: gzip\r\nContent-Length: %d\r\n"%len(raw0))+raw0)
            elif p=="badgz": await out(head(b"200 OK",IMG+b"Content-Encoding: gzip\r\nContent-Length: 5\r\n")+b"hello")
            elif p=="short": await out(head(b"200 OK",IMG+b"Content-Length: 50\r\n")+b"hello"); w.close(); return
            elif p=="longer": await out(head(b"200 OK",IMG+b"Content-Length: 5\r\n")+b"helloworld"); 
            elif p=="hugecl": await out(head(b"200 OK",IMG+b"Content-Length: 99999999999\r\n")+b"hello"); w.close(); return
            elif p=="chunkcut": await out(head(b"200 OK",IMG+b"Transfer-Encoding: chunked\r\n")+b"5\r\nhello\r\n"); w.close(); return
            elif p=="nolen": await out(head(b"200 OK",IMG+b"Connection: close\r\n")+b"hello"); w.close(); return
            elif p=="slow":
                await out(head(b"200 OK",IMG+b"Content-Length: 1000000\r\n"))
                for _ in range(1000): await out(b"x"*10); await asyncio.sleep(.02)
            elif p=="drip":
                await out(head(b"200 OK",IMG+b"Content-Length: 30\r\n"))
                for _ in range(30): await out(b"x"); await asyncio.sleep(.1)
            elif p=="stall": await out(head(b"200 OK",IMG+b"Content-Length: 30\r\n")); await asyncio.sleep(5)
            elif p=="garbage": await out(b"nonsense\r\n\r\n"); w.close(); return
            elif p.startswith("L"):
                loc=bytes.fromhex(p[1:]); await out(head(b"302 F",b"Location: "+loc+b"\r\nContent-Length: 0\r\n"))
    except (asyncio.IncompleteReadError,ConnectionError): ended["eof"]=ended.get("eof",0)+1
    except asyncio.CancelledError: pass
    finally: w.close()
class Rewrite(httpx2.AsyncBaseTransport):
    def __init__(s,port): s.port=port; s.t=httpx2.AsyncHTTPTransport()
    async def handle_async_request(s,q):
        hosts.append(str(q.url)); q.url=q.url.copy_with(scheme="http",host="127.0.0.1",port=s.port); return await s.t.handle_async_request(q)
    async def aclose(s): await s.t.aclose()
hosts=[]
async def main():
    srv=await asyncio.start_server(serve,"127.0.0.1",0); port=srv.sockets[0].getsockname()[1]
    def mk(**k):
        d=Path(tempfile.mkdtemp(dir=sys.argv[2])); rw=Rewrite(port)
        return ImageClient(ImagesConfig(directory=d,**k),transport=AsyncHTTPXTransport(transport=rw)),d,rw
    async def go(p,**k):
        c,d,rw=mk(**k); tracemalloc.start(); t=time.time()
        try: b=await c.get_bytes(H+"/p/i/"+p); s=("ok",len(b),b[:12])
        except Exception as e: s=(type(e).__module__+"."+type(e).__name__,str(e)[:150])
        pk=tracemalloc.get_traced_memory()[1]; tracemalloc.stop()
        fs=[f.name for f in d.rglob("*") if f.is_file()]
        print(f"{p[:14]:14}",s,"files",[f[:10] for f in fs],f"peak {pk>>20}MB {time.time()-t:.1f}s sent {sent.get(p,0)>>20}MB pool",rw.t._pool.connections,flush=True); await c.aclose()
    for p in ["ok","empty","short","longer","hugecl","chunkcut","nolen","truncgz","badgz","garbage","big404","big302","bigjson","bigok","bomb"]: await go(p)
    await go("stall",timeout=.5); await go("drip",timeout=.5)
    for loc in [b"https://[",b"https://images.scrydex.com:abc/x/y/ok",b"https://images.scrydex.com:99999/x/y/ok",b"https://images.scrydex.com:8443/x/y/ok",b"ftp://images.scrydex.com/a/b/ok",b"file:///etc/passwd",b"https://u:p@images.scrydex.com/x/y/ok",b"https://evil.com\\@images.scrydex.com/x/y/ok",b"https://images.scrydex.com\\@evil.com/x/y/ok",b"https://images.scrydex.com\\.evil.com/x/y/ok",b"https:///x/y/ok",b"https:x/y/ok",b"///evil.com/x",b"\\\\evil.com/x/y/ok",b"",b"\xff\xfe",b"HTTPS://IMAGES.SCRYDEX.COM/x/y/ok",b"https://images.scrydex.com./x/y/ok",b"data:image/png,xx",b"https://images.scrydex.com%2eevil.com/x"]:
        hosts.clear(); await go("L"+loc.hex()); print("   ^",loc,"reached",[h[:60] for h in hosts[1:]])
    # cookies
    c,d,rw=mk(); reqs.clear(); await c.get_bytes(H+"/p/i/ok"); await c.get_bytes(H+"/p/j/ok"); print("REQ2",reqs[1])
    # cancel
    c,d,rw=mk(); t=asyncio.create_task(c.get_bytes(H+"/p/i/slow")); await asyncio.sleep(.3); print("pool open",rw.t._pool.connections); t.cancel()
    try: await t
    except asyncio.CancelledError: print("cancelled; pool",rw.t._pool.connections,[*d.rglob("*")])
    await c.aclose()
    # close during
    for enabled in(1,):
        c,d,rw=mk(); t=asyncio.create_task(c.get_bytes(H+"/p/i/slow")); await asyncio.sleep(.3); await asyncio.gather(c.aclose(),c.aclose())
        try: await asyncio.wait_for(t,5)
        except BaseException as e: print("close during:",type(e).__module__,type(e).__name__,e)
    # close while connecting redirect / prune
    c,d,rw=mk(); t=asyncio.create_task(c.get_bytes(H+"/p/i/stall")); await asyncio.sleep(0); await c.aclose()
    try: await asyncio.wait_for(t,8)
    except BaseException as e: print("close at start:",type(e).__module__,type(e).__name__,e)
    c,d,rw=mk(); rs=await asyncio.gather(*[c.get_bytes(H+"/p/i/ok") for _ in range(150)],return_exceptions=True); print("150 same:",{type(r).__name__ for r in rs})
    srv.close()
asyncio.run(main())
