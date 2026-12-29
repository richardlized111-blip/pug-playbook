"""Find FACEIT POV videos with a timestamp for every round, through the official YouTube Data API.
usage: python3 yt.py <key file> <current videos.json> <output videos.json> [days back, default 6]
Reads titles, descriptions and lengths only; never downloads video. Never prints the key."""
import sys,json,re,os,datetime as dt,urllib.request,urllib.parse,urllib.error
API='https://www.googleapis.com/youtube/v3/'; KEEP=400
# riflers only; no main AWPers
PLAYERS=['donk','NiKo','ropz','kyousuke','b1t','XANTARES','flameZ','frozen','Twistzz','jcobbb','xertioN','KSCERATO','malbsMd','HeavyGod','makazze','magixx','Magnojez']
MAPS={'mirage':'de_mirage','dust 2':'de_dust2','dust2':'de_dust2','dust ii':'de_dust2','anubis':'de_anubis','nuke':'de_nuke','ancient':'de_ancient','inferno':'de_inferno','overpass':'de_overpass','cache':'de_cache','train':'de_train'}
def rounds(desc):
    out={}
    for m in re.finditer(r'(?:(\d{1,2}):)?(\d{1,2}):(\d{2})\s*[-–—:|]*\s*(?:round|r)\s*#?(\d{1,2})\b',desc,re.I):
        h,a,b,r=m.groups(); out.setdefault(int(r),int(h or 0)*3600+int(a)*60+int(b))
    L=[out[i] for i in range(1,len(out)+1) if i in out]
    return L if len(L)==len(out)>=13 and L==sorted(L) else []
def entry(v):
    s=v['snippet']; t=s['title']; d=s.get('description',''); R=rounds(d)
    if not R or 'faceit' not in (t+d).lower() or not v['status'].get('embeddable'): return None
    who=[p for p in PLAYERS if re.search(r'\b'+re.escape(p)+r'\b',t,re.I)]
    if not who: return None
    mp=next((MAPS[k] for k in MAPS if k in t.lower()),None) or next((MAPS[k] for k in MAPS if k in d.lower()),None)
    return dict(id=v['id'],who=who,map=mp,at=s['publishedAt'],title=t,room=(re.findall(r'faceit\.com/\S*?room/(1-[0-9a-f-]{36})',d) or [None])[0],rounds=R)
if __name__=='__main__':
    key=open(sys.argv[1],encoding='utf-8-sig').read().strip()
    if not re.fullmatch(r'[\w.\-]{20,100}',key): sys.exit('KEY FILE LOOKS WRONG: it should hold only the key')
    def get(p,**q):
        r=urllib.request.Request(API+p+'?'+urllib.parse.urlencode(q),headers={'X-goog-api-key':key})
        try: return json.load(urllib.request.urlopen(r,timeout=30))
        except urllib.error.HTTPError as e:
            try: why=json.load(e)['error']['message']
            except Exception: why=''
            sys.exit(f'YOUTUBE SAID {e.code}: '+why.replace(key,'[key]')[:300])
    old=json.load(open(sys.argv[2])) if os.path.exists(sys.argv[2]) else []; had={v['id'] for v in old}
    since=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=int(sys.argv[4]) if len(sys.argv)>4 else 6)).strftime('%Y-%m-%dT%H:%M:%SZ'); ids=[]
    for p in PLAYERS: ids+=[i['id']['videoId'] for i in get('search',part='id',type='video',order='date',q=p+' FACEIT POV CS2',publishedAfter=since,maxResults=50).get('items',[])]
    ids=[i for i in dict.fromkeys(ids) if i not in had]; E=[]
    for i in range(0,len(ids),50): E+=[e for v in get('videos',part='snippet,status',id=','.join(ids[i:i+50]),maxResults=50).get('items',[]) if (e:=entry(v))]
    out=sorted(old+E,key=lambda e:e['at'],reverse=True)[:KEEP]
    open(sys.argv[3],'w').write('[\n'+',\n'.join(json.dumps(e) for e in out)+'\n]')
    for e in E: print('NEW',e['who'],e['map'],e['at'][:10],e['room'],e['title'][:80])
    print('VIDEOS NOW',len(out),'CHANGED',bool(E))
