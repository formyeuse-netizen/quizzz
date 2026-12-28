"""Le Vol du masque — Alger, 1936."""
import random as rng
from fastapi import APIRouter
from . import run_room

router=APIRouter()
rooms={}
scores=[]
steps=('glass','sole','film','lens','ledger','keyset','casefile','win')

def mission():
    pick=rng.sample
    # Each innocent has an alibi on exactly one pair of physical clues.
    facts=[rng.randint(2,8),rng.randint(36,44),rng.randint(11,58),rng.randint(2,8),rng.randint(2,8),rng.randint(11,98)]
    people=[facts[:]]
    for i in range(3):
        profile=facts[:]
        for j in (2*i,2*i+1):profile[j]+=1 if rng.randrange(2) else -1
        people.append(profile)
    rng.shuffle(people)
    rows=[pick(range(1,10),4) for _ in range(4)]
    mask=pick(range(4),4)
    tracks=pick(range(16),6)
    stamp=pick(range(60),5)
    lag=pick(range(4,30),5)
    places=pick(range(24),4)
    digits=pick('0123456789',4)
    minute=rng.randint(12,44)
    visits=[(minute-rng.randint(1,9),minute+rng.randint(1,9)) for _ in range(3)]
    visits.extend([(minute-11,minute-2),(minute+1,minute+10),(minute-10,minute)])
    rng.shuffle(visits)
    teeth=pick(range(1,7),5)
    order=pick(range(6),6)
    return dict(facts=facts,people=people,rows=rows,mask=mask,tracks=tracks,
                stamp=stamp,lag=lag,places=places,digits=digits,minute=minute,
                visits=visits,teeth=teeth,order=order)

def join(items):return ''.join(map(str,items))

def puzzle(r,g,op,v):
    a=r['voyage']
    n=len(g['bag'])
    if op!=steps[n]:return
    if op=='glass':answer=join(row[i] for row,i in zip(a['rows'],a['mask']))
    elif op=='sole':answer=''.join(format(i,'x') for i in sorted(j//4*4+3-j%4 for j in a['tracks']))
    elif op=='film':answer=join(sorted(range(5),key=a['stamp'].__getitem__))
    elif op=='lens':answer=join(a['digits'])
    elif op=='ledger':answer=join(i for i,(x,y) in enumerate(a['visits']) if x<=a['minute']<y)
    elif op=='keyset':answer=join(7-x for x in reversed(a['teeth']))
    elif op=='casefile':answer=str(a['people'].index(a['facts']))
    elif op=='win':answer=join(a['facts'][i]%10 for i in a['order'])
    if v==answer:return op

def clues(out,r,g):
    a=r['voyage']
    n=len(g['bag'])
    out.update(facts=a['facts'][:n],glass=[[None if i==col else x for i,x in enumerate(row)] for row,col in zip(a['rows'],a['mask'])],sums=list(map(sum,a['rows'])))
    if n>=1:out['tracks']=a['tracks']
    if n>=2:out['photos']=[[t+d,d] for t,d in zip(a['stamp'],a['lag'])]
    if n>=3:out.update(places=a['places'],digits=a['digits'])
    if n>=4:out.update(minute=a['minute'],visits=a['visits'])
    if n>=5:out['teeth']=a['teeth']
    if n>=6:out['people']=a['people']
    if n>=7:out.update(order=a['order'],culprit=a['people'].index(a['facts']))

@router.post('/api/museum')
async def play(msg:dict):
    return run_room(msg,rooms,scores,steps,mission,puzzle,clues)
