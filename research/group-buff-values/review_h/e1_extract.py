"""Reviewer E: a small event file per log (no names), independent of the study's tools."""
import sys, glob, os, csv, io, pickle, time
from concurrent.futures import ProcessPoolExecutor
NAMES={"Major Brutality","Major Sorcery","Minor Brutality","Minor Sorcery","Minor Courage","Major Courage","Major Berserk","Minor Berserk","Major Savagery","Major Prophecy","Minor Savagery","Minor Prophecy","Minor Slayer","Major Slayer","Powerful Assault","Pearlescent Ward","Lucent Echoes","Merciless Charge","Sul-Xan's Torment","Calculated Defense","Standard of Might","Exploiter","Minor Force","Major Force","Aura of Pride","Bright Harbinger","Major Resolve"}
D={b"DIED",b"DIED_XP",b"KILLING_BLOW"}
def one(p):
    ev=[]; ids={}; names={}; players=set(); ver=[]; add=ev.append
    with open(p,"rb",buffering=1<<20) as f:
        for raw in f:
            i=raw.find(b","); k=raw[i+1:i+4]
            if k==b"COM":
                if raw[i+14:i+15] not in (b"D",b"K"): continue
                j=raw.find(b",",i+14); r=raw[i+14:j]
                if r in D:
                    q=raw.rstrip().split(b",")
                    t=q[19] if len(q)>19 and q[19]!=b"*" else q[9]
                    if t in players: add((int(q[0]),"D",t))
            elif k==b"EFF":
                q=raw.split(b",",17)
                if len(q)<17 or q[5] not in ids: continue
                t=q[16].rstrip()
                if t==b"*": t=q[6]
                if t in players: add((int(q[0]),"E",t,q[2][:1].decode(),q[5],q[6]))
            elif k==b"PLA":
                s=raw.rstrip(); q=s.split(b",",3); ms=int(q[0]); uid=q[2]; rest=q[3]
                a=rest[1:rest.index(b"]")].split(b",")
                j=rest.rfind(b"],["); i2=rest.rfind(b"],[",0,j)
                back=tuple(rest[j+3:-1].split(b",")); front=tuple(rest[i2+3:j].split(b","))
                g=rest[rest.find(b"[["):i2]; sets={}
                for it in g.strip(b"[]").split(b"],["):
                    z=it.split(b",")
                    if len(z)>6: sets[z[6]]=sets.get(z[6],0)+1
                add((ms,"I",uid,tuple(x for x in a if x),front,back,sets))
            elif k==b"ABI":
                r=next(csv.reader(io.StringIO(raw.decode("utf-8","replace"))))
                names[r[2].encode()]=r[3]
                if r[3] in NAMES: ids[r[2].encode()]=r[3]
            elif k==b"UNI":
                q=raw.split(b",",9); typ=q[1]
                if typ==b"UNIT_ADDED":
                    pl=q[3]==b"PLAYER"
                    (players.add if pl else players.discard)(q[2])
                    if pl: add((int(q[0]),"A",q[2],int(q[8]) if q[8].isdigit() else -1, q[4]==b"T"))
                elif typ==b"UNIT_REMOVED":
                    u=q[2].strip()
                    if u in players: add((int(q[0]),"R",u)); players.discard(u)
            elif k==b"BEG":
                if raw[i+1:i+10]==b"BEGIN_LOG":
                    r=next(csv.reader(io.StringIO(raw.decode("utf-8","replace")))); players=set(); add((int(r[0]),"L",r[6] if len(r)>6 else ""))
                elif raw[i+1:i+13]==b"BEGIN_COMBAT": add((int(raw[:i]),"C"))
            elif k==b"END":
                if raw[i+1:i+11]==b"END_COMBAT": add((int(raw[:i]),"X"))
            elif k==b"ZON":
                add((int(raw[:i]),"Z"))
    b=os.path.basename(p)[:-4]
    pickle.dump((ev,ids,names),open("ev/"+b+".pkl","wb"),protocol=4)
    return b,len(ev)
if __name__=="__main__":
    os.makedirs("ev",exist_ok=True); t=time.time()
    P=[p for p in glob.glob("../corpus/*.log") if not os.path.exists("ev/"+os.path.basename(p)[:-4]+".pkl")]
    P.sort(key=lambda p:-os.path.getsize(p))
    with ProcessPoolExecutor(8) as ex:
        n=0
        for b,k in ex.map(one,P): n+=1
    print(n,"logs",round(time.time()-t),"s")
