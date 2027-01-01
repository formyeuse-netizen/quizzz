import random as R
from fastapi import APIRouter
from escales import run_room
router=APIRouter()
rooms={}
scores=[]
steps=tuple('lens'+str(i) for i in range(9))+('win',)
def move(p,d):
    q=p+[1,6,-1,-6][d]
    return q if 0<=q<30 and abs(q%6-p%6)<=1 else -1
def trace(a,v):
    stack=[(a['source'],a['dir'])]
    seen=set();hits=set()
    while stack:
        p,d=stack.pop()
        if (p,d) in seen:continue
        seen.add((p,d))
        q=move(p,d)
        if q<0 or q in a['rocks'] or q==a['source']:continue
        if q in a['targets']:
            hits.add(q);continue
        if q in a['glass']:
            if q in a['split']:stack.append((q,d))
            d=d^(1 if v[a['glass'].index(q)]=='1' else 3)
        stack.append((q,d))
    return len(hits)
def plan(i):
    count=1+i//2+(i>=8)
    forks=(i>=3)+(i>=7)
    while True:
        d=R.randrange(4)
        start=[R.randrange(5)*6,R.randrange(6),R.randrange(5)*6+5,24+R.randrange(6)][d]
        paths=[(start,d)]
        used={start};mir={};targets=[];split=[]
        for k in range(count):
            p,heading=paths.pop(R.randrange(len(paths)))
            opts=[]
            while True:
                p=move(p,heading)
                if p<0 or p in used:break
                used.add(p)
                turns=[b for b in [1,3] if move(p,heading^b)>=0 and move(p,heading^b) not in used]
                if turns and (len(split)>=forks or (move(p,heading)>=0 and move(p,heading) not in used)):
                    opts.append((p,turns))
                    if R.random()<.58:break
            if not opts:break
            p,turns=opts[-1]
            b=R.choice(turns);mir[p]=int(b==1)
            if len(split)<forks:
                split.append(p);paths.append((p,heading))
            paths.append((p,heading^b))
        if len(mir)!=count:continue
        for p,h in paths:
            q=move(p,h)
            if q<0 or q in used:break
            used.add(q);targets.append(q)
        if len(targets)!=forks+1:continue
        free=list(set(range(30))-used);R.shuffle(free)
        for _ in range(min(i//2,len(free))):mir[free.pop()]=R.randrange(2)
        glass=sorted(mir)
        solution=''.join(str(mir[p]) for p in glass)
        a=dict(source=start,dir=d,glass=glass,targets=targets,rocks=free[:i//2],split=split)
        if trace(a,solution)!=len(targets):continue
        flips=R.sample(range(len(glass)),min(len(glass),2+i//2))
        a['initial']=''.join(str(int(c)^(j in flips)) for j,c in enumerate(solution))
        if trace(a,a['initial'])<len(targets):return a,solution
def mission():return [plan(i) for i in range(10)]
def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i>=10 or op!=steps[i]:return
    a,_=r['voyage'][i]
    if len(v)==len(a['glass']) and set(v)<=set('01') and trace(a,v)==len(a['targets']):return op
def clues(out,r,g):
    a,v=r['voyage'][min(9,len(g['bag']))]
    out['map']=a
    if out['stage'] in g['hints']:out['guide']=v
@router.post('/api/phare')
async def play(msg:dict):return run_room(msg,rooms,scores,steps,mission,puzzle,clues)
