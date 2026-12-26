"""Le Braquage du siècle. Une instance de serveur, comme les salons du quiz."""
import random, secrets, time
from fastapi import APIRouter

router=APIRouter()
rooms={}
scores=[]
limits={'solo':(1,1),'coop':(2,6),'spy':(3,6),'race':(4,10)}
def finish(r,t,now):
    r['winner']=t
    r['end']=now
    if t>=0:
        g=r['groups'][t]
        total=int(now-r['start'])+g['cost']
        r['stars']=1+int(total<1800)+int(total<1200 and not g['hints'])
        scores.append(dict(mode=r['mode'],seconds=total,names=[p['name'] for p in r['players'] if p['team']==t and p!=r.get('spy')]))
        scores.sort(key=lambda x:x['seconds'])
        scores[:]=[x for m in limits for x in [y for y in scores if y['mode']==m][:10]]

# Three pairs of puzzles can be solved in any order before the final sequence.
steps = ('phone','cams','case','lion','art','boxes','panel','vault','win')
requires = {'cams':{'phone'}, 'lion':{'case'}, 'boxes':{'art'}, 'panel':{'cams','lion','boxes'}, 'vault':{'panel'}, 'win':{'vault'}}

def stage(group):
    return next((k for k in steps if k not in group['bag']), 'end')

# Nonogram templates are checked for unique solutions before shipping.
patterns=['0111111111110111011111011', '1011011100100111111010001', '1111111100001011101110000', '0001001000111101111111111', '0010001100101110110111110', '0101100110110101111110101', '1101111111101111110001101', '1111111111100011100011011', '1110011000010010101111001', '1011011111100011100100011', '1011111011101010110101011', '0111011111111110100011100', '0110111111011110001001111', '1101011101011101110111101', '1111010100111111110011110', '0101100111111111101001101', '1110011111000001111100110', '0111111011011111111011110', '1111111111111100100101111', '0111101110001111111101000', '0110101000111010110111101', '0100101111011111111001111', '0101111111011100011101001', '1001110110101001011111000', '1010000111111111100010111', '1100001100011110110101110', '1011100100111011111001111', '0111011100011101111111111', '1110110000111011111110000', '1111111101100110001111001', '1111101010101110110110100', '1101001101110111110011000', '0011110100001000011111101', '1001110111010110110011111', '0111111111011000011010111', '1110100110100001111110010', '1111110111111101101011111', '1100010111110111101010111', '0111011111101101011001110', '0110111111111010110011110', '0101111111100101110000001', '0110100111101111111101101', '1111110111011111101111110', '0011110111011111111110101', '1010111001101101110110101', '0111011110001011111101101', '1010011111111010111001110', '1101000000111111101011010', '0111111111101101111110101', '0111011101011001101011110', '0111100100111111001111110', '0000101111110010111101111', '1000111101100111111011111', '0000001101111111100001100', '0111001111110111101011111', '1110110110011111011110111', '1011000000011111111101111', '0111111010010101101111111', '0001101101111111001111001', '1011110010111110101110111', '1001011101111101110110000', '1001011100001011111110110', '1010110111011000011111100', '1001011110100101110110010', '1011101111111111100111010', '0111111101111101111111111', '0111010010111110001001010', '1011100110101110011001101', '0001111110110111001001011', '1100010011010110110111111', '1111100010101011111000011', '0111100111011101111011011', '0111010111011110111100111', '1110110111111110011101100', '0010111101001011111111101', '1110011111110010100101100', '1101011001111111000000011', '0101011100111111000011111', '1011011100111111111111101', '0111011111011111101110110']
def runs(line):
    return [len(block) for block in line.split('0') if block] or [0]

def mission():
    pick=random.sample
    hours=pick(range(24),3)
    offsets=pick([-5,-3,-1,2,4,7],3)
    order=pick(range(3),3)
    pin=''.join(f'{(hours[i]+offsets[i])%24:02d}' for i in order)
    log=[]
    bad=pick(range(7),4)
    for i,n in enumerate(pick('123456789',7)):
        a,b=random.randint(32,92),random.randint(11,31)
        log.append([n,a,b,a-b+(random.choice([-3,-1,2,4]) if i in bad else 0)])
    cams=0
    for k in pick(range(9),random.randint(4,7)):
        cams=toggle(cams,k)
    art=random.choice(patterns)
    row,col=pick(range(1,6),2)
    # The last dispatch has only one matching envelope.
    wanted=random.randrange(8)
    dials=pick(range(1,10),3)
    return dict(hours=hours,offsets=offsets,order=order,pin=pin,log=log,cams=cams,art=art,
                target=[row,col],pulse=pick('00112233',7),dials=dials,secret=''.join(pick('123456',4)),
                wanted=wanted,envelopes=pick(range(8),8))

def toggle(mask,idx):
    for j in range(9):
        if abs(idx//3-j//3)+abs(idx%3-j%3)<=1:mask ^= 1<<j
    return mask

def puzzle(r,g,op,v):
    a=r['job']
    if not requires.get(op,set())<=g['bag']:return
    if op=='phone' and v==a['pin']:return op
    if op=='cams' and v and set(v)<=set('012345678'):
        mask=a['cams']
        for k in v:mask=toggle(mask,int(k))
        if mask==0:return op
    if op=='case' and v==''.join(n for n,x,y,z in a['log'] if x-y!=z):return op
    if op=='lion' and v==''.join(a['pulse']):return op
    if op=='art' and v==a['art']:return op
    if op=='boxes' and v==''.join(map(str,a['target'])):return op
    if op=='panel' and len(v)==4 and len(set(v))==4 and set(v)<=set('123456'):
        if v==a['secret']:return op
        exact=sum(x==y for x,y in zip(v,a['secret']))
        other=len(set(v)&set(a['secret']))-exact
        if v not in g['tries']:g['tries'][v]=[exact,other]
    if op=='vault' and len(v)==3 and set(v)<=set('0123456789'):
        x,y,z=map(int,v)
        if [x,(y+x)%10,(z+y)%10]==a['dials']:return op
    if op=='win' and v==str(a['envelopes'].index(a['wanted'])):return op

def clues(out,r,g):
    a=r['job']
    b=g['bag']
    x=a['art']
    out.update(hours=a['hours'],offsets=a['offsets'],order=a['order'],log=a['log'],
        rows=[runs(x[i:i+5]) for i in range(0,25,5)],cols=[runs(x[i::5]) for i in range(5)],
        dials=[a['dials'][j] if k in b else None for j,k in enumerate(('cams','lion','boxes'))])
    if 'phone' in b:out['cams']=a['cams']
    if 'case' in b:out['pulse']=a['pulse']
    if 'art' in b:
        row,col=a['target']
        out.update(total=row+col,diff=row-col)
    if requires['panel']<=b:out['tries']=list(g['tries'].items())[-12:]
    if 'vault' in b:out.update(wanted=a['wanted'],envelopes=a['envelopes'])


@router.post('/api/bank')
async def play(msg:dict):
    now=time.time()
    for c in list(rooms):
        if rooms[c]['until']<now:del rooms[c]
    op=str(msg.get('op',''))
    code=str(msg.get('code','')).upper()
    v=str(msg.get('v',''))[:32].strip()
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
            r.update(start=now,until=now+4000,job=mission(),
                duration={'solo':2400,'coop':2100,'spy':2100,'race':1800}[mode],
                groups=[dict(bag=set(),tries={},cost=0,hints=[],dark=0) for _ in range(2 if mode=='race' else 1)])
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
            g['dark']=now+12
        elif g['dark']<=now:
            hint=v or stage(g)
            if (op=='hint' and not spy and hint in steps and hint not in g['bag']
                    and requires.get(hint,set())<=g['bag'] and hint not in g['hints']):
                g['cost']+=60
                g['hints'].append(hint)
            elif op in steps and op not in g['bag']:
                if now<p.get('next',0):
                    out['wrong']=True
                    k=None
                else:k=puzzle(r,g,op,v)
                if k:
                    g['bag'].add(k)
                    if k=='win':finish(r,t,now)
                else:
                    if 'wrong' not in out:p['next']=now+0.65
                    out['wrong']=True
    if 'end' not in r and all(not left(a) for a in r['groups']):finish(r,-1,now)
    b=g['bag']
    out.update(left=round(left(g),1),bag=sorted(b),spy=spy,hints=g['hints'],dark=max(0,g['dark']-now),
        available=[k for k in steps if k not in b and requires.get(k,set())<=b],progress=[len(a['bag']) for a in r['groups']],uses=r.get('uses',0),cool=max(0,r.get('cool',0)-now))
    clues(out,r,g)
    if 'end' in r:
        out['ranks']=[x for x in scores if x['mode']==mode][:5]
        out.update(winner=r['winner'],stars=r.get('stars',0),traitor=r.get('spy',{}).get('name'),elapsed=int(r['end']-r['start'])+g['cost'])
    return out

