"""Reviewer E: hits as witness for the copies only a list names. Own selection on the study's pair rows (same rows in both scans)."""
import sys,os,json
sys.path.insert(0,"../v08")
import numpy as np
from watch import SRC_BITS,TGT_BITS,REAL_MASK
from pairs_lib import cluster_boot_median, fight_frame, meta
u=np.uint64
A=np.load("../base/data/_pairs.npy",mmap_mode="r"); C=np.load("../v08/data/_pairs.npy",mmap_mode="r"); B=np.load("../deaths_only/data/_pairs.npy",mmap_mode="r")
ff=fight_frame(); sz=ff.sizec.to_numpy()[np.asarray(C["gf"])]; vet=((ff.difficulty=="VETERAN")).to_numpy()[np.asarray(C["gf"])]
b=lambda n:u(1<<SRC_BITS[n])
g=lambda r,k:np.asarray(r[k]).astype(u)
as_,bs_,at_,bt_=(g(C,k) for k in ("as","bs","at","bt")); a0,b0=g(A,"as"),g(A,"bs"); d0,d1=g(B,"as"),g(B,"bs")
loose=u(0)
for n in ("Major Brutality","Major Sorcery","Major Savagery","Major Prophecy","Minor Savagery","Minor Prophecy","Empower","Minor Slayer","Exploiter"): loose|=b(n)
strict=u(REAL_MASK)&~loose
STAT=u(0)
for n in ("Burning","Chilled","Concussion","Sundered","Diseased","Poisoned","Hemorrhaging","Overcharged","Off Balance","Stagger"): STAT|=u(1<<TGT_BITS[n])
quiet=(((as_^bs_)&strict)==0)&(((at_^bt_)&u(REAL_MASK)&~STAT)==0)
near=np.minimum.reduce([np.asarray(C[c]) for c in ("a_sdt","a_tdt","b_sdt","b_tdt","a_sdn","a_tdn","b_sdn","b_tdn")]).astype(int)
ok=quiet&((( np.asarray(C["a_pat"])|np.asarray(C["b_pat"]))&3)==0)
lr=np.asarray(C["logr"]).astype(float); log=np.asarray(C["log"]); gs=np.asarray(C["gs"])
MB,MS=b("Major Brutality"),b("Major Sorcery")
sd=np.minimum.reduce([np.asarray(A[c]) for c in ("a_sdt","b_sdt","a_sdn","b_sdn")]).astype(int)
ok&=sd>=30
def show(t,m,sign):
    x=lr[m]*sign[m]; n=len(x)
    if n<8: print("%-70s n=%d"%(t,n)); return
    lo,hi=cluster_boot_median(x,log[m]); print("%-70s n=%5d logs=%3d players=%3d x%.4f [%.4f,%.4f] equal %.0f%%"%(t,n,len(set(log[m])),len(set(gs[m])),np.exp(np.median(x)),np.exp(lo),np.exp(hi),100*np.mean(x==0)))
one=np.ones(len(lr))
mbC=((as_&MB)!=0)&((bs_&MB)!=0); mb0=((a0&MB)==0)&((b0&MB)==0); mbA=((as_&MB)==0)&((bs_&MB)==0)
msch=((as_^bs_)&MS)!=0; s=np.where((bs_&MS)!=0,1.,-1.)
bare=((d0&MB)==0)&((d1&MB)==0)
for nm,z in (("small",1),("large",2)):
    w=ok&(sz==z)
    show(nm+": Major Sorcery changes, Major Brutality listed-only (v0.7 off at both)",w&msch&mbC&mb0&bare,s)
    show(nm+": Major Sorcery changes, Major Brutality absent in both",w&msch&mbA&mb0,s)
    show(nm+": Major Sorcery changes, Major Brutality on in both scans",w&msch&mbC&((a0&MB)!=0)&((b0&MB)!=0),s)
    c0=((a0&MB)==0)&((b0&MB)!=0)
    show(nm+": v0.7 Brutality comes on, v0.8 on at both, listed-only",w&c0&mbC&~(((d0&MB)!=0)&((d1&MB)!=0)),one)
    show(nm+": v0.7 Brutality goes, v0.8 on at both",w&((a0&MB)!=0)&((b0&MB)==0)&mbC,-one)
    show(nm+": Brutality comes on in both",w&c0&((as_&MB)==0)&((bs_&MB)!=0)&((as_&MS)==0),one)
    show(nm+": Brutality goes in both",w&((a0&MB)!=0)&((b0&MB)==0)&((as_&MB)!=0)&((bs_&MB)==0)&((bs_&MS)==0),-one)
    show(nm+": v0.8 Brutality or Sorcery comes on though v0.7 has it on at both",w&((a0&(MB|MS))!=0)&((b0&(MB|MS))!=0)&((as_&(MB|MS))==0)&((bs_&(MB|MS))!=0),one)
