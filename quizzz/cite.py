from fastapi import APIRouter
from escales import run_room
import random as R
router=APIRouter()
rooms={}
scores=[]
steps=tuple('arch'+str(i) for i in range(9))+('win',)
def slide(pos,walls,d):
    a=list(pos)
    delta={'L':-1,'R':1,'D':6,'U':-6}[d]
    for j in sorted(range(len(a)),key=lambda j:-delta*a[j]):
        while True:
            q=a[j]+delta
            if not 0<=q<30 or abs(q%6-a[j]%6)>1 or q in walls or q in a:break
            a[j]=q
    return tuple(a)
def plan(i):
    depth=[2,3,4,5,4,5,6,7,9,11][i]
    for attempt in range(150):
        w=set(R.sample(range(30),R.randint(5,9)))
        start=tuple(R.sample(sorted(set(range(30))-w),1 if i<4 else 2))
        seen={start};layer={start:''}
        for n in range(depth):
            nxt={}
            for pos,v in layer.items():
                for d in 'LRUD':
                    p=slide(pos,w,d)
                    if p not in seen:nxt[p]=v+d;seen.add(p)
            if not nxt:break
            layer=nxt
        opts=[p for p in layer if not set(p).intersection(start)]
        if opts and (len(next(iter(layer.values())))==depth or attempt==149):
            target=R.choice(opts)
            return dict(start=start,walls=sorted(w),target=target,limit=len(layer[target])+2),layer[target]
    return fallback[i]
def mission():return [plan(i) for i in range(10)]
def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i>=10 or steps[i]!=op:return
    a,_=r['voyage'][i]
    if len(v)>a['limit'] or set(v)-set('LRUD'):return
    p=a['start']
    for d in v:p=slide(p,a['walls'],d)
    if p==a['target']:return op
def clues(out,r,g):
    a,v=r['voyage'][min(9,len(g['bag']))]
    out['map']=a
    if out['stage'] in g['hints']:out['guide']=v
@router.post('/api/cite')
async def play(msg:dict):return run_room(msg,rooms,scores,steps,mission,puzzle,clues)

fallback=[({'start': (14,), 'walls': [0, 11, 13, 15, 25], 'target': (5,), 'limit': 4}, 'UR'), ({'start': (22,), 'walls': [7, 9, 13, 23, 25, 27, 28, 29], 'target': (17,), 'limit': 5}, 'URD'), ({'start': (22,), 'walls': [1, 4, 6, 14, 15, 21, 25], 'target': (18,), 'limit': 6}, 'ULDL'), ({'start': (2,), 'walls': [3, 4, 5, 8, 12], 'target': (24,), 'limit': 7}, 'LDRDL'), ({'start': (7, 22), 'walls': [3, 14, 19, 24, 26, 27, 29], 'target': (0, 5), 'limit': 6}, 'LDRU'), ({'start': (3, 4), 'walls': [0, 9, 11, 13, 17, 19, 20, 26, 27], 'target': (6, 1), 'limit': 7}, 'LDLUL'), ({'start': (1, 14), 'walls': [6, 9, 16, 17, 18, 20, 25], 'target': (5, 4), 'limit': 8}, 'ULDRUR'), ({'start': (28, 13), 'walls': [0, 6, 11, 17, 20, 22, 26], 'target': (18, 24), 'limit': 9}, 'ULULDLD'), ({'start': (25, 22), 'walls': [5, 7, 13, 15, 19, 21, 28], 'target': (23, 27), 'limit': 11}, 'RULDLURDR'), ({'start': (1, 6), 'walls': [3, 12, 13, 16, 29], 'target': (10, 24), 'limit': 13}, 'URDLURDRULD')]
