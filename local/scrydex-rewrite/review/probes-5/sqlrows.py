import asyncio,sys,datetime as d,sqlite3
sys.path.insert(0,sys.argv[1]+"/tests")
from support.fake_api import FakeAPI
from support.cases import with_includes
from support.payloads import payload
from scrydex import PokemonClient
from scrydex.pokemon import *
from scrydex.query import *
import logging; logging.disable(50)
CARD=with_includes(payload("card")); X=CARD["expansion"]
def c(i,**k): return {**CARD,"id":i,"expansion_sort_order":int(i[1:]),**k}
rows=[c("c1",name="Pikachu 100%",hp="90",number="4"),c("c2",name="a_b\\c",hp="130",number="TG01"),c("c3",name='q"x é',hp=None,number="10a",subtypes=[]),
 c("c4",name="nul\0x",hp="360",number="100",subtypes=None,attacks=[]),c("c5",name="PIKACHU",hp="100",number="5",attacks=[])]
async def main():
    P="/pokemon/v1/expansions/%s/cards"%X["id"]
    api=FakeAPI({P:rows,"/pokemon/v1/cards":rows,"/pokemon/v1/expansions":[X]})
    cl=api.client(PokemonClient)
    await cl.get_expansion_cards(X["id"])
    async def s(label,local=True,**p):
        try:
            r=cl.pokemon.search_cards(local=local,**p) if hasattr(cl,"pokemon") else cl.search_cards(local=local,**p)
            ids=[x.id for x in await r.to_list()]
            print(label,ids,r.source,r.complete)
        except Exception as e: print(label,"!!",type(e).__module__,type(e).__name__,ascii(str(e))[:140])
    print({k:X.get(k) for k in("id","total","printed_total","release_date","is_online_only")}, CARD["national_pokedex_numbers"],CARD.get("converted_retreat_cost"))
    await s("pct",name=contains("%"));await s("under",name=contains("_"));await s("bs",name=contains("\\"));await s("quote",name=contains('"'))
    await s("case",name="pikachu");await s("exactcase",name=exact("pikachu"));await s("nul",name=contains("\0"));await s("nul exact",name=exact("nul\0x"));await s("nul2",name=contains("\0zzz"))
    await s("empty",name="");await s("sub missing",subtypes=missing());await s("sub exists",subtypes=exists());await s("att missing",attacks=missing());await s("att.name missing",**{"attacks.name":missing()});await s("att.name none",**{"attacks.name":none_of("zz")})
    await s("hp>=100",hp=gte(100));await s("hp>='100'",hp=gte("100"));await s("num<5",number=lt(5));await s("num==0",number=exact(0));await s("num==10",number=exact(10))
    await s("any mix",number=any_of("TG01",5));await s("any enum loose",number=any_of("1"))
    x={"id":exact(X["id"])}
    await s("int by str exact, auto",local=None,expansion={**x,"total":exact(str(X["total"]))}); await s("int by int",local=None,expansion={**x,"total":exact(X["total"])})
    await s("int range by str auto",local=None,expansion={**x,"total":gte("1")})
    await s("dex str",local=None,expansion=x,national_pokedex_numbers=exact(str(CARD["national_pokedex_numbers"][0])))
    await s("bool exact true",local=None,expansion={**x,"is_online_only":exact(False)});await s("bool str",local=None,expansion={**x,"is_online_only":exact("false")})
    y,m,dd=map(int,X["release_date"].replace("/","-").split("-"))
    D=d.date(y,m,dd)
    await s("date eq",expansion={"release_date":D});await s("date exact str api",local=None,expansion={**x,"release_date":exact(X["release_date"])});await s("date exact other",local=None,expansion={**x,"release_date":exact(D.isoformat())})
    await s("date gte datetime",local=None,expansion={**x,"release_date":gte(d.datetime(y,m,dd))});await s("date gte date",local=None,expansion={**x,"release_date":gte(D)});await s("date gte str",local=None,expansion={**x,"release_date":gte(D.isoformat())}); await s("date gte slash",local=None,expansion={**x,"release_date":gte(D.isoformat().replace('-','/'))})
    await s("list",subtypes=["a","b"]);await s("tuple any",subtypes=any_of(["a"]));await s("big",hp=gt(2**70));await s("surr",name="\ud800");await s("surr api",local=False,name="\ud800")
    await s("bytes",name=exact(b"x"))
    for n in (400,900,999,1000,1100,3000): await s(f"any {n}",id=any_of(*[f"z{i}" for i in range(n)]))
    for n in (400,1100): await s(f"has {n}",subtypes=has_all(*[f"z{i}" for i in range(n)]))
    await s("long like",name="x"*50001)
    await s("fetched future auto",local=None,expansion=x,fetched_at=before(d.datetime.now(d.UTC)+d.timedelta(1)))
    await s("fetched naive date auto",local=None,expansion=x,fetched_at=after(d.date.today()-d.timedelta(1)))
    await s("obj like",expansion="a"); await s("obj exists",images=exists())
    api.requests.clear(); await s("range inj",local=False,hp=gt("1 TO *} OR name:{*")); print(api.requests)
    print(sqlite3.sqlite_version)
    await cl.close()
async def g():
    import os,traceback
    try: await main()
    except BaseException: traceback.print_exc()
    sys.stdout.flush(); os._exit(0)
asyncio.run(g())
