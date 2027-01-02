"""What comes with 267554 at its gained and faded lines (ability names only), and per-player consistency of slotted against listed."""
import glob,pickle,collections,csv,io,os
from concurrent.futures import ProcessPoolExecutor
def one(p):
    if os.path.getsize(p)==0: return None
    b=os.path.basename(p)[:-4]; ev,ids,nm=pickle.load(open("ev/"+b+".pkl","rb"))
    if b"267554" not in nm: return None
    want=collections.defaultdict(set)
    n=0
    for e in ev:
        if e[1]=="E" and e[4]==b"267554" and e[3] in "GF": want[e[0]].add((e[2],e[3]))
    G=collections.Counter(); 
    if want:
        for raw in open(p,"rb"):
            i=raw.find(b",")
            if raw[i+1:i+4]!=b"EFF": continue
            ms=int(raw[:i])
            for d in (0,):
                if ms in want:
                    q=raw.split(b",",17)
                    if len(q)<17: continue
                    t=q[16].rstrip(); t=q[6] if t==b"*" else t
                    for u,ch in want[ms]:
                        if u==t: G[(ch,q[2][:1].decode(),nm.get(q[5]),q[5].decode())]+=1
    pc=collections.Counter()
    for e in ev:
        if e[1]=="I":
            bar=set(e[4])|set(e[5])
            if any(nm.get(x) in("Werewolf Berserker","Pack Leader","Werewolf Transformation") for x in bar): pc[(tuple(sorted(nm.get(x) for x in bar if nm.get(x) in("Werewolf Berserker","Pack Leader","Werewolf Transformation"))),b"267554" in e[3])]+=1
    return G,pc
if __name__=="__main__":
    G=collections.Counter(); P=collections.Counter(); K=collections.Counter()
    with ProcessPoolExecutor(8) as ex:
        for r in ex.map(one,sorted(glob.glob("../corpus/*.log"))):
            if r: 
                G+=r[0]; P+=r[1]; K[(any(k[1] for k in r[1]),any(not k[1] for k in r[1]))]+=1
    for ch in "GF":
        print(ch,[(k[1:],v) for k,v in G.most_common(80) if k[0]==ch][:16])
    print(P); print("logs (any listed, any slotted but not listed)",K)
