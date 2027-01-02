"""Reviewer E: is a copy that 3.1's rule leaves on contradicted by the next build line? And LISTED as a sign when another caster's copy came in between."""
import glob,pickle,collections
from concurrent.futures import ProcessPoolExecutor
BAD={b"220061",b"120015",b"120008",b"177885",b"120013",b"177886",b"163359",b"61763",b"171900",b"99787",b"154716",b"263873",b"264991",b"32950"}
def one(p):
    ev,ids,names=pickle.load(open(p,"rb"))
    c=collections.Counter(); col=collections.Counter(); hang=collections.Counter()
    # per unit life event lists
    life={}; lives=[]
    ms0=0; base=0; lastms=0; present={}
    for n,e in enumerate(ev):
        t=base+e[0]; k=e[1]
        if k=="L": life={}; base+=10**10
        elif k=="A": life[e[2]]=len(lives); lives.append([])
        elif k=="R": life.pop(e[2],None)
        elif k in "EID" and e[2] in life:
            if k=="E" and e[4] in BAD: continue
            lives[life[e[2]]].append((base+e[0],n)+tuple(e[1:]))
    for L in lives:
        # sort out deaths after their ms
        L=sorted(L,key=lambda x:(x[0],x[2]=="D",x[1]))
        on={}   # (aid,caster)-> (since, last sign, died since)
        for i,e in enumerate(L):
            k=e[2]
            if k=="E":
                key=(e[5],e[6]); 
                if e[4]=="F":
                    if key in on: del on[key]
                    else: on.pop((e[5],b"?"),None)
                else:
                    on.pop((e[5],b"?"),None)
                    if key not in on: on[key]=[e[0],"",0]
            elif k=="D":
                for key in list(on):
                    sign=None; other=False
                    for f in L[i+1:]:
                        if f[2]=="E" and f[5]==key[0]:
                            if key[1]==b"?" or f[6]==key[1]: sign=f[4]; break
                            if f[4]!="F": other=True
                        elif f[2]=="I" and key[0] in f[4] : sign="L"; break
                        elif f[2]=="I" and key[1]==b"?": sign="N"; break
                    if sign in("F","L"):
                        on[key][2]+=1; on[key][1]=sign
                        if sign=="L" and other: col[(ids[key[0]],key[0].decode(),"listed after another caster's gain")]+=1
                        c[("kept",ids[key[0]],key[0].decode(),sign,"named" if key[1]!=b"?" else "bare")]+=1
                    else:
                        c[("ended",ids[key[0]],key[0].decode(),str(sign),"named" if key[1]!=b"?" else "bare")]+=1
                        del on[key]
            elif k=="I":
                here=set(x for x in e[4] if x in ids and x not in BAD)
                for key,v in list(on.items()):
                    if key[1]==b"?":
                        if key[0] not in here: del on[key]; c[("bareend",ids[key[0]],key[0].decode())]+=1
                    else:
                        c[("at",ids[key[0]],key[0].decode(),key[0] in here,"after a kept death" if v[2] else "no death")]+=1
                for a in here-{x[0] for x in on}: on[(a,b"?")]=[e[0],"",0]
        for key,v in on.items():
            if L: hang[(ids[key[0]],key[0].decode(),"kept" if v[2] else "plain")]+=1
    return c,col,hang
if __name__=="__main__":
    C=collections.Counter(); K=collections.Counter(); H=collections.Counter()
    with ProcessPoolExecutor(8) as ex:
        for a,b,h in ex.map(one,sorted(glob.glob("ev/*.pkl"))): C+=a; K+=b; H+=h
    print("named copy on at a build line: listed / not listed, without and after a kept death")
    A=collections.defaultdict(lambda:[0,0,0,0])
    for k,v in C.items():
        if k[0]=="at": A[k[1:3]][(0 if k[3] else 1)+(2 if k[4]!="no death" else 0)]+=v
    for k,v in sorted(A.items(),key=lambda x:-sum(x[1])):
        if sum(v)>=30: print("  ",k,"no death: listed %d not %d | after kept death: listed %d not %d"%tuple(v))
    print("LISTED sign with another caster's gain between",K.most_common(15))
    print("kept by sign:"); 
    for k,v in sorted(C.items(),key=lambda x:-x[1]):
        if k[0]=="kept" and v>=30: print("  ",k[1:],v)
