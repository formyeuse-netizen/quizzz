"""Le Trésor du capitaine. Une instance de serveur, comme les salons du quiz."""
import random, secrets, time
from pathlib import Path
from fastapi import APIRouter
from fastapi.staticfiles import StaticFiles

router=APIRouter()
rooms={}
scores=[]
limits={'solo':(1,1),'coop':(2,6),'spy':(3,6),'race':(4,10)}
def install(app):
    from .bank import router as bank_router
    from .archive import router as archive_router
    app.include_router(archive_router)
    from .museum import router as museum_router
    app.include_router(museum_router)
    from .chrono import router as chrono_router
    app.include_router(chrono_router)
    from .garden import router as garden_router
    app.include_router(garden_router)
    from .radio import router as radio_router
    app.include_router(radio_router)
    from .metro import router as metro_router
    app.include_router(metro_router)
    from .abyss import router as abyss_router
    app.include_router(abyss_router)
    app.include_router(bank_router)
    app.include_router(router)
    app.mount('/escales',StaticFiles(directory=Path(__file__).parent/'public',html=True))

def finish(r,t,now,scores=scores):
    r['winner']=t
    r['end']=now
    if t>=0:
        g=r['groups'][t]
        total=int(now-r['start'])+g['cost']
        r['stars']=1+int(total<1500)+int(total<960 and not g['hints'])
        scores.append(dict(mode=r['mode'],seconds=total,names=[p['name'] for p in r['players'] if p['team']==t and p!=r.get('spy')]))
        scores.sort(key=lambda x:x['seconds'])
        scores[:]=[x for m in limits for x in [y for y in scores if y['mode']==m][:10]]

steps=('barrel','case','scope','bell','wheel','cannon','light','win')
def stage(g):
    return next((x for x in steps if x not in g['bag']),'end')

def voyage():
    # Every leg stays inside the map, landing on four different squares.
    start=random.randrange(25)
    route=[start]
    moves=[]
    for _ in range(4):
        pos=route[-1]
        choices=[]
        for direction,delta in enumerate([-5,1,5,-1]):
            for n in (1,2,3):
                x=pos+delta*n
                if 0<=x<25 and (delta in (5,-5) or x//5==pos//5) and x not in route:
                    choices.append((direction,n,x))
        d,n,x=random.choice(choices)
        moves.append([d,n])
        route.append(x)
    grid=random.choices('123456789',k=25)
    for i,digit in zip(route[1:],random.sample('123456789',4)):
        grid[i]=digit
    weights=random.sample(range(1,10),3)
    turns=[random.choice([-3,-2,-1,1,2,3]) for _ in range(3)]
    heading=random.randrange(8)
    bearings=[(heading+sum(turns[:i]))%8 for i in range(1,4)]
    # Two distinct paths through the 3x3 copper inlay. Bit mask N E S W.
    pipes=random.choice([[10,12,0,0,3,12,0,0,3],[12,6,12,3,9,5,0,0,3],[12,0,0,3,12,0,0,3,10]])
    def rotate(x,n):
        return (x<<n|x>>(4-n))&15
    pieces=[rotate(x,random.randint(1,3)) for x in pipes]
    pulses=random.sample('00111100',6)
    legend=random.sample('123456789',6)
    order=random.sample(range(6),4)
    return dict(grid=grid,startCell=start,moves=moves,route=route,weights=weights,
        turns=turns,heading=heading,bearings=bearings,pipes=pipes,pieces=pieces,
        pulses=pulses,legend=legend,order=order,focus=random.choice([20,30,40,60,70,80]))

def puzzle(r,g,op,v):
    b=g['bag']
    if op in b:return
    a=r['voyage']
    if op=='barrel' and v==''.join(a['grid'][j] for j in a['route'][1:]):return op
    if op=='case' and v==''.join(map(str,a['weights'])):return op
    if op=='scope' and {'case','barrel'}<=b and v==str(a['focus']):return op
    if op=='bell' and 'scope' in b and v==''.join(a['pulses']):return op
    if op=='wheel' and 'bell' in b and v==''.join(map(str,a['bearings'])):return op
    if op=='cannon' and 'wheel' in b and v==''.join(format(x,'x') for x in a['pipes']):return op
    if op=='light' and 'cannon' in b:return op
    if op=='win' and 'light' in b and v==''.join(a['legend'][i] for i in reversed(a['order'])):return op

def clues(out,r,g):
    b=g['bag']
    a=r['voyage']
    x,y,z=a['weights']
    out.update(grid=a['grid'],startCell=a['startCell'],moves=a['moves'],pairs=[x+y,y+z,z+x],legend=a['legend'])
    if {'case','barrel'}<=b:out['focus']=a['focus']
    if 'scope' in b:out['pulses']=a['pulses']
    if 'bell' in b:out.update(turns=a['turns'],heading=a['heading'])
    if 'wheel' in b:out['pieces']=a['pieces']
    if 'light' in b:out['order']=a['order']



@router.post('/api/escales')
async def play(msg:dict):
    return run_room(msg,rooms,scores,steps,voyage,puzzle,clues)

def run_room(msg,rooms,scores,steps,voyage,puzzle,clues):
    def stage(g):
        return next((x for x in steps if x not in g['bag']),'end')
    now=time.time()
    for c in list(rooms):
        if rooms[c]['until']<now:del rooms[c]
    op=str(msg.get('op',''))
    code=str(msg.get('code','')).upper()
    v=str(msg.get('v',''))[:24].strip()
    name=str(msg.get('name','')).strip()[:16]
    if op=='create':
        if not name or v not in limits or len(rooms)>=500:return {'error':'invalid'}
        while True:
            code=''.join(secrets.choice('ABCDEFGHJKLMNPQRSTUVWXYZ23456789') for _ in range(5))
            if code not in rooms:break
        rooms[code]=dict(players=[],mode=v,until=now+1800)
    r=rooms.get(code)
    if not r:return {'error':'missing'}
    ps=r['players']
    mode=r['mode']
    low,high=limits[mode]
    p=next((x for x in ps if x['token']==msg.get('token')),None)
    if op in ('create','join') and not p:
        if not name or len(ps)>=high or 'start' in r or any(x['name'].casefold()==name.casefold() for x in ps):return {'error':'full'}
        p=dict(name=name,token=secrets.token_hex(18),team=0,last=now)
        ps.append(p)
    if not p:return {'error':'missing'}
    p['last']=now
    if op=='leave' and 'start' not in r:
        ps.remove(p)
        if not ps:del rooms[code]
        return {'leftRoom':True}
    if 'start' not in r:
        ps[:]=[x for x in ps if now-x['last']<60]
        for i,x in enumerate(ps):x['team']=i%2 if mode=='race' else 0
        if op=='start' and p==ps[0] and len(ps)>=low:
            r.update(start=now,until=now+4000,voyage=voyage(),
                duration={'solo':2100,'coop':1800,'spy':1800,'race':1500}[mode],
                groups=[dict(bag=set(),cost=0,hints=[],dark=0) for _ in range(2 if mode=='race' else 1)])
            if mode=='spy':r.update(spy=random.choice(ps),uses=2,cool=now)
    t=p['team']
    out=dict(code=code,mode=mode,team=t,host=p==ps[0],players=[[x['name'],x['team']] for x in ps],min=low,
             ranks=[x for x in scores if x['mode']==mode][:5])
    if op in ('create','join'):out['token']=p['token']
    if 'start' not in r:return out
    g=r['groups'][t]
    spy=r.get('spy')==p
    left=lambda a:max(0,r['start']+r['duration']-now-a['cost'])
    if 'end' not in r and left(g)>0:
        if op=='dark' and spy and r['uses'] and r['cool']<=now:
            r['uses']-=1
            r['cool']=now+90
            g['dark']=now+10
        elif g['dark']<=now:
            if op=='hint' and not spy and stage(g) not in g['hints']:
                g['cost']+=60
                g['hints'].append(stage(g))
            elif op in steps and op not in g['bag']:
                if now<p.get('next',0):
                    out['wrong']=True
                    k=None
                else:k=puzzle(r,g,op,v)
                if k:
                    g['bag'].add(k)
                    if k=='win':finish(r,t,now,scores)
                else:
                    if 'wrong' not in out:p['next']=now+0.65
                    out['wrong']=True
    if 'end' not in r and all(not left(a) for a in r['groups']):finish(r,-1,now,scores)
    b=g['bag']
    out.update(left=round(left(g),1),bag=sorted(b),spy=spy,hints=g['hints'],dark=max(0,g['dark']-now),
        stage=stage(g),progress=[len(a['bag']) for a in r['groups']],uses=r.get('uses',0),cool=max(0,r.get('cool',0)-now))
    clues(out,r,g)
    if 'end' in r:
        out['ranks']=[x for x in scores if x['mode']==mode][:5]
        out.update(winner=r['winner'],stars=r.get('stars',0),traitor=r.get('spy',{}).get('name'),elapsed=int(r['end']-r['start'])+g['cost'])
    return out

