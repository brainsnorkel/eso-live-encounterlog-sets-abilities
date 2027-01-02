"""For each listed id of a named buff: which slotted ability goes with it."""
import glob,pickle,collections,sys
from concurrent.futures import ProcessPoolExecutor
W=[b"183049",b"267554"]
def one(p):
    ev,ids,names=pickle.load(open(p,"rb"))
    tot=collections.Counter(); both={w:collections.Counter() for w in W}; n={w:0 for w in W}; N=0; listed=collections.Counter()
    cls={w:collections.Counter() for w in W}; c={}
    ver=""; vers=collections.Counter()
    for e in ev:
        if e[1]=="L": ver=e[2]; c={}
        elif e[1]=="A": c[e[2]]=e[3]
        elif e[1]=="I":
            N+=1; bar=set(e[4])|set(e[5])
            for b in bar: tot[b]+=1
            for x in set(e[3]):
                if x in ids: listed[(ids[x],x.decode())]+=1
            for w in W:
                if w in e[3]:
                    n[w]+=1; cls[w][c.get(e[2])]+=1; vers[(w,ver[-4:])]+=1
                    for b in bar: both[w][b]+=1
    return tot,both,n,N,listed,cls,names,vers
if __name__=="__main__":
    T=collections.Counter(); B={w:collections.Counter() for w in W}; n=collections.Counter(); N=0; L=collections.Counter(); C={w:collections.Counter() for w in W}; names={}; V=collections.Counter()
    with ProcessPoolExecutor(8) as ex:
        for t,b,k,m,l,c,nm,v in ex.map(one,sorted(glob.glob("ev/*.pkl"))):
            T+=t; N+=m; L+=l; V+=v; names.update(nm)
            for w in W: B[w]+=b[w]; n[w]+=k[w]; C[w]+=c[w]
    print("PLAYER_INFO lines",N)
    for w in W:
        print(w,names.get(w),"listed",n[w],"classes",dict(C[w]))
        r=sorted(((B[w][a]/n[w] if n[w] else 0,B[w][a]/T[a],a) for a in B[w] if B[w][a]>50),key=lambda x:-x[1]*x[0]**.5)[:10]
        for x,y,a in r: print("   slotted in %.1f%% of listings; listed in %.1f%% of the builds that slot it (%d)  %s %s"%(100*x,100*y,T[a],a.decode(),names.get(a)))
    print(sorted(V.items()))
    for k,v in sorted(L.items(),key=lambda x:(x[0][0],-x[1])): print(k,v)
