"""Protocole Amnésie. Server-authoritative shared memory and limited snapshots."""
import time, random as rng
from fastapi import APIRouter
from escales import run_room
router=APIRouter()
rooms={}
scores=[]
steps=('bracelet','pulse','lens','rotor','files','xray','tape','pod','chair','win')
icons='◆●▲■'
def perm(n):return rng.sample(range(n),n)
def mission():
    return dict(digits=[''.join(rng.sample('123456789',4)) for _ in range(5)],
        keys=[perm(4) for _ in range(5)],order=[perm(4) for _ in range(5)],
        beats=rng.sample(range(1,7),4),tiles=perm(9)[:4],dates=rng.sample(range(1,29),4),
        tape=perm(5),links=perm(4),final=perm(5),seals=rng.sample('123456789',5))
def cycle(r):return int((time.time()-r['start'])//300)
def gate(r):return str((int(r['start'])+cycle(r)*23)%90+10)
def answer(a,i):
    j=i//2
    if i%2:
        key=a['keys'][j]
        v=''.join(a['digits'][j][key.index(x)] for x in a['order'][j])
        if i==3:v=v[::-1]
        if i==5:v=v[::2]+v[1::2]
        if i==7:v=v[1:]+v[:1]
        if i==9:v+=''.join(a['seals'][n] for n in a['final'])
        return v
    if i==0:return ''.join(map(str,a['beats']))
    if i==2:return ''.join(map(str,sorted(a['tiles'])))
    if i==4:return ''.join(str(a['dates'].index(x)) for x in sorted(a['dates']))
    if i==6:return ''.join(map(str,a['tape'][::-1]))
    return ''.join(str(a['links'].index(n)) for n in range(4))
def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i>=10 or steps[i]!=op or g.get('opened',0)!=cycle(r):return
    if answer(r['voyage'],i)==v:
        g.setdefault('found',{})[i//2]=cycle(r)
        return op
def clues(out,r,g):pass
def card(a,j):
    return [' '.join(a['digits'][j]),' '.join(icons[n] for n in a['keys'][j]),' '.join(icons[n] for n in a['order'][j])]
@router.post('/api/amnesie')
async def play(msg:dict):
    out=run_room(msg,rooms,scores,steps,mission,puzzle,clues)
    if 'bag' not in out:return out
    r=rooms[out['code']]
    a=r['voyage']
    g=r['groups'][out['team']]
    c=cycle(r)
    i=len(g['bag'])
    team=[x for x in r['players'] if x['team']==out['team']]
    pos=next(n for n,x in enumerate(team) if x['token']==msg.get('token'))
    slots=[n for n in range(3) if n%len(team)==pos%3] if len(team)<3 else [pos%3]
    photos=g.setdefault('photos',[])
    found=g.setdefault('found',{})
    op=msg.get('op')
    val=str(msg.get('v',''))
    if i<10 and out['left']>0 and 'end' not in r and not out['dark']:
        if op=='unlock' and val==gate(r):g['opened']=c
        if g.get('opened',0)==c:
            if op=='photo' and val in '01234' and len(val)==1:
                j=int(val)
                if j not in photos and len(photos)<5 and found.get(j)==c and not out['spy']:
                    photos.append(j)
            if op=='capture' and not out['spy'] and len(photos)<5:
                if i%2 and val in [str(n) for n in slots]:
                    ident=f'{i}-{val}'
                    if ident not in photos:photos.append(ident)
                elif i in (0,2,6) and val=='signal' and str(i) not in photos:
                    photos.append(str(i))
            if op=='recall' and len(val)==1 and val in '01234' and not out['spy']:
                j=int(val)
                if j in found and found[j]!=c and j not in photos and out['left']>30:
                    g['cost']+=30
                    out['left']-=30
                    found[j]=c
            if op=='echo' and i%2 and not out['spy'] and g.get('echo')!=i and out['left']>60:
                g['cost']+=60
                out['left']-=60
                g['echo']=i
    j=min(i//2,4)
    if i%2:
        if g.get('echo')==i:slots=[0,1,2]
        slots=sorted(set(slots+[n for n in range(3) if f'{i}-{n}' in photos]))
        out['parts']={str(n):card(a,j)[n] for n in slots}
    elif i<10:
        k=['beats','tiles','dates','tape','links'][j]
        out[k]=a[k]
    snaps={}
    for entry in photos:
        if isinstance(entry,int):continue
        q=int(entry[0])
        if '-' in entry:snaps[entry]=card(a,q//2)[int(entry[-1])]
        elif q==0:snaps[entry]=' '.join(map(str,a['beats']))
        elif q==2:snaps[entry]=' '.join(str(n+1) for n in sorted(a['tiles']))
        elif q==6:snaps[entry]=' '.join('ABCDE'[n] for n in a['tape'])
    out['snaps']=snaps
    out.update(cycle=c,remaining=300-int(time.time()-r['start'])%300,
        locked=g.get('opened',0)!=c,gate=gate(r),photos=photos,
        records={str(n):a['seals'][n] if n in photos or when==c else None for n,when in found.items()},
        final=a['final'] if i==9 else [])
    return out
