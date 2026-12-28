"""Fréquence 13 — Alger, 1977."""
import random
from fastapi import APIRouter
from . import run_room

router=APIRouter()
rooms={}
scores=[]
steps=('script','tape','mix','wave','patch','mic','mast','win')

def mission():
    pick=random.sample
    rows=[pick('0123456789',6) for _ in range(4)]
    cuts=pick(range(6),4)
    marks=pick('ABCDEFGH',6)
    strips=pick([marks[i:i+2] for i in range(5)],5)
    faders=pick(range(1,10),3)
    waves=[random.randint(1,4),random.randint(2,5),random.randrange(4)]
    links=pick('12345',5)
    swaps=[pick(range(5),2) for _ in range(4)]
    tones=random.choices('012',k=7)
    bearing=random.randrange(8)
    turns=[random.choice([-3,-2,-1,1,2,3]) for _ in range(4)]
    archive=list(zip(pick(range(88,108),4),pick('0123456789',4)))
    return dict(rows=rows,cuts=cuts,marks=marks,strips=strips,faders=faders,waves=waves,
                links=links,swaps=swaps,tones=tones,bearing=bearing,turns=turns,archive=archive)

def puzzle(r,g,op,v):
    a=r['voyage']
    if op!=steps[len(g['bag'])]:return
    if op=='script' and v==''.join(row[j] for row,j in zip(a['rows'],a['cuts'])):return op
    if op=='tape' and v==''.join(str(a['strips'].index(a['marks'][i:i+2])) for i in range(5)):return op
    if op=='mix' and v==''.join(map(str,a['faders'])):return op
    if op=='wave' and v==''.join(map(str,a['waves'])):return op
    if op=='patch':
        pins=a['links'][:]
        for i,j in a['swaps']:pins[i],pins[j]=pins[j],pins[i]
        if v==''.join(pins):return op
    if op=='mic' and v==''.join(a['tones']):return op
    if op=='mast' and v==''.join(str((a['bearing']+sum(a['turns'][:i]))%8) for i in range(1,5)):return op
    if op=='win' and v==''.join(d for _,d in sorted(a['archive'])):return op

def clues(out,r,g):
    a=r['voyage']
    n=len(g['bag'])
    out['archive']=a['archive'][:(n+1)//2]
    out.update(rows=a['rows'],cuts=a['cuts'])
    if n>=1:out.update(strips=a['strips'],startMark=a['marks'][0])
    if n>=2:
        x,y,z=a['faders']
        out['meters']=[x+y,y+z,x+y+z]
    if n>=3:out['waves']=a['waves']
    if n>=4:out.update(links=a['links'],swaps=a['swaps'])
    if n>=5:out['tones']=a['tones']
    if n>=6:out.update(bearing=a['bearing'],turns=a['turns'])

@router.post('/api/radio')
async def play(msg:dict):
    return run_room(msg,rooms,scores,steps,mission,puzzle,clues)

