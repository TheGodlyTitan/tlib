# Unproven entries of run 001

Written on 2026-12-23. The reports hold 32 unproven entries in 25 modules:
9 serious, 6 cheap, 4 unavailable, 13 dropped.

Of the 9 serious ones, **8 are proven, at least in part, and 1 is disproved**. Only U-01 and
U-02 are likely to hurt anyone. A label says what an entry *could* do. The
suggested severity says how it turned out. One cheap entry, U-09, was already proven.

**None of this has been verified by a second agent.** The code tested is the
snapshot, which has the same source as the repository. No source, test or report was changed.

## Proven, to verify before fixing

| ID | Module | Problem | Suggested severity |
|---|---|---|---|
| U-01 | [messages.segments](modules/messages.segments.md) | A backslash lets a path value reach another path on a Windows server, credential included | medium |
| U-02 | [messages.options](modules/messages.options.md) | An empty idempotency key makes a `POST` repeat with no protection | medium or low |
| U-03 | [adapters.generics](modules/adapters.generics.md) | A default written as text gives dictionaries, not models, with no error | low |
| U-04 | [binding.generics](modules/binding.generics.md) | A `type` alias in a generic component gives dictionaries, with no error | low |
| U-05 | [adapters.generics](modules/adapters.generics.md) | Two generic bases: one field stays a dictionary, with no error | low |
| U-06 | [engine.parts](modules/engine.parts.md) | An async file raises a bare `TypeError` after the request has started | low |
| U-07 | [clients.base](modules/clients.base.md) | An `AsyncClient` used in a second `asyncio.run` raises a bare `RuntimeError` | low |
| U-08 | [messages.addresses](modules/messages.addresses.md) | A value for a port placeholder can name another host | low |
| U-09 | [adapters.structure](modules/adapters.structure.md) | An enum's `_missing_` lets a raw `KeyError` out | low |

U-03, U-04, U-05 and U-09 still happen with the planned adapter and binding fixes applied.

## All entries

### Serious

| Module | Entry | Result |
|---|---|---|
| [messages.segments](modules/messages.segments.md) | A backslash in a path value is sent as `%5C`, which some servers read as a separator | **Proven**, U-01 |
| [messages.options](modules/messages.options.md) | `idempotency_key=""` makes a `POST` count as safe to repeat | **Proven**, U-02 |
| [adapters.generics](modules/adapters.generics.md) | A type parameter's default written as text is not resolved | **Proven**, U-03 |
| [binding.generics](modules/binding.generics.md) | A `type` alias inside a generic component is not opened | **Proven**, U-04 |
| [adapters.generics](modules/adapters.generics.md) | Two bases that each fill one parameter are not combined | **Proven** for one shape, U-05 |
| [engine.parts](modules/engine.parts.md) | An async file object passes the upload check | **Proven**, U-06 |
| [clients.base](modules/clients.base.md) | An `AsyncClient` reused across `asyncio.run` calls may fail on renewal | **Proven**, U-07, and wider than the entry says |
| [messages.addresses](modules/messages.addresses.md) | A placeholder in a host can change which host is called | **Proven** for a port placeholder, U-08. No credential leaves |
| [messages.stream](modules/messages.stream.md) | `close()` from another thread while a loop is reading | **Disproved** here, see below |

### Cheap

| Module | Entry | Note |
|---|---|---|
| [adapters.structure](modules/adapters.structure.md) | An enum whose `_missing_` raises something other than `ValueError` | Already proven by the verifier, and rerun now: a raw `KeyError` on both Pythons. No finding owns it, so it is in no plan. See U-09 |
| [adapters.stdlib](modules/adapters.stdlib.md) | A timing test failed once during a mutation run | Repeat it under load |
| [binding.hints](modules/binding.hints.md) | `enclosed_names` may not be needed | Search for an annotation that fails without it |
| [messages.async_stream](modules/messages.async_stream.md) | A closer that raises would hide the error that came first | Use a closer that raises. Whether HTTPX2 can really do so is the open part |
| [messages.method](modules/messages.method.md) | `QUERY` is not repeated automatically | Read the published specification. Today's behavior is the cautious one |
| [errors.transport](modules/errors.transport.md) | httpx2 2.0.0 was not tried | An environment exists. E1 was already confirmed on 2.0.0 as transports.httpx_messages-02. Only the error causes are left |

### Unavailable

| Module | Entry | Note |
|---|---|---|
| [messages.segments](modules/messages.segments.md) | `..;` is sent as it is, and Tomcat may read it as `..` | Would be serious. Needs Java and Tomcat, which are not installed here. Windows' HTTP server leaves `..;` alone |
| [codecs.xml_builder](modules/codecs.xml_builder.md) | Entity expansion with Expat older than 2.4.1 | Would be serious. Both Pythons here carry 2.7 |
| [messages.stream](modules/messages.stream.md) | Reading after `close()` on Linux | No Linux here |
| [transports.httpx_messages](modules/transports.httpx_messages.md) | HTTP/2 was not run | `h2` and an HTTP/2 server are not installed |

### Drop

| Module | Entry | Reason |
|---|---|---|
| [adapters.generics](modules/adapters.generics.md) | `Callable[[T], int]` and `tuple[*Ts]` stay unfilled | No type that is decoded from JSON needs them |
| [adapters.structure](modules/adapters.structure.md) | Large decimals lose digits | Covered by adapters.parsing-01 |
| [adapters.structure](modules/adapters.structure.md) | Verifier's note on large decimals | A pointer to the entry above, not a new concern |
| [auth.api_key](modules/auth.api_key.md) | An API might put a placeholder key in its next links | No such API is known, and it would fail loudly with a 401 |
| [binding.generics](modules/binding.generics.md) | `Unpack[Ts]` and `Callable[[T], int]` are not looked into | No response model has that shape |
| [binding.resolve](modules/binding.resolve.md) | A subclass of `RequestOptions` is not seen as options | A design choice. Nothing subclasses it |
| [codecs.csv_codec](modules/codecs.csv_codec.md) | A blank line before the header gives a misleading message | Already refused with an error. Only the wording is off |
| [codecs.form_codec](modules/codecs.form_codec.md) | `punycode` or `utf-16` on a form response | No server is known to send one, and codecs.form_codec-02 covers the charset question |
| [codecs.xml_codec](modules/codecs.xml_codec.md) | How often APIs send unusual charsets with XML | About severity only. The fault is codecs.xml_codec-01 |
| [engine.hops](modules/engine.hops.md) | A 303 keeps `Content-Encoding` on a request with no body | Minor. No server was found that minds |
| [messages.lines](modules/messages.lines.md) | `decode_text` lets a raw `UnicodeError` out | Covered by messages.text-01 |
| [messages.response](modules/messages.response.md) | How many APIs send the odd `Link` forms | About severity only. The fault is messages.response-01 |
| [testing.chunks](modules/testing.chunks.md) | Assigning to `CHUNK_SIZE` changes nothing | A question for the owner, with no known user |

## Evidence

The scripts are at the end.

### U-01: A backslash in a path value

`encode_segment` refuses `../admin` because "a server that decodes the path would
read one as another path". It lets `..\admin` through. The server here is .NET's
`HttpListener`, on Windows' own HTTP service. A value from a user can so reach another
resource with the client's credential.

Not tested: IIS and ASP.NET Core. Servers that keep `%5C` as text are not affected.
A fix could split on both `/` and `\` when looking for `..`, which still allows `a\b`.

Output, the same on 3.12 and 3.14:

```
'report.txt'         sent /v1/files/report.txt               server resource /v1/files/report.txt auth Bearer KEY
'../admin'           RequestValidationError: 'name' cannot be sent: '../admin' is not a path value: it is empty, '.' or '..', or has su
'..\\admin'          sent /v1/files/..%5Cadmin               server resource /v1/admin            auth Bearer KEY
'..\\..\\admin'      sent /v1/files/..%5C..%5Cadmin          server resource /admin               auth Bearer KEY
'a\\..\\..\\admin'   sent /v1/files/a%5C..%5C..%5Cadmin      server resource /v1/admin            auth Bearer KEY
'a\\b'               sent /v1/files/a%5Cb                    server resource /v1/files/a/b        auth Bearer KEY
```

### U-02: An empty idempotency key

`may_repeat` asks whether the key is `None`, so an empty one counts. The server
always answers 503 here. Each repeat goes out with a blank header, so a server that
ignores a blank key would act three times. That last step depends on the API and was
not shown on a real one. With no key given, Endpoint generates one, which is safe.

Output, the same on 3.12 and 3.14:

```
no header declared                 sent 1 time(s), keys [None] InternalServerError
generated key                      sent 3 time(s), keys ['e00979...', 'e00979...', 'e00979...'] InternalServerError
idempotency_key=""                 sent 3 time(s), keys ['', '', ''] InternalServerError
headers={"Idempotency-Key": ""}    sent 3 time(s), keys ['', '', ''] InternalServerError
```

### U-03 and U-05: Text default, and two generic bases

Line 1 is the control. In line 3, `L` is used without its argument. Pyright
accepts the file. Strict mypy asks for the missing argument of `L`. With `L[User]`
written out, both fields are built correctly.

Output, the same on 3.12 and 3.14:

```
default=Card   SubX(items=[Card(id=1)])
default="Card" SubD(items=[{'id': 1}])
bare first base Both(a=Card(id=1), b={'name': 'x'})
```

### U-04: A `type` alias inside a generic component

Pyright accepts the alias. Mypy refuses it (`All type parameters should be
declared`), which is why this is low.

Output, the same on 3.12 and 3.14:

```
plain  -> [Card(id=1)]
aliased-> [{'id': 1}]
```

### U-06: An async file object

The error is a bare `TypeError`, not an `EndpointError`. The server had already
received the start of a request. The file here is a small stand-in with
`async def read`, not a real async file library.

Output, the same on 3.12 and 3.14:

```
async file !! builtins TypeError object of type 'coroutine' has no len() | requests received: 1
tuple !! builtins TypeError object of type 'coroutine' has no len() | requests received: 2
blocking !! builtins TypeError object of type 'coroutine' has no len()
```

### U-07: A second `asyncio.run`

The first script uses a mock transport and renews in both runs, as the entry
suspected. The second uses the real transport with no renewal at all, and fails too: the
connection pool belongs to the first loop. So this use does not work today, whatever the
lock does. `docs/execution.md` ("Event loops") does not say so. A line there may be enough.

Output, the same on 3.12 and 3.14:

```
first run : [{}, {}, {}, {}]
second run: [{}, 'RuntimeError: <asyncio.locks.Lock object at 0x00000258D0C18D70 [locked]> is bound to', 'RuntimeError: <asyncio.locks.Lock object at 0x00000258D0C18D70 [locked]> is bound to', 'RuntimeError: <asyncio.locks.Lock object at 0x00000258D0C18D70 [locked]> is bound to']
```

Output, the same on 3.12 and 3.14:

```
run 1 {}
run 2 !! builtins RuntimeError Event loop is closed
run 3 {}
```

### U-08: A placeholder in a host

The request goes to `evil.test` when the placeholder stands for the port, or
directly follows the host. The client's credential is **not** sent, but the body and the
caller's own headers would be. No caller in the repository writes such a path. Inside
`https://{region}.api.test` the host keeps its suffix.

Output, the same on 3.12 and 3.14:

```
url region=x@evil.test             https://x@evil.test.api.test/x | host: evil.test.api.test | auth sent: False
url port=@evil.test                https://api.test:@evil.test/x | host: evil.test | auth sent: False
own host, port=@evil.test (HOST)   https://api.test@evil.test/y | host: evil.test | auth sent: False
own host, x=:1@evil.test           https://api.test:1@evil.test/y | host: evil.test | auth sent: False
control: plain own host            https://api.test/@evil.test | host: api.test | auth sent: True
```

### U-09: An enum's `_missing_`

`StdlibAdapter().convert("blue", Color)`, where `_missing_` looks the value up in a
dictionary, on 3.12 and 3.14:

```
'r' -> Color.RED
'blue' !! KeyError 'blue' | EndpointError: False
```

### Disproved: `close()` from another thread

40 streams for each Python, closed by a second thread at different moments, half from a slow server and half from
a fast one. Every loop raised `TransportError`. None crashed, hung or ended early without an
error, and the client still worked afterwards. Windows only, with chunked bodies.

```
(('slow', 'endpoint.errors.transport.TransportError:'), 20)
(('fast', 'endpoint.errors.transport.TransportError:'), 20)
client still works: 32768
```

## Scripts

Run with `PYTHONPATH` set to `endpoint/src`, httpx2 2.18.1 installed.
`slash.py` needs Windows and `server.ps1` beside it.

<details><summary>slash.py</summary>

```python
"""A backslash in a path value, sent by Endpoint to Windows' HTTP server (http.sys)."""
import subprocess
from endpoint import *
p=subprocess.Popen(["powershell.exe","-NoProfile","-ExecutionPolicy","Bypass","-File","server.ps1"],stdout=subprocess.PIPE,text=True); assert p.stdout.readline().strip()=="ready"
class Files(Namespace[dict]):
    @operation.get("/files/{name}")
    def get(self, name: str) -> dict: ...
class Api(Client):
    HOST="http://localhost:18231"
    @namespace("/v1")
    def store(self) -> Files: ...
try:
    api=Api(auth=BearerAuth("KEY"),retry=None)
    for name in ["report.txt","../admin","..\\admin","..\\..\\admin","a\\..\\..\\admin","a\\b"]:
        try: r=api.store.get(name); print(f"{name!r:20} sent {r['raw']:34} server resource {r['resource']:20} auth {r['auth']}")
        except Exception as e: print(f"{name!r:20} {type(e).__name__}: {str(e)[:90]}")
finally:
    try: api.request("GET","/stop",dict)
    except Exception: pass
    try: p.wait(5)
    except Exception: p.kill()
```

</details>

<details><summary>server.ps1</summary>

```powershell
$l=New-Object System.Net.HttpListener; $l.Prefixes.Add("http://localhost:18231/"); $l.Start(); [Console]::Out.WriteLine("ready")
while($true){ $x=$l.GetContext(); $p=$x.Request.Url.AbsolutePath
 $b=[Text.Encoding]::UTF8.GetBytes("{""raw"":""$($x.Request.RawUrl)"",""resource"":""$p"",""auth"":""$($x.Request.Headers['Authorization'])""}")
 $x.Response.ContentType="application/json"; $x.Response.OutputStream.Write($b,0,$b.Length); $x.Response.Close(); if($p -eq "/stop"){break} }
$l.Stop()
```

</details>

<details><summary>key.py</summary>

```python
"""An empty idempotency key: is a POST repeated, and what is on the wire?"""
import http.server, threading
from endpoint import *
seen=[]
class H(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(s,*a): pass
    def do_POST(s):
        s.rfile.read(int(s.headers.get("content-length",0))); seen.append(s.headers.get("Idempotency-Key"))
        s.send_response(503); s.send_header("Content-Length","0"); s.end_headers()
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
def api(header):
    class Api(Client):
        HOST=f"http://127.0.0.1:{srv.server_port}"
        IDEMPOTENCY_HEADER=header
    return Api(retry=RetryPolicy(max_attempts=3,base_delay=0) if "max_attempts" in RetryPolicy.__init__.__code__.co_varnames else RetryPolicy(3,base_delay=0))
for label,header,opt in [("no header declared",None,RequestOptions()),("generated key","Idempotency-Key",RequestOptions()),('idempotency_key=""',"Idempotency-Key",RequestOptions(idempotency_key="")),('headers={"Idempotency-Key": ""}',"Idempotency-Key",RequestOptions(headers={"Idempotency-Key":""}))]:
    seen.clear()
    try: api(header).request("POST","/pay",None,body={"n":1},options=opt)
    except Exception as e: err=type(e).__name__
    print(f"{label:34} sent {len(seen)} time(s), keys {[k if k is None or not k else k[:6]+'...' for k in seen]} {err}")
```

</details>

<details><summary>gen2.py</summary>

```python
from dataclasses import dataclass
from typing import Generic, TypeVar
from typing_extensions import TypeVar as TV
from endpoint.adapters import StdlibAdapter
@dataclass
class Card: id: int
@dataclass
class User: name: str
X=TV("X",default=Card); D=TV("D",default="Card"); T=TypeVar("T"); U=TypeVar("U")
@dataclass
class PageX(Generic[X]): items: list[X]
@dataclass
class SubX(PageX): pass
@dataclass
class PageD(Generic[D]): items: list[D]
@dataclass
class SubD(PageD): pass
@dataclass
class Pair(Generic[T,U]):
    a: T
    b: U
@dataclass
class L(Pair[Card,U],Generic[U]): pass
@dataclass
class R(Pair[T,User],Generic[T]): pass
@dataclass
class Both(L,R[Card]): pass
a=StdlibAdapter()
print("default=Card  ",a.convert({"items":[{"id":1}]},SubX))
print('default="Card"',a.convert({"items":[{"id":1}]},SubD))
print("bare first base",a.convert({"a":{"id":1},"b":{"name":"x"}},Both))
```

</details>

<details><summary>alias.py</summary>

```python
from dataclasses import dataclass
from endpoint import Client, Namespace, namespace, operation
from endpoint.testing import MockTransport, Route
@dataclass
class Card:
    id: int
class Base[T](Namespace[T]):
    type Rows = list[T]
    @operation.get("/a")
    def aliased(self) -> Rows: ...
    @operation.get("/a")
    def plain(self) -> list[T]: ...
class Cards(Base[Card]): ...
class Api(Client):
    HOST = "https://api.test"
    @namespace("/c")
    def cards(self) -> Cards: ...
if __name__ == "__main__":
    api = Api(transport=MockTransport([Route.json("GET","/c/a",[{"id":1}])]))
    print("plain  ->", api.cards.plain()); 
    try: print("aliased->", api.cards.aliased())
    except Exception as e: print("aliased!!",type(e).__name__,e)
```

</details>

<details><summary>upload.py</summary>

```python
"""An async file object given to a multipart upload."""
import asyncio, http.server, threading, warnings
from endpoint import *
warnings.simplefilter("always")
got=[]
class H(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(s,*a): pass
    def do_POST(s):
        got.append(s.rfile.read(int(s.headers.get("content-length",0)))); s.send_response(204); s.end_headers()
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
class AFile:
    name="a.bin"
    async def read(self,n=-1): return b"DATA"
class Api(AsyncClient): HOST=f"http://127.0.0.1:{srv.server_port}"
class Sync(Client): HOST=Api.HOST
async def main():
    async with Api() as api:
        for label,part in [("async file",AFile()),("tuple",("a.bin",AFile()))]:
            try: await api.request("POST","/up",None,body={"f":part},media_type="multipart/form-data"); print(label,"sent",got[-1][:160])
            except Exception as e: print(label,"!!",type(e).__module__,type(e).__name__,str(e)[:120], "| requests received:",len(got))
asyncio.run(main())
try: Sync().request("POST","/up",None,body={"f":AFile()},media_type="multipart/form-data")
except Exception as e: print("blocking !!",type(e).__module__,type(e).__name__,str(e)[:120])
```

</details>

<details><summary>loops.py</summary>

```python
"""One AsyncClient reused across asyncio.run calls, with contended renewal."""
import asyncio
from endpoint import *
from endpoint.testing import AsyncMockTransport
class Auth:
    n=0
    def apply(s,r): return r.with_headers({"Authorization":str(s.n)})
    async def refresh(s,resp): await asyncio.sleep(.02); s.n+=1; return True
auth=Auth(); limit=1
def answer(r): return Response(200 if int(r.headers["Authorization"])>=limit else 401,{},b"{}",r)
class Api(AsyncClient): HOST="https://api.test"
api=Api(auth=auth,transport=AsyncMockTransport(fallback=answer))
async def burst(): return await asyncio.gather(*(api.request("GET","/x",dict) for _ in range(4)),return_exceptions=True)
print("first run :",[type(x).__name__ if isinstance(x,Exception) else x for x in asyncio.run(burst())])
limit=2
r=asyncio.run(burst()); print("second run:",[f"{type(x).__name__}: {str(x)[:70]}" if isinstance(x,Exception) else x for x in r])
```

</details>

<details><summary>loops2.py</summary>

```python
"""Does a client on the real transport survive a second asyncio.run without contention?"""
import asyncio, http.server, threading
from endpoint import *
class H(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(s,*a): pass
    def do_GET(s): s.send_response(200); s.send_header("Content-Type","application/json"); s.send_header("Content-Length","2"); s.end_headers(); s.wfile.write(b"{}")
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),H); srv.daemon_threads=True; threading.Thread(target=srv.serve_forever,daemon=True).start()
class Api(AsyncClient): HOST=f"http://127.0.0.1:{srv.server_port}"
api=Api()
async def one(): return await api.request("GET","/x",dict)
for i in range(3):
    try: print("run",i+1,asyncio.run(one()))
    except Exception as e: print("run",i+1,"!!",type(e).__module__,type(e).__name__,str(e)[:100])
```

</details>

<details><summary>host.py</summary>

```python
"""Can a placeholder in a host move a credential to another host?"""
from endpoint import *
from endpoint.testing import MockTransport
from urllib.parse import urlsplit
class Sub(Namespace[dict]):
    HOST = "https://{region}.api.test"
class Port(Namespace[dict]):
    HOST = "https://api.test:{port}"
def go(label, f):
    t = MockTransport(fallback=lambda r: Response(204, {}, b"", r))
    class Api(Client):
        HOST = "https://api.test"
        @namespace("/a")
        def sub(self) -> Sub: ...
        @namespace("/b")
        def port(self) -> Port: ...
    try:
        f(Api(transport=t, auth=BearerAuth("SECRET"))); r = t.calls[-1].request if hasattr(t.calls[-1],"request") else t.calls[-1]
        print(f"{label:34}", r.url, "| host:", urlsplit(r.url).hostname, "| auth sent:", "SECRET" in str(dict(r.headers)))
    except Exception as e: print(f"{label:34} !!", type(e).__name__, str(e)[:110])
go("url region=x@evil.test", lambda a: a.request("GET", "https://{region}.api.test/x", None, path_params={"region": "x@evil.test"}))
go("url port=@evil.test", lambda a: a.request("GET", "https://api.test:{port}/x", None, path_params={"port": "@evil.test"}))
go("own host, port=@evil.test (HOST)", lambda a: a.request("GET", "https://api.test{x}/y", None, path_params={"x": "@evil.test"}))
go("own host, x=:1@evil.test", lambda a: a.request("GET", "https://api.test{x}/y", None, path_params={"x": ":1@evil.test"}))
go("control: plain own host", lambda a: a.request("GET", "https://api.test/{x}", None, path_params={"x": "@evil.test"}))
```

</details>

<details><summary>missing.py</summary>

```python
from enum import Enum
from endpoint.adapters import StdlibAdapter
from endpoint.errors import EndpointError
class Color(Enum):
    RED = "red"
    @classmethod
    def _missing_(cls, value): return {"r": cls.RED}[value]
for v in ("r","blue"):
    try: print(repr(v), "->", StdlibAdapter().convert(v, Color))
    except Exception as e: print(repr(v), "!!", type(e).__name__, e, "| EndpointError:", isinstance(e, EndpointError))
```

</details>

<details><summary>closer.py</summary>

```python
"""close() from another thread while a loop reads a slow body. argv: chunk mode."""
import sys, threading, time, http.server
from endpoint import *
class H(http.server.BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    def log_message(s,*a): pass
    def do_GET(s):
        s.send_response(200); s.send_header("Transfer-Encoding","chunked"); s.end_headers()
        try:
            for i in range(int(s.path[1:].split("-")[0])): s.wfile.write(b"4000\r\n"+b"x"*0x4000+b"\r\n"); s.wfile.flush(); time.sleep(float(s.path.split("-")[1]))
            s.wfile.write(b"0\r\n\r\n")
        except OSError: pass
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),H); srv.daemon_threads=True; threading.Thread(target=srv.serve_forever,daemon=True).start()
class Api(Client): HOST=f"http://127.0.0.1:{srv.server_port}"
from collections import Counter
out=Counter()
with Api(timeout=3) as api:
    for i in range(40):
        path,delay=(("/2000-0",.002+i*.0005) if i%2 else ("/20-0.02",.05))
        st=api.request("GET",path,Stream); size=0; t0=time.time()
        k=threading.Timer(delay,st.close); k.start()
        try:
            for c in st: size+=len(c)
            full=int(path[1:].split("-")[0])*0x4000
            res="complete" if size==full else "ENDED EARLY, NO ERROR"
        except Exception as e: res=f"{type(e).__module__}.{type(e).__name__}: {str(e)[:60]}"
        k.join(); out[("fast" if i%2 else "slow",res.split(" GET ")[0][:95])]+=1
        if time.time()-t0>2.5: out["blocked over 2.5 s"]+=1
    print(*out.items(),sep="\n"); st=api.request("GET","/2-0",Stream); print("client still works:",len(st.read().content))
```

</details>
