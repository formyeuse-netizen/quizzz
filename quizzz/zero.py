from fastapi import APIRouter
from escales import run_room
import random as R
import rail,echo,phare,cite
router=APIRouter()
rooms={}
scores=[]
steps=('cut','flash','flood','statue','train','twin','lamp','tilt','market','win')
def digits(n):return ''.join(R.sample('123456789',n))
def mission():
    reels=R.sample(range(-8,9),5)
    memory=digits(5)
    guard=''.join(R.choice('0123') for _ in range(5))
    heavy,light=R.sample('ABCDE',2)
    weights={x:int(x==heavy)-int(x==light) for x in 'ABCDE'}
    rows=[]
    for a in 'ABCDE':
        for b in 'ABCDE':
            if a<b:rows.append([a,'>' if weights[a]>weights[b] else '<' if weights[a]<weights[b] else '=',b])
    R.shuffle(rows)
    order=R.sample(range(9),9)
    links=['▶']+R.sample(list('✦◆☀☂♣☾♜⚑'),8)+['■']
    tiles=[None]*9;solution=''
    for j,k in enumerate(order):
        rev=R.randrange(2)
        tile=links[j:j+2]
        tiles[k]=tile[::-1] if rev else tile
        solution+=str(k)+str(rev)
    return [(dict(reels=reels),''.join(str(reels.index(x)) for x in sorted(reels))),
        (dict(memory=memory),memory[::-1]),(dict(goal=4),'023202'),
        (dict(guard=guard),guard),rail.plan(4),echo.plan(3),phare.plan(5),cite.plan(6),
        (dict(rows=rows),heavy+light),(dict(tiles=tiles),solution)]
def water(v):
    a=b=0
    for d in v:
        if d=='0':a=5
        elif d=='1':b=3
        elif d=='2':t=min(a,3-b);a-=t;b+=t
        elif d=='3':b=0
        elif d=='4':a=0
        elif d=='5':t=min(b,5-a);b-=t;a+=t
        else:return False
    return a==4
def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i>=10 or steps[i]!=op:return
    a,ans=r['voyage'][i]
    if 4<=i<=7:
        m=(rail,echo,phare,cite)[i-4]
        if m.puzzle({'voyage':[(a,ans)]},{'bag':[]},m.steps[0],v):return op
    elif i==2:
        if water(v):return op
    elif v==ans:return op
def clues(out,r,g):
    i=min(len(g['bag']),9)
    out['map']=r['voyage'][i][0]
    out['film']=r['voyage'][9][0]['tiles'][:len(g['bag'])]
    if out['stage'] in g['hints']:out['guide']=r['voyage'][i][1]
@router.post('/api/zero')
async def play(msg:dict):return run_room(msg,rooms,scores,steps,mission,puzzle,clues)

