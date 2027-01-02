"""Reviewer E: own reading of raw logs. Interval per copy, own damage reader, boss-damage-weighted uptime of Major Brutality or Sorcery and others.
Rules: v7 (all ends at death, only gained lines), v8 (3.1's rule), low (v8, but a listed-only copy stands only up to its last proof),
slot (183049 on whenever the last build line slots the Tome skill, otherwise v8), high (v8, but nothing ends at a death without a line saying so)."""
import sys,glob,os,csv,io,json,collections,bisect,pickle
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,"."); 
EFF={"MBS":("Major Brutality","Major Sorcery"),"MB":("Major Brutality",),"MiC":("Minor Courage",),"MSP":("Major Savagery","Major Prophecy"),"MBer":("Major Berserk",),"MiSl":("Minor Slayer",),"LE":("Lucent Echoes",),"MaC":("Major Courage",),"PERM":("perm",),"REST":("rest",)}
BAD={b"220061",b"120015",b"120008",b"177885",b"120013",b"177886"}
NM={n for v in EFF.values() for n in v}
TOME={"Inspired Scholarship","Recuperative Treatise","Tome-Bearer's Inspiration"}
DM={b"DAMAGE",b"CRITICAL_DAMAGE",b"DOT_TICK",b"DOT_TICK_CRITICAL",b"BLOCKED_DAMAGE",b"DAMAGE_SHIELDED"}
DD={b"DIED",b"DIED_XP",b"KILLING_BLOW"}
RULES=("v7","v8","low","slot","high","upd","coll")
def one(p):
    ids={}; tome=set(); units={}; life={}; nlife=0; lives=[]; hits=[]; fights=[]; cur=None; last=-10**9; diff=zone=""; lastms=None; k=0; ver=""
    def newlife(uid):
        nonlocal nlife
        life[uid]=len(lives); lives.append({"E":[], "D":[], "I":[], "end":None})
    def close(uid,key):
        l=life.pop(uid,None)
        if l is not None: lives[l]["end"]=key
    ses=0; base=0
    with open(p,"rb",buffering=1<<20) as f:
        for raw in f:
            i=raw.find(b","); t=raw[i+1:i+4]
            ms=int(raw[:i])
            if ms==lastms: k+=1
            else: lastms=ms; k=0
            key=((base+ms)<<20)+k
            if t==b"COM":
                j=raw.find(b",",i+14); r=raw[i+14:j]
                if r in DM:
                    if cur is None: continue
                    q=raw.rstrip().split(b",")
                    if len(q)<29: continue
                    tu=units.get(q[19])
                    if tu is None or tu[0]!="b": continue
                    su=q[9]; u=units.get(su)
                    if u is None: continue
                    pet=0
                    if u[0]!="p":
                        su=u[1]; u=units.get(su); pet=1
                        if u is None or u[0]!="p": continue
                    l=life.get(su)
                    if l is not None: hits.append((cur,l,key,int(q[5]),pet))
                elif r in DD:
                    q=raw.rstrip().split(b","); d=q[19] if len(q)>19 and q[19]!=b"*" else q[9]
                    if d in life: lives[life[d]]["D"].append(((base+ms)<<20)+0xFFFFF)
            elif t==b"EFF":
                q=raw.split(b",",17)
                if len(q)<17 or q[5] not in ids: continue
                d=q[16].rstrip(); d=q[6] if d==b"*" else d
                if d in life: lives[life[d]]["E"].append((key,q[2][:1],q[5],q[6]))
            elif t==b"PLA":
                s=raw.rstrip().split(b",",3); uid=s[2]; rest=s[3]
                if uid in life:
                    a=set(rest[1:rest.index(b"]")].split(b",")); j=rest.rfind(b"],["); i2=rest.rfind(b"],[",0,j)
                    bar=set(rest[j+3:-1].split(b","))|set(rest[i2+3:j].split(b","))
                    lives[life[uid]]["I"].append((key,a&set(ids),bool(bar&tome)))
                    if cur is not None: fights[cur]["m"].add(life[uid])
            elif t==b"ABI":
                r=next(csv.reader(io.StringIO(raw.decode("utf-8","replace")))); a=r[2].encode()
                if r[3] in NM and a not in BAD: ids[a]=r[3]
                if r[3] in TOME: tome.add(a)
            elif t==b"UNI":
                y=raw[i+1:raw.find(b",",i+1)]
                if y==b"UNIT_ADDED":
                    r=next(csv.reader(io.StringIO(raw.decode("utf-8","replace")))); uid=r[2].encode(); close(uid,key)
                    if r[3]=="PLAYER": units[uid]=("p",None); newlife(uid)
                    else: units[uid]=("b" if r[7]=="T" and r[15]=="0" else "m",r[15].encode())
                elif y==b"UNIT_REMOVED":
                    uid=raw.rstrip().split(b",")[2]; close(uid,key); units.pop(uid,None)
                elif y==b"UNIT_CHANGED":
                    r=next(csv.reader(io.StringIO(raw.decode("utf-8","replace")))); uid=r[2].encode(); u=units.get(uid)
                    if u and u[0]!="p": units[uid]=(u[0] if r[10]=="0" else "m",r[10].encode())
            elif t==b"BEG":
                if raw[i+1:i+10]==b"BEGIN_LOG":
                    for u in list(life): close(u,key-1)
                    units={}; base+=10**10; lastms=None; r=next(csv.reader(io.StringIO(raw.decode()))); ver=r[6][-4:]; cur=None; last=-10**9
                elif raw[i+1:i+13]==b"BEGIN_COMBAT":
                    if fights and ms-last<=1000 and fights[-1]["base"]==base: cur=len(fights)-1
                    else: cur=len(fights); fights.append({"m":set(),"z":zone,"d":diff,"v":ver,"base":base})
            elif t==b"END" and raw[i+1:i+11]==b"END_COMBAT": cur=None; last=ms
            elif t==b"ZON":
                r=next(csv.reader(io.StringIO(raw.decode("utf-8","replace")))); zone,diff=r[3],r[4]
                for u in [u for u in units if units[u][0]!="p"]: del units[u]
    INF=1<<62
    out={}
    need={h[1] for h in hits}
    iv={}
    for l in need:
        L=lives[l]; end=L["end"] or INF
        byaid=collections.defaultdict(list)
        for e in L["E"]: byaid[e[2]].append(e)
        lst=collections.defaultdict(list)
        for key,a,s in L["I"]:
            for x in a: lst[x].append(key)
        allI=[x[0] for x in L["I"]]; D=sorted(set(L["D"]))
        res={r:collections.defaultdict(list) for r in RULES}
        for aid in set(byaid)|set(lst):
            nm=ids[aid]; E=byaid.get(aid,[]); I=lst.get(aid,[])
            copies=collections.defaultdict(list)
            for e in E: copies[e[3]].append((e[0],e[1]))
            named=[]
            for rule in ("v7","v8","high","upd","coll"):
                ivs=[]
                for c,ce in copies.items():
                    st=None; ce=list(ce)
                    # F with caster 0: ends copies of this aid (rough: any whose caster is not the owner) handled as end of all others
                    zero=[x[0] for x in copies.get(b"0",[]) if x[1]==b"F"] if c!=b"0" else []
                    marks=sorted([(a,b) for a,b in ce]+[(z,b"z") for z in zero]+[(d,b"D") for d in D])
                    keys=[a for a,b in ce]
                    for a,b in marks:
                        if b in (b"G",b"U"):
                            if st is None: st=a
                        elif b in(b"F",b"z"):
                            if b==b"z" and c in units: continue
                            if st is not None: ivs.append((st,a)); st=None
                        elif b==b"D" and st is not None and rule!="high":
                            keep=False
                            if rule in ("v8","upd","coll"):
                                n=bisect.bisect_right(keys,a); ne=ce[n] if n<len(ce) else (INF,None)
                                m=bisect.bisect_right(I,a); ni=I[m] if m<len(I) else INF
                                keep = (ni<ne[0] and ni<INF) or ne[1]==b"F" or (rule=="upd" and ne[1]==b"U")
                                if rule=="coll" and keep and ni<ne[0] and any(a<x[0]<ni and x[3]!=c and x[1]!=b"F" for x in E): keep=False
                            if not keep: ivs.append((st,a)); st=None
                    if st is not None: ivs.append((st,end))
                ivs.sort()
                if rule=="v7": res["v7"][nm]+=ivs; continue
                # listed only
                bare=[]; low=[]; st=None; proof=None
                marks=sorted([(e[0],e[1]) for e in E]+[(k,b"L" if k in set(I) else b"N") for k in allI]+[(d,b"D") for d in D]) if I else []
                Ek=[e[0] for e in E]
                for a,b in marks:
                    if b==b"L":
                        if st is None:
                            if not any(x<=a<y for x,y in ivs): st=proof=a
                        else: proof=a
                    elif st is not None:
                        stop=False
                        if b==b"D":
                            if rule in ("v8","upd","coll"):
                                n=bisect.bisect_right(Ek,a); ne=(E[n][0],E[n][1]) if n<len(E) else (INF,None)
                                m=bisect.bisect_right(allI,a); ni=allI[m] if m<len(allI) else INF
                                keep=(ni<ne[0] and ni in I) or ne[1]==b"F" or (rule=="upd" and ne[1]==b"U")
                                stop=not keep
                        else:
                            stop=True
                            if b==b"F": proof=a
                        if stop: bare.append((st,a)); low.append((st,proof)); st=None
                if st is not None: bare.append((st,end)); low.append((st,proof))
                res[rule][nm]+=ivs+bare
                if rule=="v8":
                    res["low"][nm]+=ivs+low
                    if aid!=b"183049": res["slot"][nm]+=ivs+bare
                    if aid in (b"183049",b"267554"): res["v8"]["perm"]+=ivs+bare
                    elif nm in ("Major Brutality","Major Sorcery") and aid!=b"267555": res["v8"]["rest"]+=ivs+bare
        sl=[]
        for n,(key,a,s) in enumerate(L["I"]):
            if s: sl.append((key,L["I"][n+1][0] if n+1<len(L["I"]) else end))
        res["slot"]["Major Brutality"]+=sl
        # merge
        for r in RULES:
            for e,nms in EFF.items():
                x=sorted(sum((res[r].get(n,[]) for n in nms),[])); m=[]
                for a,b in x:
                    if m and a<=m[-1][1]: m[-1][1]=max(m[-1][1],b)
                    else: m.append([a,b])
                iv[(l,r,e)]=([a for a,b in m],[b for a,b in m])
    tot=collections.Counter()
    for fi,l,key,v,pet in hits:
        f=fights[fi]; n=len(f["m"]); ctx="small" if 2<=n<=4 else "large" if n>=5 else "solo"
        c=(ctx,f["d"],f["z"],f["v"])
        tot[(c,"all","")]+=v
        for r in RULES:
            for e in EFF:
                s,t=iv[(l,r,e)]; j=bisect.bisect_right(s,key)-1
                if j>=0 and key<t[j]: tot[(c,r,e)]+=v
    return tot
if __name__=="__main__":
    meta=json.load(open("../v08/data/_all_meta.json"))
    d=collections.Counter(); big=collections.Counter()
    for f in meta["fights"]:
        if f.get("boss_dmg") and f["difficulty"]=="VETERAN" and not f["trial"] and f["size"]=="small": d[f["log"]]+=f["boss_dmg"]
        if f.get("boss_dmg") and f["difficulty"]=="VETERAN" and f["trial"] and f["size"]=="large": big[f["log"]]+=f["boss_dmg"]
    small=[meta["logs"][i] for i in d]; large=[meta["logs"][i] for i in sorted(big)]
    P=sorted(set(small)|set(large)); print(len(small),"logs with small groups,",len(large),"trial logs of",len(big))
    P=["../corpus/"+x+".log" for x in P]; P=[p for p in P if os.path.exists(p)]; P.sort(key=lambda p:-os.path.getsize(p))
    T=collections.Counter()
    with ProcessPoolExecutor(8) as ex:
        for t in ex.map(one,P): T.update(t)
    pickle.dump(T,open("e4b.pkl","wb"))
    TR={"Hel Ra Citadel","Aetherian Archive","Sanctum Ophidia","Maw of Lorkhaj","Halls of Fabrication","Asylum Sanctorium","Cloudrest","Sunspire","Kyne's Aegis","Rockgrove","Dreadsail Reef","Sanity's Edge","Lucent Citadel","Ossein Cage"}
    for nm,ok in (("2-4 vet, not a trial",lambda c:c[0]=="small" and c[1]=="VETERAN" and c[2] not in TR),("trial vet (sample)",lambda c:c[0]=="large" and c[1]=="VETERAN" and c[2] in TR)):
        for v in ("","11.2","11.3","12.0","12.1"):
            al=sum(x for (c,r,e),x in T.items() if r=="all" and ok(c) and c[3].endswith(v))
            if not al: continue
            print("==",nm,v or "all","boss damage %.3g"%al)
            for e in EFF if not v else ("MBS","MiC"):
                print("   %-5s"%e," ".join("%s %5.1f"%(r,100*sum(x for (c,r2,e2),x in T.items() if r2==r and e2==e and ok(c) and c[3].endswith(v))/al) for r in RULES))
