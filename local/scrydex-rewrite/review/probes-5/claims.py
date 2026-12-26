import sys,os; sys.path.insert(0,sys.argv[1])
import asyncio
from scenario import *
from scrydex.query import none_of, has_all
async def main():
    run=Scenario(sys.argv[2],sys.argv[3])
    st=lambda f: searched(f())
    async with run.client() as c:
        for k,f in {
          "limit101":lambda:c.search_cards(name="x",limit=101),"limit150":lambda:c.search_cards(name="x",limit=150),"limit 120 of exp":lambda:c.search_expansions(name="x",limit=101),
          "any_of()":lambda:c.search_cards(name=any_of()),"none_of()":lambda:c.search_cards(name=none_of()),"has_all()":lambda:c.search_cards(name=has_all()),"list any_of()":lambda:c.search_cards(subtypes=any_of()),
          "range inj":lambda:c.search_cards(hp=gte("1 TO *] OR name:[*"),limit=1),
          "big any":lambda:c.search_cards(id=any_of(*map(str,range(1100)))),"list":lambda:c.search_cards(local=True,subtypes=["a"]),"sur":lambda:c.search_cards(local=True,name="\ud800"),
        }.items(): await run.step(k,lambda f=f:searched(f()))
        await run.step("sweep",lambda:collect(c.get_all_expansions(),0))
        await run.step("exp cards",lambda:c.get_expansion_cards("me1"))
        await run.step("auto total exact str",lambda:searched(c.search_cards(expansion={"id":exact("me1"),"total":exact("130")})))
        await run.step("auto hp",lambda:searched(c.search_cards(expansion={"id":exact("me1")},hp=gte("9"))))
    await asyncio.sleep(.5)
    async with run.client(storage={"entity_ttl":0.3}) as c:
        await run.step("expired auto exp",lambda:searched(c.search_expansions(id=exact("me1"))))
async def g():
    try: await main()
    except BaseException:
        import traceback; traceback.print_exc()
    sys.stdout.flush(); os._exit(0)
asyncio.run(g())
