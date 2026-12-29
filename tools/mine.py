"""Turn what Gemini saw (seen.json) into library plays.
usage: python3 mine.py --test <seen.json> <truth.json>            compare Gemini with a real demo; prints PASS or FAIL
       python3 mine.py <seen.json> <videos.json> <plays.json in> <plays.json out>
A play = the same spot reached in the first 15 s of 3 or more rounds of one match, same side."""
import sys,json
SAME={'House':'B apartments','Back alley':'B apartments','Upper tunnels':'B tunnels'}   # spots on the way to the same play (Mirage, Dust2)
SKIP={'SideAlley','Outside long','Outside tunnels','CT spawn','T spawn','Spawn','Jungle','Connector','Stairs','Market','Alley','Street'}   # places passed through, not plays
FWD={'Underpass','Mid','Top mid','B apartments','A ramp','Palace','Long doors','B tunnels','Lower tunnels','Outside','Secret','A main','B main','Banana','Water','Apartments','Highway','Garage','Squeaky','Monster','Connector','Lobby','Second mid'}
MID={'Underpass','Catwalk'}   # a CT who goes there has pushed mid
STAY=4   # seconds he must stay, so a place he only runs through does not count
def norm(s,side): s='Long doors' if side=='T' and s=='Long' else SAME.get(s,s); return 'Mid' if s=='Top mid' or side=='CT' and s in MID else s
def spots(x,upto=15):
    o={}; R=[]
    for s,t in x['route']:
        s=norm(s,x['side'])
        if not R or R[-1][0]!=s: R.append((s,t))
    end=min(x['fight'] if x['fight'] is not None and x['fight']>0 else 45,45)
    for i,(s,t) in enumerate(R):
        nxt=R[i+1][1] if i+1<len(R) else end
        if -1<=t<=upto and s not in SKIP and (nxt-t>=STAY or i+1==len(R)): o.setdefault(s,t)
    return o
def groups(W):
    """[(side, spot, [round,...])]: biggest groups first; each round is used once, by the spot he ends up in if there is a tie"""
    G=[]
    for side in('CT','T'):
        L={int(r):spots(x) for r,x in W.items() if x['side']==side}
        while L:
            c={}
            for r,s in L.items():
                for k,t in s.items(): c.setdefault(k,[]).append((r,t))
            c={k:v for k,v in c.items() if len(v)>=3}
            if not c: break
            k=max(c,key=lambda k:(len(c[k]),sum(t for _,t in c[k])/len(c[k]))); R=sorted(r for r,_ in c[k]); G.append((side,k,R)); L={r:s for r,s in L.items() if r not in R}
    return G
if sys.argv[1]=='--test':
    S=json.load(open(sys.argv[2])); T=json.load(open(sys.argv[3])); W=S.get(T['video'],{}); D=T['rounds']
    if len(W)<len(D): print('NOT FINISHED',len(W),'of',len(D),'rounds watched'); sys.exit()
    side=sum(W[r]['side']==D[r]['side'] for r in D)/len(D); f=[abs(W[r]['fight']-D[r]['fight'])<=3 for r in D if D[r]['fight'] and D[r]['fight']<25 and W[r]['fight'] is not None]
    right=tot=0
    for s,k,R in groups(W):
        ok=[r for r in R if D[str(r)]['side']==s and k in {norm(q,s) for q in D[str(r)]['spots']}]; right+=len(ok); tot+=len(R); print('GEMINI PLAY',s,k,R,'demo agrees in',ok)
    for p in T['plays']: print('DEMO PLAY',p['side'],p['title'],p['rounds'])
    acc=right/tot if tot else 0; print(f"side right {side:.0%}, first fight within 3 s {sum(f)}/{len(f)}, rounds in plays right {right}/{tot} = {acc:.0%}")
    print('PASS' if side>=.95 and acc>=.8 and tot>=9 else 'FAIL'); sys.exit()
S,V,P=[json.load(open(p)) for p in sys.argv[1:4]]; n=0
old={}
for p in P:
    if 'seen' in p: old[p['video']]=p['seen']
    else: old[p['video']]=999   # made from a real demo: leave it alone
have=set(old)
for v in V:
    W=S.get(v['id'],{}); R=v['rounds']
    if not v['map'] or len(W)<=old.get(v['id'],0): continue   # nothing new was watched
    if v['id'] not in old and v['room'] and any(q['video'] in have and q['room']==v['room'] and q['who']==v['who'] for q in V if q['id']!=v['id'] for q in [dict(q,video=q['id'])]): continue
    P=[p for p in P if p['video']!=v['id']]
    for side,k,rs in groups(W):
        ex=[]
        for r in rs:
            x=W[str(r)]; f=x['fight']; room=(R[r]-R[r-1]) if r<len(R) else 999; live=max(0,min(x['live'],20,room-(f if f is not None else 10)-1)); t=int(R[r-1]+max(0,live-2)); ex.append(dict(r=r,t=t,end=int(R[r-1]+live+(f+6 if f is not None and f<=35 else 25))))
        early=sum(W[str(r)]['fight'] is not None and W[str(r)]['fight']<=35 for r in rs)/len(rs)
        name=k if k[1:2]==' ' or k[:2]=='T ' else k[0].lower()+k[1:]
        P.append(dict(id=f"{v['id']}-{side}-{rs[0]}",map=v['map'],side=side,title=('Push ' if side=='CT' and k in FWD else 'Hold ' if side=='CT' and k.endswith('site') else 'Take ')+name,player=v['who'][0],video=v['id'],early=round(early,2),seen=len(W),ex=ex)); n+=1; print('PLAY',v['who'],v['map'],side,P[-1]['title'],'rounds',rs)
    have.add(v['id'])
open(sys.argv[4],'w').write('[\n'+',\n'.join(json.dumps(p,separators=(',',':')) for p in P)+'\n]'); print('ADDED',n,'PLAYS NOW',len(P))
