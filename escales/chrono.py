"""L’Horloger de la Casbah — four linked pairs across a century."""
import random as rng
from fastapi import APIRouter
from . import run_room

router=APIRouter()
rooms={}
scores=[]
steps=('ink','print','drum','echo','weight','dial','route','win')
moves=((0,1),(0,2),(1,0),(1,2),(2,0),(2,1))

def mission():
    # Build a self-avoiding 6-step route on the vault, then leave a few extra passages.
    while True:
        path=[0]
        for _ in range(6):
            i=path[-1]
            options=[j for j in range(16) if j not in path and adjacent(i,j)]
            if not options:break
            path.append(rng.choice(options))
        if len(path)==7 and path[-1]==15:break
    extra=rng.sample(sorted(set(range(16))-set(path)),3)
    return dict(pages=rng.sample(range(1,7),6),total=rng.choice([13,14,15]),
                names=rng.sample('0123456789',6),gears=rng.sample(range(6),3),
                pins=rng.sample(range(1,8),5),post=rng.choice([1,2]),
                hours=rng.sample(range(1,13),4),blocked=sorted(set(range(16))-set(path+extra)),
                face=rng.choices('0123456789',k=16))

def adjacent(i,j):
    return abs(i//4-j//4)+abs(i%4-j%4)==1

def puzzle(r,g,op,v):
    if op!=steps[len(g['bag'])]:return
    a=r['voyage']
    if op=='ink' and len(v)==len(set(v))==4 and set(v)<=set('012345') and sum(a['pages'][int(i)] for i in v)==a['total']:
        g['ink']=list(map(int,v))
        return op
    if op=='print' and v==''.join(a['names'][i] for i in g['ink']):return op
    if op=='drum' and len(v)==3 and set(v)<=set('012345'):
        x,y,z=map(int,v)
        if [(x+y)%6,(y+z)%6,z]==a['gears']:return op
    if op=='echo' and v==''.join(map(str,reversed(a['pins']))):return op
    if op=='weight':
        towers=[[4,3,2,1],[],[]]
        if set(v)-set('012345'):return
        for m in v:
            i,j=moves[int(m)]
            if not towers[i] or (towers[j] and towers[j][-1]<towers[i][-1]):return
            towers[j].append(towers[i].pop())
        if len(towers[a['post']])==4:return op
    if op=='dial' and v==''.join(str(12-h or 12).zfill(2) for h in a['hours']):return op
    if op=='route' and len(v)==len(set(v))==7 and v.startswith('0') and v.endswith('f') and set(v)<=set('0123456789abcdef'):
        cells=[int(i,16) for i in v]
        if not set(cells).intersection(a['blocked']) and all(adjacent(i,j) for i,j in zip(cells,cells[1:])):
            g['route']=cells
            return op
    if op=='win' and v==''.join(a['face'][i] for i in reversed(g['route'][1:-1])):return op

def clues(out,r,g):
    a=r['voyage']
    n=len(g['bag'])
    out.update(pages=a['pages'],total=a['total'])
    if n:out.update(ink=g['ink'],names=a['names'])
    for i,key in enumerate(('gears','pins','post','hours','blocked','face'),2):
        if n>=i:out[key]=a[key]
    if n==7:out['route']=g['route']

@router.post('/api/chrono')
async def play(msg:dict):
    return run_room(msg,rooms,scores,steps,mission,puzzle,clues)
