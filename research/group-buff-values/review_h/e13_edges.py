"""(a) Does v0.8 make false pairs of its own, where a listed-only copy starts at its build line between two hits? (b) Standard of Might by version and whose."""
import sys,json; sys.path.insert(0,"../v08")
import numpy as np
from watch import SRC_BITS,REAL_MASK
m=json.load(open("../v08/data/_all_meta.json")); H=np.load("../v08/data/_all_hits.npy",mmap_mode="r"); u=np.uint64
c={k:np.asarray(H[k]) for k in ("gf","gs","aid","tgt","kind","ms","pet","over","tshield","val","mag","stam","smask","tmask","pmask","omask","boss")}
ok=(c["pet"]==0)&(c["kind"]<=3)&(c["over"]==0)&(c["tshield"]==0)&(c["val"]>0)
i=np.flatnonzero(ok); i=i[np.lexsort((c["ms"][i],c["kind"][i],c["tgt"][i],c["aid"][i],c["gs"][i],c["gf"][i]))]; a,b=i[:-1],i[1:]
s=np.ones(len(a),bool)
for k in ("gf","gs","aid","tgt","kind","mag","stam"): s&=c[k][a]==c[k][b]
s&=(c["ms"][b]-c["ms"][a]<=4000)&(c["ms"][b]>c["ms"][a]); a,b=a[s],b[s]
lr=np.log(c["val"][b]/c["val"][a].astype(float)); q=((c["tmask"][a]^c["tmask"][b])&u(REAL_MASK))==0
print("pairs",len(a))
for n in ("Major Brutality","Minor Courage","Major Berserk","Minor Berserk","Major Savagery","Major Prophecy","Lucent Echoes"):
    B=u(1<<SRC_BITS[n]); x=(c["smask"][a]^c["smask"][b])&u(REAL_MASK); one=(x==B)&q; up=one&((c["smask"][b]&B)!=0)
    bare=up&(((c["pmask"][b]|c["omask"][b])&B)==0)
    print(n,"one-effect pairs that come on",up.sum(),"of them by a list alone",bare.sum(),"x%.4f"%np.exp(np.median(lr[bare])) if bare.sum()>5 else "")
v=np.array([f["version"][-4:] for f in m["fights"]]); T=np.array([f["size"]=="large" and f["difficulty"]=="VETERAN" and f["trial"] for f in m["fights"]])
B=u(1<<SRC_BITS["Standard of Might"]); bs=(c["boss"]==1)&T[c["gf"]]; g=c["gf"][bs]; val=c["val"][bs].astype(float); sm=(c["smask"][bs]&B)!=0; own=(c["pmask"][bs]&B)!=0; oth=(c["omask"][bs]&B)!=0; vv=v[g]
tot=val.sum()
for w in sorted(set(v)):
    k=vv==w
    if val[k].sum()>0: print("Standard of Might trials",w,"uptime %.1f%% own %.1f%% other's %.1f%%"%tuple(100*val[k&z].sum()/val[k].sum() for z in (sm,own,oth)))
print("share of the damage under it that is the caster's own", val[own].sum()/val[sm].sum())
