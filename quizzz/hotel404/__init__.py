"""Chambre 404. Une instance de serveur, comme les salons du quiz."""
import random, secrets, time
from pathlib import Path
from fastapi import APIRouter
from fastapi.staticfiles import StaticFiles

router=APIRouter()
rooms={}
scores=[]
limits={'solo':(1,1),'coop':(2,6),'spy':(3,6),'race':(4,10)}
words=['SOS','SOL','LOT','MOT','OST','TOM']
morse={'S':'...','O':'---','L':'.-..','M':'--','T':'-'}
def install(app):
    app.include_router(router)
    app.mount('/hotel404',StaticFiles(directory=Path(__file__).parent/'public',html=True))

def stage(g):
    for k in ['lamp','cell','uv','drawer','power','pc','key','win']:
        if k not in g['bag']:return k
    return 'end'

def finish(r,t,now):
    r['winner']=t
    r['end']=now
    if t>=0:
        g=r['groups'][t]
        total=int(now-r['start'])+g['cost']
        r['stars']=1+int(total<1200)+int(total<720 and not g['hints'])
        scores.append(dict(mode=r['mode'],seconds=total,names=[p['name'] for p in r['players'] if p['team']==t and p!=r.get('spy')]))
        scores.sort(key=lambda x:x['seconds'])
        scores[:]=[x for m in limits for x in [y for y in scores if y['mode']==m][:10]]

def puzzle(r,g,op,v):
    bag=g['bag']
    if op in ('lamp','cell'):return op
    if op=='uv' and {'lamp','cell'}<=bag:return op
    if op=='drawer' and 'uv' in bag and v==r['pin']:return op
    if op=='power' and 'drawer' in bag and v==r['bits']:return op
    if op=='pc' and 'power' in bag and v.upper()==r['word']:return op
    if op=='key' and 'pc' in bag and v==''.join(r['digits'][i] for i in r['order']):return op
    if op=='win' and 'key' in bag:return op

@router.post('/api/hotel404')
async def play(msg:dict):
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
    if 'start' not in r:
        ps[:]=[x for x in ps if now-x['last']<60]
        for i,x in enumerate(ps):x['team']=i%2 if mode=='race' else 0
        if op=='start' and p==ps[0] and len(ps)>=low:
            pin=str(random.randint(1000,9999))
            r.update(start=now,until=now+3600,pin=pin,word=random.choice(words),
                digits=random.sample('123456789',4),order=random.sample(range(4),4),
                bits=format(random.randint(2,30),'05b'),duration={'solo':1800,'coop':1500,'spy':1500,'race':1200}[mode],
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
            elif op in ('lamp','cell','uv','drawer','power','pc','key','win') and now>=p.get('next',0):
                k=puzzle(r,g,op,v)
                if k:
                    g['bag'].add(k)
                    if k=='win':finish(r,t,now)
                else:
                    p['next']=now+1
                    out['wrong']=True
    if 'end' not in r and all(not left(a) for a in r['groups']):finish(r,-1,now)
    b=g['bag']
    out.update(left=round(left(g),1),bag=sorted(b),spy=spy,hints=g['hints'],dark=max(0,g['dark']-now),
        stage=stage(g),progress=[len(a['bag']) for a in r['groups']],uses=r.get('uses',0),cool=max(0,r.get('cool',0)-now))
    if 'uv' in b:out['mirror']=r['pin'][::-1]
    if 'drawer' in b:out['watt']=sum(n for n,k in zip([1,2,4,8,16],r['bits']) if k=='1')
    if 'power' in b:out['signal']=' '.join(morse[c] for c in r['word'])
    if 'pc' in b:out.update(digits=r['digits'],order=r['order'])
    if 'end' in r:
        out['ranks']=[x for x in scores if x['mode']==mode][:5]
        out.update(winner=r['winner'],stars=r.get('stars',0),traitor=r.get('spy',{}).get('name'),elapsed=int(r['end']-r['start'])+g['cost'])
    return out

