"""After a death: how long until the FADED that the rule takes as 'it had stood', per id; and how many of those lines share one ms with others (a sweep)."""
import glob,pickle,collections,numpy as np
from concurrent.futures import ProcessPoolExecutor
def one(p):
    ev,ids,nm=pickle.load(open(p,"rb")); on=collections.defaultdict(dict); pend={}; out=[]; 
    for e in ev:
        k=e[1]
        if k=="L": on.clear(); pend={}
        elif k in "AR": on.pop(e[2],None); pend={x:v for x,v in pend.items() if x[0]!=e[2]}
        elif k=="E":
            x=(e[2],e[4],e[5])
            if x in pend:
                t=pend.pop(x)
                if e[3]=="F": out.append((ids[e[4]],e[0]-t))
                else: out.append((ids[e[4]],-1))
            if e[3]=="F": on[e[2]].pop(x,None)
            else: on[e[2]][x]=1
        elif k=="D":
            for x in list(on.get(e[2],())): pend.setdefault(x,e[0])
            on.pop(e[2],None)
    return out
if __name__=="__main__":
    A=collections.defaultdict(list)
    with ProcessPoolExecutor(8) as ex:
        for r in ex.map(one,sorted(glob.glob("ev/*.pkl"))):
            for n,d in r: A[n].append(d)
    for n,v in sorted(A.items(),key=lambda x:-len(x[1])):
        v=np.array(v); f=v[v>=0]
        if len(f)>50: print("%-20s next line F %d, G/U %d | F delay: same ms %.0f%%, <=100 ms %.0f%%, <=1 s %.0f%%, median %.1f s, p90 %.1f s"%(n,len(f),(v<0).sum(),100*np.mean(f==0),100*np.mean(f<=100),100*np.mean(f<=1000),np.median(f)/1000,np.percentile(f,90)/1000))
