"""Abysses · S-09. Independent sessions and score table."""
import random
from fastapi import APIRouter
from . import run_room

router=APIRouter()
rooms={}
scores=[]
steps=('power','valve','sonar','radio','route','tank','echo','win')

def mission():
    sample=random.sample
    target=random.randrange(12,31)
    clicks=sample(range(1,5),3)
    valves=[(clicks[i]+clicks[i-1])%5 for i in range(3)]
    x,y=sample(range(1,6),2)
    distances=[x+y,6-x+y,x+6-y]
    code=sample('0123456789',4)
    # Two blocked cells per interior column, with a guaranteed path.
    pos=0
    safe=[0]
    while pos!=24:
        pos+=random.choice(([1] if pos%5<4 else [])+([5] if pos<20 else []))
        safe.append(pos)
    mines=sample(sorted(set(range(25))-set(safe)),9)
    echo=random.choices('1234',k=6)
    scraps=list(zip(sample(range(1,10),4),sample('0123456789',4)))
    return dict(target=target,valves=valves,distances=distances,point=y*7+x,
                code=code,mines=mines,volume=random.choice([1,4]),echo=echo,scraps=scraps)

def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i>=len(steps) or op!=steps[i]:return
    a=r['voyage']
    if op=='power' and v==format(a['target'],'05b'):return op
    if op=='valve' and len(v)==3 and all(c in '01234' for c in v):
        if [(int(v[j])+int(v[j-1]))%5 for j in range(3)]==a['valves']:return op
    if op=='sonar' and v==str(a['point']):return op
    if op=='radio' and v==''.join(a['code']):return op
    if op=='route':
        pos=0
        for c in v:
            if c=='R' and pos%5<4:pos+=1
            elif c=='D' and pos<20:pos+=5
            else:return
            if pos in a['mines']:return
        if pos==24:return op
    if op=='tank':
        x=y=0
        for c in v:
            if c=='A':x=5
            elif c=='B':y=3
            elif c=='a':x=0
            elif c=='b':y=0
            elif c=='X':n=min(x,3-y);x-=n;y+=n
            elif c=='Y':n=min(y,5-x);y-=n;x+=n
            else:return
        if x==a['volume']:return op
    if op=='echo' and v==''.join(reversed(a['echo'])):return op
    if op=='win' and v==''.join(d for _,d in sorted(a['scraps'],reverse=True)):return op

def clues(out,r,g):
    a=r['voyage']
    i=len(g['bag'])
    out['scraps']=a['scraps'][:(i+1)//2]
    for field in ['target','valves','distances','code','mines','volume','echo'][:i+1]:
        if field=='code':
            out['morse']=[('-----','.----','..---','...--','....-','.....','-....','--...','---..','----.')[int(d)] for d in a[field]]
        else:out[field]=a[field]

@router.post('/api/abyss')
async def play(msg:dict):
    return run_room(msg,rooms,scores,steps,mission,puzzle,clues)

