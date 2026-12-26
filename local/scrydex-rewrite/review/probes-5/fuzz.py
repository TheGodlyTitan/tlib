import json,sys,datetime as d
from scrydex.pokemon.models import PokemonCard
from scrydex.pokemon import Rarity, Supertype
from scrydex import mtg
from scrydex.query import *
try:
    from scrydex.query import SearchQuery
except ImportError:
    from scrydex.query.query import SearchQuery
import scrydex.query as Q
import logging; logging.disable(50)
vals=["a","",'q"x',"b\\","x\\\"","*","a*","a?","OR","AND","NOT","TO",">5","<5","=x","a:b","(a","a)","[1 TO 2]","100%","a_b","é","\0","a\0b","\u3000x","\ud800","2023/01/01",5,5.5,-1,True,None,float("nan"),2**70,d.date(2023,1,1),d.datetime(2023,1,1),Rarity.RARE,Supertype.POKEMON,mtg.Rarity.COMMON,["a","b"],("a",),{"a":1},{},b"x","1] OR name:[* ","x TO *} rarity:{*",]
fields=["name","hp","subtypes","rarity","attacks.name","expansion.id","expansion.release_date","national_pokedex_numbers","nmae","name.x","attacks.cost","variants.prices","variants.prices.x","name' OR 1","","expansion.","expansion"," name"]
one=["exact","startswith","endswith","contains","gt","gte","lt","lte","before","after"]
many=["any_of","none_of","has_all"]
out={}
def show(f):
    try: return repr(f())
    except Exception as e: return f"{type(e).__name__}: {e} {getattr(e,'suggestions',None)}"
def put(label,p):
    try: q=SearchQuery(PokemonCard,p)
    except Exception as e:
        out[label]=f"{type(e).__name__}: {e} {getattr(e,'suggestions',None)}";return
    out[label]=[show(q.to_q),show(q.to_sql),show(q.scope),show(q.mode_stable),show(q.local_only)]
for f in fields:
    for v in vals:
        put(f"{f}|{v!r}",{f:v})
        for o in one: put(f"{f}|{o}({v!r})",{f:getattr(Q,o)(v)})
        for o in many:
            put(f"{f}|{o}({v!r},'z',7)",{f:getattr(Q,o)(v,'z',7)})
        put(f"{f}|between({v!r})",{f:between(v,"z")})
    for o in many: put(f"{f}|{o}()",{f:getattr(Q,o)()})
    put(f"{f}|exists",{f:exists()}); put(f"{f}|missing",{f:missing()})
put("empty",{}); put("multi",{"name":"b","expansion":{"id":exact("x"),"name":"q"},"hp":gt(3)})
put("dup",{"expansion.id":exact("a"),"expansion":{"id":any_of("a","b")}})
put("intkey",{"expansion":{5:"x"}})
json.dump(out,open(sys.argv[1],"w"))
