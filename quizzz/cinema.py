"""La Dernière Séance — Alger, 1974."""
import random as rng
from fastapi import APIRouter
from escales import run_room

router=APIRouter()
rooms={}
scores=[]
steps=('seat','till','splice','lamp','poster','mirror','coat','chest','cut','win')
frames=(0,0,0,0,5,-5,0,5,-5,0)

def mission():
    # roll through midnight, retaining a common timeline for both teams
    return dict(row=rng.randrange(1,5),col=rng.randrange(2,6),
        slip=''.join(rng.sample('123456789',4)),times=rng.sample([-7,-4,-1,2,4],5),
        lamps=rng.choice([((m<<1)^m^(m>>1))&31 for m in range(1,32) if ((m<<1)^m^(m>>1))&31]),offset=rng.choice([1,2,3,4,6,7,8,9]),
        reflection=''.join(rng.sample('123456789',4)),order=rng.sample(range(4),4),
        snap=rng.randrange(1,9),director=rng.randrange(2520),
        badges=rng.sample(range(101,999),10))

def puzzle(r,g,op,v):
    a=r['voyage']
    i=len(g['bag'])
    if i>=10 or steps[i]!=op:return
    f,_,val=v.partition(':')
    if f!=str(frames[i]):return
    if op=='seat':ok=val==str(a['row']*6+a['col']-1)
    if op=='till':ok=val==a['slip'][::2]+a['slip'][1::2]
    if op=='splice':ok=val==''.join(str(a['times'].index(t)) for t in sorted(a['times']))
    if op=='lamp':ok=val==str(a['lamps'])
    if op=='poster':ok=val==str((10-a['offset'])%10)
    if op=='mirror':ok=val==a['reflection'][::-1]
    if op=='coat':ok=val==str(a['director']%len(r['players']))
    if op=='chest':ok=val==''.join(a['slip'][j] for j in a['order'])
    if op=='cut':ok=val==str(a['snap'])
    if op=='win':ok=val==''.join(a['reflection'][j] for j in a['order'][::-1])
    return op if ok else None

def clues(out,r,g):
    a=r['voyage']
    i=len(g['bag'])
    out.update(row=a['row'],col=a['col'])
    for j,key in enumerate(('slip','times','lamps','offset','reflection','badges','order','snap'),1):
        if i>=j:out[key]=a[key]
    if i>=6:
        who=a['director']%len(r['players'])
        out['badge']=a['badges'][who]
        if i>=7:out['operator']=who

@router.post('/api/cinema')
async def play(msg:dict):
    out=run_room(msg,rooms,scores,steps,mission,puzzle,clues)
    if 'bag' in out:
        r=rooms[out['code']]
        if not r.get('long_reel'):
            duration={'solo':2400,'coop':2100,'spy':2100,'race':1800}[r['mode']]
            out['left']+=duration-r['duration']
            r.update(duration=duration,long_reel=True)
    return out

