"""Le Barrage — shared flood levels per team."""
import time,random as rng
from fastapi import APIRouter
from escales import run_room
router=APIRouter()
rooms={}
scores=[]
steps=('gauges','fuses','rotor','wheel','case','map','vice','sluice','signal','win')
walls=(0,0,1,1,2,2,2,3,3,3)
limits=(38,65,45,52,23,60,35,47,54,28)
def perm(n):return rng.sample(range(n),n)
def mission():
    bits=rng.randrange(1,16)
    return dict(nums=rng.sample(range(1,10),4),order=perm(4),bits=bits,
        offset=rng.randrange(1,12),aim=rng.choice([1,2,3,4,6,7]),
        tiles=rng.sample(range(9),4),route=rng.choice(['RRDD','DRDR','RDDR','DRRD','DDRR','RDRD']),
        grid=rng.sample(range(1,10),9),sizes=rng.sample(range(11,30),5),
        ratio=rng.randrange(2,8),word=perm(4),seals=rng.sample('123456789',4),final=perm(4))
def update(r,g):
    now=time.time()
    lv=g.setdefault('levels',[16,72,58,81])
    n=int((now-g.get('tick',r['start']))/12)
    if n>0:
        g['tick']=g.get('tick',r['start'])+n*12
        lv[:]=[min(88,x+n) for x in lv]
    return lv
def answer(a,i):
    if i==0:return ''.join(str(a['nums'][n]) for n in a['order'])
    if i==1:return str(a['bits'])
    if i==2:return str((12-a['offset'])%12)
    if i==3:return str(a['aim'])
    if i==4:return ''.join(map(str,sorted(a['tiles'])))
    if i==5:
        p=0;v=''
        for d in a['route']:
            p+=1 if d=='R' else 3
            v+=str(a['grid'][p])
        return v
    if i==6:return ''.join(str(a['sizes'].index(x)) for x in sorted(a['sizes']))
    if i==7:return str(a['ratio'])
    if i==8:return ''.join(map(str,a['word'][::-1]))
    return ''.join(a['seals'][j] for j in a['final'])
def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i<10 and op==steps[i] and update(r,g)[walls[i]]<=limits[i] and v==answer(r['voyage'],i):return op
def clues(out,r,g):
    a=r['voyage'];i=min(9,len(g['bag']))
    out.update(levels=update(r,g),limit=limits[i],zone=walls[i],seals=a['seals'][:sum(k in g['bag'] for k in ('fuses','wheel','vice','signal'))])
    for k in ('nums order','bits','offset','aim','tiles','route grid','sizes','ratio','word','final')[i].split():out[k]=a[k]
    if i==1:out['bits']=a['bits']^(a['bits']<<1&15)
@router.post('/api/barrage')
async def play(msg:dict):
    out=run_room(msg,rooms,scores,steps,mission,puzzle,clues)
    if 'bag' in out and 'winner' not in out and out['left']>0 and not out['dark'] and msg.get('op')=='pump':
        r=rooms[out['code']];g=r['groups'][out['team']]
        v=str(msg.get('v',''))
        if len(v)==2 and all(x in '0123' for x in v) and v[0]!=v[1] and not out['spy'] and time.time()>=g.get('cooldown',0):
            src,dst=map(int,v);lv=g['levels']
            amt=min(25,lv[src])
            if amt:
                lv[src]-=amt
                overflow=max(0,lv[dst]+amt-88)
                lv[dst]=min(88,lv[dst]+amt)
                g['cooldown']=time.time()+0.45
                if overflow:
                    g['cost']+=10
                    out['left']=max(0,out['left']-10)
                out['moved']=amt
                out['spill']=overflow
    return out
