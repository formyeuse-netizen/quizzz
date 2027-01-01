from fastapi import APIRouter
from escales import run_room
import random as R
router=APIRouter()
rooms={}
scores=[]
steps=tuple('stall'+str(i) for i in range(9))+('win',)
def plan(i):
    n=[3,4,6,8,5,6,8,5,7,9][i]
    kind=['+','-','+','-','++','--','++','+-','+-','+-'][i]
    picks=R.sample('ABCDEFGHI'[:n],len(kind))
    if kind!='+-':picks.sort()
    return dict(ids='ABCDEFGHI'[:n],kind=kind,budget=[2,3,3,4,5,6,7,6,8,9][i]),''.join(picks)
def mission():return [plan(i) for i in range(10)]
def puzzle(r,g,op,v):
    i=len(g['bag'])
    if i>=10 or op!=steps[i]:return
    a,answer=r['voyage'][i]
    if v==answer and g.get(op):return op
    g['cost']+=15
def clues(out,r,g):
    a,v=r['voyage'][min(9,len(g['bag']))]
    out['map']=a
    out['logbook']=g.get(out['stage'],[])
    if out['stage'] in g['hints']:out['guide']=v[0] if len(v)>1 else ''.join(c for c in a['ids'] if c!=v)[:max(1,len(a['ids'])//2)]
@router.post('/api/souk')
async def play(msg:dict):
    out=run_room(msg,rooms,scores,steps,mission,puzzle,clues)
    if msg.get('op')=='weigh' and out.get('stage') in steps and out['left']>0 and not out['dark'] and 'winner' not in out and msg.get('step')==out['stage']:
        r=rooms[out['code']];g=r['groups'][out['team']]
        a,v=r['voyage'][len(g['bag'])]
        parts=str(msg.get('v',''))[:24].split('/')
        if len(parts)==2 and parts[0] and len(parts[0])==len(parts[1]) and len(set(''.join(parts)))==2*len(parts[0]) and set(''.join(parts))<=set(a['ids']):
            log=g.setdefault(out['stage'],[])
            def weight(t):return sum((1 if k=='+' else -1) for c,k in zip(v,a['kind']) if c in t)
            l,h=parts;d=weight(l)-weight(h)
            row=[l,'>' if d>0 else '<' if d<0 else '=',h]
            if row not in log:
                if len(log)>=a['budget']:g['cost']+=10
                log.append(row)
                if len(log)>40:log.pop(0)
            out['logbook']=log;out['result']=row
    return out
