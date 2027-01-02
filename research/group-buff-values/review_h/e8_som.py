"""Standard of Might: share of trial boss damage under each id, by version; and Major Brutality uptime by member."""
import glob,pickle,collections
c=collections.Counter()
for p in glob.glob("ev/*.pkl"):
    ev,ids,names=pickle.load(open(p,"rb")); v=""; cl={}
    for e in ev:
        if e[1]=="L": v=e[2][-4:]
        elif e[1]=="A": cl[e[2]]=e[3]
        elif e[1]=="E" and ids.get(e[4])=="Standard of Might" and e[3]=="G": c[(v,e[4].decode(),"self" if e[5]==e[2] else "other")]+=1
for k,v in sorted(c.items()): print(k,v)
