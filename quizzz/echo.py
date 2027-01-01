import random as R
from fastapi import APIRouter
from escales import run_room
router=APIRouter()
rooms={}
scores=[]
steps=tuple('seal'+str(i) for i in range(9))+('win',)
def move(p,d):
    if (p%6==0 and d=='L') or (p%6==5 and d=='R'):return -1
    return p+dict(U=-6,D=6,L=-1,R=1,W=0).get(d,100)
def plan(i):
    n=3+i*7//9
    while True:
        a=[R.randrange(30)]
        for _ in range(n*2):
            opts=[q for q in (move(a[-1],d) for d in 'UDLR') if 0<=q<30 and q not in a]
            if not opts:break
            a.append(R.choice(opts))
        if len(a)==2*n+1:break
    x=a[n::-1];y=a[n:]
    if i>=3:
        z=R.choice([x,y])
        z.insert(1,z[0])
        (y if z is x else x).insert(n-1,(y if z is x else x)[n-2])
    times=([2] if i>=3 else [])+([n-1] if i>=6 else [])+([5] if i==9 else [])+[len(x)-1]
    def path(arr):return ''.join({1:'R',-1:'L',6:'D',-6:'U',0:'W'}[q-p] for p,q in zip(arr,arr[1:]))
    R.shuffle(a)
    return dict(floor=a,start=x[0],pairs=[[x[t],y[t]] for t in sorted(times)],limit=len(x)-1),path(x)+'/'+path(y)
def mission():return [plan(i) for i in range(10)]
def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i>=10 or op!=steps[i] or v.count('/')!=1:return
    a,_=r['voyage'][i]
    b,c=v.split('/')
    if not b or not c or max(len(b),len(c))>a['limit']:return
    x=y=a['start'];j=0
    for t,d in enumerate(c):
        x=move(x,b[t] if t<len(b) else 'W');y=move(y,d)
        if x not in a['floor'] or y not in a['floor']:return
        if [x,y]==a['pairs'][j]:
            j+=1
            if j==len(a['pairs']):return op
def clues(out,r,g):
    a,v=r['voyage'][min(9,len(g['bag']))]
    out['map']=a
    if out['stage'] in g['hints']:out['prefix']=v.split('/')[0]
@router.post('/api/echo')
async def play(msg:dict):return run_room(msg,rooms,scores,steps,mission,puzzle,clues)
