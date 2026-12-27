"""Line 00, Algiers. The two teams get the same timetable."""
import random
from fastapi import APIRouter
from . import run_room

router=APIRouter()
rooms={}
scores=[]
steps=('seat','clock','punch','map','track','cars','brake','win')
routes=('ABDF','ABEF','ACDF','ACEF')
edges=('AB','AC','BD','BE','CD','CE','DF','EF')

def mission():
    pick=random.sample
    seat=pick('123456789',9)
    stops=pick(range(9),4)
    minute=random.randrange(35,59)
    delay=pick(range(10,30),3)
    holes=pick(range(8),4)
    while True:
        times=dict(zip(edges,pick(range(2,16),8)))
        lengths=[sum(times[r[i:i+2]] for i in range(3)) for r in routes]
        if lengths.count(min(lengths))==1:break
    cars=pick('ABCDE',5)
    pairs=pick([cars[i]+cars[i+1] for i in range(4)],4)
    levers=pick(range(1,10),4)
    goal=random.randint(3,6)
    changes=pick([2,-2,3,-3,4,-4],6)
    # Generate a feasible order of pressure changes within the safe zone.
    import itertools
    paths=[p for p in itertools.permutations(range(6)) if all(1<=goal+sum(changes[j] for j in p[:i])<=8 for i in range(1,7))]
    stamps=list(zip(pick(range(1,10),4),pick('0123456789',4)))
    return dict(seat=seat,stops=stops,minute=minute,delay=delay,holes=holes,times=times,
                route=routes[lengths.index(min(lengths))],cars=cars,pairs=pairs,levers=levers,
                goal=goal,changes=changes,first=random.choice(paths)[0],stamps=stamps)

def puzzle(r,g,op,v):
    a=r['voyage']
    if op!=steps[len(g['bag'])]:return
    if op=='seat' and v==''.join(a['seat'][i] for i in a['stops']):return op
    if op=='clock':
        h,m=divmod((23*60+a['minute']+sum(a['delay']))%1440,60)
        if v==f'{h:02d}{m:02d}':return op
    if op=='punch' and v==''.join(str(i) for i in sorted(4*(i//4)+3-i%4 for i in a['holes'])):return op
    if op=='map' and v==a['route']:return op
    if op=='track' and v==''.join(str(i) for i in sorted(range(4),key=a['levers'].__getitem__)):return op
    if op=='cars' and v==''.join(a['cars']):return op
    if op=='brake' and sorted(v)==list('012345') and int(v[0])==a['first']:
        value=a['goal']
        for key in v:
            value+=a['changes'][int(key)]
            if not 1<=value<=8:return
        return op
    if op=='win' and v==''.join(d for _,d in sorted(a['stamps'])):return op

def clues(out,r,g):
    a=r['voyage']
    n=len(g['bag'])
    out['stamps']=a['stamps'][:(n+1)//2]
    for fields in [('seat','stops'),('minute','delay'),('holes',),('times',),('levers',),('pairs',),('goal','changes','first')][:n+1]:
        for k in fields:out[k]=a[k]

@router.post('/api/metro')
async def play(msg:dict):
    return run_room(msg,rooms,scores,steps,mission,puzzle,clues)

