"""Les Archives de minuit. Nine independent exhibits and one shared portal."""
import random as rng
from fastapi import APIRouter
from . import run_room

router=APIRouter()
rooms={}
scores=[]
steps=('keys','gold','lock','sonar','rail','tuner','buds','timepiece','mask','win')

def distance(i,j,n):
    return abs(i//n-j//n)+abs(i%n-j%n)

def mission():
    pick=rng.sample
    keys=[pick(range(1,8),6) for _ in range(4)]
    coins=list(zip(pick(range(1,10),6),pick(range(1,10),6)))
    pickset=pick(range(6),3)
    target=[sum(coins[i][j] for i in pickset) for j in range(2)]
    lock=pick(range(1,10),3)
    cell=rng.choice([i for i in range(25) if i not in (0,4,20)])
    rail=rng.choices(range(1,10),k=9)
    def cost(i):
        if i==8:return rail[i]
        return rail[i]+min(cost(j) for j in (i+1,i+3) if j<9 and distance(i,j,3)==1)
    row=pick(range(1,5),4)
    cols=pick(range(1,5),4)
    flowers=[int(c<=r) for r in row for c in cols]
    start=rng.randrange(1440)
    delta=pick([-145,-95,-45,35,80,115,135],3)
    # Symmetries of a serpentine walk preserve edge adjacency.
    path=rng.choice([[0,1,2,5,4,3,6,7,8],[0,1,2,5,8,7,6,3,4],[4,1,0,3,6,7,8,5,2]])
    for _ in range(rng.randrange(4)):path=[3*(i%3)+2-i//3 for i in path]
    if rng.randrange(2):path=path[::-1]
    return dict(keys=keys,coins=coins,target=target,lock=lock,cell=cell,rail=rail,budget=cost(0),
                freq=pick(range(1,10),2),flowers=flowers,row=row,cols=[5-c for c in cols],
                start=start,delta=delta,masks=pick(list('012345')*2,12),path=path,tiles=pick(range(9),9))

def join(v):return ''.join(map(str,v))

def puzzle(r,g,op,v):
    a=r['voyage']
    if op=='keys':ans=join(28-sum(row) for row in a['keys'])
    elif op=='gold':
        if len(v)==len(set(v))==3 and set(v)<=set('012345') and [sum(a['coins'][int(i)][j] for i in v) for j in range(2)]==a['target']:return op
        return
    elif op=='lock':ans=join(a['lock'])
    elif op=='sonar':ans=str(a['cell'])
    elif op=='rail':
        if len(v)==5 and v[0]=='0' and v[-1]=='8' and set(v)<=set('012345678'):
            path=list(map(int,v))
            if all(distance(i,j,3)==1 for i,j in zip(path,path[1:])) and sum(a['rail'][i] for i in path)==a['budget']:return op
        return
    elif op=='tuner':ans=join(a['freq'])
    elif op=='buds':ans=join(a['flowers'])
    elif op=='timepiece':
        t=(a['start']+sum(a['delta']))%1440
        ans=f'{t//60:02}{t%60:02}'
    elif op=='mask':
        if len(v)==12 and set(v)==set('0123456789ab') and all(a['masks'][int(v[i],16)]==a['masks'][int(v[i+1],16)] for i in range(0,12,2)):return op
        return
    elif op=='win' and len(g['bag'])==9:ans=join(a['path'])
    else:return
    if v==ans:return op

def clues(out,r,g):
    a=r['voyage']
    x,y,z=a['lock']
    out.update({k:a[k] for k in ('keys','coins','target','rail','budget','freq','row','cols','start','delta','masks')})
    out.update(pairs=[x+y,y+z,x+z],ranges=[distance(a['cell'],i,5) for i in (0,4,20)])
    path=a['path']
    arrows={i:{1:'→',-1:'←',3:'↓',-3:'↑'}[j-i] for i,j in zip(path,path[1:])}
    out['tiles']={k:[i,arrows.get(i,'◆')] for k,i in zip(steps,a['tiles']) if k in g['bag']}

@router.post('/api/archive')
async def play(msg:dict):
    order=steps
    if msg.get('op')=='hint' and msg.get('v') in steps:
        k=msg['v']
        # The shared engine charges a hint for the first unsolved exhibit.
        room=rooms.get(str(msg.get('code','')).upper())
        player=next((p for p in room['players'] if p['token']==msg.get('token')),None) if room else None
        if player and 'groups' in room:
            bag=room['groups'][player['team']]['bag']
            if k in bag or (k=='win' and len(bag)<9):msg={**msg,'op':'poll'}
            else:order=(k,)+tuple(x for x in steps if x!=k)
    return run_room(msg,rooms,scores,order,mission,puzzle,clues)
