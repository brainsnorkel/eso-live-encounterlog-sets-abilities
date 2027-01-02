import sys, glob, os, collections, csv, io
from concurrent.futures import ProcessPoolExecutor
IDS={b"183049",b"267554"}
def one(p):
    c=collections.Counter(); info={}; pl=set()
    for raw in open(p,"rb"):
        if b"EFFECT_CHANGED" in raw[:30]:
            q=raw.split(b",",17)
            if len(q)<17 or q[5] not in IDS: continue
            t=q[16].rstrip(); own = t==b"*" or t==q[6]
            tgt=q[6] if t==b"*" else t
            c[(q[5].decode(),q[2].decode(),"own" if own else ("other player" if q[6] in pl else "other unit"),tgt in pl)]+=1
        elif b"ABILITY_INFO" in raw[:30]:
            r=next(csv.reader(io.StringIO(raw.decode("utf-8","replace"))))
            if r[2].encode() in IDS: info[r[2]]=tuple(r[3:7])
        elif b",UNIT_ADDED," in raw[:30]:
            q=raw.split(b",",4)
            (pl.add if q[3]==b"PLAYER" else pl.discard)(q[2])
    return c,info
if __name__=="__main__":
    C=collections.Counter(); I=collections.Counter()
    with ProcessPoolExecutor(8) as ex:
        for c,i in ex.map(one,sorted(glob.glob(sys.argv[1]+"/*.log"))):
            C+=c
            for k,v in i.items(): I[(k,v)]+=1
    for k,v in sorted(C.items()): print(k,v)
    for k,v in I.items(): print(k,v)
