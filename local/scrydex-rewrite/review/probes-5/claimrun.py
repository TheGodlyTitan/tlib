import sys,json,pathlib,tempfile
W=pathlib.Path(sys.argv[1]); sys.path[:0]=[str(W/"scrydex-rewrite/tests"),str(W/"scrydex-rewrite/src")]
from parity import test_parity as T
from parity.server import serving
for name,py,src in(("OLD",T.OLD_PYTHON,W/"scrydex/src"),("NEW",sys.executable,W/"scrydex-rewrite/src")):
    f=pathlib.Path(tempfile.mkdtemp(prefix="r5",dir=W))
    with serving(T.served()) as a:
        out=T.run(py,src,f,str(pathlib.Path(__file__).with_name("claims.py")),str(W/"scrydex-rewrite/tests/parity"),a,str(f/"p.db"))
    for l in out.splitlines():
        d=json.loads(l); r=d.get("returned")
        if isinstance(r,dict) and "ids" in r: r={**r,"ids":len(r["ids"])}
        elif isinstance(r,list): r=len(r)
        q=[dict(x[1]).get("q",x[0]) for x in d["requests"]]
        print(name,d["step"],"|",r if r is not None else (d.get("raised"),(d.get("message")or"")[:110]),"|",q)
