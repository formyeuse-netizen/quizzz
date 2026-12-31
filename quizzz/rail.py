import random as R
from fastapi import APIRouter
from escales import run_room
router=APIRouter()
rooms={}
scores=[]
steps=tuple('line'+str(i) for i in range(9))+('win',)
def move(p,d):
    if d not in 'URDLW':return -1
    x=p%6
    if (d=='R' and x==5) or (d=='L' and not x):return -1
    return p+dict(U=-6,R=1,D=6,L=-1,W=0)[d]
def plan(i):
    size=5+i
    while True:
        path=[R.randrange(30)]
        while len(path)<=size:
            opts=[move(path[-1],d) for d in 'URDL']
            opts=[q for q in opts if 0<=q<30 and q not in path]
            if not opts:break
            path.append(R.choice(opts))
        if len(path)>size:break
    rest=list(set(range(30))-set(path))
    switches=R.sample(path[1:-1],0 if i<2 else 1 if i<6 else 2)
    lights=R.sample([q for q in path[1:-1] if q not in switches],0 if i<4 else 1 if i<7 else 2)
    lights.sort(key=path.index)
    track=path.copy()
    for _ in range(3+i//2):
        track.append(R.choice(list({move(q,d) for d in 'URDL' for q in track if move(q,d) in rest and move(q,d) not in track})))
    stops=[path[size*j//(2+i//3)] for j in range(1,2+i//3)]+[path[-1]]
    seq=''
    gates={}
    arrows={}
    for p,q in zip(path,path[1:]):
        d=next(d for d in 'URDL' if move(p,d)==q)
        if p in switches:arrows[str(p)]=d
        if q in lights:
            if q==lights[0] or R.randrange(2):seq+='W'
            gates[str(q)]=(len(seq)+1)%2
        seq+=d
    R.shuffle(track)
    return dict(start=path[0],track=track,stops=stops,gates=gates,arrows=arrows,limit=len(seq)),seq
def mission():return [plan(i) for i in range(10)]
def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i>=10 or op!=steps[i]:return
    a,_=r['voyage'][i]
    p=a['start'];j=0
    if len(v)>a['limit']:return
    for t,d in enumerate(v,1):
        if d!='W' and a['arrows'].get(str(p),d)!=d:return
        p=move(p,d)
        if p not in a['track'] or (d!='W' and a['gates'].get(str(p),t%2)!=t%2):return
        if p==a['stops'][j]:
            j+=1
            if j==len(a['stops']):return op if t==len(v) else None
def clues(out,r,g):
    a,seq=r['voyage'][min(9,len(g['bag']))]
    out['map']=a
    if out['stage'] in g['hints']:out['prefix']=seq[:len(seq)//2+1]
@router.post('/api/rail')
async def play(msg:dict):return run_room(msg,rooms,scores,steps,mission,puzzle,clues)
