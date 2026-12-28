"""La Serre de minuit."""
from random import sample, choice, randrange
from fastapi import APIRouter
from . import run_room

router=APIRouter()
rooms={}
scores=[]
steps=('leaf','wood','valve','pour','star','beam','lily','win')

def mission():
    seeds=sample(range(1,6),5)
    digits=sample('0123456789',5)
    order=sample(range(4),4)
    grid=[order[(i+j)%4] for i in sample(range(4),4) for j in range(4)]
    holes=[4*i+randrange(4) for i in range(4)]
    lights=[0]*9
    while not any(lights):
        for i in sample(range(9),5):
            for j in range(9):
                if abs(i//3-j//3)+abs(i%3-j%3)<=1: lights[j]^=1
    stars=sample(range(9),4)
    petals=sample(range(1,9),8)
    return dict(seeds=seeds,digits=digits,grid=grid,holes=holes,lights=lights,
                target=choice([[4,4,0],[4,1,3],[1,4,3],[2,5,1]]),
                stars=stars,turn=choice([1,2,3]),flip=randrange(2),
                petals=petals,jumps=sample([2,3,5,6,7],4),start=randrange(8),
                seals=sample('0123456789',4),order=sample(range(4),4))

def beam(bits,flip):
    if len(bits)!=6 or set(bits)-set('01'):return False
    mirrors=[(1,2),(1,0),(3,0),(3,4),(4,4),(4,2)]
    x,y,dx,dy=0,2,1,0
    seen=set()
    while 0<=x<5 and 0<=y<5:
        if (x,y) in mirrors:
            i=mirrors.index((x,y))
            seen.add(i)
            dx,dy=(dy,dx) if int(bits[i])^flip else (-dy,-dx)
        x+=dx;y+=dy
    return (x,y)==(5,2) and len(seen)==6

def puzzle(r,g,op,v):
    a=r['voyage']
    if op!=steps[len(g['bag'])]:return
    if op=='leaf' and v==''.join(d for _,d in sorted(zip(a['seeds'],a['digits']))):return op
    if op=='wood' and v==''.join(str(a['grid'][i]) for i in a['holes']):return op
    if op=='valve':
        if len(v)!=9 or set(v)-set('01'):return
        if all(sum(int(v[j]) for j in range(9) if abs(i//3-j//3)+abs(i%3-j%3)<=1)%2==a['lights'][i] for i in range(9)):return op
    if op=='pour':
        amounts=[8,0,0]
        if set(v)-set('012345'):return
        for move in v:
            i,j=[(0,1),(0,2),(1,0),(1,2),(2,0),(2,1)][int(move)]
            n=min(amounts[i],[8,5,3][j]-amounts[j])
            amounts[i]-=n
            amounts[j]+=n
        if amounts==a['target']:return op
    if op=='star':
        cells=a['stars']
        for _ in range(a['turn']):cells=[i%3*3+2-i//3 for i in cells]
        if v==''.join(map(str,cells)):return op
    if op=='beam' and beam(v,a['flip']):return op
    if op=='lily' and v==''.join(str(a['petals'][(a['start']+sum(a['jumps'][:i]))%8]) for i in range(1,5)):return op
    if op=='win' and v==''.join(a['seals'][i] for i in a['order']):return op

def clues(out,r,g):
    a=r['voyage']
    n=len(g['bag'])
    out['seals']=a['seals'][:(n+1)//2]
    out.update(seeds=a['seeds'],digits=a['digits'])
    if n>=1:out['tiles']=[None if i in a['holes'] else x for i,x in enumerate(a['grid'])]
    for i,keys in enumerate([['lights'],['target'],['stars','turn'],['flip'],['petals','jumps','start'],['order']],2):
        if n>=i:out.update({k:a[k] for k in keys})

@router.post('/api/garden')
async def play(msg:dict):
    return run_room(msg,rooms,scores,steps,mission,puzzle,clues)
