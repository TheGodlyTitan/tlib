import sys,asyncio,tempfile,shutil,os
from pathlib import Path
sys.path.insert(0,sys.argv[1]+"/src")
from endpoint import Response
from endpoint.testing import AsyncMockTransport
from scrydex.config import ImagesConfig
from scrydex.images import *
H="https://images.scrydex.com"
def h(r): return Response(200,{"content-type":"image/png"},("IMG "+r.url).encode(),r)
U=["/pokemon/me1-1/NUL","/pokemon/me1-1/CON","/pokemon/me1-1/COM1","/pokemon/me1-1/nul.png","/pokemon/NUL/large","/pokemon/CON/large","/NUL/a/b","/pokemon/COM¹/large","/pokemon/me1-1/a*b","/pokemon/me1-1/a|b","/pokemon/me1-1/a<b",'/pokemon/me1-1/a"b',"/pokemon/me1-1/CONIN$","/pokemon/me1-1/"+"x"*300,"/pokemon/me1-1/"+"x"*240,"/pokemon/"+"y"*200+"/large","/pokemon/%2e%2e/large","/pokemon/me1-1/a%2Fb","/pokemon/me1-1/large%00","/pokemon//me1-1/large"," /pokemon/me1-1/large","/pokemon/me1-1/lar\tge","/pokemon/me1-1/é","/pokemon/me1-1/%C3%A9","/pokemon/me1-1/é","/pokemon/me1-1/.PART","/pokemon/me1-1/x.PART","/pokemon/me1-1/\ud800"]
async def one(u,**k):
    d=Path(tempfile.mkdtemp(dir=sys.argv[2])); t=AsyncMockTransport(fallback=h)
    c=ImageClient(ImagesConfig(directory=d),transport=t)
    try:
        r=await c.get_bytes(u); r2=await c.get_bytes(u); s=("ok",len(r),r==r2,"calls",len(t.calls))
    except Exception as e: s=(type(e).__name__,str(e)[:110],"calls",len(t.calls))
    fs=[p.relative_to(d).as_posix()[-60:] for p in d.rglob("*") if p.is_file()]
    print(ascii(u[27:][:40]),"->",ascii(s),ascii(fs))
async def pair(a,b):
    d=Path(tempfile.mkdtemp(dir=sys.argv[2])); t=AsyncMockTransport(fallback=h)
    c=ImageClient(ImagesConfig(directory=d),transport=t)
    try:
        await c.get_bytes(a); r=await c.get_bytes(b); print("PAIR",ascii(a),"|",ascii(b),"->",r[:80],len(t.calls))
    except Exception as e: print("PAIR",a,b,type(e).__name__,e)
async def main():
    for u in U: await one(H+u)
    for u in [" "+H+"/pokemon/me1-1/large","HTTPS://IMAGES.SCRYDEX.COM/pokemon/me1-1/large",H+":443/pokemon/me1-1/large",H+":8443/pokemon/me1-1/large",H+":abc/pokemon/me1-1/large",H+":99999/pokemon/me1-1/large","https://u:p@images.scrydex.com/pokemon/me1-1/large","https://evil.com\\@images.scrydex.com/a/b/c",H+"./a/b/c",H+"\n/a/b/c"]: await one(u)
    L=H+"/pokemon/me1-1/large"
    for b in [H+"/pokemon/ME1-1/large",L+"?v=2",L+"#x",H+":8443/pokemon/me1-1/large","https://u:p@images.scrydex.com/pokemon/me1-1/large"]: await pair(L,b)
    await pair(H+"/pokemon/longexpansion-1/large",H+"/pokemon/LONGEX~1/large")
asyncio.run(main())
