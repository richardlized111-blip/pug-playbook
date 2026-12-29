"""Have Gemini watch round openings of public YouTube POVs by link (no download).
usage: python3 watch.py <gemini key file> <videos.json> <seen.json in> <seen.json out> [max videos] [only this video id]
seen.json: {video id: {round: {side, live, fight, kill, route:[[spot, second],...]}}}. Seconds are counted from the round going live. Never prints the key."""
import sys,json,re,os,time,urllib.request,urllib.error
MODELS=['gemini-4-hydrogen','gemini-3.8-flash','gemini-3.7-flash','gemini-3.6-flash','gemini-3.5-flash']; N=6; CLIP=45
if os.environ.get('GM'): MODELS=os.environ['GM'].split(',')
if os.environ.get('GN'): N=int(os.environ['GN'])
SPOTS={'de_mirage':'CT spawn, T spawn, A site, A ramp, Palace, Tetris, Stairs, Jungle, Connector, Window, Mid, Top mid, Underpass, Catwalk, Market, B site, B apartments, Back alley, House',
'de_dust2':'CT spawn, T spawn, A site, Long, Long doors, Outside long, Pit, Short, Mid, Top mid, Mid doors, Lower tunnels, Upper tunnels, Outside tunnels, B site, B doors, Window, Goose',
'de_ancient':'CT spawn, T spawn, A site, A main, Donut, Mid, Top mid, Elbow, Cave, B site, B ramp, B main, Lane, Temple, Red room, House, Snipers nest',
'de_anubis':'CT spawn, T spawn, A site, A main, Heaven, Mid, Connector, Water, Bridge, Palace, B site, B main, Ruins, Street, Alley',
'de_cache':'CT spawn, T spawn, A site, A main, Squeaky, Highway, Forklift, Mid, Boost, Garage, Vents, Sandbags, Z connector, B site, B main, Checkers, Heaven, Sunroom, Warehouse',
'de_nuke':'CT spawn, T spawn, Outside, Secret, Garage, Heaven, Hell, Hut, Lobby, Squeaky, A site, Ramp, Trophy, Control room, B site, Vents, T roof, Silo, Decon',
'de_inferno':'CT spawn, T spawn, A site, A short, A long, Mid, Top mid, Second mid, Apartments, Balcony, Pit, Library, Arch, Banana, Top banana, Car, B site, Construction, Coffins, T ramp, Moto',
'de_overpass':'CT spawn, T spawn, A site, Long, Short, Toilets, Connector, Playground, Fountain, Party, Bank, Water, Monster, B site, Short B, Sandbags, Heaven, Tunnels',
'de_train':'CT spawn, T spawn, A site, Ivy, Connector, T stairs, Pop dog, Heaven, Hell, Z, B site, Upper B, Lower B, Lobby, Olof'}
K=None; dead=set()
def sec(t):
    q=re.findall(r'\d+',str(t or '').split('.')[0]); return sum(int(x)*60**i for i,x in enumerate(q[::-1])) if 2<=len(q)<=3 else None
def ask(body):
    """try each model in turn; returns parsed JSON or None when today's free limit is used up"""
    for turn in range(12):
        wait=20
        for m in MODELS:
            if m in dead: continue
            q=urllib.request.Request(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent',headers={'X-goog-api-key':K,'Content-Type':'application/json'},data=json.dumps(body).encode())
            try:
                r=json.load(urllib.request.urlopen(q,timeout=240)); t=''.join(p.get('text','') for p in r['candidates'][0]['content']['parts'] if not p.get('thought')); return m,json.loads(t),r['usageMetadata']['totalTokenCount']
            except urllib.error.HTTPError as e:
                if e.code>=500: print('  busy',m,e.code,flush=True)
                s=e.read().decode(errors='replace').replace(K,'[key]')
                if e.code==429:
                    print('  limit',m,re.findall(r'limit: \d+|PerDay|PerMinute|input_token|_requests',s)[:6],flush=True)
                    if 'PerDay' in s or 'per day' in s.lower(): dead.add(m)
                    d=re.search(r'retryDelay": "(\d+)',s); wait=max(wait,min(70,int(d[1])+2 if d else 60))
                elif e.code in(400,403,404): print('GEMINI SAID',m,e.code,s[:400]); dead.add(m)
            except Exception as e: print('  no answer from',m,type(e).__name__,flush=True)
        if len(dead)==len(MODELS): return None
        time.sleep(wait)
    return None
def watch(v,out,save):
    R=v['rounds']; spots=SPOTS.get(v['map']) or 'the usual callouts of the map'
    S=dict(type='ARRAY',items=dict(type='OBJECT',required=['round','side','live','route','fight','kill'],properties=dict(round=dict(type='INTEGER'),side=dict(type='STRING',enum=['CT','T']),live=dict(type='STRING'),fight=dict(type='STRING',nullable=True),kill=dict(type='BOOLEAN'),route=dict(type='ARRAY',items=dict(type='OBJECT',required=['spot','at'],properties=dict(spot=dict(type='STRING'),at=dict(type='STRING')))))))
    for i in range(0,len(R),N):
        if all(str(r) in out for r in range(i+1,min(i+N,len(R))+1)): continue
        P=[]
        for r in range(i+1,min(i+N,len(R))+1):
            P+=[dict(text=f'Clip of round {r}:'),dict(fileData=dict(fileUri='https://www.youtube.com/watch?v='+v['id']),videoMetadata=dict(startOffset=f"{R[r-1]}s",endOffset=f"{min(R[r-1]+CLIP,R[r]) if r<len(R) else R[r-1]+CLIP}s",fps=1))]
        P.append(dict(text=f"""These are clips of a CS2 match on {(v['map'] or 'an unnamed map')[3:]}, all from one player's point of view, one clip per round. Follow where HE goes from the scenery and his arrow on the radar, not where teammates are or what they say. Write every time as the video's own timestamp, MM:SS, as shown for the frames. For every clip give:
round; side (CT or T: from the spawn he starts in and his gear);
live: the time freeze time ends and players can move freely (the round clock starts running down from 1:55);
route: the spots he passes through in order after that, each with the time he enters it. Use only these names: {spots}. Include every spot he stays in for a second or more, up to his first fight or the end of the clip;
fight: the time of his first kill or his own death, whichever is first, or null if neither happens in the clip;
kill: true if that first event was his kill.
Answer only from what is visible."""))
        a=ask(dict(contents=[dict(parts=P)],generationConfig=dict(responseMimeType='application/json',responseSchema=S,thinkingConfig=dict(thinkingLevel=os.environ.get('GT','low')),mediaResolution=os.environ.get('GR','MEDIA_RESOLUTION_MEDIUM'))))
        if a is None: return None
        m,J,tk=a; print('  rounds',i+1,'to',min(i+N,len(R)),m,tk,'tokens',flush=True)
        for x in J:
            r=x['round']
            if not i+1<=r<=min(i+N,len(R)): continue
            c0=R[r-1]; l=sec(x['live'])
            if l is None or not c0-1<=l<=c0+CLIP: print('  round',r,'has no usable start time'); l=c0+14
            f=sec(x['fight']); f=None if f is None or f<l else f-l; rt=[[p['spot'],q-l] for p in x['route'] if (q:=sec(p['at'])) is not None and c0-1<=q<=c0+CLIP+1]
            out[str(r)]=dict(side=x['side'],live=l-c0,fight=f,kill=x['kill'],route=rt,by=m)
        save()
    return out
if __name__=='__main__':
    K=open(sys.argv[1],encoding='utf-8-sig').read().strip(); V=json.load(open(sys.argv[2])); seen=json.load(open(sys.argv[3])) if os.path.exists(sys.argv[3]) else {}
    mx=int(sys.argv[5]) if len(sys.argv)>5 else 20; only=sys.argv[6] if len(sys.argv)>6 else None; n=0
    for v in V:
        if len(seen.get(v['id'],{}))>=len(v['rounds']) or only and v['id']!=only or not v['map'] or n>=mx: continue
        print(v['title'][:80],flush=True); o=watch(v,seen.setdefault(v['id'],{}),lambda:json.dump(seen,open(sys.argv[4],'w')))
        if o is None: print('STOPPED: free limit reached or Gemini busy; the rest waits for the next run'); break
        n+=1
    print('WATCHED',n,'TOTAL',len(seen))
