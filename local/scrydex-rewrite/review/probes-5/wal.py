import sys,asyncio,os,time; sys.path.insert(0,sys.argv[1]+"/src")
from scrydex.storage import ScrydexStorage
async def main():
    while time.time()<float(sys.argv[3]): pass
    s=ScrydexStorage(sys.argv[2])
    try:
        await s.connection(); 
        async with s.transaction(): await s.execute("select 1")
        await s.close(); print("ok")
    except BaseException as e: print(type(e).__name__,e)
    sys.stdout.flush(); os._exit(0)
asyncio.run(main())
