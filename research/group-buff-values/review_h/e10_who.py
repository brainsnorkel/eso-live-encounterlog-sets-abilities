"""Whose damage in the four-player fights is dealt without Major Brutality or Sorcery (v0.8 state)?"""
import json,numpy as np,collections
m=json.load(open("../v08/data/_all_meta.json")); h=np.load("../v08/data/_all_hits.npy",mmap_mode="r"); h0=np.load("../base/data/_all_hits.npy",mmap_mode="r")
import sys; sys.path.insert(0,"../v08"); from watch import SRC_BITS
ok=np.array([f["size"]=="small" and f["difficulty"]=="VETERAN" and not f["trial"] for f in m["fights"]]); tr=np.array([f["size"]=="large" and f["difficulty"]=="VETERAN" and f["trial"] for f in m["fights"]])
dur=np.array([f["dur"] for f in m["fights"]])
gf=np.asarray(h["gf"]); boss=np.asarray(h["boss"])==1; val=np.asarray(h["val"]).astype(float); sm=np.asarray(h["smask"]); s0=np.asarray(h0["smask"]); gs=np.asarray(h["gs"]); pet=np.asarray(h["pet"])
M=np.uint64((1<<SRC_BITS["Major Brutality"])|(1<<SRC_BITS["Major Sorcery"]))
for nm,w in (("small",ok),("trial",tr)):
    for d in (0,30):
        s=boss&(w&(dur>=d))[gf]; on=(sm[s]&M)!=0; o0=(s0[s]&M)!=0; v=val[s]; print(nm,">=%d s"%d,"v0.7 %.1f v0.8 %.1f"%(100*v[o0].sum()/v.sum(),100*v[on].sum()/v.sum()))
    key=np.array([hash(p["key"]) for p in m["players"]]); cls=np.array([p["class"] for p in m["players"]]); a=gs[s]
    tot=collections.Counter(); off=collections.Counter(); kk=key[a]
    U,inv=np.unique(kk,return_inverse=True); t=np.bincount(inv,weights=v); f=np.bincount(inv,weights=v*~on); o=np.argsort(-f)
    print(nm,"players",len(U),"share of the damage without it, top five:",[round(100*f[i]/f.sum()) for i in o[:5]],"their own share of all damage:",[round(100*t[i]/t.sum()) for i in o[:5]],"own uptime",[round(100-100*f[i]/t[i]) for i in o[:5]])
