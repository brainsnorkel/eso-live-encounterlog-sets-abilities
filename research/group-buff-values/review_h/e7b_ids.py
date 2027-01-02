"""Reviewer E: factor on a hit of every id that has the name of one of the seven, from raw lines and the study's pair rows (v0.8 masks only for 'nothing else changed')."""
import sys,glob,os,csv,io,json,collections,hashlib
sys.path.insert(0,"../v08")
import numpy as np
from concurrent.futures import ProcessPoolExecutor
NAMES=["Standard of Might","Powerful Assault","Merciless Charge"]
from local_inputs import salt
def one(a):
    li,p=a; ids={}; un={}; pl={}; ses=-1; out=[]; st={}; who=collections.Counter(); epoch=0; tgtpl=collections.Counter()
    with open(p,"rb",buffering=1<<20) as f:
        for raw in f:
            i=raw.find(b","); t=raw[i+1:i+4]
            if t==b"EFF":
                q=raw.split(b",",17)
                if len(q)<17 or q[5] not in ids: continue
                d=q[16].rstrip(); d=q[6] if d==b"*" else d
                if d not in un: continue
                k=(d,q[5]); s=st.setdefault(k,set()); was=bool(s)
                if q[2]==b"FADED": s.discard(q[6])
                else: s.add(q[6])
                if q[2]==b"GAINED": who[(ids[q[5]],q[5].decode(),"self" if q[6]==d else "player" if q[6] in un else "other unit")]+=1; tgtpl[(ids[q[5]],q[5].decode(),un[d])]+=1
                if was!=bool(s): out.append((li,epoch,un[d],int(q[0]),int(q[5]),1 if s else 0))
            elif t==b"ABI":
                r=next(csv.reader(io.StringIO(raw.decode("utf-8","replace"))))
                if r[3] in NAMES: ids[r[2].encode()]=r[3]
            elif t==b"UNI":
                q=raw.split(b",",4)
                if q[1]==b"UNIT_ADDED":
                    un.pop(q[2],None)
                    for k in [k for k in st if k[0]==q[2]]: del st[k]
                    if q[3]==b"PLAYER":
                        r=next(csv.reader(io.StringIO(raw.decode("utf-8","replace"))))
                        key=r[11] or r[10]
                        if not key or r[12]=="0": key=f"anon:{os.path.basename(p)}:{ses}:{r[5]}"
                        h=hashlib.sha1(salt()+key.encode()).hexdigest()[:12]
                        un[q[2]]=pl.setdefault(h,len(pl))
                elif q[1]==b"UNIT_REMOVED": un.pop(q[2].strip(),None)
            elif t==b"BEG" and raw[i+1:i+10]==b"BEGIN_LOG":
                r=next(csv.reader(io.StringIO(raw.decode()))); epoch=int(r[2]); ses+=1; un={}; st={}
    return out,who,{k.decode():v for k,v in ids.items()},len({k for k in tgtpl})
if __name__=="__main__":
    from watch import SRC_BITS,TGT_BITS,REAL_MASK
    from pairs_lib import cluster_boot_median
    m=json.load(open("../v08/data/_all_meta.json")); logs=m["logs"]
    p0={}
    for g,x in enumerate(m["players"]): p0.setdefault(x["log"],g)
    ev=[]; W=collections.Counter(); N={}
    with ProcessPoolExecutor(8) as ex:
        for o,w,n,_ in ex.map(one,[(i,"../corpus/"+l+".log") for i,l in enumerate(logs)]): ev+=o; W+=w; N.update(n)
    ev=np.array(ev,dtype=np.int64); print(len(ev),"toggles")
    ep=np.array([f["epoch"] for f in m["fights"]]); 
    C=np.load("../v08/data/_pairs.npy",mmap_mode="r"); u=np.uint64
    gs=np.asarray(C["gs"]).astype(np.int64); ms=np.asarray(C["ms"]); gap=np.asarray(C["gap"]).astype(np.int64); gf=np.asarray(C["gf"]); log=np.asarray(C["log"])
    lr=np.asarray(C["logr"]).astype(float); crit=np.asarray(C["kind"])%2==1
    a,b,c,d=(np.asarray(C[k]).astype(u) for k in ("as","bs","at","bt")); pat=((np.asarray(C["a_pat"])|np.asarray(C["b_pat"]))&3)==0
    STAT=u(0)
    for n in ("Burning","Chilled","Concussion","Sundered","Diseased","Poisoned","Hemorrhaging","Overcharged"): STAT|=u(1<<TGT_BITS[n])
    tq=(((c^d)&u(REAL_MASK)&~STAT)==0)&pat
    sess={e:i for i,e in enumerate(sorted(set(ep.tolist())))}
    es=np.array([sess[e] for e in ep.tolist()])[gf]
    BIG=10**9
    key=(gs*100000+es)*BIG
    g0=np.array([p0.get(i,0) for i in range(len(logs))])
    keep=np.array([int(e) in sess for e in ev[:,1]]); ev=ev[keep]
    ek=((g0[ev[:,0]]+ev[:,2])*100000+np.array([sess[int(e)] for e in ev[:,1]]))*BIG+ev[:,3]
    for nm in NAMES:
        bit=u(1<<SRC_BITS[nm]); sq=(((a^b)&u(REAL_MASK)&~bit)==0)&tq
        if nm=="Lucent Echoes": sq=sq&crit
        allk=[int(i) for i,n in N.items() if n==nm]
        cnt={}
        for i in allk:
            s=np.sort(ek[ev[:,4]==i]); cnt[i]=(s,)
        for i in allk:
            e=ev[:,4]==i; o=np.argsort(ek[e]); s=ek[e][o]; v=ev[e][o][:,5]
            if len(s)<20: continue
            lo=np.searchsorted(s,key+ms-30); hi=np.searchsorted(s,key+ms+gap+30)
            inn=np.searchsorted(s,key+ms+30); in2=np.searchsorted(s,key+ms+gap-30)
            sel=sq&(hi-lo==1)&(in2-inn==1)
            for j in allk:
                if j!=i:
                    sj=cnt[j][0]; sel=sel&(np.searchsorted(sj,key+ms-30)==np.searchsorted(sj,key+ms+gap+30))
            sg=np.where(v[np.minimum(inn[sel],len(v)-1)]==1,1,-1); x=lr[sel]*sg
            w={k[2]:n for k,n in W.items() if k[1]==str(i)}
            if len(x)<15: print(nm,i,"n=%d"%len(x),"gained from",w); continue
            ver=np.array([f["version"][-4:] for f in m["fights"]])[gf[sel]]; same=(np.asarray(C["a_bar"])[sel]==np.asarray(C["b_bar"])[sel])
            for vv in sorted(set(ver.tolist())):
                q=ver==vv; print("      %s n=%d x%.4f"%(vv,q.sum(),np.exp(np.median(x[q]))))
            if same.sum()>=15: print("      same bar at both hits n=%d x%.4f"%(same.sum(),np.exp(np.median(x[same]))))
            l,h=cluster_boot_median(x,log[sel]); print("%-20s %-7d n=%6d logs=%3d x%.4f [%.4f,%.4f] on x%.4f off x%.4f equal %.0f%%"%(nm,i,len(x),len(set(log[sel])),np.exp(np.median(x)),np.exp(l),np.exp(h),np.exp(np.median(x[sg==1])) if (sg==1).any() else 0,np.exp(np.median(x[sg==-1])) if (sg==-1).any() else 0,100*np.mean(x==0)),"gained from",w)
