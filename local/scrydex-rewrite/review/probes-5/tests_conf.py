from support.cases import with_includes
from support.payloads import payload
CARD=with_includes(payload("card")); EXPANSION=payload("card")["expansion"]
def cards(count,start=0): return [{**CARD,"id":f"card-{n:04}","expansion_sort_order":n} for n in range(start,start+count)]
