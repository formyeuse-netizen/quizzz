"""Le Musée des Regards. One guardian per team, shared line of sight."""
import time,random as rng
from fastapi import APIRouter
from escales import run_room
router=APIRouter()
rooms={}
scores=[]
steps=('clock','guest','beam','glass','focus','negative','stars','orbit','safe','win')
def perm(n):return rng.sample(range(n),n)
def mission():
    return dict(hour=rng.randint(1,11),minute=rng.randint(1,59),keys=perm(5),pattern=perm(5)[:4],
        path=rng.choice(['0101','0110','1001','1010']),dots=perm(9)[:4],
        focus=rng.randint(2,8),strip=perm(9)[:4],sky=perm(16)[:5],
        orbit=rng.randint(1,11),plates=rng.sample('123456789',4),order=perm(4))
def answer(a,i):
    if i==0:
        h,m=divmod(720-a['hour']*60-a['minute'],60)
        return f'{h or 12:02}{m:02}'
    if i==1:return ''.join(str(a['keys'].index(n)) for n in a['pattern'])
    if i==2:return a['path']
    if i==3:return ''.join(map(str,sorted(n//3*3+2-n%3 for n in a['dots'])))
    if i==4:return str(a['focus'])
    if i==5:return ''.join(str(9-n) for n in a['strip'][::-1])
    if i==6:return ','.join(map(str,a['sky']))
    if i==7:return str(a['orbit'])
    if i==8:return ''.join(a['plates'][j] for j in a['order'])
    return 'open'
def tick(r,g,t):
    prev=g.get('checked',r['start'])
    g['checked']=t
    until=max(g.get('mirror',0),max(g.get('watch',{}).values(),default=0))
    delta=max(0,t-max(prev,until))
    watched=max(0,t-prev-delta)
    g['danger']=max(0,g.get('danger',0)-watched*4)+delta
    if g['danger']>=45:
        g['danger']=0
        g['cost']+=25
        g['strikes']=g.get('strikes',0)+1
def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i<10 and op==steps[i] and answer(r['voyage'],i)==v:
        if i==9 and (g.get('danger',0)<7 or g.get('mirror',0)>time.time() or any(v>time.time() for v in g.get('watch',{}).values())):return
        g['shards']=min(3,g.get('shards',2)+1)
        if i==8:g['danger']=0
        return op
def clues(out,r,g):
    a=r['voyage'];i=min(9,len(g['bag']))
    out['plates']=a['plates'][:sum(k in g['bag'] for k in ('guest','glass','negative','orbit'))]
    for k in ('hour minute','keys pattern','path','dots','focus','strip','sky','orbit','order','')[i].split():out[k]=a[k]
@router.post('/api/regards')
async def play(msg:dict):
    now=time.time()
    r=rooms.get(str(msg.get('code','')).upper())
    p=next((x for x in r['players'] if x['token']==msg.get('token')),None) if r else None
    if p and 'groups' in r and 'end' not in r:
        g=r['groups'][p['team']]
        tick(r,g,now)
        watch=g.setdefault('watch',{})
        if msg.get('look') is True and g['dark']<=now:watch[p['token']]=now+3.5
        else:watch.pop(p['token'],None)
        if msg.get('op')=='mirror' and g.get('mirror',0)<=now and g.get('shards',2)>0 and r.get('spy')!=p and g['dark']<=now:
            g['shards']=g.get('shards',2)-1
            g['mirror']=now+25
    out=run_room(msg,rooms,scores,steps,mission,puzzle,clues)
    if 'bag' in out:
        r=rooms[out['code']];g=r['groups'][out['team']]
        out.update(danger=int(g.get('danger',0)),strikes=g.get('strikes',0),
          guards=sum(v>now for v in g.get('watch',{}).values()),shards=g.get('shards',2),
          mirror=max(0,round(g.get('mirror',0)-now)))
    return out
