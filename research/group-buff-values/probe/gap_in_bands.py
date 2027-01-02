"""The gap between gained and faded pairs as a share of the effect's size, like with like: armour debuffs and critical damage
effects inside the value table's own bands, other effects on the skills that answer them. Large groups, clear pairs.
From the review of pull request 362, behind section 5.4. Totals only."""
import sys,os
sys.dont_write_bytecode=True
S=__import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
sys.path.insert(0,S)
import numpy as np,pandas as pd
from pairs_lib import fight_frame,load_pairs,meta
import uplift as U
ff=fight_frame(meta()); df=load_pairs(); df["sizec"]=ff.sizec.to_numpy()[df.gf]
d=df[df.clear&(df.sizec==2)&(df.cls==1)]
def hg(g):
    return g[g.gained].lr.median(),g[~g.gained].lr.median()
def wm(x): lo,hi=np.percentile(x,[5,95]); return np.clip(x,lo,hi).mean()
print("ARMOUR: half gap / middle, weighted over bands (bands with 60+ of each)")
for n in list(U.ARMOUR)+list(U.SRC_ARMOUR):
    g=d[d.name==n]; so=U.armour_sum(g.t_other.to_numpy().astype(np.uint64),g.s_other.to_numpy().astype(np.uint64),skip=n); b=np.searchsorted(U.ARMOUR_EDGES,so,side="right")-1
    W=H=M=HW=MW=0; parts=[]
    for k in range(6):
        q=g[b==k]
        if min(q.gained.sum(),(~q.gained).sum())<60: continue
        x,y=hg(q); xw,yw=wm(q[q.gained].lr),wm(q[~q.gained].lr)
        W+=len(q); H+=len(q)*(x-y)/2; M+=len(q)*(x+y)/2; HW+=len(q)*(xw-yw)/2; MW+=len(q)*(xw+yw)/2
        parts.append(f"{k}:{len(q)} {100*(x-y)/2:.2f}/{100*(x+y)/2:.2f}")
    x,y=hg(g)
    if W: print(f"{n:22s} plain {50*(x-y)/((x+y)/2):6.1f}%  within bands median {100*H/M:6.1f}%  wins.mean {100*HW/MW:6.1f}%  {parts}")
print("CRIT effects on critical hits within bands")
for n in list(U.SRC_CRIT)+list(U.TGT_CRIT):
    g=d[(d.name==n)&(d.crit==1)]
    s_o,t_o=g.s_other.to_numpy().astype(np.uint64),g.t_other.to_numpy().astype(np.uint64)
    o=np.zeros(len(g))
    for n2,v in list(U.SRC_CRIT.items())+list(U.OWN_CRIT.items()):
        if n2!=n: o+=v*U.bit(s_o,U.SRC_BITS,n2)
    for n2,v in U.TGT_CRIT.items():
        if n2!=n: o+=v*U.bit(t_o,U.TGT_BITS,n2)
    b=np.searchsorted(U.CRIT_EDGES,o,side="right")-1
    W=H=M=HW=MW=0
    for k in range(5):
        q=g[b==k]
        if min(q.gained.sum(),(~q.gained).sum())<60: continue
        x,y=hg(q); xw,yw=wm(q[q.gained].lr),wm(q[~q.gained].lr)
        W+=len(q); H+=len(q)*(x-y)/2; M+=len(q)*(x+y)/2; HW+=len(q)*(xw-yw)/2; MW+=len(q)*(xw+yw)/2
    if W: print(f"{n:22s} n={W} median {100*H/M:6.1f}%  wins.mean {100*HW/MW:6.1f}%")
print("PERSON effects on skills that answer (own ability median/effect median>=.5)")
for n in ("Major Courage","Minor Courage","Powerful Assault","Pearlescent Ward","Aura of Pride","Major Slayer","Major Berserk","Minor Berserk","Magical Banner","Touch of Z'en","Off Balance","Bright Harbinger","Calculated Defense","Exploitation","Standard of Might","Shattering Banner","Heat Shock"):
    g=d[d.name==n]; l0=g.lr.median(); a=g.groupby("aid").lr.agg(["median","size"]); a=a[a["size"]>=40]["median"]/l0
    r=g.aid.map(a); k=g[r.isna()|(r>=.5)]; rr=r[k.index].fillna(1).clip(.5); x=(k.lr/rr)
    p,q=x[k.gained].median(),x[~k.gained].median(); print(f"{n:20s} {100*(p-q)/2:5.2f} of {100*(p+q)/2:5.2f} = +/-{100*(p-q)/(p+q):5.1f}%   n {k.gained.sum()}/{(~k.gained).sum()}")
