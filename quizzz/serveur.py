"""
Serveur du jeu de quiz.

Lancement :
    py -m pip install fastapi uvicorn
    py serveur.py

Puis ouvre http://localhost:8000 dans ton navigateur.
"""

import asyncio
import datetime
import hashlib
import json
import random
import re
import sqlite3
import string
import time
import urllib.request

import os

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from matching import verifier_reponse, normaliser, levenshtein, tolerance_fautes, meme_mot_au_pluriel

# --- Regles du jeu ---------------------------------------------------------

DUREE_MANCHE = 20           # secondes par question
FENETRE_APRES_PREMIER = 10  # temps laisse aux autres apres la 1re bonne reponse
OBJECTIF = 100              # score qui met fin a la partie
PAUSE_ENTRE_MANCHES = 5     # secondes d'affichage de la reponse
BONUS_PREMIER = 2           # points supplementaires pour celui qui trouve en 1er
JOUEURS_MAX = 10
DELAI_RECONNEXION = 180     # secondes avant de fermer un salon ou tout le monde est deconnecte
DELAI_ENVOI = 6             # au-dela, un telephone qui ne recoit plus est considere deconnecte
ATTENTE_IMAGE = 1.5         # premiere image d'une partie : temps laisse pour la charger

# --- Modes de jeu ---
MODES = ["escape","sabotage","imposteur","basique", "pouvoirs", "equipes", "survie", "blitz", "coop", "chacun",
         "tournoi", "bombe", "quittedouble",
         "sonore", "chronologie", "proche", "carte", "montre"]
# Modes "format de question" : toutes les questions sont d'un meme genre.
MODES_FORMAT = {"sonore": None, "chronologie": "chrono", "proche": "nombre", "carte": "carte"}
TEMPS_MONTRE = 60          # contre-la-montre : duree totale (s)
PAUSE_MONTRE = 1.2         # on montre la reponse un court instant
DUREE_CHRONO = 30          # ordonner 4 evenements prend plus de temps
DUREE_NOMBRE = 25
VIES_SURVIE = 3            # vies de depart en mode survie
DUREE_BLITZ = 8            # chrono court (s) en mode blitz
FENETRE_BLITZ = 4          # fenetre (s) apres la 1re bonne reponse en blitz
MANCHES_BLITZ = 20         # nb de manches par defaut en blitz
DELAI_ANNONCE = 4          # secondes d'affichage des annonces de tournoi
FUSE_MIN = 12              # duree mini (s) de la meche en mode bombe
FUSE_MAX = 22             # duree maxi (s) de la meche en mode bombe
START_QD = 100            # score de depart en mode quitte ou double
MANCHES_QD = 10           # nb de manches par defaut en quitte ou double
DUREE_MISE = 10           # secondes pour choisir sa mise

# --- Pouvoirs (phase 2) ---
SERIE_POUR_CHARGE = 3      # bonnes reponses d'affilee pour gagner 1 charge
COOLDOWN_POUVOIR = 8       # secondes de recharge entre deux pouvoirs
POUVOIRS = ["indice", "gel", "double", "skip"]
DUREE_GEL = 3              # secondes de blocage inflige par le gel

# --- Questions speciales ---
TYPES_SPECIAUX = ("citez", "duel", "chrono", "nombre", "carte")
# Modes ou les nouveaux formats (chrono/nombre/carte) peuvent se glisser
MODES_FORMATS_OK = ("basique", "pouvoirs", "equipes", "survie", "blitz", "coop")
PART_SPECIALES = 0.15      # proportion de questions speciales quand l'option est active

# --- Solo / defi du jour ---
MODES_SOLO = ["basique", "blitz", "survie", "quittedouble",
              "sonore", "chronologie", "proche", "carte", "montre"]
DEFI_N = 10                 # questions du defi du jour
REVISION_MAX = 10           # "Reviser mes erreurs" : questions par serie
REVISION_DUREE = 30         # chrono plus long : on revise, on ne court pas
DEFI_DUREE = 20             # chrono fixe du defi
DEFI_RAPIDE = 6             # trouve en moins de X s = case orange
DEFI_EPOCH = datetime.date(2026, 11, 1)   # defi n°1 = 2 novembre 2026
PAUSE_SOLO = 3              # pause plus courte quand on joue seul

# --- Reactions / avatars ---
REACTIONS = ["😂", "🔥", "😱", "👏", "🤯", "😭"]
DELAI_REACTION = 0.8        # anti-spam (s)

# --- Signalements : envoyes vers un webhook (Discord ou Google Sheet) ---
# Sur Render : Environment > SIGNALEMENTS_WEBHOOK = l'adresse du webhook.
WEBHOOK_SIGNALEMENTS = os.environ.get("SIGNALEMENTS_WEBHOOK", "").strip()
RAISONS = {"reponse": "Mauvaise réponse", "image": "Image cassée / pas claire",
           "question": "Question pas claire", "autre": "Autre"}

BASE = "questions.db"

CATEGORIES = ["algerie", "football", "nba", "sport", "anime",
              "film", "series", "culture_g", "geographie", "histoire", "physique",
              "musique", "animaux", "voitures", "jeuxvideo", "logos", "drapeaux",
              "aliments", "langues", "corps", "cuisine", "espace", "races",
              "nature", "jeuxsociete", "monuments", "tableaux", "instruments",
              "emojis", "anagrammes", "dinosaures", "stades", "pieges", "sons"]
# "Toutes les categories" = sans les sons (il faut un casque : on les choisit exprès)
CATEGORIES_DEFAUT = [c for c in CATEGORIES if c != "sons"]
DIFFICULTES = ["facile", "moyen", "difficile"]

app = FastAPI()
import secrets as _sec, hmac as _hm, importlib as _imp
from starlette.requests import Request as _Request
from pathlib import Path as _StatsPath
from contextlib import closing as _closing

_rooms=dict(hotel404="Chambre 404",escales="Le Trésor du capitaine",bank="Le Braquage du siècle",abyss="Abysses",metro="Le Dernier Métro",radio="Fréquence 13",garden="La Serre de minuit",chrono="L’Horloger de la Casbah",museum="Le Vol du masque",archive="Les Archives de minuit",cinema="La Dernière Séance",amnesie="Protocole Amnésie",barrage="Le Barrage",regards="Le Musée des Regards",rail="Le Dernier Aiguillage",echo="La Chambre des Échos",phare="Le Phare des Brumes",cite="La Cité renversée",souk="Le Souk des Ombres",zero="La Bobine zéro")
_pages={'/hotel404/':'hotel404','/hotel404/index.html':'hotel404','/escales/cap.html':'escales',**{'/escales/'+k+'.html':k for k in list(_rooms)[2:]}}
_modules={k:_imp.import_module(k if k in ('hotel404','escales','cinema','amnesie','barrage','regards','rail','echo','phare','cite','souk','zero') else 'escales.'+k) for k in _rooms}
_dbpath=os.getenv('BTQ_STATS_DB','btq_stats.sqlite3')
_remote=os.getenv('BTQ_DATABASE_URL','').strip()
if _remote:
    import psycopg,threading
    _links=threading.local()
    class _Remote:
        def __init__(self):
            conn=getattr(_links,'db',None)
            if conn is None or conn.closed or time.monotonic()-getattr(_links,'used',0)>50:
                if conn is not None:conn.close()
                conn=psycopg.connect(_remote,connect_timeout=8,sslmode='require',prepare_threshold=None,autocommit=True)
                _links.db=conn
            _links.used=time.monotonic()
            self.conn=conn
            self.tx=conn.transaction()
        def __enter__(self):
            self.tx.__enter__()
            return self
        def __exit__(self,*args):
            try:return self.tx.__exit__(*args)
            finally:
                if args[0]:self.conn.close()
        def close(self):pass
        def execute(self,sql,params=()):
            return self.conn.execute(sql.replace('?','%s'),params)
        def executescript(self,sql):
            for q in sql.split(';'):
                if q.strip():self.execute(q)
def _db():
    return _Remote() if _remote else sqlite3.connect(_dbpath,timeout=2)
def _setup_stats():
    with _closing(_db()) as c,c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS epoch(t INTEGER);
        
        CREATE TABLE IF NOT EXISTS hits(day INTEGER,device TEXT,kind TEXT,n INTEGER,last INTEGER,PRIMARY KEY(day,device,kind));
        CREATE TABLE IF NOT EXISTS games(id TEXT PRIMARY KEY,room TEXT,mode TEXT,started INTEGER,seen INTEGER,players INTEGER,status INTEGER,duration INTEGER,stage TEXT,hints INTEGER,deadline INTEGER);
        CREATE TABLE IF NOT EXISTS people(game TEXT,device TEXT,seen INTEGER,PRIMARY KEY(game,device));
        """)
        c.execute("INSERT INTO epoch SELECT ? WHERE NOT EXISTS (SELECT 1 FROM epoch)",(int(time.time()),))
from concurrent.futures import ThreadPoolExecutor as _Executor
from threading import BoundedSemaphore as _Bound
_writes=_Executor(max_workers=1,thread_name_prefix='btq-stats')
_slots=_Bound(2000)
_ready=False
def _ensure():
    global _ready
    if not _ready:
        _setup_stats()
        _ready=True
def _save(fn,args):
    try:
        for delay in (0,1,3):
            try:
                if delay:time.sleep(delay)
                _ensure()
                fn(*args)
                return
            except Exception:pass
        print('Statistiques : écriture indisponible')
    finally:_slots.release()
def _queue(fn,*args):
    if not _remote:return fn(*args)
    if _slots.acquire(False):_writes.submit(_save,fn,args)
if not _remote:_ensure()
else:_queue(lambda:None)
def _day(t):return (t+3600)//86400
def _hit(d,k,t):
    with _closing(_db()) as c,c:
        c.execute('INSERT INTO hits VALUES(?,?,?,1,?) ON CONFLICT(day,device,kind) DO UPDATE SET n=hits.n+1,last=excluded.last',(_day(t),d,k,t))
        if _sec.randbelow(200)==0:
            c.execute('DELETE FROM hits WHERE day<?',(_day(t)-89,))
            c.execute('DELETE FROM people WHERE seen<?',(t-90*86400,))
            c.execute('DELETE FROM games WHERE started<?',(t-90*86400,))
def _game(k,data,d,t):
    if 'left' not in data:return
    mod=_modules[k]
    r=mod.rooms.get(data['code'])
    if not r or 'start' not in r:return
    start=int(r['start'])
    gid=hashlib.sha256((k+str(r['start'])+data['code']).encode()).hexdigest()[:24]
    status=0 if 'end' not in r else (1 if r['winner']>=0 else -1)
    g=max(r['groups'],key=lambda x:len(x['bag']))
    stage=next((s for s in getattr(mod,'steps',('lamp','cell','uv','drawer','power','pc','key','win')) if s not in g['bag']),'win')
    if k=='archive':stage=str(len(g['bag']))+'/9'
    hints=sum(len(a['hints']) for a in r['groups'])
    state=(status,stage,hints)
    recent=r.setdefault('_btq_devices',{})
    if recent.get(d,0)>t-20 and r.get('_btq_state')==state:return
    if r.get('_btq_done'):return
    _queue(_savegame,(gid,k,r['mode'],start,t,len(r['players']),status,int(r.get('end',t))-start,stage,hints,start+r['duration']),(gid,d,t))
    if len(recent)>64:recent.clear()
    recent[d]=t
    r['_btq_state']=state
    if status:r['_btq_done']=True

def _savegame(row,person):
    with _closing(_db()) as c,c:
        c.execute('INSERT INTO games VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET seen=excluded.seen,status=excluded.status,duration=excluded.duration,stage=excluded.stage,hints=excluded.hints WHERE games.status=0 AND games.seen<=excluded.seen',row)
        c.execute('INSERT INTO people VALUES(?,?,?) ON CONFLICT(game,device) DO UPDATE SET seen=excluded.seen',person)

class _Measure:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        path=scope.get('path','')
        api=path.removeprefix('/api/') if path.startswith('/api/') else ''
        kind={'/':'home','/ouvrir-escape':'click','/escales/':'menu','/escales/index.html':'menu'}.get(path,_pages.get(path))
        if scope['type']!='http' or not ((kind and scope['method']=='GET') or (api in _rooms and scope['method']=='POST')):
            return await self.app(scope,receive,send)
        req=_Request(scope)
        old=req.cookies.get('btq_a','')
        raw=old if re.fullmatch('[a-f0-9]{32}',old) else _sec.token_hex(16)
        d=hashlib.sha256(raw.encode()).hexdigest()[:24]
        ok=False
        async def track(m):
            nonlocal ok
            try:
                if m['type']=='http.response.start':
                    ok=200<=m['status']<400
                    if ok and raw!=old:
                        m.setdefault('headers',[]).append((b'set-cookie',('btq_a='+raw+'; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=2592000').encode()))
                    if ok and kind:
                        now=int(time.time())
                        _queue(_hit,d,kind,now)
                        if kind=='menu' and req.query_params.get('via')=='accueil':
                            _queue(_hit,d,'click',now)
                        elif kind=='click':
                            _queue(_hit,d,'menu',now)
                elif ok and api and m['type']=='http.response.body' and m.get('body'):
                    _game(api,json.loads(m['body']),d,int(time.time()))
            except Exception:
                print('Statistiques : événement ignoré')
            await send(m)
        await self.app(scope,receive,track)
app.add_middleware(_Measure)

@app.get('/ouvrir-escape',include_in_schema=False)
async def _open_escape():
    # Old installed clients may still navigate here. Avoid redirected SW responses.
    html=(_StatsPath(__file__).parent/'escales'/'public'/'index.html').read_text(encoding='utf-8')
    return HTMLResponse(html.replace('<meta','<base href="/escales/"><meta',1),headers={'Cache-Control':'no-store'})

_private={'Cache-Control':'private, no-store','X-Robots-Tag':'noindex, nofollow','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}
@app.get('/admin',include_in_schema=False)
async def _panel():
    return HTMLResponse(_panel_html,headers=_private)

@app.post('/admin/data',include_in_schema=False)
def _report(request:_Request,days:int=7):
    digest=hashlib.sha256(request.headers.get('authorization','').encode()).hexdigest()
    if not _hm.compare_digest(digest,os.getenv("BTQ_AUTH_HASH","0cc062bd8394e7da5a7eb594775041b54dd7b932d1b887b35a2f69589a29d3ac")):
        return Response(status_code=401,headers=_private)
    now=int(time.time())
    days=max(1,min(90,days))
    day=_day(now)-days+1
    since=day*86400-3600
    _ensure()
    with _closing(_db()) as c,c:
        epoch=c.execute('SELECT min(t) FROM epoch').fetchone()[0]
        hits=dict(c.execute('SELECT kind,sum(n) FROM hits WHERE day>=? GROUP BY kind',(day,)))
        visitors,live=c.execute('SELECT count(distinct device),count(distinct CASE WHEN last>=? THEN device END) FROM hits WHERE day>=?',(now-300,day)).fetchone()
        unique,playing=c.execute('SELECT count(distinct device),count(distinct CASE WHEN people.seen>=? AND status=0 AND deadline>? THEN device END) FROM people JOIN games ON games.id=people.game WHERE started>=?',(now-45,now,since)).fetchone()
        rows=c.execute('SELECT room,mode,started,players,status,duration,stage,hints,deadline,seen FROM games WHERE started>=? ORDER BY started DESC',(since,)).fetchall()
    return JSONResponse(dict(storage="PostgreSQL" if _remote else "SQLite",epoch=epoch,now=now,day=day,days=days,rooms=_rooms,hits=hits,visitors=visitors,live=live,unique=unique,playing=playing,games=rows),headers=_private)
_panel_html=r"""
<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Escape Game · Administration</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0b121b;color:#eef4fb;font:15px/1.5 system-ui}main{max-width:1180px;margin:auto;padding:4vw 4%}header,.row{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px}strong,small{color:#65e6c0;letter-spacing:.1em;font-weight:700}h1{font-size:clamp(28px,4vw,44px);margin:10px 0;letter-spacing:-.045em}h2{margin:0 0 14px;font-size:19px}p,th,label,footer{color:#aebdce}section,form,article{background:#131f2d;border:1px solid #283748;border-radius:16px;padding:20px;margin:15px 0;overflow:auto}form{max-width:440px;margin:14vh auto;padding:30px}input,select,button{background:#1d3043;color:white;border:1px solid #364c60;border-radius:9px;padding:11px;font:inherit}input{width:100%;margin:8px 0 15px}button{cursor:pointer}button:hover{border-color:#65e6c0}.go{background:#71edc8;color:#081c1c;font-weight:bold}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px;margin-top:18px}article{margin:0;padding:16px}b{font-size:29px;display:block}table{border-collapse:collapse;width:100%;white-space:nowrap}td,th{padding:11px 9px;border-bottom:1px solid #293747;text-align:right;font-variant-numeric:tabular-nums}th{font-size:13px;font-weight:500}td:first-child,th:first-child{text-align:left}i{display:block;margin-top:5px;background:#65e6c0;height:4px;border-radius:3px}.bars{height:155px;display:flex;align-items:end;gap:3px;border-bottom:1px solid #405467}.bars div{flex:1;max-width:90px;background:#65e6c0;border-radius:4px 4px 0 0;min-width:1px}.bars div:hover{background:#fff}footer,p{font-size:13px}#err{color:#ffb194}#status{color:#7be6cc}details{margin-top:18px}summary{cursor:pointer}button:focus-visible,input:focus-visible{outline:2px solid #65e6c0}
</style>
<main><header><strong>BREAK THE QUIZ　 /　 ESCAPE GAME</strong><span id="status"></span></header>
<form id="login"><small>ACCÈS PRIVÉ</small><h1>Administration</h1><label>Clé d’accès<input id="secret" type="password" autocomplete="current-password" required></label><button class="go">Ouvrir le tableau de bord</button></form><p role="alert" id="err"></p>
<div hidden id="panel"><header><h1>Activité des salles</h1><div class="row"><select id="days" aria-label="Période"><option value="1">Aujourd’hui</option><option value="7" selected>7 jours</option><option value="30">30 jours</option><option value="90">90 jours</option></select><button id="csv">Exporter CSV</button><button id="exit">Déconnexion</button></div></header><div id="report"></div>
<footer>Heure d’Alger · Historique sur 90 jours. Exporte les périodes à conserver plus longtemps.<details><summary>Comment lire ces chiffres ?</summary>
<p>Les visiteurs correspondent aux navigateurs ayant ouvert l’accueil ou une page Escape Game. Le cookie anonyme expire après 30 jours. Plusieurs appareils, les robots ou les cookies bloqués peuvent fausser les comptes. Les clics mesurent le passage par le bouton de l’accueil. Une ouverture de salle inclut les rechargements.</p>
<p>Une participation correspond à une place occupée au démarrage. Un même joueur peut participer plusieurs fois. Les joueurs en ligne sont les navigateurs ayant contacté une partie active dans les 45 dernières secondes. Les visiteurs récents ont ouvert une page dans les 5 dernières minutes.</p>
<p>Les parties sont rattachées au jour de départ. Le taux de réussite et la durée moyenne hors pénalités portent sur les parties terminées, gagnées ou perdues. Un abandon est estimé si le délai est dépassé sans résultat. La dernière étape indique la première énigme non résolue de l’équipe la plus avancée. Pour les Archives, elle indique le nombre d’objets résolus.</p></details></footer></div></main>
<script>
const $=id=>document.getElementById(id),date=t=>new Date(t*1000).toLocaleString('fr-FR',{timeZone:'Africa/Algiers',dateStyle:'short',timeStyle:'short'}),sum=(a,i)=>a.reduce((n,x)=>n+x[i],0),pct=(n,d)=>d?Math.round(100*n/d)+' %':'—',clock=n=>Math.floor(n/60)+' min '+String(n%60).padStart(2,'0')+' s'
let key='',timer,rows=[],seq=0
function table(cols,items){return '<table><thead><tr>'+cols.map(c=>'<th>'+c+'</th>').join('')+'</tr></thead><tbody>'+items.map(a=>'<tr>'+a.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
function render(d){
const g=d.games,h=d.hits,ended=a=>a.filter(x=>x[4]),won=a=>a.filter(x=>x[4]>0).length,drop=x=>!x[4]&&d.now>=x[8],done=ended(g),lost=g.filter(drop),avg=a=>a.length?clock(Math.round(sum(a,5)/a.length)):'—'
const cards=[['Visiteurs',d.visitors],['Clics Escape Game',h.click||0],['Vues du catalogue',h.menu||0],['Navigateurs joueurs',d.unique],['Participations',sum(g,3)],['Parties lancées',g.length],['Terminées',done.length],['Gagnées',won(g)],['Réussite',pct(won(g),done.length)],['Durée moyenne',avg(done)],['Abandons estimés',lost.length],['Indices utilisés',sum(g,7)]]
let html='<p>Stockage · '+d.storage+' · Collecte depuis le '+date(d.epoch)+' · Actualisé le '+date(d.now)+'</p><div class="grid">'+cards.map(([a,b])=>'<article><label>'+a+'</label><b>'+b+'</b></article>').join('')+'</div>'
let counts=Array(d.days).fill(0);for(let x of g)counts[Math.floor((x[2]+3600)/86400)-d.day]++
let max=Math.max(1,...counts),day=i=>date((d.day+i)*86400).split(' ')[0]
html+='<section><h2>Parties lancées par jour</h2><div class="bars">'+counts.map((n,i)=>'<div title="'+day(i)+' · '+n+'" style="height:'+Math.max(1,100*n/max)+'%"></div>').join('')+'</div><div class="row"><label>'+day(0)+'</label><label>Pic · '+Math.max(...counts)+'</label><label>Aujourd’hui · '+counts.at(-1)+'</label></div></section>'
let group=(labels,i)=>Object.entries(labels).map(([k,name])=>{let a=g.filter(x=>x[i]===k),e=ended(a);return [name,...(i?[]:[h[k]||0]),sum(a,3),a.length,e.length,won(a),pct(won(a),e.length),avg(e),a.filter(drop).length,sum(a,7)]}).sort((a,b)=>b[i?2:3]-a[i?2:3])
let cols=['Participations','Départs','Fins','Victoires','Réussite','Durée moy.','Abandons ≈','Indices'],rooms=group(d.rooms,0),modes=group({solo:'Solo',coop:'Coopération',spy:'Saboteur',race:'Course'},1)
let stops={};for(let [k,,,,,,stage] of lost){let label=d.rooms[k]+' · '+stage;stops[label]=(stops[label]||0)+1}
let top=Object.entries(stops).sort((a,b)=>b[1]-a[1])
rows=[['Mesure','Valeur'],...cards,[],['Salle','Ouvertures',...cols],...rooms,[],['Mode',...cols],...modes,[],['Étape','Abandons estimés'],...top,[],['Jour','Départs'],...counts.map((n,i)=>[day(i),n])]
html+='<section><h2>Popularité des salles</h2>'+table(['Salle','Ouvertures',...cols],rooms.map(([name,...r])=>[name+'<i style="width:'+100*r[2]/Math.max(1,rooms[0][3])+'%"></i>',...r]))+'</section><section><h2>Modes de jeu</h2>'+table(['Mode',...cols],modes)+'</section><section><h2>Dernière étape avant abandon estimé</h2>'+(top.length?table(['Salle · étape','Parties'],top):'<p>Aucun abandon estimé sur cette période.</p>')+'</section>'
$('report').innerHTML=html;$('status').textContent=d.live+' visiteurs récents · '+d.playing+' en jeu'
}
async function load(){clearTimeout(timer);const id=++seq;try{const res=await fetch('/admin/data?days='+$('days').value,{method:'POST',headers:{Authorization:'Bearer '+key},cache:'no-store'});if(id!==seq)return;if(res.status===401){key='';throw Error('Clé incorrecte.')}if(!res.ok)throw Error('Statistiques indisponibles.');let d=await res.json();if(id!==seq)return;render(d);$('login').hidden=true;$('secret').value='';$('panel').hidden=false;$('err').textContent=''}catch(e){$('err').textContent=e.message}if(key&&id===seq&&!$('panel').hidden)timer=setTimeout(load,30000)}
$('login').onsubmit=e=>{e.preventDefault();key=$('secret').value.trim();load()};$('days').onchange=load
$('exit').onclick=()=>{key='';rows=[];seq++;clearTimeout(timer);location.replace('/admin')}
$('csv').onclick=()=>{let a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+rows.map(r=>r.join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'}));a.download='Escape-'+$('days').value+'j.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)}
addEventListener('pagehide',()=>{key='';rows=[];seq++;clearTimeout(timer);$('report').replaceChildren();$('panel').hidden=true;$('login').hidden=false;$('status').textContent=''})
</script></html>
"""

app.add_middleware(GZipMiddleware, minimum_size=2000)   # carte du monde, page
salons = {}

# Sert les images locales : depose tes photos dans un dossier "images"
# a cote de serveur.py, puis reference-les avec "/images/ta_photo.jpg".
os.makedirs("images", exist_ok=True)
app.mount("/images", StaticFiles(directory="images"), name="images")


def points_pour(secondes, duree=DUREE_MANCHE):
    """10 points si instantane, 1 point si on repond a la derniere seconde."""
    part = min(max(secondes / duree, 0), 1)
    return max(1, round(10 - 9 * part))


def indice_de(reponse):
    """Masque la reponse en revelant seulement la 1re lettre et la longueur.
    Ex. "The Dark Knight" -> "T•• •••• ••••••" (nb de mots + longueurs visibles)."""
    out = []
    premiere = True
    for ch in reponse:
        if ch.isalnum():
            out.append(ch.upper() if premiere else "•")
            premiere = False
        else:
            out.append(ch)
    return "".join(out)


# --- Acces aux questions ---------------------------------------------------

def _migrer_base():
    """Ajoute les colonnes des questions speciales si la base est ancienne."""
    try:
        conn = sqlite3.connect(BASE)
        cols = {r[1] for r in conn.execute("PRAGMA table_info(questions)")}
        if "type" not in cols:
            conn.execute("ALTER TABLE questions ADD COLUMN type TEXT NOT NULL DEFAULT 'normal'")
        if "extra" not in cols:
            conn.execute("ALTER TABLE questions ADD COLUMN extra TEXT DEFAULT ''")
        conn.commit()
        conn.close()
    except Exception:
        pass


_migrer_base()

COLONNES = ("id, question, reponse, alias, categorie, difficulte, avec_image, "
            "url_image, sujet_image, type, extra, cle")


def _ligne_vers_question(ligne):
    try:
        extra = json.loads(ligne["extra"]) if ligne["extra"] else {}
    except (TypeError, ValueError):
        extra = {}
    return {
        "id": ligne["id"],
        "question": ligne["question"],
        "reponse": ligne["reponse"],
        "alias": json.loads(ligne["alias"]),
        "categorie": ligne["categorie"],
        "difficulte": ligne["difficulte"],
        "avec_image": ligne["avec_image"],
        "image": ligne["url_image"] if ligne["avec_image"] else "",
        "sujet_image": ligne["sujet_image"] or "",
        "qtype": ligne["type"] or "normal",
        "extra": extra,
    }


def piocher(categories, difficultes, deja_posees, types=None):
    conn = sqlite3.connect(BASE)
    conn.row_factory = sqlite3.Row
    trous_dif = ",".join("?" * len(difficultes))
    requete = (f"SELECT {COLONNES} "
               f"FROM questions WHERE difficulte IN ({trous_dif})")
    params = list(difficultes)
    if categories is not None:
        requete += f" AND categorie IN ({','.join('?' * len(categories))})"
        params += list(categories)
    if types:
        requete += f" AND type IN ({','.join('?' * len(types))})"
        params += list(types)
    if deja_posees:
        requete += f" AND id NOT IN ({','.join('?' * len(deja_posees))})"
        params += list(deja_posees)
    requete += " ORDER BY RANDOM() LIMIT 1"
    ligne = conn.execute(requete, params).fetchone()
    conn.close()
    if not ligne:
        return None
    return _ligne_vers_question(ligne)


def question_par_id(qid):
    conn = sqlite3.connect(BASE)
    conn.row_factory = sqlite3.Row
    ligne = conn.execute(f"SELECT {COLONNES} FROM questions WHERE id = ?",
                         (qid,)).fetchone()
    conn.close()
    return _ligne_vers_question(ligne) if ligne else None


def date_algerie():
    """Date du jour a Alger (UTC+1, pas d'heure d'ete)."""
    return (datetime.datetime.utcnow() + datetime.timedelta(hours=1)).date()


def numero_defi(jour):
    return (jour - DEFI_EPOCH).days


def choisir_defi(jour):
    """Les 10 questions du jour, identiques pour tout le monde : on classe les
    questions par une empreinte (date + question) et on prend les premieres,
    3 faciles / 4 moyennes / 3 difficiles, toutes de categories differentes."""
    conn = sqlite3.connect(BASE)
    lignes = conn.execute(
        "SELECT id, cle, categorie, difficulte FROM questions "
        "WHERE type = 'normal' AND categorie != 'sons'").fetchall()
    conn.close()
    graine = jour.isoformat()

    def empreinte(cle):
        return hashlib.sha1((graine + "|" + cle).encode("utf-8")).hexdigest()

    lignes.sort(key=lambda r: empreinte(r[1]))
    plan = ["facile"] * 3 + ["moyen"] * 4 + ["difficile"] * 3
    choisis, cats = [], set()
    for dif in plan:
        pris = None
        for r in lignes:
            if r[3] == dif and r[2] not in cats and r[0] not in choisis:
                pris = r
                break
        if pris is None:      # plus de categorie libre : on accepte un doublon
            pris = next((r for r in lignes if r[3] == dif and r[0] not in choisis),
                        None)
        if pris:
            choisis.append(pris[0])
            cats.add(pris[2])
    return choisis


def groupe_correspondant(saisie, groupes):
    """Index du groupe de reponses (liste d'alias) qui correspond a la saisie,
    en privilegiant une correspondance exacte, puis la plus proche. None sinon."""
    s = normaliser(saisie)
    if not s:
        return None
    meilleur, best_d = None, None
    for i, groupe in enumerate(groupes):
        for cand in groupe:
            c = normaliser(cand)
            if not c:
                continue
            if c == s:
                return i
            d = 0.5 if meme_mot_au_pluriel(s, c) else levenshtein(s, c)
            if (d == 0.5 or d <= tolerance_fautes(c)) and (best_d is None or d < best_d):
                meilleur, best_d = i, d
    return meilleur


def lire_nombre(texte):
    """'1 889', '8849m', '384 400 km', '384.400', '13,8' -> float (None si illisible)."""
    t = (texte or "").strip().lower()
    for c in (" ", "\u202f", "\xa0", "'", "\u2019"):
        t = t.replace(c, "")
    m = re.match(r"^-?[\d.,]*\d", t)
    if not m:
        return None
    n = m.group(0)
    if n.count(".") > 1:
        n = n.replace(".", "")
    if n.count(",") > 1:
        n = n.replace(",", "")
    if "." in n and "," in n:                       # le dernier separateur = decimale
        n = n.replace("." if n.rfind(",") > n.rfind(".") else ",", "")
    if n.count(".") == 1 and len(n.split(".")[1]) == 3:
        n = n.replace(".", "")                      # 384.400 = milliers
    try:
        return float(n.replace(",", "."))
    except ValueError:
        return None


def indice_question(question, pris=None):
    """Indice a diffuser a mi-temps. None = pas d'indice (duel)."""
    qt = question.get("qtype", "normal")
    if qt in ("duel", "chrono", "nombre"):
        return None
    if qt == "carte" and question["extra"].get("mode") == "cliquer":
        return None
    if qt == "citez":
        groupes = question["extra"].get("groupes", [])
        libres = [g for i, g in enumerate(groupes) if i not in (pris or {})]
        if not libres:
            return None
        return indice_de(random.choice(libres)[0])
    return indice_de(question["reponse"])


def signaler_question(qid):
    conn = sqlite3.connect(BASE)
    conn.execute("UPDATE questions SET signalements = signalements + 1 "
                 "WHERE id = ?", (qid,))
    conn.commit()
    conn.close()


def _poster_webhook(url, donnees):
    if "discord.com/api/webhooks" in url or "discordapp.com/api/webhooks" in url:
        corps = {"content": donnees["texte"][:1900]}
    else:
        corps = donnees
    req = urllib.request.Request(
        url, data=json.dumps(corps, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "BreakTheQuiz"},
        method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        r.read()


async def envoyer_signalement(question, raison, pseudo, derniere_saisie=""):
    """Envoie le signalement au webhook configure (sinon : rien, sans erreur)."""
    if not WEBHOOK_SIGNALEMENTS:
        return
    lib = RAISONS.get(raison, "Autre")
    texte = (f"🚩 **{lib}** — question #{question['id']} ({question['categorie']})\n"
             f"Q : {question['question']}\n"
             f"Réponse : {question['reponse']}\n"
             + (f"Image : {question['image']}\n" if question.get("image") else "")
             + (f"Le joueur a tapé : {derniere_saisie}\n" if derniere_saisie else "")
             + f"Signalé par {pseudo}")
    donnees = {
        "texte": texte, "date": datetime.datetime.utcnow().isoformat() + "Z",
        "id": question["id"], "categorie": question["categorie"],
        "question": question["question"], "reponse": question["reponse"],
        "image": question.get("image", ""), "raison": lib, "pseudo": pseudo,
        "saisie": derniere_saisie,
    }
    try:
        await asyncio.to_thread(_poster_webhook, WEBHOOK_SIGNALEMENTS, donnees)
    except Exception as e:
        print("Signalement non envoye :", e)


# --- Salon -----------------------------------------------------------------

MISSIONS = {"imposteur": 3, "escape": 2, "sabotage": 3}


from functools import lru_cache
from collections import deque

@lru_cache(maxsize=128)
def historique_modes_hote(jeton):
    return {}

def tirer(salon, mode, banque, nombre):
    # Une file par hôte et par jeu. Les clés déjà jouées passent en fin de file.
    if not hasattr(salon, "historique_modes"):
        salon.historique_modes = historique_modes_hote(salon.hote) if salon.hote else {}
    if mode not in salon.historique_modes:
        file = list(banque)
        random.shuffle(file)
        salon.historique_modes[mode] = (deque(file), deque(maxlen=10), [0])
    file, recents, compteur = salon.historique_modes[mode]
    resultat, themes = [], set()
    for _ in range(nombre):
        if compteur[0] >= len(banque):
            # Garder les dernières cartes en fin de paquet à la reprise.
            fin = min(40, len(file)//2)
            cartes = list(file)
            debut = cartes[:-fin]
            random.shuffle(debut)
            file.clear()
            file.extend(debut + cartes[-fin:])
            compteur[0] = 0
        # Priorité aux thèmes différents, parmi les prochaines cartes seulement.
        choix = 0
        for i, cle in enumerate(file):
            if i >= min(40, len(file), len(banque)-compteur[0]): break
            if mode == "imposteur":
                if any(a in recents for a in cle): continue
            elif banque[cle] in themes: continue
            choix = i
            break
        file.rotate(-choix)
        cle = file.popleft()
        file.rotate(choix)
        compteur[0] += 1
        resultat.append(cle)
        themes.add(banque[cle])
        if mode == "imposteur": recents.extend(cle)
    file.extend(resultat)
    return resultat

@lru_cache(maxsize=1)
def banque_images():
    familles = """lion|tigre|léopard|guépard|jaguar|puma|panthère des neiges
caracal|lynx roux|serval|chat des sables|chat sauvage|ocelot|lynx
loup|chacal|coyote|lycaon|hyène rayée|hyène tachetée|renard
fennec|renard|chacal|tanuki|loup à crinière
ours blanc|ours brun|ours noir|ours à lunettes|panda géant
panda roux|raton laveur|tanuki|blaireau|ratel|glouton
belette|hermine|fouine|putois|mangouste|suricate
gorille|chimpanzé|orang-outan|bonobo|gibbon
magot|patas|mandrill|nasique|babouin|ouistiti
tarsier|ouistiti|maki catta|paresseux|koala
éléphant d'afrique|éléphant d'asie|rhinocéros|hippopotame|buffle|girafe
zèbre|cheval de Przewalski|âne|okapi|cheval
lama|alpaga|vigogne|chameau de bactriane|dromadaire
vache|yak|bison|buffle|aurochs|bœuf musqué|gnou
mouton|chèvre|mouflon à manchettes|bouquetin|chamois|chèvre des montagnes rocheuses
cerf|daim|chevreuil|renne|élan|chamois
addax|koudou|bongo|oryx|saola|saïga|impala
gazelle|springbok|impala|dik-dik|gnou|oryx
sanglier|cochon|phacochère|tapir|hippopotame
écureuil|marmotte|hamster|gerboise|chinchilla|cochon d'inde|lapin
castor|loutre|capybara|ornithorynque|raton laveur
échidné|porc-épic|hérisson|pangolin|tatou|tamanoir
kangourou|quokka|koala|wombat|diable de tasmanie|opossum
phoque|otarie|morse|éléphant de mer|loutre de mer
dugong|lamantin|béluga|narval|grand dauphin|marsouin
baleine bleue|baleine à bosse|cachalot|orque|béluga|narval
requin blanc|requin grande gueule|requin-marteau|requin-baleine|raie manta
anchois|sardine|hareng|maquereau|morue|bar|thon albacore
brochet|perche|truite|saumon|esturgeon|poisson-chat|carpe koï
poisson rouge|carpe koï|poisson-clown|hippocampe|rascasse volante
anguille|murène|barracuda|espadon|piranha
calmar|pieuvre|seiche|nautile|méduse
crabe|homard|langoustine|bernard-l'ermite|limule
oursin|étoile de mer|méduse|hippocampe|poisson-lune
anaconda|python|cobra royal|mamba vert|vipère à cornes|serpent à sonnette
alligator|crocodile|dragon de komodo|tortue serpentine
tortue géante|tortue luth|tortue serpentine
grenouille|crapaud|axolotl|salamandre|triton crêté
gecko|caméléon|salamandre|dendrobate|triton crêté
aigle royal|faucon pèlerin|vautour|condor|pygargue à tête blanche|harpie féroce|gypaète barbu
hibou|chouette effraie|chouette hulotte|grand-duc d'europe|faucon pèlerin
autruche|émeu|nandou|casoar|kiwi|outarde houbara
flamant rose|grue|cigogne|héron|spatule|ibis rouge|marabout|messager sagittaire
canard colvert|cygne|oie|pélican|cormoran
mouette|goéland|albatros|fou de bassan|fou à pieds bleus|cormoran|pélican
manchot empereur|pingouin|macareux|fou à pieds bleus
coq|dinde|faisan|paon|grand tétras
ara|cacatoès|perroquet gris|perruche ondulée|kakapo
toucan|calao|quetzal|ara|oiseau de paradis|colibri
geai|pie|corbeau|merle|étourneau|pigeon
pinson|rouge-gorge|mésange|chardonneret|canari|moineau|rossignol|hirondelle
huppe|pivert|martin-pêcheur|kookaburra|tisserin
abeille|bourdon|frelon asiatique|luciole|cigale
coccinelle|doryphore|lucane cerf-volant|scarabée rhinocéros|fourmi
monarque|papillon machaon|libellule|criquet|mante religieuse
tarentule|veuve noire|scorpion|mille-pattes|mante religieuse
escargot|ver de terre|mille-pattes|fourmi
taupe|hérisson|chauve-souris|chouette|hibou
aigle|condor|vautour|faucon pèlerin
perruche|canari|perroquet gris
manchot|macareux|pingouin""".splitlines()
    with sqlite3.connect(BASE) as db:
        db.row_factory = sqlite3.Row
        photos = {r["reponse"].lower(): _ligne_vers_question(r) for r in db.execute(
            f"SELECT {COLONNES} FROM questions WHERE categorie='animaux' "
            "AND avec_image=1 AND url_image LIKE 'https%' AND type='normal'")}
    duos = {}
    for f in familles:
        noms = [n for n in f.split("|") if n in photos]
        for a in noms:
            for b in noms:
                if a < b and photos[a]["image"] != photos[b]["image"] and (a,b) not in {
                    ("cheval","cheval de przewalski"),("lynx","lynx roux")}:
                    duos[a,b] = f
    return photos, duos

def duo_images(salon):
    photos, duos = banque_images()
    paire = tirer(salon,"imposteur",duos,1)[0]
    return [photos[n] for n in random.sample(paire,2)]

def echantillon(salon, mode, liste):
    return tirer(salon, mode, dict.fromkeys(liste), 4)

def coffre(salon):
    # Chaque ligne associe un pays, sa capitale et un monument.
    lieux = [
        ("Algérie","Alger","Mémorial du Martyr"), ("France","Paris","Tour Eiffel"),
        ("Italie","Rome","Colisée"), ("Égypte","Le Caire","Pyramides de Gizeh"),
        ("Inde","New Delhi","Taj Mahal"), ("Chine","Pékin","Grande Muraille"),
        ("Japon","Tokyo","Mont Fuji"), ("Australie","Canberra","Opéra de Sydney"),
        ("Brésil","Brasília","Christ Rédempteur de Rio"), ("Grèce","Athènes","Parthénon")]
    dates = [(1969,"Premier pas sur la Lune"), (1989,"Chute du mur de Berlin"),
             (1912,"Naufrage du Titanic"), (1962,"Indépendance de l’Algérie"),
             (2007,"Premier iPhone"), (1998,"Premier Mondial gagné par la France"),
             (1945,"Fin de la Seconde Guerre mondiale"), (1889,"Inauguration de la tour Eiffel")]
    def melange(liste):
        return random.sample(liste, len(liste))

    def chiffres():
        return random.sample("0123456789", 4)

    etapes = []
    butin = []
    def ajouter(titre, consigne, fiches, solution, aide):
        butin.append(random.choice("0123456789"))
        etapes.append((titre, consigne, melange(fiches), "".join(solution), aide))

    villes = echantillon(salon,"lieux",lieux+[
        ("Tunisie","Tunis","Amphithéâtre d’El Jem"),("Maroc","Rabat","Mosquée Hassan II"),
        ("Espagne","Madrid","Sagrada Família"),("Portugal","Lisbonne","Tour de Belém"),
        ("Mexique","Mexico","Chichén Itzá"),("Pérou","Lima","Machu Picchu"),
        ("Royaume-Uni","Londres","Big Ben"),("Allemagne","Berlin","Porte de Brandebourg"),
        ("Jordanie","Amman","Pétra"),("Turquie","Ankara","Mosquée bleue d’Istanbul"),
        ("États-Unis","Washington","Statue de la Liberté"),("Cambodge","Phnom Penh","Angkor Vat"),
        ("Émirats arabes unis","Abou Dabi","Burj Khalifa"),("Russie","Moscou","Kremlin de Moscou")])
    code = chiffres()
    ajouter("Le passeport", "Reliez chaque monument à la capitale de son pays. Lisez les chiffres dans l’ordre des escales.",
            [f"Escale {i+1} · {m}" for i, (_,_,m) in enumerate(villes)] +
            [f"{c} → {n}" for (_,c,_),n in zip(villes,code)], code,
            "Pays à visiter dans l’ordre : " + " → ".join(p for p,_,_ in villes))
    refs = melange("ABCD")
    faits = sorted(echantillon(salon,"dates",dates+[
        (1789,"Prise de la Bastille"),(1930,"Premier Mondial de football masculin"),
        (1990,"Première CAN gagnée par l’Algérie"),(2019,"Deuxième CAN gagnée par l’Algérie"),
        (2004,"Lancement de Facebook"),(2005,"Première vidéo YouTube"),
        (1957,"Lancement de Spoutnik 1"),(1961,"Youri Gagarine dans l’espace"),
        (1997,"Sortie américaine du Titanic de James Cameron"),(2002,"Billets en euros en circulation"),
        (2010,"Premier Mondial de football masculin en Afrique"),(2022,"Mondial au Qatar"),
        (1804,"Sacre de Napoléon Ier"),(1914,"Début de la Première Guerre mondiale"),
        (1949,"Création de l’OTAN"),(1982,"Premier Mondial de football de l’Algérie")]))
    code = chiffres()
    ajouter("Les archives", "Classez les événements du plus ancien au plus récent. Chaque dossier porte un chiffre.",
            [f"{f} → fiche {a}" for (_,f),a in zip(faits,refs)] + [f"Fiche {a} = {n}" for a,n in zip(refs,code)], code,
            "Années dans l’ordre : " + " · ".join(str(a) for a,_ in faits))
    symboles = echantillon(salon,"symboles",["Lune","Clé","Soleil","Œil","Loup","Rose","Feu","Mer","Tour","Pont","Arc","Or","Lac","Vent","Aigle","Étoile","Croix","Anneau","Glace","Perle","Sable","Masque","Lame","Cœur"])
    code = chiffres()
    ajouter("Le circuit", "Suivez les fils depuis le départ. Notez le chiffre de chaque borne traversée.",
            ["Départ → "+symboles[0]] + [f"{a} mène à {b}" for a,b in zip(symboles,symboles[1:])] +
            [f"Borne {a} = {n}" for a,n in zip(symboles,code)], code, "Trajet : "+" → ".join(symboles))
    code = chiffres()
    decalages = random.sample(range(1,9),4)
    ajouter("Le brouilleur", "Soustrayez la clé du signal de la même fréquence. Si le résultat est négatif, ajoutez 10. Lisez de 1 à 4.",
            [f"F{i} · signal {(int(n)+d)%10}" for i,(n,d) in enumerate(zip(code,decalages),1)] +
            [f"F{i} · clé {d}" for i,d in enumerate(decalages,1)], code,
            f"Le premier chiffre est {code[0]}. Exemple : 2 − 5 donne 7 après ajout de 10.")
    ordre = random.sample(range(4),4)
    ajouter("La chambre forte", "Utilisez les quatre jetons gagnés. Reconstituez l’ordre des tiroirs puis tapez leurs valeurs.",
            [f"Position {i} → {sym}" for i,sym in enumerate(symboles,1)] + [f"{sym} → tiroir {a+1}" for sym,a in zip(symboles,ordre)],
            [butin[a] for a in ordre], "Commencez par le tiroir "+str(ordre[0]+1))
    return etapes, butin


class Mission:
    def __init__(self, salon):
        self.s = salon
        self.ids = [k for k,j in salon.joueurs.items() if j["ws"] is not None]
        self.noms = [f"{i+1} · {salon.joueurs[k]['pseudo']}" for i,k in enumerate(self.ids)]
        self.groupe = list(range(len(self.ids)))
        self.espion = random.choice(self.groupe) if salon.mode != "escape" else None
        self.exclu = None
        self.votes, self.mots = {}, {}
        self.indices = set()
        self.erreurs = 0
        self.cool = {}
        self.etape = 0
        self.reveil = asyncio.Event()
        self.photo = salon.mode == "imposteur"
        self.resultat = ""
        if self.photo:
            self.images = duo_images(salon)
            self.phase("mot", 75)
        else:
            self.salles, self.tresor = coffre(salon)
            self.phase("coffre", 900)

    def phase(self, nom, duree):
        self.nom = nom
        self.fin = time.monotonic()+duree
        self.cle = os.urandom(8).hex()

    def terminer(self, texte):
        self.resultat = texte
        self.phase("fin", 0)

    def avancer(self):
        if self.nom == "mot":
            self.phase("vote", 60)
        elif self.nom == "vote":
            scores = [list(self.votes.values()).count(i) for i in self.groupe]
            if scores.count(max(scores)) != 1:
                self.terminer("Égalité au vote. L’imposteur gagne !")
            elif scores.index(max(scores)) == self.espion:
                self.phase("chance", 25)
            else:
                self.terminer("Mauvais suspect ! L’imposteur gagne.")
        elif self.nom == "chance":
            self.terminer("Imposteur démasqué ! Le groupe gagne.")
        elif self.nom == "coffre":
            self.terminer("Temps écoulé ! " + ("Le traître gagne." if self.espion is not None else "Le coffre reste fermé."))

    def vue(self, i):
        m = dict(type="mission", phase=self.nom, cle=self.cle, moi=i, noms=self.noms,
                 reste=max(0,self.fin-time.monotonic()), traitre=i==self.espion,
                 vote=self.votes.get(i), nbVotes=len(self.votes), exclu=self.exclu)
        if self.nom == "fin":
            m.update(resultat=self.resultat, espion=self.espion)
            if self.photo:
                m.update(photos=[q["reponse"] for q in self.images], votes=self.votes)
            else:
                m.update(resolus=self.etape, solution=self.salles[min(self.etape,4)][3])
        elif self.photo:
            m.update(animal=self.images[int(i==self.espion)]["reponse"], image=self.images[int(i==self.espion)]["image"],
                     mots=self.mots if self.nom!="mot" else {}, donne=i in self.mots, nb=len(self.mots))
        else:
            titre,regle,cartes,_,aide = self.salles[self.etape]
            actifs = [x for x in self.groupe if x!=self.exclu and self.s.joueurs[self.ids[x]]["ws"] is not None] or self.groupe
            m.update(titre=titre, regle=regle, etape=self.etape, jetons=self.tresor[:self.etape],
                     cartes=[c for j,c in enumerate(cartes) if actifs[(j+self.etape)%len(actifs)]==i],
                     aide=aide if self.etape in self.indices else "", erreurs=self.erreurs,
                     danger=self.espion is not None)
        return m

    def action(self, k, msg):
        if k not in self.ids or msg.get("cle")!=self.cle or self.nom=="fin":
            return
        i = self.ids.index(k)
        if i==self.exclu:
            return
        now = time.monotonic()
        op = msg.get("op")
        val = str(msg.get("val",""))[:80].strip()
        if now>=self.fin:
            self.avancer()
        elif op=="mot" and self.nom=="mot" and i not in self.mots:
            q = self.images[int(i==self.espion)]
            if not val.isalpha() or len(val)>24 or verifier_reponse(val,q["reponse"],q["alias"]):
                return "Un seul mot, sans nommer l’un des animaux."
            self.mots[i]=val
            if len(self.mots)==len(self.ids):
                self.avancer()
        elif op=="vote" and self.nom in ("vote","coffre") and self.espion is not None and self.exclu is None:
            if val not in [str(x) for x in self.groupe if x!=i]:
                return
            if self.votes.get(i)==int(val):
                return
            self.votes[i]=int(val)
            if self.photo and len(self.votes)==len(self.ids):
                self.avancer()
            elif not self.photo and list(self.votes.values()).count(int(val))>len(self.ids)//2:
                self.exclu=int(val)
        elif op=="chance" and self.nom=="chance" and i==self.espion and val:
            q=self.images[0]
            if verifier_reponse(val,q["reponse"],q["alias"]):
                self.terminer("Bonne réponse ! L’imposteur sauve sa partie.")
            else:
                self.avancer()
        elif op=="code" and self.nom=="coffre":
            if len(val)!=4 or not val.isdigit():
                return "Il faut quatre chiffres."
            if now<self.cool.get(i,0):
                return "Attends quelques secondes avant de réessayer."
            if val!=self.salles[self.etape][3]:
                self.cool[i]=now+10
                self.erreurs+=1
                self.fin-=10
            else:
                self.etape+=1
                if self.etape==5:
                    self.terminer("Coffre ouvert ! L’équipe s’échappe.")
                else:
                    self.cle=os.urandom(8).hex()
        elif op=="aide" and self.nom=="coffre" and self.etape not in self.indices:
            self.indices.add(self.etape)
            self.fin-=30
        else:
            return
        if self.nom=="coffre" and self.fin<=now:
            self.avancer()
        self.reveil.set()

    async def jouer(self):
        while True:
            self.reveil.clear()
            fini = self.nom=="fin"
            await asyncio.gather(*(self.s.envoyer(self.s.joueurs[k], self.vue(i))
                                   for i,k in enumerate(self.ids)))
            if fini:
                self.s.etat="fini"
                return
            if time.monotonic()>=self.fin and self.nom!="fin":
                self.avancer()
            elif not self.reveil.is_set():
                try:
                    await asyncio.wait_for(self.reveil.wait(), max(0,self.fin-time.monotonic()))
                except asyncio.TimeoutError:
                    if self.nom!="fin" and time.monotonic()>=self.fin:
                        self.avancer()



FETE = {"bluff":3, "encheres":2, "telepathie":2, "rare":2, "auteur":3}
TRIO = {"contrat":2, "plafond":2, "confiance":2}
SIX={"expert":3,"plusmoins":1,"memoire":1,"ordre":1,"dilemme":2,"interdit":3}
MODES_SOLO.extend(["plusmoins","memoire","ordre"])
FETE.update(SIX)
FETE.update(TRIO)
MISSIONS.update(FETE)
MODES.extend(FETE)

SUJETS = {
    "telepathie": [
        "Un plat qu’on mange pendant le Ramadan ?", "Un animal qui fait peur ?",
        "Une ville où partir en vacances ?", "Une couleur de voiture ?",
        "Un objet qu’on perd toujours ?", "Un fruit qu’on mange en été ?",
        "Un super-pouvoir que tout le monde voudrait ?", "Un ingrédient de pizza ?",
        "Un joueur de foot célèbre ?", "Un cadeau de dernière minute ?",
        "Un personnage de dessin animé ?", "Une boisson au petit déjeuner ?",
        "Une chose qu’on emporte à la plage ?", "Un métier rêvé quand on est enfant ?",
        "Un pays connu pour sa cuisine ?", "Un animal qui dort beaucoup ?"],
    "auteur": [
        "Quelle est ta pire excuse pour arriver en retard ?",
        "Quel talent inutile possèdes-tu ?", "Quelle chanson connais-tu par cœur ?",
        "Quel métier voulais-tu faire à dix ans ?", "Quelle est ta combinaison de plats la plus bizarre ?",
        "Quel achat regrettes-tu ?", "Quel film pourrais-tu regarder dix fois ?",
        "Que ferais-tu avec une journée d’invisibilité ?", "Quelle petite habitude te trahit ?",
        "Quelle est ta plus drôle erreur de message ?", "Quel est ton premier souvenir de vacances ?",
        "Quelle peur étrange avais-tu enfant ?", "Qu’emporterais-tu sur une île déserte ?",
        "À quel jeu es-tu mauvais perdant ?", "Quel surnom te donnerais-tu ?"]
}


SUJETS["telepathie"] += """Un truc qu’on achète à la station-service ?
Un mot qu’on crie devant un match ?
Une appli qu’on ouvre sans réfléchir ?
Une garniture de crêpe ?
Un parfum de glace ?
Un légume qui finit dans le couscous ?
Un gâteau de l’Aïd ?
Une ville algérienne au bord de la mer ?
Un pays du Maghreb ?
Une chose à tremper dans le café ?
Une sauce pour les frites ?
Un objet au fond du cartable ?
Un bruit qui empêche de dormir ?
Un animal qui pique ?
Un sport qui se joue avec un filet ?
Une pièce où cacher un cadeau ?
Un truc qui tombe en panne au pire moment ?
Un objet qu’on trouve dans la boîte à gants ?
Un cadeau pour la fête des mères ?
Un fruit difficile à éplucher ?
Une marque de baskets ?
Un objet à gonfler ?
Un métier où on porte un uniforme ?
Une chose qu’on vérifie avant de sortir ?
Un jeu de cartes ?
Un jeu auquel on jouait dans la cour ?
Un personnage qui porte une cape ?
Un méchant de cinéma ?
Une série à regarder en famille ?
Une chanson qu’on entend aux mariages ?
Un instrument très bruyant ?
Un animal qui vit dans le désert ?
Un truc qu’on fait quand le Wi-Fi coupe ?
Une excuse pour raccrocher ?
Un objet qu’on prête mais qu’on ne récupère jamais ?
Un truc qui fait peur dans le noir ?
Un aliment qui sent fort ?
Une boisson servie avec des glaçons ?
Une enseigne de fast-food ?
Un club de foot espagnol ?
Une célébrité avec une moustache ?
Une destination de voyage de noces ?
Un truc qu’on fait dans les bouchons ?
Une chose à ne jamais oublier à l’aéroport ?
Un animal qui marche lentement ?
Un sport où on porte un casque ?
Un objet qui roule ?
Un truc qui colle aux doigts ?
Une matière où on peut s’endormir ?
Un mot qu’on apprend en anglais dès le début ?
Une chose à faire pendant une coupure de courant ?
Un truc qu’on commande à partager ?
Une couleur de maillot de gardien ?
Un objet qu’on casse souvent ?
Une ville avec un métro ?
Un animal qu’on dessine en deux secondes ?
Un truc qui fond au soleil ?
Un objet à piles ?
Un aliment qu’on mange avec les mains ?
Une odeur qui rappelle l’enfance ?
Un métier qui commence très tôt ?
Une chose qu’on collectionne ?
Un truc qu’on laisse toujours pour demain ?
Un cadeau dans un paquet minuscule ?
Une chose qu’on fait devant un miroir ?
Un animal qu’on trouve sur un logo ?
Un objet de cuisine qui fait du bruit ?
Un truc qu’on regarde au cinéma avant le film ?
Un objet dans une salle d’attente ?
Un véhicule jaune ?
Une chose qui va toujours par deux ?
Un truc à faire quand il neige ?
Une marque de téléphone ?
Un aliment qu’on garde au congélateur ?
Un mot qui rime avec ballon ?
Un prénom qu’on donne à un chat ?
Un jeu vidéo de course ?
Un objet à emporter au camping ?
Un animal qui change de couleur ?
Un truc qui fait éternuer ?
Un endroit où on doit chuchoter ?
Une chose qu’on achète au stade ?
Un accessoire de magicien ?
Un plat meilleur le lendemain ?""".splitlines()
SUJETS["auteur"] += """Quel serait le titre du film sur ta vie ?
Quelle phrase dirait ta mère pour t’imiter ?
Tu ouvres un resto demain, quel est son nom ?
Quel emoji résume ton réveil ?
Quelle est la dernière chose que tu as dû réparer ?
Quel plat pourrais-tu manger sept jours de suite ?
Quelle règle inventerais-tu pour le groupe ?
Quel objet de ta chambre mérite une médaille ?
Tu deviens prof, quelle matière enseignes-tu ?
Quel détail peut gâcher ton sandwich ?
Quelle chanson lancerais-tu pour entrer sur un ring ?
Quel personnage fictif choisirais-tu comme coloc ?
Quelle corvée déléguerais-tu à un robot ?
Quel était ton dessin animé du matin ?
Quel mot prononçais-tu mal étant petit ?
Quelle est ta technique pour éviter la vaisselle ?
Que dirait ton téléphone s’il pouvait se plaindre ?
Quel serait ton premier achat avec un million de dinars ?
Quelle destination choisirais-tu pour un week-end gratuit ?
Quel aliment refuses-tu même par politesse ?
Quel est ton plus grand exploit en cuisine ?
Quelle est ta spécialité au barbecue ?
Tu rates ton avion, quelle en est la raison ?
Quel métier ne tiendrais-tu pas une journée ?
Quelle musique te fait danser malgré toi ?
Quelle phrase répètes-tu quand tu perds ?
Quel serait ton nom de rappeur ?
Ton équipe perd 4-0, quel discours fais-tu à la pause ?
Quelle invention inutile voudrais-tu breveter ?
Quel serait ton cri de guerre ?
Que caches-tu en premier quand des invités arrivent ?
Quelle mode aimerais-tu faire revenir ?
Quelle est ta commande habituelle au café ?
Quel objet prend trop de place dans tes poches ?
Dans quel univers de jeu vidéo passerais-tu une semaine ?
Tu gagnes une médaille pour quelle activité du quotidien ?
Ta voiture te donne un conseil, lequel ?
Quelle habitude de conduite te rend fou ?
Quelle était ta meilleure cachette enfant ?
Quelle est la dernière chose que tu as oubliée en sortant ?
Quel rôle aurais-tu dans un braquage de cinéma ?
Quel serait ton point faible dans un film de survie ?
Quelle excuse donnerais-tu pour quitter une réunion interminable ?
Quelle est ta première réaction quand internet coupe ?
Quel son mettrais-tu à la place de ton klaxon ?
Tu lances une chaîne YouTube, quel est ton premier tuto ?
Qu’est-ce qui te fait rire au mauvais moment ?
Quel aliment mériterait sa propre fête nationale ?
Quelle phrase écrirais-tu sur ton maillot ?
Quel était ton goûter préféré à la récré ?
Tu échanges ta voix avec une star, laquelle ?
Quel geste te trahit quand tu bluffes ?
Quel objet du salon sauverais-tu d’un déménagement express ?
Quelle serait ta première loi en tant que maire ?
Quel petit luxe te rend heureux ?
Quelle ville représente le mieux ton caractère ?
Que commanderais-tu à trois heures du matin ?
Quelle application supprimerais-tu pendant un mois ?
Quelle question poserais-tu à ton toi de 80 ans ?
Quel mot de darija apprendrais-tu à un touriste ?
Tu dois organiser une sortie pour tout le groupe, on va où ?
Quel sport aimerais-tu commenter en direct ?
Quelle serait ta devise de pirate ?
Quel objet banal te rend nostalgique ?
Quelle série mériterait une autre fin selon toi ?
Quel métier ferais-tu dans une autre vie ?
Quelle serait ta première phrase sur la Lune ?
Quel animal ferait un bon patron selon toi ?
Quel goût de chips inventerais-tu ?
Que mets-tu dans le panier sans regarder le prix ?
Quelle est la pire place dans une voiture selon toi ?
Si ton frigo avait un mot de passe, quel serait son indice ?
Quel conseil donnerais-tu à un nouveau dans ce groupe ?
Ton réveil peut te dire une seule phrase, laquelle ?
Quel est ton plan pour survivre à un mariage sans danser ?
Quelle tâche te prend toujours deux fois plus de temps que prévu ?
Quel détail remarques-tu en premier chez quelqu’un ?
Quelle tradition lancerais-tu entre potes ?
Quelle chanson choisirais-tu pour un karaoké en duo ?
Quel objet rachètes-tu parce que tu oublies où tu l’as rangé ?
Quelle est ta technique pour choisir une bonne pastèque ?
Tu dois imiter une pub, laquelle choisis-tu ?
Quelle nouvelle épreuve ajouterais-tu aux Jeux olympiques ?
Quel serait le nom du groupe si tu le renommais maintenant ?
À quoi ressemblerait ton dimanche parfait ?""".splitlines()

@lru_cache(maxsize=8)
def catalogue(filtre):
    with sqlite3.connect(BASE) as db:
        return {i:c for i,c,e in db.execute(
            f"SELECT id,categorie,extra FROM questions WHERE {filtre}")
            if filtre!="type='citez'" or len(json.loads(e or "{}").get("groupes",[]))>=6}

PERSONNALISABLES={"rare","encheres","bluff","plafond","contrat","confiance","dilemme","ordre","auteur","telepathie"}
LIBRES={"repas":"À table","loisirs":"Sport et loisirs","voyage":"Voyages","bestioles":"Animaux","vie":"Vie quotidienne","imagination":"Imagination"}
def sujet_theme(q):
    v=normaliser(q)
    for k,termes in [
        ("repas","plat repas pizza boisson fruit crepe gateau cuisine manger sauce glace cafe aliment chips pastèque sandwich barbecue manger resto legume frigo commande gouter"),
        ("loisirs","match sport foot chanson jeu serie film musique video club concert jouer equipe karaoke maillot musique stade dessin"),
        ("voyage","voyage pays ville vacances avion plage camping aeroport maghreb ile destination"),
        ("bestioles","animal chat chien insecte"),
        ("imagination","serait serais deviens invent pouvoir invisible invisibilite pirate robot lune million sauver imaginer")]:
        if any(t in v.split() for t in normaliser(termes).split()):return k
    return "vie"

@lru_cache(None)
def themes_mode(mode):
    if mode in SUJETS:return {q:sujet_theme(q) for q in SUJETS[mode]}
    if mode=="ordre":return {t:t for t in ECHELLES}
    if mode in ("confiance","dilemme","expert"):
        bonus={"éléments":"physique","capitales":"geographie","réalisateurs":"film","wilayas":"algerie","buteurs":"football","algérie":"algerie","musique":"musique"}
        with sqlite3.connect(BASE) as db:
            cats=dict(db.execute("select id,categorie from questions"))
        return {i:cats[i] if i>0 else bonus[CARTES_BONUS[i][2]] for i in banque_confiance()[1]}
    return catalogue(filtre_mode(mode))

@lru_cache(None)
def disponibles(mode):
    from collections import Counter
    return dict(Counter(themes_mode(mode).values()))

def config_mode(s):
    if s.mode not in PERSONNALISABLES:return None
    counts=disponibles(s.mode)
    return dict(actifs=len(s.actifs()),nb=s.tours_fete,choix=s.filtres_fete.get(s.mode,list(counts)),counts=counts,
        noms={t:ECHELLES[t][0] for t in counts} if s.mode=="ordre" else LIBRES)

def lot_filtre(s,mode,cle,banque,n):
    filtre=s.filtres_fete.get(mode)
    if filtre:
        cats=themes_mode(mode)
        banque={i:v for i,v in banque.items() if cats[i] in filtre}
        cle=(cle,tuple(sorted(filtre)))
    resultat=[]
    while len(resultat)<n:
        resultat.extend(tirer(s,cle,banque,min(n-len(resultat),len(banque))))
    return resultat


def filtre_mode(mode):
    if mode in ("contrat","plafond"):
        return ("type='nombre'" if mode=="plafond" else
                "type='normal' AND categorie!='anagrammes' AND avec_image=0 "
                "AND coalesce(extra,'') NOT LIKE '%audio%' AND length(reponse) BETWEEN 3 AND 45 "
                "AND difficulte IN ('facile','moyen')")
    return ("type='normal' AND categorie!='anagrammes' AND avec_image=0 AND difficulte IN ('moyen','difficile') "
              "AND length(reponse) BETWEEN 1 AND 60 AND coalesce(extra,'') NOT LIKE '%audio%'"
              if mode=="bluff" else "type='citez'")

def lot_questions(salon,mode,filtre):
    ids=lot_filtre(salon,mode, "listes" if mode in ("encheres","rare") else mode, catalogue(filtre),salon.tours_fete)
    with sqlite3.connect(BASE) as db:
        db.row_factory=sqlite3.Row
        return [_ligne_vers_question(db.execute(
            f"SELECT {COLONNES} FROM questions WHERE id=?", (i,)).fetchone()) for i in ids]

def sujets_fete(mode,salon):
    if mode in SUJETS:
        return [dict(question=q) for q in lot_filtre(salon,mode,mode,themes_mode(mode),salon.tours_fete)]
    filtre=filtre_mode(mode)
    return lot_questions(salon,mode,filtre)


class Fete(Mission):
    """Les réponses et les auteurs restent côté serveur jusqu’au dépouillement."""
    def __init__(self, salon):
        self.s=salon
        self.mode=salon.mode
        self.ids=[k for k,j in salon.joueurs.items() if j["ws"] is not None]
        self.noms=[f"{i+1} · {salon.joueurs[k]['pseudo']}" for i,k in enumerate(self.ids)]
        self.groupe=list(range(len(self.ids)))
        self.points=[0]*len(self.ids)
        self.reveil=asyncio.Event()
        self.sujets=cartes_six(salon,self.mode,len(self.ids)) if self.mode in SIX else nouvelles_manches(self.mode,len(self.ids),salon) if self.mode in TRIO else sujets_fete(self.mode,salon)
        self.numero=-1
        self.suivante()

    def suivante(self):
        self.numero+=1
        self.q=self.sujets[self.numero]
        self.groupes=self.q.get("extra",{}).get("groupes",[])
        self.rep,self.votes={},{}
        self.bilan=[]
        self.sortis=set()
        self.meneur=None
        self.mise=0
        self.pris=[]
        self.depart=self.points.copy()
        self.phase("offre" if self.mode=="encheres" else "saisie",30 if self.mode!="auteur" else 45)

    def bilan_manche(self):
        for i,k in enumerate(self.ids):
            self.s.joueurs[k]["score"]=self.points[i]
        self.phase("bilan",10)

    def vue(self,i):
        m=dict(type="fete",mode=self.mode,phase=self.nom,cle=self.cle,moi=i,noms=self.noms,
               reste=max(0,self.fin-time.monotonic()),question=self.q["question"],
               numero=self.numero+1,total=len(self.sujets),points=self.points if self.nom in ("bilan","fin") else self.depart)
        if self.nom=="saisie":
            m.update(envoye=i in self.rep,nb=len(self.rep),texte=self.rep.get(i))
        elif self.nom=="choix":
            m.update(envoye=i in self.votes,nb=len(self.votes),
                     options=[[j,t] for j,t in enumerate(self.options) if j!=self.interdit.get(i)])
            if self.mode=="auteur":
                m.update(citation=self.rep[self.auteur],position=self.position+1,
                         nombre=len(self.ordre),aMoi=i==self.auteur)
        elif self.nom in ("offre","defi"):
            m.update(meneur=self.meneur,mise=self.mise,maxi=len(self.groupes),
                     sorti=i in self.sortis,abandons=len(self.sortis),pris=self.pris)
        else:
            m.update(bilan=self.bilan,gains=[v-w for v,w in zip(self.points,self.depart)])
        return m

    def preparer_bluff(self):
        self.options=[self.q["reponse"]]
        for t in self.rep.values():
            if t and not any(normaliser(t)==normaliser(a) for a in self.options):
                self.options.append(t)
        random.shuffle(self.options)
        self.interdit={i:next(j for j,a in enumerate(self.options) if normaliser(t)==normaliser(a))
                       for i,t in self.rep.items() if t}
        if len(self.options)==1:
            self.bilan=["Aucun bluff proposé. Réponse : "+self.q["reponse"]]
            self.bilan_manche()
        else:
            self.phase("choix",25)

    def citation(self):
        if self.position==len(self.ordre):
            if not self.bilan:
                self.bilan=["Tout le monde a passé."]
            self.bilan_manche()
            return
        self.auteur=self.ordre[self.position]
        self.options=self.noms
        self.interdit={i:i for i in self.groupe}
        self.votes={}
        self.phase("choix",15)

    def comparer(self):
        cles={}
        for i,t in self.rep.items():
            if t:
                cles[i]=groupe_correspondant(t,self.groupes) if self.mode=="rare" else normaliser(t)
        for i in self.groupe:
            k=cles.get(i)
            n=list(cles.values()).count(k)
            note=""
            if k is None or k=="":
                note=" · non reconnue" if self.rep.get(i) else ""
            elif self.mode=="rare":
                self.points[i]+=10 if n==1 else 0
                note=" · unique" if n==1 else " · doublon"
            else:
                self.points[i]+=n if n>1 else 0
                note=f" · ×{n}"
            self.bilan.append(self.noms[i]+" — "+(self.rep.get(i) or "Passé")+note)
        self.bilan_manche()

    def avancer(self):
        if self.nom=="bilan":
            if self.numero+1==len(self.sujets):
                self.phase("fin",0)
            else:
                self.suivante()
        elif self.nom=="offre":
            if self.meneur is None:
                self.bilan=["Aucune enchère. Aucun point."]
                self.bilan_manche()
            else:
                self.phase("defi",30)
        elif self.nom=="defi":
            gagne=len(self.pris)>=self.mise
            for i in self.groupe:
                if (i==self.meneur)==gagne:
                    self.points[i]+=10
            self.bilan=[f"{self.noms[self.meneur]} · {len(self.pris)}/{self.mise} · "+
                        ("Pari tenu !" if gagne else "Pari perdu."),", ".join(self.pris)]
            self.bilan_manche()
        elif self.nom=="saisie":
            if self.mode=="bluff":
                self.preparer_bluff()
            elif self.mode=="auteur":
                self.ordre=[i for i,t in self.rep.items() if t]
                random.shuffle(self.ordre)
                self.position=0
                self.citation()
            else:
                self.comparer()
        elif self.nom=="choix" and self.mode=="auteur":
            justes=[i for i,v in self.votes.items() if v==self.auteur]
            for i in justes:
                self.points[i]+=10
            self.bilan.append(f"« {self.rep[self.auteur]} » — {self.noms[self.auteur]} · {len(justes)} bonne(s) réponse(s)")
            self.position+=1
            self.citation()
        elif self.nom=="choix":
            self.bilan=["Vraie réponse · "+self.q["reponse"]]
            for i,v in self.votes.items():
                if self.options[v]==self.q["reponse"]:
                    self.points[i]+=10
            for i,j in self.interdit.items():
                n=list(self.votes.values()).count(j)
                self.points[i]+=5*n
                self.bilan.append(f"{self.noms[i]} · {self.rep[i]} · {n} piège(s) réussi(s)")
            self.bilan_manche()

    def action(self,k,msg):
        if k not in self.ids or msg.get("cle")!=self.cle or self.nom=="fin":
            return
        i=self.ids.index(k)
        op=msg.get("op")
        t=" ".join(str(msg.get("val","")).split())[:120]
        if time.monotonic()>=self.fin:
            self.avancer()
        elif self.nom=="saisie" and i not in self.rep and op in ("texte","passer"):
            if op=="passer":
                t=""
            elif not normaliser(t):
                return "Écris une réponse ou passe."
            elif self.mode=="bluff" and verifier_reponse(t,self.q["reponse"],self.q["alias"]):
                return "Trop proche de la vérité ! Invente une autre réponse."
            self.rep[i]=t
            if len(self.rep)==len(self.ids):
                self.avancer()
        elif self.nom=="choix" and op=="vote" and i not in self.votes:
            if self.mode=="auteur" and i==self.auteur:
                return
            if t not in [str(j) for j in range(len(self.options)) if j!=self.interdit.get(i)]:
                return
            self.votes[i]=int(t)
            if len(self.votes)==len(self.ids)-int(self.mode=="auteur"):
                self.avancer()
        elif self.nom=="offre" and i!=self.meneur and i not in self.sortis:
            if op=="passer":
                self.sortis.add(i)
            elif op=="mise" and t.isascii() and t.isdigit() and self.mise<int(t)<=len(self.groupes):
                self.mise=int(t)
                self.meneur=i
                self.fin=max(self.fin,time.monotonic()+6)
            else:
                return f"Annonce entre {self.mise+1} et {len(self.groupes)}."
            if len(self.sortis)+int(self.meneur is not None)==len(self.ids) or self.mise==len(self.groupes):
                self.avancer()
        elif self.nom=="defi" and i==self.meneur and op=="texte":
            j=groupe_correspondant(t,self.groupes)
            if j is None:
                return "Réponse non reconnue. Essaie une autre !"
            mot=self.groupes[j][0]
            if mot in self.pris:
                return "Déjà cité !"
            self.pris.append(mot)
            if len(self.pris)>=self.mise:
                self.avancer()
        else:
            return
        self.reveil.set()




# Une question existante et trois alternatives cohérentes, sans indice sur la bonne case.
DISTRACTEURS = {
    1:"Alger|Constantine|Annaba", 2:"Jean-Paul Sartre|André Gide|Victor Hugo",
    3:"Mont Chélia|Lalla Khedidja|Mont Toubkal",4:"Gazelle|Dromadaire|Aigle",
    5:"1982|1986|1994",6:"JS Kabylie|ES Sétif|USM Alger",
    8:"81|92|104",9:"Magic Johnson|Steve Nash|Chris Paul",
    10:"Gazon|Moquette|Dur",11:"Jenson Button|Damon Hill|Nigel Mansell",
    12:"Australie|Angleterre|France",14:"Madhouse|Toei Animation|Kyoto Animation",
    16:"Martin Scorsese|Steven Spielberg|David Fincher",17:"Old Boy|Burning|Dernier train pour Busan",
    19:"Vanille|Curcuma|Cannelle",20:"Plomb|Argent|Étain",21:"Nokia|Ericsson|Siemens",
    22:"Soudan|Égypte|Libye",23:"Bosphore|Ormuz|Malacca",25:"1954|1960|1965",
    26:"Néron|Auguste|Trajan",28:"Joule|Watt|Pascal",29:"Proton|Neutron|Photon",
    30:"Albert Einstein|Ernest Rutherford|Max Planck",31:"Oran|Constantine|Annaba",
    32:"Mer Noire|Mer Rouge|Mer Caspienne",33:"Dirham|Livre|Franc",34:"Gobi|Kalahari|Namib",
    35:"Chaâbi|Reggae|Fado",36:"Alpes|Andes|Pyrénées",37:"Tipaza|Djemila|Volubilis",
    38:"Houari Boumédiène|Chadli Bendjedid|Liamine Zéroual",
}


CARTES_BONUS = {-1: ('Quel élément chimique a pour symbole H ?', 'Hydrogène', 'éléments'), -2: ('Quel élément chimique a pour symbole He ?', 'Hélium', 'éléments'), -3: ('Quel élément chimique a pour symbole Li ?', 'Lithium', 'éléments'), -4: ('Quel élément chimique a pour symbole Be ?', 'Béryllium', 'éléments'), -5: ('Quel élément chimique a pour symbole B ?', 'Bore', 'éléments'), -6: ('Quel élément chimique a pour symbole C ?', 'Carbone', 'éléments'), -7: ('Quel élément chimique a pour symbole N ?', 'Azote', 'éléments'), -8: ('Quel élément chimique a pour symbole O ?', 'Oxygène', 'éléments'), -9: ('Quel élément chimique a pour symbole F ?', 'Fluor', 'éléments'), -10: ('Quel élément chimique a pour symbole Ne ?', 'Néon', 'éléments'), -11: ('Quel élément chimique a pour symbole Na ?', 'Sodium', 'éléments'), -12: ('Quel élément chimique a pour symbole Mg ?', 'Magnésium', 'éléments'), -13: ('Quel élément chimique a pour symbole Al ?', 'Aluminium', 'éléments'), -14: ('Quel élément chimique a pour symbole Si ?', 'Silicium', 'éléments'), -15: ('Quel élément chimique a pour symbole P ?', 'Phosphore', 'éléments'), -16: ('Quel élément chimique a pour symbole S ?', 'Soufre', 'éléments'), -17: ('Quel élément chimique a pour symbole Cl ?', 'Chlore', 'éléments'), -18: ('Quel élément chimique a pour symbole Ar ?', 'Argon', 'éléments'), -19: ('Quel élément chimique a pour symbole K ?', 'Potassium', 'éléments'), -20: ('Quel élément chimique a pour symbole Ca ?', 'Calcium', 'éléments'), -21: ('Quel élément chimique a pour symbole Sc ?', 'Scandium', 'éléments'), -22: ('Quel élément chimique a pour symbole Ti ?', 'Titane', 'éléments'), -23: ('Quel élément chimique a pour symbole V ?', 'Vanadium', 'éléments'), -24: ('Quel élément chimique a pour symbole Cr ?', 'Chrome', 'éléments'), -25: ('Quel élément chimique a pour symbole Mn ?', 'Manganèse', 'éléments'), -26: ('Quel élément chimique a pour symbole Fe ?', 'Fer', 'éléments'), -27: ('Quel élément chimique a pour symbole Co ?', 'Cobalt', 'éléments'), -28: ('Quel élément chimique a pour symbole Ni ?', 'Nickel', 'éléments'), -29: ('Quel élément chimique a pour symbole Cu ?', 'Cuivre', 'éléments'), -30: ('Quel élément chimique a pour symbole Zn ?', 'Zinc', 'éléments'), -31: ('Quel élément chimique a pour symbole Ga ?', 'Gallium', 'éléments'), -32: ('Quel élément chimique a pour symbole Ge ?', 'Germanium', 'éléments'), -33: ('Quel élément chimique a pour symbole As ?', 'Arsenic', 'éléments'), -34: ('Quel élément chimique a pour symbole Se ?', 'Sélénium', 'éléments'), -35: ('Quel élément chimique a pour symbole Br ?', 'Brome', 'éléments'), -36: ('Quel élément chimique a pour symbole Kr ?', 'Krypton', 'éléments'), -37: ('Quel élément chimique a pour symbole Rb ?', 'Rubidium', 'éléments'), -38: ('Quel élément chimique a pour symbole Sr ?', 'Strontium', 'éléments'), -39: ('Quel élément chimique a pour symbole Y ?', 'Yttrium', 'éléments'), -40: ('Quel élément chimique a pour symbole Zr ?', 'Zirconium', 'éléments'), -41: ('Quel élément chimique a pour symbole Nb ?', 'Niobium', 'éléments'), -42: ('Quel élément chimique a pour symbole Mo ?', 'Molybdène', 'éléments'), -43: ('Quel élément chimique a pour symbole Tc ?', 'Technétium', 'éléments'), -44: ('Quel élément chimique a pour symbole Ru ?', 'Ruthénium', 'éléments'), -45: ('Quel élément chimique a pour symbole Rh ?', 'Rhodium', 'éléments'), -46: ('Quel élément chimique a pour symbole Pd ?', 'Palladium', 'éléments'), -47: ('Quel élément chimique a pour symbole Ag ?', 'Argent', 'éléments'), -48: ('Quel élément chimique a pour symbole Cd ?', 'Cadmium', 'éléments'), -49: ('Quel élément chimique a pour symbole In ?', 'Indium', 'éléments'), -50: ('Quel élément chimique a pour symbole Sn ?', 'Étain', 'éléments'), -51: ('Quel élément chimique a pour symbole Sb ?', 'Antimoine', 'éléments'), -52: ('Quel élément chimique a pour symbole Te ?', 'Tellure', 'éléments'), -53: ('Quel élément chimique a pour symbole I ?', 'Iode', 'éléments'), -54: ('Quel élément chimique a pour symbole Xe ?', 'Xénon', 'éléments'), -55: ('Quel élément chimique a pour symbole Cs ?', 'Césium', 'éléments'), -56: ('Quel élément chimique a pour symbole Ba ?', 'Baryum', 'éléments'), -57: ('Quel élément chimique a pour symbole La ?', 'Lanthane', 'éléments'), -58: ('Quel élément chimique a pour symbole Ce ?', 'Cérium', 'éléments'), -59: ('Quel élément chimique a pour symbole Pr ?', 'Praséodyme', 'éléments'), -60: ('Quel élément chimique a pour symbole Nd ?', 'Néodyme', 'éléments'), -61: ('Quel élément chimique a pour symbole Pm ?', 'Prométhium', 'éléments'), -62: ('Quel élément chimique a pour symbole Sm ?', 'Samarium', 'éléments'), -63: ('Quel élément chimique a pour symbole Eu ?', 'Europium', 'éléments'), -64: ('Quel élément chimique a pour symbole Gd ?', 'Gadolinium', 'éléments'), -65: ('Quel élément chimique a pour symbole Tb ?', 'Terbium', 'éléments'), -66: ('Quel élément chimique a pour symbole Dy ?', 'Dysprosium', 'éléments'), -67: ('Quel élément chimique a pour symbole Ho ?', 'Holmium', 'éléments'), -68: ('Quel élément chimique a pour symbole Er ?', 'Erbium', 'éléments'), -69: ('Quel élément chimique a pour symbole Tm ?', 'Thulium', 'éléments'), -70: ('Quel élément chimique a pour symbole Yb ?', 'Ytterbium', 'éléments'), -71: ('Quel élément chimique a pour symbole Lu ?', 'Lutécium', 'éléments'), -72: ('Quel élément chimique a pour symbole Hf ?', 'Hafnium', 'éléments'), -73: ('Quel élément chimique a pour symbole Ta ?', 'Tantale', 'éléments'), -74: ('Quel élément chimique a pour symbole W ?', 'Tungstène', 'éléments'), -75: ('Quel élément chimique a pour symbole Re ?', 'Rhénium', 'éléments'), -76: ('Quel élément chimique a pour symbole Os ?', 'Osmium', 'éléments'), -77: ('Quel élément chimique a pour symbole Ir ?', 'Iridium', 'éléments'), -78: ('Quel élément chimique a pour symbole Pt ?', 'Platine', 'éléments'), -79: ('Quel élément chimique a pour symbole Hg ?', 'Mercure', 'éléments'), -80: ('Quel élément chimique a pour symbole Tl ?', 'Thallium', 'éléments'), -81: ('Quel élément chimique a pour symbole Pb ?', 'Plomb', 'éléments'), -82: ('Quel élément chimique a pour symbole Bi ?', 'Bismuth', 'éléments'), -83: ('Quel élément chimique a pour symbole Po ?', 'Polonium', 'éléments'), -84: ('Quel élément chimique a pour symbole At ?', 'Astate', 'éléments'), -85: ('Quel élément chimique a pour symbole Rn ?', 'Radon', 'éléments'), -86: ('Quel élément chimique a pour symbole Fr ?', 'Francium', 'éléments'), -87: ('Quel élément chimique a pour symbole Ra ?', 'Radium', 'éléments'), -88: ('Quel élément chimique a pour symbole Ac ?', 'Actinium', 'éléments'), -89: ('Quel élément chimique a pour symbole Th ?', 'Thorium', 'éléments'), -90: ('Quel élément chimique a pour symbole Pa ?', 'Protactinium', 'éléments'), -91: ('Quel élément chimique a pour symbole U ?', 'Uranium', 'éléments'), -92: ('Quel élément chimique a pour symbole Np ?', 'Neptunium', 'éléments'), -93: ('Quel élément chimique a pour symbole Pu ?', 'Plutonium', 'éléments'), -94: ('Quel élément chimique a pour symbole Am ?', 'Américium', 'éléments'), -95: ('Quel élément chimique a pour symbole Cm ?', 'Curium', 'éléments'), -96: ('Quel élément chimique a pour symbole Bk ?', 'Berkélium', 'éléments'), -97: ('Quel élément chimique a pour symbole Cf ?', 'Californium', 'éléments'), -98: ('Quel élément chimique a pour symbole Es ?', 'Einsteinium', 'éléments'), -99: ('Quel élément chimique a pour symbole Fm ?', 'Fermium', 'éléments'), -100: ('Quel élément chimique a pour symbole Md ?', 'Mendélévium', 'éléments'), -101: ('Quel élément chimique a pour symbole No ?', 'Nobélium', 'éléments'), -102: ('Quel élément chimique a pour symbole Lr ?', 'Lawrencium', 'éléments'), -103: ('Quel élément chimique a pour symbole Rf ?', 'Rutherfordium', 'éléments'), -104: ('Quel élément chimique a pour symbole Db ?', 'Dubnium', 'éléments'), -105: ('Quel élément chimique a pour symbole Sg ?', 'Seaborgium', 'éléments'), -106: ('Quel élément chimique a pour symbole Bh ?', 'Bohrium', 'éléments'), -107: ('Quel élément chimique a pour symbole Hs ?', 'Hassium', 'éléments'), -108: ('Quel élément chimique a pour symbole Mt ?', 'Meitnérium', 'éléments'), -109: ('Quel élément chimique a pour symbole Ds ?', 'Darmstadtium', 'éléments'), -110: ('Quel élément chimique a pour symbole Rg ?', 'Roentgenium', 'éléments'), -111: ('Quel élément chimique a pour symbole Cn ?', 'Copernicium', 'éléments'), -112: ('Quel élément chimique a pour symbole Nh ?', 'Nihonium', 'éléments'), -113: ('Quel élément chimique a pour symbole Fl ?', 'Flérovium', 'éléments'), -114: ('Quel élément chimique a pour symbole Mc ?', 'Moscovium', 'éléments'), -115: ('Quel élément chimique a pour symbole Lv ?', 'Livermorium', 'éléments'), -116: ('Quel élément chimique a pour symbole Ts ?', 'Tennesse', 'éléments'), -117: ('Quel élément chimique a pour symbole Og ?', 'Oganesson', 'éléments'), -118: ('De quel pays Alger est-elle la capitale ?', 'Algérie', 'capitales'), -119: ('De quel pays Luanda est-elle la capitale ?', 'Angola', 'capitales'), -120: ('De quel pays Gaborone est-elle la capitale ?', 'Botswana', 'capitales'), -121: ('De quel pays Ouagadougou est-elle la capitale ?', 'Burkina Faso', 'capitales'), -122: ('De quel pays Gitega est-elle la capitale ?', 'Burundi', 'capitales'), -123: ('De quel pays Yaoundé est-elle la capitale ?', 'Cameroun', 'capitales'), -124: ('De quel pays Praia est-elle la capitale ?', 'Cap-Vert', 'capitales'), -125: ('De quel pays Bangui est-elle la capitale ?', 'République centrafricaine', 'capitales'), -126: ("De quel pays N'Djamena est-elle la capitale ?", 'Tchad', 'capitales'), -127: ('De quel pays Moroni est-elle la capitale ?', 'Comores', 'capitales'), -128: ('De quel pays Brazzaville est-elle la capitale ?', 'République du Congo', 'capitales'), -129: ('De quel pays Kinshasa est-elle la capitale ?', 'République démocratique du Congo', 'capitales'), -130: ('De quel pays Le Caire est-elle la capitale ?', 'Égypte', 'capitales'), -131: ('De quel pays Malabo est-elle la capitale ?', 'Guinée équatoriale', 'capitales'), -132: ('De quel pays Asmara est-elle la capitale ?', 'Érythrée', 'capitales'), -133: ('De quel pays Addis-Abeba est-elle la capitale ?', 'Éthiopie', 'capitales'), -134: ('De quel pays Libreville est-elle la capitale ?', 'Gabon', 'capitales'), -135: ('De quel pays Banjul est-elle la capitale ?', 'Gambie', 'capitales'), -136: ('De quel pays Accra est-elle la capitale ?', 'Ghana', 'capitales'), -137: ('De quel pays Conakry est-elle la capitale ?', 'Guinée', 'capitales'), -138: ('De quel pays Bissau est-elle la capitale ?', 'Guinée-Bissau', 'capitales'), -139: ('De quel pays Yamoussoukro est-elle la capitale ?', "Côte d'Ivoire", 'capitales'), -140: ('De quel pays Nairobi est-elle la capitale ?', 'Kenya', 'capitales'), -141: ('De quel pays Maseru est-elle la capitale ?', 'Lesotho', 'capitales'), -142: ('De quel pays Monrovia est-elle la capitale ?', 'Liberia', 'capitales'), -143: ('De quel pays Tripoli est-elle la capitale ?', 'Libye', 'capitales'), -144: ('De quel pays Antananarivo est-elle la capitale ?', 'Madagascar', 'capitales'), -145: ('De quel pays Lilongwe est-elle la capitale ?', 'Malawi', 'capitales'), -146: ('De quel pays Bamako est-elle la capitale ?', 'Mali', 'capitales'), -147: ('De quel pays Nouakchott est-elle la capitale ?', 'Mauritanie', 'capitales'), -148: ('De quel pays Port-Louis est-elle la capitale ?', 'Maurice', 'capitales'), -149: ('De quel pays Rabat est-elle la capitale ?', 'Maroc', 'capitales'), -150: ('De quel pays Maputo est-elle la capitale ?', 'Mozambique', 'capitales'), -151: ('De quel pays Windhoek est-elle la capitale ?', 'Namibie', 'capitales'), -152: ('De quel pays Niamey est-elle la capitale ?', 'Niger', 'capitales'), -153: ('De quel pays Abuja est-elle la capitale ?', 'Nigeria', 'capitales'), -154: ('De quel pays Kigali est-elle la capitale ?', 'Rwanda', 'capitales'), -155: ('De quel pays São Tomé est-elle la capitale ?', 'Sao Tomé-et-Principe', 'capitales'), -156: ('De quel pays Dakar est-elle la capitale ?', 'Sénégal', 'capitales'), -157: ('De quel pays Victoria est-elle la capitale ?', 'Seychelles', 'capitales'), -158: ('De quel pays Freetown est-elle la capitale ?', 'Sierra Leone', 'capitales'), -159: ('De quel pays Mogadiscio est-elle la capitale ?', 'Somalie', 'capitales'), -160: ('De quel pays Djouba est-elle la capitale ?', 'Soudan du Sud', 'capitales'), -161: ('De quel pays Khartoum est-elle la capitale ?', 'Soudan', 'capitales'), -162: ('De quel pays Lomé est-elle la capitale ?', 'Togo', 'capitales'), -163: ('De quel pays Tunis est-elle la capitale ?', 'Tunisie', 'capitales'), -164: ('De quel pays Kampala est-elle la capitale ?', 'Ouganda', 'capitales'), -165: ('De quel pays Lusaka est-elle la capitale ?', 'Zambie', 'capitales'), -166: ('De quel pays Harare est-elle la capitale ?', 'Zimbabwe', 'capitales'), -167: ('De quel pays Kaboul est-elle la capitale ?', 'Afghanistan', 'capitales'), -168: ('De quel pays Erevan est-elle la capitale ?', 'Arménie', 'capitales'), -169: ('De quel pays Bakou est-elle la capitale ?', 'Azerbaïdjan', 'capitales'), -170: ('De quel pays Manama est-elle la capitale ?', 'Bahreïn', 'capitales'), -171: ('De quel pays Dacca est-elle la capitale ?', 'Bangladesh', 'capitales'), -172: ('De quel pays Thimphou est-elle la capitale ?', 'Bhoutan', 'capitales'), -173: ('De quel pays Bandar Seri Begawan est-elle la capitale ?', 'Brunei', 'capitales'), -174: ('De quel pays Phnom Penh est-elle la capitale ?', 'Cambodge', 'capitales'), -175: ('De quel pays Pékin est-elle la capitale ?', 'Chine', 'capitales'), -176: ('De quel pays Nicosie est-elle la capitale ?', 'Chypre', 'capitales'), -177: ('De quel pays Tbilissi est-elle la capitale ?', 'Géorgie', 'capitales'), -178: ('De quel pays New Delhi est-elle la capitale ?', 'Inde', 'capitales'), -179: ('De quel pays Jakarta est-elle la capitale ?', 'Indonésie', 'capitales'), -180: ('De quel pays Téhéran est-elle la capitale ?', 'Iran', 'capitales'), -181: ('De quel pays Bagdad est-elle la capitale ?', 'Irak', 'capitales'), -182: ('De quel pays Tokyo est-elle la capitale ?', 'Japon', 'capitales'), -183: ('De quel pays Amman est-elle la capitale ?', 'Jordanie', 'capitales'), -184: ('De quel pays Astana est-elle la capitale ?', 'Kazakhstan', 'capitales'), -185: ('De quel pays Bichkek est-elle la capitale ?', 'Kirghizistan', 'capitales'), -186: ('De quel pays Vientiane est-elle la capitale ?', 'Laos', 'capitales'), -187: ('De quel pays Beyrouth est-elle la capitale ?', 'Liban', 'capitales'), -188: ('De quel pays Malé est-elle la capitale ?', 'Maldives', 'capitales'), -189: ('De quel pays Oulan-Bator est-elle la capitale ?', 'Mongolie', 'capitales'), -190: ('De quel pays Naypyidaw est-elle la capitale ?', 'Birmanie', 'capitales'), -191: ('De quel pays Katmandou est-elle la capitale ?', 'Népal', 'capitales'), -192: ('De quel pays Pyongyang est-elle la capitale ?', 'Corée du Nord', 'capitales'), -193: ('De quel pays Mascate est-elle la capitale ?', 'Oman', 'capitales'), -194: ('De quel pays Islamabad est-elle la capitale ?', 'Pakistan', 'capitales'), -195: ('De quel pays Manille est-elle la capitale ?', 'Philippines', 'capitales'), -196: ('De quel pays Doha est-elle la capitale ?', 'Qatar', 'capitales'), -197: ('De quel pays Riyad est-elle la capitale ?', 'Arabie saoudite', 'capitales'), -198: ('De quel pays Séoul est-elle la capitale ?', 'Corée du Sud', 'capitales'), -199: ('De quel pays Damas est-elle la capitale ?', 'Syrie', 'capitales'), -200: ('De quel pays Douchanbé est-elle la capitale ?', 'Tadjikistan', 'capitales'), -201: ('De quel pays Bangkok est-elle la capitale ?', 'Thaïlande', 'capitales'), -202: ('De quel pays Dili est-elle la capitale ?', 'Timor oriental', 'capitales'), -203: ('De quel pays Ankara est-elle la capitale ?', 'Turquie', 'capitales'), -204: ('De quel pays Achgabat est-elle la capitale ?', 'Turkménistan', 'capitales'), -205: ('De quel pays Abou Dabi est-elle la capitale ?', 'Émirats arabes unis', 'capitales'), -206: ('De quel pays Tachkent est-elle la capitale ?', 'Ouzbékistan', 'capitales'), -207: ('De quel pays Hanoï est-elle la capitale ?', 'Vietnam', 'capitales'), -208: ('De quel pays Sanaa est-elle la capitale ?', 'Yémen', 'capitales'), -209: ('De quel pays Taipei est-elle la capitale ?', 'Taïwan', 'capitales'), -210: ('De quel pays Tirana est-elle la capitale ?', 'Albanie', 'capitales'), -211: ('De quel pays Vienne est-elle la capitale ?', 'Autriche', 'capitales'), -212: ('De quel pays Minsk est-elle la capitale ?', 'Biélorussie', 'capitales'), -213: ('De quel pays Bruxelles est-elle la capitale ?', 'Belgique', 'capitales'), -214: ('De quel pays Sarajevo est-elle la capitale ?', 'Bosnie-Herzégovine', 'capitales'), -215: ('De quel pays Sofia est-elle la capitale ?', 'Bulgarie', 'capitales'), -216: ('De quel pays Zagreb est-elle la capitale ?', 'Croatie', 'capitales'), -217: ('De quel pays Prague est-elle la capitale ?', 'Tchéquie', 'capitales'), -218: ('De quel pays Copenhague est-elle la capitale ?', 'Danemark', 'capitales'), -219: ('De quel pays Tallinn est-elle la capitale ?', 'Estonie', 'capitales'), -220: ('De quel pays Helsinki est-elle la capitale ?', 'Finlande', 'capitales'), -221: ('De quel pays Paris est-elle la capitale ?', 'France', 'capitales'), -222: ('De quel pays Berlin est-elle la capitale ?', 'Allemagne', 'capitales'), -223: ('De quel pays Athènes est-elle la capitale ?', 'Grèce', 'capitales'), -224: ('De quel pays Budapest est-elle la capitale ?', 'Hongrie', 'capitales'), -225: ('De quel pays Reykjavik est-elle la capitale ?', 'Islande', 'capitales'), -226: ('De quel pays Dublin est-elle la capitale ?', 'Irlande', 'capitales'), -227: ('De quel pays Rome est-elle la capitale ?', 'Italie', 'capitales'), -228: ('De quel pays Pristina est-elle la capitale ?', 'Kosovo', 'capitales'), -229: ('De quel pays Riga est-elle la capitale ?', 'Lettonie', 'capitales'), -230: ('De quel pays Vaduz est-elle la capitale ?', 'Liechtenstein', 'capitales'), -231: ('De quel pays Vilnius est-elle la capitale ?', 'Lituanie', 'capitales'), -232: ('De quel pays La Valette est-elle la capitale ?', 'Malte', 'capitales'), -233: ('De quel pays Chisinau est-elle la capitale ?', 'Moldavie', 'capitales'), -234: ('De quel pays Podgorica est-elle la capitale ?', 'Monténégro', 'capitales'), -235: ('De quel pays Skopje est-elle la capitale ?', 'Macédoine du Nord', 'capitales'), -236: ('De quel pays Oslo est-elle la capitale ?', 'Norvège', 'capitales'), -237: ('De quel pays Varsovie est-elle la capitale ?', 'Pologne', 'capitales'), -238: ('De quel pays Lisbonne est-elle la capitale ?', 'Portugal', 'capitales'), -239: ('De quel pays Bucarest est-elle la capitale ?', 'Roumanie', 'capitales'), -240: ('De quel pays Moscou est-elle la capitale ?', 'Russie', 'capitales'), -241: ('De quel pays Belgrade est-elle la capitale ?', 'Serbie', 'capitales'), -242: ('De quel pays Bratislava est-elle la capitale ?', 'Slovaquie', 'capitales'), -243: ('De quel pays Ljubljana est-elle la capitale ?', 'Slovénie', 'capitales'), -244: ('De quel pays Madrid est-elle la capitale ?', 'Espagne', 'capitales'), -245: ('De quel pays Stockholm est-elle la capitale ?', 'Suède', 'capitales'), -246: ('De quel pays Berne est-elle la capitale ?', 'Suisse', 'capitales'), -247: ('De quel pays Kiev est-elle la capitale ?', 'Ukraine', 'capitales'), -248: ('De quel pays Londres est-elle la capitale ?', 'Royaume-Uni', 'capitales'), -249: ("De quel pays Saint John's est-elle la capitale ?", 'Antigua-et-Barbuda', 'capitales'), -250: ('De quel pays Buenos Aires est-elle la capitale ?', 'Argentine', 'capitales'), -251: ('De quel pays Nassau est-elle la capitale ?', 'Bahamas', 'capitales'), -252: ('De quel pays Bridgetown est-elle la capitale ?', 'Barbade', 'capitales'), -253: ('De quel pays Belmopan est-elle la capitale ?', 'Belize', 'capitales'), -254: ('De quel pays Brasilia est-elle la capitale ?', 'Brésil', 'capitales'), -255: ('De quel pays Ottawa est-elle la capitale ?', 'Canada', 'capitales'), -256: ('De quel pays Santiago est-elle la capitale ?', 'Chili', 'capitales'), -257: ('De quel pays Bogota est-elle la capitale ?', 'Colombie', 'capitales'), -258: ('De quel pays San José est-elle la capitale ?', 'Costa Rica', 'capitales'), -259: ('De quel pays La Havane est-elle la capitale ?', 'Cuba', 'capitales'), -260: ('De quel pays Roseau est-elle la capitale ?', 'Dominique', 'capitales'), -261: ('De quel pays Saint-Domingue est-elle la capitale ?', 'République dominicaine', 'capitales'), -262: ('De quel pays Quito est-elle la capitale ?', 'Équateur', 'capitales'), -263: ('De quel pays Saint-Georges est-elle la capitale ?', 'Grenade', 'capitales'), -264: ('De quel pays Georgetown est-elle la capitale ?', 'Guyana', 'capitales'), -265: ('De quel pays Port-au-Prince est-elle la capitale ?', 'Haïti', 'capitales'), -266: ('De quel pays Tegucigalpa est-elle la capitale ?', 'Honduras', 'capitales'), -267: ('De quel pays Kingston est-elle la capitale ?', 'Jamaïque', 'capitales'), -268: ('De quel pays Mexico est-elle la capitale ?', 'Mexique', 'capitales'), -269: ('De quel pays Managua est-elle la capitale ?', 'Nicaragua', 'capitales'), -270: ('De quel pays Asuncion est-elle la capitale ?', 'Paraguay', 'capitales'), -271: ('De quel pays Lima est-elle la capitale ?', 'Pérou', 'capitales'), -272: ('De quel pays Basseterre est-elle la capitale ?', 'Saint-Kitts-et-Nevis', 'capitales'), -273: ('De quel pays Castries est-elle la capitale ?', 'Sainte-Lucie', 'capitales'), -274: ('De quel pays Kingstown est-elle la capitale ?', 'Saint-Vincent-et-les-Grenadines', 'capitales'), -275: ('De quel pays Paramaribo est-elle la capitale ?', 'Suriname', 'capitales'), -276: ('De quel pays Port of Spain est-elle la capitale ?', 'Trinité-et-Tobago', 'capitales'), -277: ('De quel pays Washington est-elle la capitale ?', 'États-Unis', 'capitales'), -278: ('De quel pays Montevideo est-elle la capitale ?', 'Uruguay', 'capitales'), -279: ('De quel pays Caracas est-elle la capitale ?', 'Venezuela', 'capitales'), -280: ('De quel pays Canberra est-elle la capitale ?', 'Australie', 'capitales'), -281: ('De quel pays Suva est-elle la capitale ?', 'Fidji', 'capitales'), -282: ('De quel pays Tarawa est-elle la capitale ?', 'Kiribati', 'capitales'), -283: ('De quel pays Majuro est-elle la capitale ?', 'Îles Marshall', 'capitales'), -284: ('De quel pays Palikir est-elle la capitale ?', 'Micronésie', 'capitales'), -285: ('De quel pays Yaren est-elle la capitale ?', 'Nauru', 'capitales'), -286: ('De quel pays Wellington est-elle la capitale ?', 'Nouvelle-Zélande', 'capitales'), -287: ('De quel pays Ngerulmud est-elle la capitale ?', 'Palaos', 'capitales'), -288: ('De quel pays Port Moresby est-elle la capitale ?', 'Papouasie-Nouvelle-Guinée', 'capitales'), -289: ('De quel pays Apia est-elle la capitale ?', 'Samoa', 'capitales'), -290: ('De quel pays Honiara est-elle la capitale ?', 'Îles Salomon', 'capitales'), -291: ("De quel pays Nuku'alofa est-elle la capitale ?", 'Tonga', 'capitales'), -292: ('De quel pays Funafuti est-elle la capitale ?', 'Tuvalu', 'capitales'), -293: ('De quel pays Port-Vila est-elle la capitale ?', 'Vanuatu', 'capitales'), -294: ('Quelle wilaya algérienne porte le numéro 01 ?', 'Adrar', 'wilayas'), -295: ('Quelle wilaya algérienne porte le numéro 02 ?', 'Chlef', 'wilayas'), -296: ('Quelle wilaya algérienne porte le numéro 03 ?', 'Laghouat', 'wilayas'), -297: ('Quelle wilaya algérienne porte le numéro 04 ?', 'Oum El Bouaghi', 'wilayas'), -298: ('Quelle wilaya algérienne porte le numéro 05 ?', 'Batna', 'wilayas'), -299: ('Quelle wilaya algérienne porte le numéro 06 ?', 'Béjaïa', 'wilayas'), -300: ('Quelle wilaya algérienne porte le numéro 07 ?', 'Biskra', 'wilayas'), -301: ('Quelle wilaya algérienne porte le numéro 08 ?', 'Béchar', 'wilayas'), -302: ('Quelle wilaya algérienne porte le numéro 09 ?', 'Blida', 'wilayas'), -303: ('Quelle wilaya algérienne porte le numéro 10 ?', 'Bouira', 'wilayas'), -304: ('Quelle wilaya algérienne porte le numéro 11 ?', 'Tamanrasset', 'wilayas'), -305: ('Quelle wilaya algérienne porte le numéro 12 ?', 'Tébessa', 'wilayas'), -306: ('Quelle wilaya algérienne porte le numéro 13 ?', 'Tlemcen', 'wilayas'), -307: ('Quelle wilaya algérienne porte le numéro 14 ?', 'Tiaret', 'wilayas'), -308: ('Quelle wilaya algérienne porte le numéro 15 ?', 'Tizi Ouzou', 'wilayas'), -309: ('Quelle wilaya algérienne porte le numéro 16 ?', 'Alger', 'wilayas'), -310: ('Quelle wilaya algérienne porte le numéro 17 ?', 'Djelfa', 'wilayas'), -311: ('Quelle wilaya algérienne porte le numéro 18 ?', 'Jijel', 'wilayas'), -312: ('Quelle wilaya algérienne porte le numéro 19 ?', 'Sétif', 'wilayas'), -313: ('Quelle wilaya algérienne porte le numéro 20 ?', 'Saïda', 'wilayas'), -314: ('Quelle wilaya algérienne porte le numéro 21 ?', 'Skikda', 'wilayas'), -315: ('Quelle wilaya algérienne porte le numéro 22 ?', 'Sidi Bel Abbès', 'wilayas'), -316: ('Quelle wilaya algérienne porte le numéro 23 ?', 'Annaba', 'wilayas'), -317: ('Quelle wilaya algérienne porte le numéro 24 ?', 'Guelma', 'wilayas'), -318: ('Quelle wilaya algérienne porte le numéro 25 ?', 'Constantine', 'wilayas'), -319: ('Quelle wilaya algérienne porte le numéro 26 ?', 'Médéa', 'wilayas'), -320: ('Quelle wilaya algérienne porte le numéro 27 ?', 'Mostaganem', 'wilayas'), -321: ('Quelle wilaya algérienne porte le numéro 28 ?', "M'Sila", 'wilayas'), -322: ('Quelle wilaya algérienne porte le numéro 29 ?', 'Mascara', 'wilayas'), -323: ('Quelle wilaya algérienne porte le numéro 30 ?', 'Ouargla', 'wilayas'), -324: ('Quelle wilaya algérienne porte le numéro 31 ?', 'Oran', 'wilayas'), -325: ('Quelle wilaya algérienne porte le numéro 32 ?', 'El Bayadh', 'wilayas'), -326: ('Quelle wilaya algérienne porte le numéro 33 ?', 'Illizi', 'wilayas'), -327: ('Quelle wilaya algérienne porte le numéro 34 ?', 'Bordj Bou Arréridj', 'wilayas'), -328: ('Quelle wilaya algérienne porte le numéro 35 ?', 'Boumerdès', 'wilayas'), -329: ('Quelle wilaya algérienne porte le numéro 36 ?', 'El Tarf', 'wilayas'), -330: ('Quelle wilaya algérienne porte le numéro 37 ?', 'Tindouf', 'wilayas'), -331: ('Quelle wilaya algérienne porte le numéro 38 ?', 'Tissemsilt', 'wilayas'), -332: ('Quelle wilaya algérienne porte le numéro 39 ?', 'El Oued', 'wilayas'), -333: ('Quelle wilaya algérienne porte le numéro 40 ?', 'Khenchela', 'wilayas'), -334: ('Quelle wilaya algérienne porte le numéro 41 ?', 'Souk Ahras', 'wilayas'), -335: ('Quelle wilaya algérienne porte le numéro 42 ?', 'Tipaza', 'wilayas'), -336: ('Quelle wilaya algérienne porte le numéro 43 ?', 'Mila', 'wilayas'), -337: ('Quelle wilaya algérienne porte le numéro 44 ?', 'Aïn Defla', 'wilayas'), -338: ('Quelle wilaya algérienne porte le numéro 45 ?', 'Naâma', 'wilayas'), -339: ('Quelle wilaya algérienne porte le numéro 46 ?', 'Aïn Témouchent', 'wilayas'), -340: ('Quelle wilaya algérienne porte le numéro 47 ?', 'Ghardaïa', 'wilayas'), -341: ('Quelle wilaya algérienne porte le numéro 48 ?', 'Relizane', 'wilayas'), -342: ('Quelle wilaya algérienne porte le numéro 49 ?', 'Timimoun', 'wilayas'), -343: ('Quelle wilaya algérienne porte le numéro 50 ?', 'Bordj Badji Mokhtar', 'wilayas'), -344: ('Quelle wilaya algérienne porte le numéro 51 ?', 'Ouled Djellal', 'wilayas'), -345: ('Quelle wilaya algérienne porte le numéro 52 ?', 'Béni Abbès', 'wilayas'), -346: ('Quelle wilaya algérienne porte le numéro 53 ?', 'In Salah', 'wilayas'), -347: ('Quelle wilaya algérienne porte le numéro 54 ?', 'In Guezzam', 'wilayas'), -348: ('Quelle wilaya algérienne porte le numéro 55 ?', 'Touggourt', 'wilayas'), -349: ('Quelle wilaya algérienne porte le numéro 56 ?', 'Djanet', 'wilayas'), -350: ('Quelle wilaya algérienne porte le numéro 57 ?', "El M'Ghair", 'wilayas'), -351: ('Quelle wilaya algérienne porte le numéro 58 ?', 'El Meniaa', 'wilayas'), -462: ('Qui a réalisé « The Shawshank Redemption » (sortie américaine en 1994) ?', 'Frank Darabont', 'réalisateurs'), -463: ('Qui a réalisé « The Dark Knight » (sortie américaine en 2008) ?', 'Christopher Nolan', 'réalisateurs'), -464: ('Qui a réalisé « Pulp Fiction » (sortie américaine en 1994) ?', 'Quentin Tarantino', 'réalisateurs'), -465: ('Qui a réalisé « The Godfather » (sortie américaine en 1972) ?', 'Francis Ford Coppola', 'réalisateurs'), -466: ('Qui a réalisé « The Lord of the Rings: The Fellowship of the Ring » (sortie américaine en 2001) ?', 'Peter Jackson', 'réalisateurs'), -467: ('Qui a réalisé « Fight Club » (sortie américaine en 1999) ?', 'David Fincher', 'réalisateurs'), -468: ('Qui a réalisé « The Lord of the Rings: The Return of the King » (sortie américaine en 2003) ?', 'Peter Jackson', 'réalisateurs'), -469: ('Qui a réalisé « The Lord of the Rings: The Two Towers » (sortie américaine en 2002) ?', 'Peter Jackson', 'réalisateurs'), -470: ('Qui a réalisé « Forrest Gump » (sortie américaine en 1994) ?', 'Robert Zemeckis', 'réalisateurs'), -471: ('Qui a réalisé « American Beauty » (sortie américaine en 1999) ?', 'Sam Mendes', 'réalisateurs'), -472: ('Qui a réalisé « Gladiator » (sortie américaine en 2000) ?', 'Ridley Scott', 'réalisateurs'), -473: ('Qui a réalisé « Se7en » (sortie américaine en 1995) ?', 'David Fincher', 'réalisateurs'), -474: ("Qui a réalisé « Schindler's List » (sortie américaine en 1993) ?", 'Steven Spielberg', 'réalisateurs'), -475: ('Qui a réalisé « Memento » (sortie américaine en 2001) ?', 'Christopher Nolan', 'réalisateurs'), -476: ('Qui a réalisé « Batman Begins » (sortie américaine en 2005) ?', 'Christopher Nolan', 'réalisateurs'), -477: ('Qui a réalisé « Saving Private Ryan » (sortie américaine en 1998) ?', 'Steven Spielberg', 'réalisateurs'), -478: ('Qui a réalisé « The Usual Suspects » (sortie américaine en 1995) ?', 'Bryan Singer', 'réalisateurs'), -479: ('Qui a réalisé « The Departed » (sortie américaine en 2006) ?', 'Martin Scorsese', 'réalisateurs'), -480: ('Qui a réalisé « Avatar » (sortie américaine en 2009) ?', 'James Cameron', 'réalisateurs'), -481: ('Qui a réalisé « The Godfather: Part II » (sortie américaine en 1974) ?', 'Francis Ford Coppola', 'réalisateurs'), -482: ('Qui a réalisé « The Silence of the Lambs » (sortie américaine en 1991) ?', 'Jonathan Demme', 'réalisateurs'), -483: ('Qui a réalisé « Raiders of the Lost Ark » (sortie américaine en 1981) ?', 'Steven Spielberg', 'réalisateurs'), -484: ('Qui a réalisé « Titanic » (sortie américaine en 1997) ?', 'James Cameron', 'réalisateurs'), -485: ('Qui a réalisé « Braveheart » (sortie américaine en 1995) ?', 'Mel Gibson', 'réalisateurs'), -486: ('Qui a réalisé « The Sixth Sense » (sortie américaine en 1999) ?', 'M. Night Shyamalan', 'réalisateurs'), -487: ('Qui a réalisé « Terminator 2: Judgment Day » (sortie américaine en 1991) ?', 'James Cameron', 'réalisateurs'), -488: ('Qui a réalisé « Pirates of the Caribbean: The Curse of the Black Pearl » (sortie américaine en 2003) ?', 'Gore Verbinski', 'réalisateurs'), -489: ('Qui a réalisé « Kill Bill: Volume 1 » (sortie américaine en 2003) ?', 'Quentin Tarantino', 'réalisateurs'), -490: ('Qui a réalisé « Goodfellas » (sortie américaine en 1990) ?', 'Martin Scorsese', 'réalisateurs'), -491: ('Qui a réalisé « V for Vendetta » (sortie américaine en 2006) ?', 'James McTeigue', 'réalisateurs'), -492: ('Qui a réalisé « Eternal Sunshine of the Spotless Mind » (sortie américaine en 2004) ?', 'Michel Gondry', 'réalisateurs'), -493: ("Qui a réalisé « One Flew Over the Cuckoo's Nest » (sortie américaine en 1975) ?", 'Milos Forman', 'réalisateurs'), -494: ('Qui a réalisé « Reservoir Dogs » (sortie américaine en 1992) ?', 'Quentin Tarantino', 'réalisateurs'), -495: ('Qui a réalisé « Donnie Darko » (sortie américaine en 2001) ?', 'Richard Kelly', 'réalisateurs'), -496: ('Qui a réalisé « The Prestige » (sortie américaine en 2006) ?', 'Christopher Nolan', 'réalisateurs'), -497: ('Qui a réalisé « Back to the Future » (sortie américaine en 1985) ?', 'Robert Zemeckis', 'réalisateurs'), -498: ('Qui a réalisé « The Green Mile » (sortie américaine en 1999) ?', 'Frank Darabont', 'réalisateurs'), -499: ('Qui a réalisé « Transformers » (sortie américaine en 2007) ?', 'Michael Bay', 'réalisateurs'), -500: ('Qui a réalisé « Inception » (sortie américaine en 2010) ?', 'Christopher Nolan', 'réalisateurs'), -501: ('Qui a réalisé « Blade Runner » (sortie américaine en 1982) ?', 'Ridley Scott', 'réalisateurs'), -502: ('Qui a réalisé « Requiem for a Dream » (sortie américaine en 2000) ?', 'Darren Aronofsky', 'réalisateurs'), -503: ('Qui a réalisé « Kill Bill: Volume 2 » (sortie américaine en 2004) ?', 'Quentin Tarantino', 'réalisateurs'), -504: ('Qui a réalisé « WALL-E » (sortie américaine en 2008) ?', 'Andrew Stanton', 'réalisateurs'), -505: ('Qui a réalisé « Alien » (sortie américaine en 1979) ?', 'Ridley Scott', 'réalisateurs'), -506: ('Qui a réalisé « The Terminator » (sortie américaine en 1984) ?', 'James Cameron', 'réalisateurs'), -507: ('Qui a réalisé « Inglourious Basterds » (sortie américaine en 2009) ?', 'Quentin Tarantino', 'réalisateurs'), -508: ('Qui a réalisé « The Shining » (sortie américaine en 1980) ?', 'Stanley Kubrick', 'réalisateurs'), -509: ('Qui a réalisé « Slumdog Millionaire » (sortie américaine en 2008) ?', 'Danny Boyle', 'réalisateurs'), -510: ('Qui a réalisé « Iron Man » (sortie américaine en 2008) ?', 'Jon Favreau', 'réalisateurs'), -511: ('Qui a réalisé « Snatch » (sortie américaine en 2000) ?', 'Guy Ritchie', 'réalisateurs'), -512: ('Qui a réalisé « Apocalypse Now » (sortie américaine en 1979) ?', 'Francis Ford Coppola', 'réalisateurs'), -513: ('Qui a réalisé « Casino Royale » (sortie américaine en 1967) ?', 'John Huston', 'réalisateurs'), -514: ('Qui a réalisé « Casino Royale » (sortie américaine en 2006) ?', 'Martin Campbell', 'réalisateurs'), -515: ('Qui a réalisé « Indiana Jones and the Last Crusade » (sortie américaine en 1989) ?', 'Steven Spielberg', 'réalisateurs'), -516: ('Qui a réalisé « Twelve Monkeys » (sortie américaine en 1995) ?', 'Terry Gilliam', 'réalisateurs'), -517: ('Qui a réalisé « Casablanca » (sortie américaine en 1941) ?', 'Michael Curtiz', 'réalisateurs'), -518: ('Qui a réalisé « Spider-Man » (sortie américaine en 2002) ?', 'Sam Raimi', 'réalisateurs'), -519: ('Qui a réalisé « Cidade de Deus » (sortie américaine en 2003) ?', 'Katia Lund', 'réalisateurs'), -520: ('Qui a réalisé « L.A. Confidential » (sortie américaine en 1997) ?', 'Curtis Hanson', 'réalisateurs'), -521: ('Qui a réalisé « Finding Nemo » (sortie américaine en 2003) ?', 'Andrew Stanton', 'réalisateurs'), -522: ('Qui a réalisé « Shrek » (sortie américaine en 2001) ?', 'Andrew Adamson', 'réalisateurs'), -523: ('Qui a réalisé « 2001: A Space Odyssey » (sortie américaine en 1968) ?', 'Stanley Kubrick', 'réalisateurs'), -524: ('Qui a réalisé « The Incredibles » (sortie américaine en 2004) ?', 'Brad Bird', 'réalisateurs'), -525: ('Qui a réalisé « Children of Men » (sortie américaine en 2006) ?', 'Alfonso Cuaron', 'réalisateurs'), -526: ('Qui a réalisé « The Truman Show » (sortie américaine en 1998) ?', 'Peter Weir', 'réalisateurs'), -527: ('Qui a réalisé « Taxi Driver » (sortie américaine en 1976) ?', 'Martin Scorsese', 'réalisateurs'), -528: ('Qui a réalisé « El Laberinto del Fauno » (sortie américaine en 2006) ?', 'Guillermo Del Toro', 'réalisateurs'), -529: ('Qui a réalisé « I am Legend » (sortie américaine en 2007) ?', 'Francis Lawrence', 'réalisateurs'), -530: ('Qui a réalisé « Scarface » (sortie américaine en 1983) ?', 'Brian De Palma', 'réalisateurs'), -531: ('Qui a réalisé « District 9 » (sortie américaine en 2009) ?', 'Neill Blomkamp', 'réalisateurs'), -532: ('Qui a réalisé « Jurassic Park » (sortie américaine en 1993) ?', 'Steven Spielberg', 'réalisateurs'), -533: ('Qui a réalisé « Jurassic Park 3 » (sortie américaine en 2001) ?', 'Joe Johnston', 'réalisateurs'), -534: ('Qui a réalisé « Toy Story » (sortie américaine en 1995) ?', 'John Lasseter', 'réalisateurs'), -535: ('Qui a réalisé « Trainspotting » (sortie américaine en 1996) ?', 'Danny Boyle', 'réalisateurs'), -536: ("Qui a réalisé « Pirates of the Caribbean: Dead Man's Chest » (sortie américaine en 2006) ?", 'Gore Verbinski', 'réalisateurs'), -537: ('Qui a réalisé « Good Will Hunting » (sortie américaine en 1987) ?', 'Gus Van Sant', 'réalisateurs'), -538: ('Qui a réalisé « Juno » (sortie américaine en 2007) ?', 'Jason Reitman', 'réalisateurs'), -539: ('Qui a réalisé « Independence Day » (sortie américaine en 1996) ?', 'Roland Emmerich', 'réalisateurs'), -540: ('Qui a réalisé « The Bourne Ultimatum » (sortie américaine en 2007) ?', 'Paul Greengrass', 'réalisateurs'), -541: ('Qui a réalisé « Spider-Man 2 » (sortie américaine en 2004) ?', 'Sam Raimi', 'réalisateurs'), -542: ('Qui a réalisé « Spider-Man 3 » (sortie américaine en 2007) ?', 'Sam Raimi', 'réalisateurs'), -543: ('Qui a réalisé « Million Dollar Baby » (sortie américaine en 2004) ?', 'Clint Eastwood', 'réalisateurs'), -544: ('Qui a réalisé « Big Fish » (sortie américaine en 2003) ?', 'Tim Burton', 'réalisateurs'), -545: ("Qui a réalisé « Ocean's Eleven » (sortie américaine en 2001) ?", 'Steven Soderbergh', 'réalisateurs'), -546: ('Qui a réalisé « Jaws » (sortie américaine en 1975) ?', 'Steven Spielberg', 'réalisateurs'), -547: ('Qui a réalisé « The Curious Case of Benjamin Button » (sortie américaine en 2008) ?', 'David Fincher', 'réalisateurs'), -548: ('Qui a réalisé « Cloverfield » (sortie américaine en 2008) ?', 'Matt Reeves', 'réalisateurs'), -549: ('Qui a réalisé « Minority Report » (sortie américaine en 2002) ?', 'Steven Spielberg', 'réalisateurs'), -550: ('Qui a réalisé « Indiana Jones and the Kingdom of the Crystal Skull » (sortie américaine en 2008) ?', 'Steven Spielberg', 'réalisateurs'), -551: ('Qui a réalisé « Groundhog Day » (sortie américaine en 1993) ?', 'Harold Ramis', 'réalisateurs'), -552: ('Qui a réalisé « Shaun of the Dead » (sortie américaine en 2004) ?', 'Edgar Wright', 'réalisateurs'), -553: ('Qui a réalisé « The Pianist » (sortie américaine en 2002) ?', 'Roman Polanski', 'réalisateurs'), -554: ('Qui a réalisé « Superbad » (sortie américaine en 2007) ?', 'Greg Mottola', 'réalisateurs'), -555: ('Qui a réalisé « Star Trek » (sortie américaine en 2009) ?', 'J.J. Abrams', 'réalisateurs'), -556: ("Qui a réalisé « Pirates of the Caribbean: At World's End » (sortie américaine en 2007) ?", 'Gore Verbinski', 'réalisateurs'), -557: ('Qui a réalisé « King Kong » (sortie américaine en 1976) ?', 'John Guillermin', 'réalisateurs'), -558: ('Qui a réalisé « King Kong » (sortie américaine en 2005) ?', 'Peter Jackson', 'réalisateurs'), -559: ('Qui a réalisé « Watchmen » (sortie américaine en 2009) ?', 'Zack Snyder', 'réalisateurs'), -560: ("Qui a réalisé « Harry Potter and the Sorcerer's Stone » (sortie américaine en 2001) ?", 'Chris Columbus', 'réalisateurs'), -561: ('Qui a réalisé « Ratatouille » (sortie américaine en 2007) ?', 'Brad Bird', 'réalisateurs'), -562: ('Qui a réalisé « The Fifth Element » (sortie américaine en 1997) ?', 'Luc Besson', 'réalisateurs'), -563: ('Qui a réalisé « Lost in Translation » (sortie américaine en 2003) ?', 'Sofia Coppola', 'réalisateurs'), -564: ('Qui a réalisé « Live Free or Die Hard » (sortie américaine en 2007) ?', 'Len Wiseman', 'réalisateurs'), -565: ('Qui a réalisé « Hot Fuzz » (sortie américaine en 2007) ?', 'Edgar Wright', 'réalisateurs'), -566: ('Qui a réalisé « Troy » (sortie américaine en 2004) ?', 'Wolfgang Petersen', 'réalisateurs'), -567: ('Qui a réalisé « The Hangover » (sortie américaine en 2009) ?', 'Todd Phillips', 'réalisateurs'), -568: ('Qui a réalisé « A Beautiful Mind » (sortie américaine en 2001) ?', 'Ron Howard', 'réalisateurs'), -569: ('Qui a réalisé « The Princess Bride » (sortie américaine en 1987) ?', 'Rob Reiner', 'réalisateurs'), -570: ('Qui a réalisé « The Bourne Identity » (sortie américaine en 2002) ?', 'Doug Liman', 'réalisateurs'), -571: ('Qui a réalisé « Magnolia » (sortie américaine en 1999) ?', 'Paul Thomas Anderson', 'réalisateurs'), -572: ('Qui a réalisé « X-Men » (sortie américaine en 2000) ?', 'Bryan Singer', 'réalisateurs'), -573: ('Qui a réalisé « Harry Potter and the Chamber of Secrets » (sortie américaine en 2002) ?', 'Chris Columbus', 'réalisateurs'), -574: ('Qui a réalisé « Men in Black » (sortie américaine en 1997) ?', 'Barry Sonnenfeld', 'réalisateurs'), -575: ('Qui a réalisé « Mystic River » (sortie américaine en 2003) ?', 'Clint Eastwood', 'réalisateurs'), -576: ('Qui a réalisé « Toy Story 2 » (sortie américaine en 1999) ?', 'John Lasseter', 'réalisateurs'), -577: ('Qui a réalisé « 12 Angry Men » (sortie américaine en 1957) ?', 'Sidney Lumet', 'réalisateurs'), -578: ('Qui a réalisé « Blood Diamond » (sortie américaine en 2006) ?', 'Edward Zwick', 'réalisateurs'), -579: ('Qui a réalisé « The Simpsons Movie » (sortie américaine en 2007) ?', 'David Silverman', 'réalisateurs'), -580: ('Qui a réalisé « The Da Vinci Code » (sortie américaine en 2006) ?', 'Ron Howard', 'réalisateurs'), -581: ('Qui a réalisé « Brokeback Mountain » (sortie américaine en 2005) ?', 'Ang Lee', 'réalisateurs'), -582: ('Qui a réalisé « American Gangster » (sortie américaine en 2007) ?', 'Ridley Scott', 'réalisateurs'), -583: ('Qui a réalisé « Being John Malkovich » (sortie américaine en 1999) ?', 'Spike Jonze', 'réalisateurs'), -584: ('Qui a réalisé « Gangs of New York » (sortie américaine en 2002) ?', 'Martin Scorsese', 'réalisateurs'), -585: ('Qui a réalisé « X2 » (sortie américaine en 2003) ?', 'Bryan Singer', 'réalisateurs'), -586: ('Qui a réalisé « Harry Potter and the Goblet of Fire » (sortie américaine en 2005) ?', 'Mike Newell', 'réalisateurs'), -587: ('Qui a réalisé « Signs » (sortie américaine en 2002) ?', 'M. Night Shyamalan', 'réalisateurs'), -588: ('Qui a réalisé « Batman » (sortie américaine en 1989) ?', 'Tim Burton', 'réalisateurs'), -589: ('Qui a réalisé « Knocked Up » (sortie américaine en 2007) ?', 'Judd Apatow', 'réalisateurs'), -590: ('Qui a réalisé « Indiana Jones and the Temple of Doom » (sortie américaine en 1984) ?', 'Steven Spielberg', 'réalisateurs'), -591: ('Qui a réalisé « Up » (sortie américaine en 2009) ?', 'Pete Docter', 'réalisateurs'), -592: ('Qui a réalisé « X-Men: The Last Stand » (sortie américaine en 2006) ?', 'Brett Ratner', 'réalisateurs'), -593: ('Qui a réalisé « Harry Potter and the Prisoner of Azkaban » (sortie américaine en 2004) ?', 'Alfonso Cuaron', 'réalisateurs'), -594: ('Qui a réalisé « Platoon » (sortie américaine en 1986) ?', 'Oliver Stone', 'réalisateurs'), -595: ('Qui a réalisé « Casino » (sortie américaine en 1995) ?', 'Martin Scorsese', 'réalisateurs'), -596: ('Qui a réalisé « The Rock » (sortie américaine en 1996) ?', 'Michael Bay', 'réalisateurs'), -597: ('Qui a réalisé « Terminator 3: Rise of the Machines » (sortie américaine en 2003) ?', 'Jonathan Mostow', 'réalisateurs'), -598: ('Qui a réalisé « Sleepy Hollow » (sortie américaine en 1999) ?', 'Tim Burton', 'réalisateurs'), -599: ('Qui a réalisé « Serenity » (sortie américaine en 2005) ?', 'Joss Whedon', 'réalisateurs'), -600: ('Qui a réalisé « American Pie » (sortie américaine en 1999) ?', 'Paul Weitz', 'réalisateurs'), -601: ('Qui a réalisé « Rain Man » (sortie américaine en 1988) ?', 'Barry Levinson', 'réalisateurs'), -602: ('Qui a réalisé « The Last Samurai » (sortie américaine en 2003) ?', 'Edward Zwick', 'réalisateurs'), -603: ('Qui a réalisé « Shutter Island » (sortie américaine en 2010) ?', 'Martin Scorsese', 'réalisateurs'), -604: ('Qui a réalisé « Collateral » (sortie américaine en 2004) ?', 'Michael Mann', 'réalisateurs'), -605: ('Qui a réalisé « ET: The Extra-Terrestrial » (sortie américaine en 1982) ?', 'Steven Spielberg', 'réalisateurs'), -606: ('Qui a réalisé « Tropic Thunder » (sortie américaine en 2008) ?', 'Ben Stiller', 'réalisateurs'), -607: ('Qui a réalisé « The Bourne Supremacy » (sortie américaine en 2004) ?', 'Paul Greengrass', 'réalisateurs'), -608: ('Qui a réalisé « Harry Potter and the Order of the Phoenix » (sortie américaine en 2007) ?', 'David Yates', 'réalisateurs'), -609: ('Qui a réalisé « 28 Days Later... » (sortie américaine en 2003) ?', 'Danny Boyle', 'réalisateurs'), -610: ('Qui a réalisé « The Exorcist » (sortie américaine en 1973) ?', 'William Friedkin', 'réalisateurs'), -611: ('Qui a réalisé « Mulholland Drive » (sortie américaine en 2001) ?', 'David Lynch', 'réalisateurs'), -612: ('Qui a réalisé « Cast Away » (sortie américaine en 2000) ?', 'Robert Zemeckis', 'réalisateurs'), -613: ('Qui a réalisé « Superman Returns » (sortie américaine en 2006) ?', 'Bryan Singer', 'réalisateurs'), -614: ('Qui a réalisé « Edward Scissorhands » (sortie américaine en 1990) ?', 'Tim Burton', 'réalisateurs'), -615: ('Qui a réalisé « Charlie and the Chocolate Factory » (sortie américaine en 2005) ?', 'Tim Burton', 'réalisateurs'), -616: ('Qui a réalisé « Face/Off » (sortie américaine en 1997) ?', 'John Woo', 'réalisateurs'), -617: ("Qui a réalisé « It's a Wonderful Life » (sortie américaine en 1945) ?", 'Frank Capra', 'réalisateurs'), -618: ('Qui a réalisé « Hancock » (sortie américaine en 2008) ?', 'Peter Berg', 'réalisateurs'), -619: ('Qui a réalisé « Dogma » (sortie américaine en 1999) ?', 'Kevin Smith', 'réalisateurs'), -620: ('Qui a réalisé « Into the Wild » (sortie américaine en 2007) ?', 'Sean Penn', 'réalisateurs'), -621: ('Qui a réalisé « American Psycho » (sortie américaine en 2000) ?', 'Mary Harron', 'réalisateurs'), -622: ('Qui a réalisé « Black Hawk Down » (sortie américaine en 2001) ?', 'Ridley Scott', 'réalisateurs'), -623: ('Qui a réalisé « 3:10 to Yuma » (sortie américaine en 2007) ?', 'James Mangold', 'réalisateurs'), -624: ('Qui a réalisé « Unbreakable » (sortie américaine en 2000) ?', 'M. Night Shyamalan', 'réalisateurs'), -625: ('Qui a réalisé « Amadeus » (sortie américaine en 1984) ?', 'Milos Forman', 'réalisateurs'), -626: ('Qui a réalisé « The Fugitive » (sortie américaine en 1993) ?', 'Andrew Davis', 'réalisateurs'), -627: ('Qui interprète « Bridge Over Troubled Water » dans le top annuel américain de 1970 ?', 'Simon & Garfunkel', 'musique'), -628: ('Qui interprète « (They Long to Be) Close to You » dans le top annuel américain de 1970 ?', 'The Carpenters', 'musique'), -629: ('Qui interprète « American Woman » dans le top annuel américain de 1970 ?', 'The Guess Who', 'musique'), -630: ("Qui interprète « Raindrops Keep Fallin' on My Head » dans le top annuel américain de 1970 ?", 'B.J. Thomas', 'musique'), -631: ('Qui interprète « War » dans le top annuel américain de 1970 ?', 'Edwin Starr', 'musique'), -632: ("Qui interprète « Ain't No Mountain High Enough » dans le top annuel américain de 1970 ?", 'Diana Ross', 'musique'), -633: ("Qui interprète « I'll Be There » dans le top annuel américain de 1970 ?", 'The Jackson 5', 'musique'), -634: ('Qui interprète « Get Ready » dans le top annuel américain de 1970 ?', 'Rare Earth', 'musique'), -635: ('Qui interprète « Let It Be » dans le top annuel américain de 1970 ?', 'The Beatles', 'musique'), -636: ('Qui interprète « Band of Gold » dans le top annuel américain de 1970 ?', 'Freda Payne', 'musique'), -637: ('Qui interprète « Mama Told Me (Not to Come) » dans le top annuel américain de 1970 ?', 'Three Dog Night', 'musique'), -638: ('Qui interprète « Everything Is Beautiful » dans le top annuel américain de 1970 ?', 'Ray Stevens', 'musique'), -639: ('Qui interprète « Make It with You » dans le top annuel américain de 1970 ?', 'Bread', 'musique'), -640: ("Qui interprète « Hitchin' a Ride » dans le top annuel américain de 1970 ?", 'Vanity Fare', 'musique'), -641: ('Qui interprète « ABC » dans le top annuel américain de 1970 ?', 'The Jackson 5', 'musique'), -642: ("Qui interprète « Cracklin' Rosie » dans le top annuel américain de 1970 ?", 'Neil Diamond', 'musique'), -643: ('Qui interprète « Candida » dans le top annuel américain de 1970 ?', 'Dawn', 'musique'), -644: ('Qui interprète « Thank You (Falettinme Be Mice Elf Agin) » dans le top annuel américain de 1970 ?', 'Sly & the Family Stone', 'musique'), -645: ('Qui interprète « Spill the Wine » dans le top annuel américain de 1970 ?', 'Eric Burdon & War', 'musique'), -646: ('Qui interprète « Love Will Keep Us Together » dans le top annuel américain de 1975 ?', 'Captain & Tennille', 'musique'), -647: ('Qui interprète « Rhinestone Cowboy » dans le top annuel américain de 1975 ?', 'Glen Campbell', 'musique'), -648: ('Qui interprète « Philadelphia Freedom » dans le top annuel américain de 1975 ?', 'Elton John', 'musique'), -649: ('Qui interprète « Before the Next Teardrop Falls » dans le top annuel américain de 1975 ?', 'Freddy Fender', 'musique'), -650: ('Qui interprète « My Eyes Adored You » dans le top annuel américain de 1975 ?', 'Frankie Valli', 'musique'), -651: ('Qui interprète « Some Kind of Wonderful » dans le top annuel américain de 1975 ?', 'Grand Funk Railroad', 'musique'), -652: ('Qui interprète « Shining Star » dans le top annuel américain de 1975 ?', 'Earth, Wind & Fire', 'musique'), -653: ('Qui interprète « Fame » dans le top annuel américain de 1975 ?', 'David Bowie', 'musique'), -654: ('Qui interprète « Laughter in the Rain » dans le top annuel américain de 1975 ?', 'Neil Sedaka', 'musique'), -655: ('Qui interprète « One of These Nights » dans le top annuel américain de 1975 ?', 'Eagles', 'musique'), -656: ("Qui interprète « Thank God I'm a Country Boy » dans le top annuel américain de 1975 ?", 'John Denver', 'musique'), -657: ("Qui interprète « Jive Talkin' » dans le top annuel américain de 1975 ?", 'Bee Gees', 'musique'), -658: ('Qui interprète « Best of My Love » dans le top annuel américain de 1975 ?', 'Eagles', 'musique'), -659: ("Qui interprète « Lovin' You » dans le top annuel américain de 1975 ?", 'Minnie Riperton', 'musique'), -660: ('Qui interprète « Kung Fu Fighting » dans le top annuel américain de 1975 ?', 'Carl Douglas', 'musique'), -661: ('Qui interprète « Black Water » dans le top annuel américain de 1975 ?', 'The Doobie Brothers', 'musique'), -662: ('Qui interprète « The Ballroom Blitz » dans le top annuel américain de 1975 ?', 'Sweet', 'musique'), -663: ("Qui interprète « (Hey Won't You Play) Another Somebody Done Somebody Wrong Song » dans le top annuel américain de 1975 ?", 'B.J. Thomas', 'musique'), -664: ("Qui interprète « He Don't Love You (Like I Love You) » dans le top annuel américain de 1975 ?", 'Tony Orlando and Dawn', 'musique'), -665: ('Qui interprète « At Seventeen » dans le top annuel américain de 1975 ?', 'Janis Ian', 'musique'), -666: ('Qui interprète « Call Me » dans le top annuel américain de 1980 ?', 'Blondie', 'musique'), -667: ('Qui interprète « Another Brick in the Wall, Part II » dans le top annuel américain de 1980 ?', 'Pink Floyd', 'musique'), -668: ('Qui interprète « Magic » dans le top annuel américain de 1980 ?', 'Olivia Newton-John', 'musique'), -669: ('Qui interprète « Rock with You » dans le top annuel américain de 1980 ?', 'Michael Jackson', 'musique'), -670: ('Qui interprète « Do That to Me One More Time » dans le top annuel américain de 1980 ?', 'Captain & Tennille', 'musique'), -671: ('Qui interprète « Crazy Little Thing Called Love » dans le top annuel américain de 1980 ?', 'Queen', 'musique'), -672: ('Qui interprète « Coming Up » dans le top annuel américain de 1980 ?', 'Paul McCartney', 'musique'), -673: ('Qui interprète « Funkytown » dans le top annuel américain de 1980 ?', 'Lipps Inc.', 'musique'), -674: ("Qui interprète « It's Still Rock and Roll to Me » dans le top annuel américain de 1980 ?", 'Billy Joel', 'musique'), -675: ('Qui interprète « The Rose » dans le top annuel américain de 1980 ?', 'Bette Midler', 'musique'), -676: ('Qui interprète « Escape (The Piña Colada Song) » dans le top annuel américain de 1980 ?', 'Rupert Holmes', 'musique'), -677: ('Qui interprète « Cars » dans le top annuel américain de 1980 ?', 'Gary Numan', 'musique'), -678: ('Qui interprète « Cruisin » dans le top annuel américain de 1980 ?', 'Smokey Robinson', 'musique'), -679: ('Qui interprète « Lost in Love » dans le top annuel américain de 1980 ?', 'Air Supply', 'musique'), -680: ('Qui interprète « Little Jeannie » dans le top annuel américain de 1980 ?', 'Elton John', 'musique'), -681: ('Qui interprète « Ride Like the Wind » dans le top annuel américain de 1980 ?', 'Christopher Cross', 'musique'), -682: ('Qui interprète « Upside Down » dans le top annuel américain de 1980 ?', 'Diana Ross', 'musique'), -683: ("Qui interprète « Please Don't Go » dans le top annuel américain de 1980 ?", 'KC and the Sunshine Band', 'musique'), -684: ('Qui interprète « Babe » dans le top annuel américain de 1980 ?', 'Styx', 'musique'), -685: ('Qui interprète « Careless Whisper » dans le top annuel américain de 1985 ?', 'George Michael', 'musique'), -686: ('Qui interprète « Like a Virgin » dans le top annuel américain de 1985 ?', 'Madonna', 'musique'), -687: ('Qui interprète « Wake Me Up Before You Go-Go » dans le top annuel américain de 1985 ?', 'Wham!', 'musique'), -688: ('Qui interprète « I Want to Know What Love Is » dans le top annuel américain de 1985 ?', 'Foreigner', 'musique'), -689: ('Qui interprète « I Feel for You » dans le top annuel américain de 1985 ?', 'Chaka Khan', 'musique'), -690: ('Qui interprète « Out of Touch » dans le top annuel américain de 1985 ?', 'Daryl Hall & John Oates', 'musique'), -691: ('Qui interprète « Everybody Wants to Rule the World » dans le top annuel américain de 1985 ?', 'Tears for Fears', 'musique'), -692: ('Qui interprète « Money for Nothing » dans le top annuel américain de 1985 ?', 'Dire Straits', 'musique'), -693: ('Qui interprète « Crazy for You » dans le top annuel américain de 1985 ?', 'Madonna', 'musique'), -694: ('Qui interprète « Take On Me » dans le top annuel américain de 1985 ?', 'a-ha', 'musique'), -695: ('Qui interprète « Everytime You Go Away » dans le top annuel américain de 1985 ?', 'Paul Young', 'musique'), -696: ('Qui interprète « Easy Lover » dans le top annuel américain de 1985 ?', 'Philip Bailey and Phil Collins', 'musique'), -697: ("Qui interprète « Can't Fight This Feeling » dans le top annuel américain de 1985 ?", 'REO Speedwagon', 'musique'), -698: ('Qui interprète « We Built This City » dans le top annuel américain de 1985 ?', 'Starship', 'musique'), -699: ('Qui interprète « The Power of Love » dans le top annuel américain de 1985 ?', 'Huey Lewis and the News', 'musique'), -700: ("Qui interprète « Don't You (Forget About Me) » dans le top annuel américain de 1985 ?", 'Simple Minds', 'musique'), -701: ('Qui interprète « Cherish » dans le top annuel américain de 1985 ?', 'Kool & the Gang', 'musique'), -702: ("Qui interprète « St. Elmo's Fire (Man in Motion) » dans le top annuel américain de 1985 ?", 'John Parr', 'musique'), -703: ('Qui interprète « The Heat Is On » dans le top annuel américain de 1985 ?', 'Glenn Frey', 'musique'), -704: ('Qui interprète « We Are the World » dans le top annuel américain de 1985 ?', 'USA for Africa', 'musique'), -705: ('Qui interprète « Hold On » dans le top annuel américain de 1990 ?', 'En Vogue', 'musique'), -706: ('Qui interprète « It Must Have Been Love » dans le top annuel américain de 1990 ?', 'Roxette', 'musique'), -707: ('Qui interprète « Nothing Compares 2 U » dans le top annuel américain de 1990 ?', "Sinéad O'Connor", 'musique'), -708: ('Qui interprète « Poison » dans le top annuel américain de 1990 ?', 'Bell Biv DeVoe', 'musique'), -709: ('Qui interprète « Vogue » dans le top annuel américain de 1990 ?', 'Madonna', 'musique'), -710: ('Qui interprète « Vision of Love » dans le top annuel américain de 1990 ?', 'Mariah Carey', 'musique'), -711: ('Qui interprète « Another Day in Paradise » dans le top annuel américain de 1990 ?', 'Phil Collins', 'musique'), -712: ('Qui interprète « Cradle of Love » dans le top annuel américain de 1990 ?', 'Billy Idol', 'musique'), -713: ('Qui interprète « Blaze of Glory » dans le top annuel américain de 1990 ?', 'Jon Bon Jovi', 'musique'), -714: ('Qui interprète « Do Me! » dans le top annuel américain de 1990 ?', 'Bell Biv DeVoe', 'musique'), -715: ('Qui interprète « How Am I Supposed to Live Without You » dans le top annuel américain de 1990 ?', 'Michael Bolton', 'musique'), -716: ('Qui interprète « Pump Up the Jam » dans le top annuel américain de 1990 ?', 'Technotronic', 'musique'), -717: ('Qui interprète « Opposites Attract » dans le top annuel américain de 1990 ?', 'Paula Abdul', 'musique'), -718: ('Qui interprète « Escapade » dans le top annuel américain de 1990 ?', 'Janet Jackson', 'musique'), -719: ('Qui interprète « All I Wanna Do Is Make Love to You » dans le top annuel américain de 1990 ?', 'Heart', 'musique'), -720: ('Qui interprète « Close to You » dans le top annuel américain de 1990 ?', 'Maxi Priest', 'musique'), -721: ('Qui interprète « Black Velvet » dans le top annuel américain de 1990 ?', 'Alannah Myles', 'musique'), -722: ('Qui interprète « Release Me » dans le top annuel américain de 1990 ?', 'Wilson Phillips', 'musique'), -723: ('Qui interprète « Waterfalls » dans le top annuel américain de 1995 ?', 'TLC', 'musique'), -724: ('Qui interprète « Kiss from a Rose » dans le top annuel américain de 1995 ?', 'Seal', 'musique'), -725: ('Qui interprète « On Bended Knee » dans le top annuel américain de 1995 ?', 'Boyz II Men', 'musique'), -726: ('Qui interprète « Another Night » dans le top annuel américain de 1995 ?', 'Real McCoy', 'musique'), -727: ('Qui interprète « Fantasy » dans le top annuel américain de 1995 ?', 'Mariah Carey', 'musique'), -728: ('Qui interprète « Take a Bow » dans le top annuel américain de 1995 ?', 'Madonna', 'musique'), -729: ("Qui interprète « Don't Take It Personal (Just One of Dem Days) » dans le top annuel américain de 1995 ?", 'Monica', 'musique'), -730: ('Qui interprète « This Is How We Do It » dans le top annuel américain de 1995 ?', 'Montell Jordan', 'musique'), -731: ('Qui interprète « I Know » dans le top annuel américain de 1995 ?', 'Dionne Farris', 'musique'), -732: ('Qui interprète « Water Runs Dry » dans le top annuel américain de 1995 ?', 'Boyz II Men', 'musique'), -733: ('Qui interprète « Freak Like Me » dans le top annuel américain de 1995 ?', 'Adina Howard', 'musique'), -734: ('Qui interprète « Run-Around » dans le top annuel américain de 1995 ?', 'Blues Traveler', 'musique'), -735: ('Qui interprète « I Can Love You Like That » dans le top annuel américain de 1995 ?', 'All-4-One', 'musique'), -736: ('Qui interprète « Have You Ever Really Loved a Woman? » dans le top annuel américain de 1995 ?', 'Bryan Adams', 'musique'), -737: ('Qui interprète « Always » dans le top annuel américain de 1995 ?', 'Bon Jovi', 'musique'), -738: ('Qui interprète « Total Eclipse of the Heart » dans le top annuel américain de 1995 ?', 'Nicki French', 'musique'), -739: ('Qui interprète « You Gotta Be » dans le top annuel américain de 1995 ?', "Des'ree", 'musique'), -740: ('Qui interprète « Breathe » dans le top annuel américain de 2000 ?', 'Faith Hill', 'musique'), -741: ('Qui interprète « I Wanna Know » dans le top annuel américain de 2000 ?', 'Joe', 'musique'), -742: ('Qui interprète « Everything You Want » dans le top annuel américain de 2000 ?', 'Vertical Horizon', 'musique'), -743: ('Qui interprète « Say My Name » dans le top annuel américain de 2000 ?', "Destiny's Child", 'musique'), -744: ('Qui interprète « I Knew I Loved You » dans le top annuel américain de 2000 ?', 'Savage Garden', 'musique'), -745: ('Qui interprète « Amazed » dans le top annuel américain de 2000 ?', 'Lonestar', 'musique'), -746: ('Qui interprète « Bent » dans le top annuel américain de 2000 ?', 'Matchbox Twenty', 'musique'), -747: ("Qui interprète « He Wasn't Man Enough » dans le top annuel américain de 2000 ?", 'Toni Braxton', 'musique'), -748: ('Qui interprète « Higher » dans le top annuel américain de 2000 ?', 'Creed', 'musique'), -749: ('Qui interprète « Try Again » dans le top annuel américain de 2000 ?', 'Aaliyah', 'musique'), -750: ("Qui interprète « Jumpin', Jumpin' » dans le top annuel américain de 2000 ?", "Destiny's Child", 'musique'), -751: ('Qui interprète « Thong Song » dans le top annuel américain de 2000 ?', 'Sisqó', 'musique'), -752: ('Qui interprète « Kryptonite » dans le top annuel américain de 2000 ?', '3 Doors Down', 'musique'), -753: ('Qui interprète « There You Go » dans le top annuel américain de 2000 ?', 'Pink', 'musique'), -754: ('Qui interprète « Music » dans le top annuel américain de 2000 ?', 'Madonna', 'musique'), -755: ("Qui interprète « Doesn't Really Matter » dans le top annuel américain de 2000 ?", 'Janet', 'musique'), -756: ('Qui interprète « What a Girl Wants » dans le top annuel américain de 2000 ?', 'Christina Aguilera', 'musique'), -757: ('Qui interprète « Back at One » dans le top annuel américain de 2000 ?', 'Brian McKnight', 'musique'), -758: ('Qui interprète « We Belong Together » dans le top annuel américain de 2005 ?', 'Mariah Carey', 'musique'), -759: ('Qui interprète « Hollaback Girl » dans le top annuel américain de 2005 ?', 'Gwen Stefani', 'musique'), -760: ('Qui interprète « Let Me Love You » dans le top annuel américain de 2005 ?', 'Mario', 'musique'), -761: ('Qui interprète « Since U Been Gone » dans le top annuel américain de 2005 ?', 'Kelly Clarkson', 'musique'), -762: ('Qui interprète « Boulevard of Broken Dreams » dans le top annuel américain de 2005 ?', 'Green Day', 'musique'), -763: ('Qui interprète « Behind These Hazel Eyes » dans le top annuel américain de 2005 ?', 'Kelly Clarkson', 'musique'), -764: ('Qui interprète « Disco Inferno » dans le top annuel américain de 2005 ?', '50 Cent', 'musique'), -765: ('Qui interprète « You and Me » dans le top annuel américain de 2005 ?', 'Lifehouse', 'musique'), -766: ("Qui interprète « Don't Phunk with My Heart » dans le top annuel américain de 2005 ?", 'The Black Eyed Peas', 'musique'), -767: ('Qui interprète « Shake It Off » dans le top annuel américain de 2005 ?', 'Mariah Carey', 'musique'), -768: ('Qui interprète « Mr. Brightside » dans le top annuel américain de 2005 ?', 'The Killers', 'musique'), -769: ('Qui interprète « Just a Lil Bit » dans le top annuel américain de 2005 ?', '50 Cent', 'musique'), -770: ('Qui interprète « Pon de Replay » dans le top annuel américain de 2005 ?', 'Rihanna', 'musique'), -771: ('Qui interprète « Beverly Hills » dans le top annuel américain de 2005 ?', 'Weezer', 'musique'), -772: ('Qui interprète « Tik Tok » dans le top annuel américain de 2010 ?', 'Kesha', 'musique'), -773: ('Qui interprète « Need You Now » dans le top annuel américain de 2010 ?', 'Lady Antebellum', 'musique'), -774: ('Qui interprète « Hey, Soul Sister » dans le top annuel américain de 2010 ?', 'Train', 'musique'), -775: ('Qui interprète « Bad Romance » dans le top annuel américain de 2010 ?', 'Lady Gaga', 'musique'), -776: ('Qui interprète « Dynamite » dans le top annuel américain de 2010 ?', 'Taio Cruz', 'musique'), -777: ('Qui interprète « In My Head » dans le top annuel américain de 2010 ?', 'Jason Derulo', 'musique'), -778: ('Qui interprète « Rude Boy » dans le top annuel américain de 2010 ?', 'Rihanna', 'musique'), -779: ('Qui interprète « Teenage Dream » dans le top annuel américain de 2010 ?', 'Katy Perry', 'musique'), -780: ('Qui interprète « Just the Way You Are » dans le top annuel américain de 2010 ?', 'Bruno Mars', 'musique'), -781: ('Qui interprète « Cooler Than Me » dans le top annuel américain de 2010 ?', 'Mike Posner', 'musique'), -782: ('Qui interprète « Imma Be » dans le top annuel américain de 2010 ?', 'The Black Eyed Peas', 'musique'), -783: ('Qui interprète « Thinking Out Loud » dans le top annuel américain de 2015 ?', 'Ed Sheeran', 'musique'), -784: ('Qui interprète « Trap Queen » dans le top annuel américain de 2015 ?', 'Fetty Wap', 'musique'), -785: ('Qui interprète « Sugar » dans le top annuel américain de 2015 ?', 'Maroon 5', 'musique'), -786: ('Qui interprète « Shut Up and Dance » dans le top annuel américain de 2015 ?', 'Walk the Moon', 'musique'), -787: ('Qui interprète « Blank Space » dans le top annuel américain de 2015 ?', 'Taylor Swift', 'musique'), -788: ('Qui interprète « Watch Me » dans le top annuel américain de 2015 ?', 'Silentó', 'musique'), -789: ('Qui interprète « Earned It » dans le top annuel américain de 2015 ?', 'The Weeknd', 'musique'), -790: ('Qui interprète « Cheerleader (Felix Jaehn Remix) » dans le top annuel américain de 2015 ?', 'OMI', 'musique'), -791: ("Qui interprète « Can't Feel My Face » dans le top annuel américain de 2015 ?", 'The Weeknd', 'musique'), -792: ('Qui interprète « Love Me Like You Do » dans le top annuel américain de 2015 ?', 'Ellie Goulding', 'musique'), -793: ('Qui interprète « Take Me to Church » dans le top annuel américain de 2015 ?', 'Hozier', 'musique'), -794: ('Qui interprète « Want to Want Me » dans le top annuel américain de 2015 ?', 'Jason Derulo', 'musique'), -795: ('Qui interprète « Shake It Off » dans le top annuel américain de 2015 ?', 'Taylor Swift', 'musique'), -796: ('Qui interprète « Fight Song » dans le top annuel américain de 2015 ?', 'Rachel Platten', 'musique'), -797: ('Qui interprète « Blinding Lights » dans le top annuel américain de 2020 ?', 'The Weeknd', 'musique'), -798: ('Qui interprète « Circles » dans le top annuel américain de 2020 ?', 'Post Malone', 'musique'), -799: ('Qui interprète « The Box » dans le top annuel américain de 2020 ?', 'Roddy Ricch', 'musique'), -800: ("Qui interprète « Don't Start Now » dans le top annuel américain de 2020 ?", 'Dua Lipa', 'musique'), -801: ('Qui interprète « Adore You » dans le top annuel américain de 2020 ?', 'Harry Styles', 'musique'), -802: ('Qui interprète « Memories » dans le top annuel américain de 2020 ?', 'Maroon 5', 'musique'), -803: ('Qui interprète « The Bones » dans le top annuel américain de 2020 ?', 'Maren Morris', 'musique'), -804: ('Qui interprète « Someone You Loved » dans le top annuel américain de 2020 ?', 'Lewis Capaldi', 'musique'), -805: ('Qui interprète « Say So » dans le top annuel américain de 2020 ?', 'Doja Cat', 'musique'), -806: ('Qui interprète « Dance Monkey » dans le top annuel américain de 2020 ?', 'Tones and I', 'musique'), -807: ('Qui interprète « Roxanne » dans le top annuel américain de 2020 ?', 'Arizona Zervas', 'musique'), -808: ('Qui interprète « Everything I Wanted » dans le top annuel américain de 2020 ?', 'Billie Eilish', 'musique'), -809: ('Qui interprète « Roses (Imanbek remix) » dans le top annuel américain de 2020 ?', 'Saint Jhn', 'musique'), -810: ('Qui interprète « Watermelon Sugar » dans le top annuel américain de 2020 ?', 'Harry Styles', 'musique'), -811: ('Combien de buts pour cette sélection au Mondial masculin 1930, hors tirs au but · Brésil ?', '5', 'buteurs'), -812: ('Combien de buts pour cette sélection au Mondial masculin 1930, hors tirs au but · France ?', '4', 'buteurs'), -813: ('Combien de buts pour cette sélection au Mondial masculin 1930, hors tirs au but · Argentine ?', '18', 'buteurs'), -814: ('Combien de buts pour cette sélection au Mondial masculin 1930, hors tirs au but · Uruguay ?', '15', 'buteurs'), -815: ('Combien de buts pour cette sélection au Mondial masculin 1930, hors tirs au but · Mexique ?', '4', 'buteurs'), -816: ('Combien de buts pour cette sélection au Mondial masculin 1934, hors tirs au but · Italie ?', '12', 'buteurs'), -817: ('Combien de buts pour cette sélection au Mondial masculin 1934, hors tirs au but · Espagne ?', '4', 'buteurs'), -818: ('Combien de buts pour cette sélection au Mondial masculin 1934, hors tirs au but · Suède ?', '4', 'buteurs'), -819: ('Combien de buts pour cette sélection au Mondial masculin 1938, hors tirs au but · Brésil ?', '14', 'buteurs'), -820: ('Combien de buts pour cette sélection au Mondial masculin 1938, hors tirs au but · France ?', '4', 'buteurs'), -821: ('Combien de buts pour cette sélection au Mondial masculin 1938, hors tirs au but · Italie ?', '11', 'buteurs'), -822: ('Combien de buts pour cette sélection au Mondial masculin 1938, hors tirs au but · Suède ?', '11', 'buteurs'), -823: ('Combien de buts pour cette sélection au Mondial masculin 1950, hors tirs au but · Brésil ?', '22', 'buteurs'), -824: ('Combien de buts pour cette sélection au Mondial masculin 1950, hors tirs au but · Italie ?', '4', 'buteurs'), -825: ('Combien de buts pour cette sélection au Mondial masculin 1950, hors tirs au but · Espagne ?', '10', 'buteurs'), -826: ('Combien de buts pour cette sélection au Mondial masculin 1950, hors tirs au but · Uruguay ?', '15', 'buteurs'), -827: ('Combien de buts pour cette sélection au Mondial masculin 1950, hors tirs au but · Suède ?', '11', 'buteurs'), -828: ('Combien de buts pour cette sélection au Mondial masculin 1954, hors tirs au but · Brésil ?', '8', 'buteurs'), -829: ('Combien de buts pour cette sélection au Mondial masculin 1954, hors tirs au but · France ?', '3', 'buteurs'), -830: ('Combien de buts pour cette sélection au Mondial masculin 1954, hors tirs au but · Italie ?', '6', 'buteurs'), -831: ('Combien de buts pour cette sélection au Mondial masculin 1954, hors tirs au but · Angleterre ?', '8', 'buteurs'), -832: ('Combien de buts pour cette sélection au Mondial masculin 1954, hors tirs au but · Belgique ?', '5', 'buteurs'), -833: ('Combien de buts pour cette sélection au Mondial masculin 1954, hors tirs au but · Uruguay ?', '16', 'buteurs'), -834: ('Combien de buts pour cette sélection au Mondial masculin 1958, hors tirs au but · Brésil ?', '16', 'buteurs'), -835: ('Combien de buts pour cette sélection au Mondial masculin 1958, hors tirs au but · France ?', '23', 'buteurs'), -836: ('Combien de buts pour cette sélection au Mondial masculin 1958, hors tirs au but · Argentine ?', '5', 'buteurs'), -837: ('Combien de buts pour cette sélection au Mondial masculin 1958, hors tirs au but · Angleterre ?', '4', 'buteurs'), -838: ('Combien de buts pour cette sélection au Mondial masculin 1958, hors tirs au but · Suède ?', '12', 'buteurs'), -839: ('Combien de buts pour cette sélection au Mondial masculin 1962, hors tirs au but · Brésil ?', '14', 'buteurs'), -840: ('Combien de buts pour cette sélection au Mondial masculin 1962, hors tirs au but · Italie ?', '3', 'buteurs'), -841: ('Combien de buts pour cette sélection au Mondial masculin 1962, hors tirs au but · Angleterre ?', '5', 'buteurs'), -842: ('Combien de buts pour cette sélection au Mondial masculin 1962, hors tirs au but · Uruguay ?', '4', 'buteurs'), -843: ('Combien de buts pour cette sélection au Mondial masculin 1962, hors tirs au but · Mexique ?', '3', 'buteurs'), -844: ('Combien de buts pour cette sélection au Mondial masculin 1966, hors tirs au but · Brésil ?', '4', 'buteurs'), -845: ('Combien de buts pour cette sélection au Mondial masculin 1966, hors tirs au but · Argentine ?', '4', 'buteurs'), -846: ('Combien de buts pour cette sélection au Mondial masculin 1966, hors tirs au but · Angleterre ?', '11', 'buteurs'), -847: ('Combien de buts pour cette sélection au Mondial masculin 1966, hors tirs au but · Portugal ?', '17', 'buteurs'), -848: ('Combien de buts pour cette sélection au Mondial masculin 1966, hors tirs au but · Espagne ?', '4', 'buteurs'), -849: ('Combien de buts pour cette sélection au Mondial masculin 1970, hors tirs au but · Brésil ?', '19', 'buteurs'), -850: ('Combien de buts pour cette sélection au Mondial masculin 1970, hors tirs au but · Italie ?', '10', 'buteurs'), -851: ('Combien de buts pour cette sélection au Mondial masculin 1970, hors tirs au but · Angleterre ?', '4', 'buteurs'), -852: ('Combien de buts pour cette sélection au Mondial masculin 1970, hors tirs au but · Belgique ?', '4', 'buteurs'), -853: ('Combien de buts pour cette sélection au Mondial masculin 1970, hors tirs au but · Uruguay ?', '4', 'buteurs'), -854: ('Combien de buts pour cette sélection au Mondial masculin 1970, hors tirs au but · Mexique ?', '6', 'buteurs'), -855: ('Combien de buts pour cette sélection au Mondial masculin 1974, hors tirs au but · Brésil ?', '6', 'buteurs'), -856: ('Combien de buts pour cette sélection au Mondial masculin 1974, hors tirs au but · Argentine ?', '9', 'buteurs'), -857: ('Combien de buts pour cette sélection au Mondial masculin 1974, hors tirs au but · Italie ?', '5', 'buteurs'), -858: ('Combien de buts pour cette sélection au Mondial masculin 1974, hors tirs au but · Pays-Bas ?', '15', 'buteurs'), -859: ('Combien de buts pour cette sélection au Mondial masculin 1974, hors tirs au but · Suède ?', '7', 'buteurs'), -860: ('Combien de buts pour cette sélection au Mondial masculin 1978, hors tirs au but · Brésil ?', '10', 'buteurs'), -861: ('Combien de buts pour cette sélection au Mondial masculin 1978, hors tirs au but · France ?', '5', 'buteurs'), -862: ('Combien de buts pour cette sélection au Mondial masculin 1978, hors tirs au but · Argentine ?', '15', 'buteurs'), -863: ('Combien de buts pour cette sélection au Mondial masculin 1978, hors tirs au but · Italie ?', '9', 'buteurs'), -864: ('Combien de buts pour cette sélection au Mondial masculin 1978, hors tirs au but · Pays-Bas ?', '15', 'buteurs'), -865: ('Quelle ville algérienne est surnommée la ville des ponts suspendus ?', 'Constantine', 'algérie'), -866: ('Dans quelle ville algérienne se trouve le jardin d’essai du Hamma ?', 'Alger', 'algérie'), -867: ('Dans quelle ville algérienne se trouve le palais El Mechouar ?', 'Tlemcen', 'algérie'), -868: ('Quelle ville algérienne est connue pour sa basilique Saint-Augustin sur les hauteurs d’Hippone ?', 'Annaba', 'algérie')}
@lru_cache(maxsize=1)
def banque_confiance():
    prefixes=("Quelle est la capitale de","Quelle marque commercialise","Quel long métrage a remporté",
              "Qui signe la mise en scène","À qui doit-on la réalisation","Quel studio a développé",
              "Quelle série réunit","Dans quelle série lancée","À quel artiste ou groupe",
              "Quel club a remporté la f","Quel pays partage une fro","Quelle est cette langue",
              "Dans quel pays la monnaie","En quelle année a eu lieu")
    cartes, themes = dict(DISTRACTEURS), dict.fromkeys(DISTRACTEURS,"classique")
    with sqlite3.connect(BASE) as db:
        for p in prefixes:
            lignes=db.execute("SELECT id,reponse,alias FROM questions WHERE type='normal' "
                "AND avec_image=0 AND question LIKE ? AND length(reponse)<=40 "
                "AND coalesce(extra,'') NOT LIKE '%audio%'",(p+"%",)).fetchall()
            pool={normaliser(r):r for _,r,_ in lignes}
            for i,r,a in lignes:
                exclus={normaliser(t) for t in [r]+json.loads(a)}
                options=[v for k,v in pool.items() if k and k not in exclus]
                if len(options)>=3 and i not in cartes:
                    cartes[i]=options
                    themes[i]=p
    groupes={}
    for q,r,k in CARTES_BONUS.values():
        groupes.setdefault(k,{})[normaliser(r)]=r
    for ident,(q,r,k) in CARTES_BONUS.items():
        cartes[ident]=[v for key,v in groupes[k].items() if key and key!=normaliser(r)]
        themes[ident]=k
    return cartes,themes

def nouvelles_manches(mode,n,salon):
    with sqlite3.connect(BASE) as db:
        db.row_factory=sqlite3.Row
        if mode=="confiance":
            banque,themes=banque_confiance()
            ids=lot_filtre(salon,mode,"quiz_partage",themes,salon.tours_fete*(n//2))
            cartes=[]
            for ident in ids:
                if ident in CARTES_BONUS:
                    question,reponse,_=CARTES_BONUS[ident]
                    q=dict(question=question,reponse=reponse)
                else:
                    q=_ligne_vers_question(db.execute(f"SELECT {COLONNES} FROM questions WHERE id=?",(ident,)).fetchone())
                choix=[q["reponse"]]+(banque[ident].split("|") if ident in DISTRACTEURS else random.sample(banque[ident],3))
                random.shuffle(choix)
                cartes.append((q["question"],choix,choix.index(q["reponse"])))
            return [dict(question="Fais-moi confiance",cartes=cartes[i:i+n//2])
                    for i in range(0,len(cartes),n//2)]
        filtre=filtre_mode(mode)
    return lot_questions(salon,mode,filtre)


def rotations(joueurs,nombre=5):
    # Alterner les partenaires et répartir les rôles, y compris le troisième poste.
    from itertools import combinations
    from collections import Counter
    rencontres,lectures,trios=Counter(),Counter(),Counter()
    def paires(g):
        return combinations(sorted(g),2)
    def candidat():
        ordre=random.sample(joueurs,len(joueurs))
        groupes=[ordre[j:j+2] for j in range(0,len(ordre)-1,2)]
        if len(ordre)%2:
            groupes[-1].append(ordre[-1])
        for g in groupes:
            g.sort(key=lambda i:lectures[i])
        return groupes
    def cout(gs):
        return (sum(rencontres[p]**2 for g in gs for p in paires(g)),
                sum(trios[i] for g in gs if len(g)==3 for i in g),
                sum(lectures[g[0]] for g in gs))
    tours=[]
    for _ in range(nombre):
        gs=min((candidat() for _ in range(120)),key=cout)
        for g in gs:
            rencontres.update(paires(g))
            lectures[g[0]]+=1
            if len(g)==3:
                trios.update(g)
        tours.append(gs)
    return tours


class Defis(Fete):
    def suivante(self):
        self.numero+=1
        self.q=self.sujets[self.numero]
        self.rep={}
        self.bilan=[]
        self.depart=self.points.copy()
        if self.mode=="contrat":
            if not self.numero:
                self.ordre=random.sample(self.groupe,len(self.ids))
                self.programme=random.sample(range(5),5)
            self.aides=set()
            self.cibles={i:random.choice([j for j in self.groupe if j!=i]) for i in self.groupe}
            self.objectifs={i:self.programme[(self.ordre.index(i)+self.numero)%5] for i in self.groupe}
            self.bons=[]
        elif self.mode=="confiance":
            if not self.numero:
                self.rotations=rotations(self.groupe,len(self.sujets))
            self.equipes=self.rotations[self.numero]
        self.phase(self.mode,35 if self.mode=="confiance" else 25)

    def mission_privee(self,i):
        return ["Sois le deuxième à trouver.","Réponds juste dans les 3 dernières secondes.",
                "Trouve avant "+self.noms[self.cibles[i]]+".","Trouve sans demander d’indice.",
                "Trouve dans les 10 premières secondes."][self.objectifs[i]]

    def vue(self,i):
        m=super().vue(i)
        if self.nom!=self.mode:
            return m
        m.pop("bilan",None)
        m.pop("gains",None)
        m.update(envoye=i in self.rep,nb=len(self.rep))
        if self.mode=="contrat":
            m.update(secret=self.mission_privee(i),trouves=len(self.bons),
                     aide=indice_de(self.q["reponse"]) if i in self.aides else "",
                     reussi=self.rep.get(i))
        elif self.mode=="plafond":
            m.update(unite=self.q["extra"].get("unite",""),estimation=self.rep.get(i))
        else:
            for g,(q,choix,_) in zip(self.equipes,self.q["cartes"]):
                if i not in g:
                    continue
                chef=g[0]
                m.update(equipe=g,envoye=chef in self.rep,nb=len(self.rep),groupes=len(self.equipes))
                if i==chef:
                    m.update(question=q)
                else:
                    m.update(question="Tes propositions",choix=[
                        [j,t] for j,t in enumerate(choix) if len(g)==2 or j//2+1==g.index(i)])
                break
        return m

    def avancer(self):
        if self.nom!=self.mode:
            return super().avancer()
        if self.mode=="contrat":
            self.bilan.append("Réponse · "+self.q["reponse"])
            for i in self.groupe:
                self.bilan.append(self.noms[i]+" · "+self.mission_privee(i)+" "+
                                  ("Bonus gagné !" if self.points[i]-self.depart[i]==15 else "Bonus manqué."))
        elif self.mode=="plafond":
            cible=self.q["extra"]["valeur"]
            meilleur=max((v for v in self.rep.values() if v<=cible),default=None)
            self.bilan.append("Réponse · "+self.q["reponse"])
            if meilleur is None:
                self.bilan.append("Aucune estimation sous le plafond ou à égalité. Aucun point.")
            for i,v in sorted(self.rep.items(),key=lambda p:-p[1]):
                if v==meilleur:
                    self.points[i]+=10
                self.bilan.append(self.noms[i]+" · "+str(v).removesuffix(".0").replace(".",",")+
                                  (" · Trop haut" if v>cible else " · +10" if v==meilleur else ""))
        else:
            for g,(q,choix,bonne) in zip(self.equipes,self.q["cartes"]):
                vote=self.rep.get(g[0])
                if vote==bonne:
                    for i in g:
                        self.points[i]+=10
                self.bilan.append(" + ".join(self.noms[i] for i in g)+" · "+q+" → "+choix[bonne]+
                                  (" ✓" if vote==bonne else " · Temps écoulé" if vote is None else " · Choix : "+choix[vote]))
        self.bilan_manche()

    def action(self,k,msg):
        if self.nom!=self.mode or k not in self.ids or msg.get("cle")!=self.cle:
            return
        i=self.ids.index(k)
        reste=self.fin-time.monotonic()
        op=msg.get("op")
        texte=str(msg.get("val","")).strip()[:100]
        if reste<=0:
            self.avancer()
        elif i in self.rep:
            return
        elif self.mode=="contrat":
            if op=="indice" and i not in self.aides:
                self.aides.add(i)
            elif op=="texte" and normaliser(texte):
                ok=verifier_reponse(texte,self.q["reponse"],self.q["alias"])
                self.rep[i]=ok
                if ok:
                    self.bons.append(i)
                    bonus=[len(self.bons)==2,reste<=3,self.cibles[i] not in self.bons,
                           i not in self.aides,reste>=15][self.objectifs[i]]
                    self.points[i]+=10+5*bonus
            else:
                return
        elif self.mode=="plafond":
            if op!="texte" or not re.fullmatch(r"-?\d{1,14}(?:[.,]\d{1,6})?",re.sub(r"\s","",texte)):
                return "Entre un nombre sans unité, par exemple 1 250 ou 13,8."
            self.rep[i]=float(re.sub(r"\s","",texte).replace(",","."))
        else:
            if op!="lettre" or texte not in ("0","1","2","3") or not any(i==g[0] for g in self.equipes):
                return
            self.rep[i]=int(texte)
        if self.nom==self.mode and len(self.rep)==(len(self.equipes) if self.mode=="confiance" else len(self.ids)):
            self.avancer()
        self.reveil.set()



# Six modes de salon. Les solutions restent dans les cartes côté serveur.
ECHELLES = {"geo": ["Superficie arrondie", "km²", [["Angola", 1247000], ["Burkina Faso", 273000], ["Cameroun", 475000], ["Tchad", 1284000], ["République du Congo", 342000], ["République démocratique du Congo", 2345000], ["Éthiopie", 1104000], ["Gabon", 268000], ["Ghana", 239000], ["Guinée", 246000], ["Côte d'Ivoire", 322000], ["Kenya", 580000], ["Liberia", 111000], ["Libye", 1760000], ["Madagascar", 587000], ["Mali", 1240000], ["Mauritanie", 1031000], ["Maurice", 2000], ["Mozambique", 802000], ["Namibie", 826000], ["Niger", 1267000], ["Nigeria", 924000], ["Rwanda", 26000], ["Sénégal", 197000], ["Somalie", 638000], ["Afrique du Sud", 1221000], ["Soudan", 1886000], ["Tanzanie", 945000], ["Togo", 57000], ["Tunisie", 164000], ["Ouganda", 242000], ["Zambie", 753000], ["Zimbabwe", 391000], ["Afghanistan", 652000], ["Arménie", 30000], ["Azerbaïdjan", 87000], ["Bangladesh", 148000], ["Cambodge", 181000], ["Chypre", 9000], ["Géorgie", 70000], ["Indonésie", 1905000], ["Iran", 1648000], ["Irak", 438000], ["Japon", 378000], ["Jordanie", 89000], ["Kazakhstan", 2725000], ["Koweït", 18000], ["Liban", 10000], ["Malaisie", 331000], ["Mongolie", 1564000], ["Népal", 147000], ["Corée du Nord", 121000], ["Oman", 310000], ["Pakistan", 882000], ["Philippines", 342000], ["Qatar", 12000], ["Arabie saoudite", 2150000], ["Corée du Sud", 100000], ["Sri Lanka", 66000], ["Syrie", 185000], ["Thaïlande", 513000], ["Turquie", 784000], ["Émirats arabes unis", 84000], ["Ouzbékistan", 447000], ["Vietnam", 331000], ["Yémen", 528000], ["Taïwan", 36000], ["Albanie", 29000], ["Autriche", 84000], ["Biélorussie", 208000], ["Belgique", 31000], ["Bosnie-Herzégovine", 51000], ["Bulgarie", 111000], ["Croatie", 57000], ["Tchéquie", 79000], ["Estonie", 45000], ["Finlande", 338000], ["Allemagne", 357000], ["Grèce", 132000], ["Hongrie", 93000], ["Islande", 103000], ["Irlande", 70000], ["Italie", 301000], ["Lettonie", 65000], ["Lituanie", 65000], ["Luxembourg", 3000], ["Pays-Bas", 42000], ["Norvège", 324000], ["Pologne", 313000], ["Portugal", 92000], ["Roumanie", 238000], ["Slovaquie", 49000], ["Slovénie", 20000], ["Espagne", 506000], ["Suède", 450000], ["Suisse", 41000], ["Royaume-Uni", 243000], ["Bahamas", 14000], ["Bolivie", 1099000], ["Brésil", 8516000], ["Canada", 9985000], ["Chili", 756000], ["Colombie", 1142000], ["Costa Rica", 51000], ["Cuba", 110000], ["République dominicaine", 49000], ["Équateur", 277000], ["Salvador", 21000], ["Guatemala", 109000], ["Haïti", 28000], ["Honduras", 112000], ["Jamaïque", 11000], ["Mexique", 1964000], ["Nicaragua", 130000], ["Panama", 75000], ["Paraguay", 407000], ["Pérou", 1285000], ["Trinité-et-Tobago", 5000], ["Uruguay", 181000], ["Venezuela", 916000], ["Australie", 7692000], ["Fidji", 18000], ["Nouvelle-Zélande", 270000]]], "chim": ["Numéro atomique", "", [["Hydrogène (H)", 1], ["Hélium (He)", 2], ["Lithium (Li)", 3], ["Béryllium (Be)", 4], ["Bore (B)", 5], ["Carbone (C)", 6], ["Azote (N)", 7], ["Oxygène (O)", 8], ["Fluor (F)", 9], ["Néon (Ne)", 10], ["Sodium (Na)", 11], ["Magnésium (Mg)", 12], ["Aluminium (Al)", 13], ["Silicium (Si)", 14], ["Phosphore (P)", 15], ["Soufre (S)", 16], ["Chlore (Cl)", 17], ["Argon (Ar)", 18], ["Potassium (K)", 19], ["Calcium (Ca)", 20], ["Scandium (Sc)", 21], ["Titane (Ti)", 22], ["Vanadium (V)", 23], ["Chrome (Cr)", 24], ["Manganèse (Mn)", 25], ["Fer (Fe)", 26], ["Cobalt (Co)", 27], ["Nickel (Ni)", 28], ["Cuivre (Cu)", 29], ["Zinc (Zn)", 30], ["Gallium (Ga)", 31], ["Germanium (Ge)", 32], ["Arsenic (As)", 33], ["Sélénium (Se)", 34], ["Brome (Br)", 35], ["Krypton (Kr)", 36], ["Rubidium (Rb)", 37], ["Strontium (Sr)", 38], ["Yttrium (Y)", 39], ["Zirconium (Zr)", 40], ["Niobium (Nb)", 41], ["Molybdène (Mo)", 42], ["Technétium (Tc)", 43], ["Ruthénium (Ru)", 44], ["Rhodium (Rh)", 45], ["Palladium (Pd)", 46], ["Argent (Ag)", 47], ["Cadmium (Cd)", 48], ["Indium (In)", 49], ["Étain (Sn)", 50], ["Antimoine (Sb)", 51], ["Tellure (Te)", 52], ["Iode (I)", 53], ["Xénon (Xe)", 54], ["Césium (Cs)", 55], ["Baryum (Ba)", 56], ["Lanthane (La)", 57], ["Cérium (Ce)", 58], ["Praséodyme (Pr)", 59], ["Néodyme (Nd)", 60], ["Prométhium (Pm)", 61], ["Samarium (Sm)", 62], ["Europium (Eu)", 63], ["Gadolinium (Gd)", 64], ["Terbium (Tb)", 65], ["Dysprosium (Dy)", 66], ["Holmium (Ho)", 67], ["Erbium (Er)", 68], ["Thulium (Tm)", 69], ["Ytterbium (Yb)", 70], ["Lutécium (Lu)", 71], ["Hafnium (Hf)", 72], ["Tantale (Ta)", 73], ["Tungstène (W)", 74], ["Rhénium (Re)", 75], ["Osmium (Os)", 76], ["Iridium (Ir)", 77], ["Platine (Pt)", 78], ["Or (Au)", 79], ["Mercure (Hg)", 80], ["Thallium (Tl)", 81], ["Plomb (Pb)", 82], ["Bismuth (Bi)", 83], ["Polonium (Po)", 84], ["Astate (At)", 85], ["Radon (Rn)", 86], ["Francium (Fr)", 87], ["Radium (Ra)", 88], ["Actinium (Ac)", 89], ["Thorium (Th)", 90], ["Protactinium (Pa)", 91], ["Uranium (U)", 92], ["Neptunium (Np)", 93], ["Plutonium (Pu)", 94], ["Américium (Am)", 95], ["Curium (Cm)", 96], ["Berkélium (Bk)", 97], ["Californium (Cf)", 98], ["Einsteinium (Es)", 99], ["Fermium (Fm)", 100], ["Mendélévium (Md)", 101], ["Nobélium (No)", 102], ["Lawrencium (Lr)", 103], ["Rutherfordium (Rf)", 104], ["Dubnium (Db)", 105], ["Seaborgium (Sg)", 106], ["Bohrium (Bh)", 107], ["Hassium (Hs)", 108], ["Meitnérium (Mt)", 109], ["Darmstadtium (Ds)", 110], ["Roentgenium (Rg)", 111], ["Copernicium (Cn)", 112], ["Nihonium (Nh)", 113], ["Flérovium (Fl)", 114], ["Moscovium (Mc)", 115], ["Livermorium (Lv)", 116], ["Tennesse (Ts)", 117], ["Oganesson (Og)", 118]]], "serie": ["Série américaine · année de lancement", "", [["Breaking Bad (AMC)", 2008], ["Firefly (FOX)", 2002], ["Band of Brothers (HBO)", 2001], ["Game of Thrones (HBO)", 2011], ["The Wire (HBO)", 2002], ["Person of Interest (CBS)", 2011], ["Stargate SG·1 (Syfy)", 1997], ["Stargate Atlantis (Syfy)", 2004], ["Star Trek: The Next Generation (Syndication)", 1987], ["Justified (FX)", 2010], ["House (FOX)", 2004], ["Battlestar Galactica (Syfy)", 2003], ["Fargo (FX)", 2014], ["Fringe (FOX)", 2008], ["Banshee (Cinemax)", 2013], ["Farscape (Syfy)", 1999], ["The X-Files (FOX)", 1993], ["The Americans (FX)", 2013], ["Buffy the Vampire Slayer (UPN)", 1997], ["Friends (NBC)", 1994], ["Grimm (NBC)", 2011], ["Supernatural (The CW)", 2005], ["Silicon Valley (HBO)", 2014], ["Shameless (Paramount+ with Showtime)", 2011], ["The Newsroom (HBO)", 2012], ["Dexter (Paramount+ with Showtime)", 2006], ["Black Sails (STARZ)", 2014], ["Spartacus: Gods of the Arena (STARZ)", 2011], ["Babylon 5 (TNT)", 1993], ["Star Trek (NBC)", 1966], ["Star Trek: Deep Space Nine (Syndication)", 1993], ["The Knick (Cinemax)", 2014], ["Sons of Anarchy (FX)", 2008], ["Boardwalk Empire (HBO)", 2010], ["Elementary (CBS)", 2012], ["Warehouse 13 (Syfy)", 2009], ["The Pacific (HBO)", 2010], ["Star Trek: Voyager (UPN)", 1995], ["Homeland (Paramount+ with Showtime)", 2011], ["Penny Dreadful (Paramount+ with Showtime)", 2014], ["The Killing (AMC)", 2011], ["The Originals (The CW)", 2013], ["Castle (ABC)", 2009], ["Hell on Wheels (AMC)", 2011], ["The Mentalist (CBS)", 2008], ["Lost (ABC)", 2004], ["24 (FOX)", 2001], ["Chuck (NBC)", 2007], ["Halt and Catch Fire (AMC)", 2014], ["Hannibal (NBC)", 2013], ["White Collar (USA Network)", 2009], ["Terminator: The Sarah Connor Chronicles (FOX)", 2008], ["Married... with Children (FOX)", 1987], ["True Detective (HBO)", 2014], ["Forever (ABC)", 2014], ["Bones (FOX)", 2005], ["The Middle (ABC)", 2009], ["Blue Bloods (CBS)", 2010], ["The Good Wife (CBS)", 2009], ["CSI: Crime Scene Investigation (CBS)", 2000], ["Ray Donovan (Paramount+ with Showtime)", 2013], ["Suits (USA Network)", 2011], ["Parks and Recreation (NBC)", 2009], ["Teen Wolf (MTV)", 2011], ["Stargate Universe (Syfy)", 2009], ["It's Always Sunny in Philadelphia (FXX)", 2005], ["Six Feet Under (HBO)", 2001], ["Mad Men (AMC)", 2007], ["Angel (The WB)", 1999], ["Smallville (The CW)", 2001], ["Dead Like Me (Paramount+ with Showtime)", 2003], ["Marvel's Agents of S.H.I.E.L.D. (ABC)", 2013], ["Brooklyn Nine-Nine (NBC)", 2013], ["Chicago P.D. (NBC)", 2014], ["The Big Bang Theory (CBS)", 2007], ["The Blacklist (NBC)", 2013], ["Haven (Syfy)", 2010], ["The Leftovers (HBO)", 2014], ["Sanctuary (Syfy)", 2008], ["Twin Peaks (Paramount+ with Showtime)", 1990], ["Carnivàle (HBO)", 2003], ["Human Target (FOX)", 2010], ["Bates Motel (A&E)", 2013], ["Rectify (SundanceTV)", 2013], ["The Night Shift (NBC)", 2014], ["Marvel's Agent Carter (ABC)", 2015], ["Broad City (Comedy Central)", 2014], ["Major Crimes (TNT)", 2012], ["Olive Kitteridge (HBO)", 2014], ["Tales from the Crypt (HBO)", 1989], ["Columbo (ABC)", 1968], ["True Blood (HBO)", 2008], ["Californication (Paramount+ with Showtime)", 2007], ["Outlander (STARZ)", 2014], ["Chicago Fire (NBC)", 2012], ["NCIS (CBS)", 2003], ["The Vampire Diaries (The CW)", 2009], ["NCIS: Los Angeles (CBS)", 2009], ["Parenthood (NBC)", 2010], ["Law & Order: Special Victims Unit (NBC)", 1999], ["Weeds (Paramount+ with Showtime)", 2005], ["TURN: Washington's Spies (AMC)", 2014], ["Kingdom (Audience Network)", 2014], ["Power (STARZ)", 2014], ["Louie (FX)", 2010], ["Rizzoli & Isles (TNT)", 2010], ["Legend of the Seeker (Syndication)", 2008], ["Revenge (ABC)", 2011], ["Last Man Standing (FOX)", 2011], ["Modern Family (ABC)", 2009], ["Scandal (ABC)", 2012], ["Nikita (The CW)", 2010], ["Veep (HBO)", 2012], ["House of Lies (Paramount+ with Showtime)", 2012], ["Episodes (Paramount+ with Showtime)", 2011], ["Nurse Jackie (Paramount+ with Showtime)", 2009], ["How I Met Your Mother (CBS)", 2005], ["Tyrant (FX)", 2014], ["Chasing Life (Freeform)", 2014], ["Hart of Dixie (The CW)", 2011], ["Hot in Cleveland (TV Land)", 2010], ["Smash (NBC)", 2012], ["Jane by Design (Freeform)", 2012], ["Day Break (ABC)", 2006], ["The 100 (The CW)", 2014], ["Gotham (FOX)", 2014], ["Hawaii Five-0 (CBS)", 2010], ["Madam Secretary (CBS)", 2014], ["Red Band Society (FOX)", 2014], ["Defiance (Syfy)", 2013], ["The Affair (Paramount+ with Showtime)", 2014], ["Heroes (NBC)", 2006], ["Almost Human (FOX)", 2013], ["Key & Peele (Comedy Central)", 2012], ["Signed, Sealed, Delivered (Hallmark Mystery)", 2013], ["Murder in the First (TNT)", 2014], ["You're the Worst (FXX)", 2014], ["American Crime (ABC)", 2015], ["Melissa & Joey (Freeform)", 2010], ["Baby Daddy (Freeform)", 2012], ["Perception (TNT)", 2012], ["Sirens (USA Network)", 2014], ["Dollhouse (FOX)", 2009], ["Moonlight (CBS)", 2007], ["FlashForward (ABC)", 2009], ["Birds of Prey (The WB)", 2002], ["How to Get Away with Murder (ABC)", 2014], ["Grey's Anatomy (ABC)", 2005], ["Reign (The CW)", 2013], ["Falling Skies (TNT)", 2011], ["Mom (CBS)", 2013], ["Devious Maids (Lifetime)", 2013], ["Vegas (CBS)", 2012], ["Revolution (NBC)", 2012], ["The League (FXX)", 2009], ["Rogue (Audience Network)", 2013], ["Satisfaction (USA Network)", 2014], ["Being Mary Jane (BET)", 2013], ["Switched at Birth (Freeform)", 2011], ["Don't Trust the B---- in Apartment 23 (ABC)", 2012]]], "film": ["Oscar du meilleur film · année de la cérémonie", "", [["Oppenheimer", 2024], ["Everything Everywhere All at Once", 2023], ["Coda", 2022], ["Nomadland", 2021], ["Parasite", 2020], ["Green Book", 2019], ["La Forme de l'eau", 2018], ["Moonlight", 2017], ["Spotlight", 2016], ["Birdman", 2015], ["Twelve Years a Slave", 2014], ["Argo", 2013], ["The Artist", 2012], ["Le Discours d'un roi", 2011], ["Démineurs", 2010], ["Slumdog Millionaire", 2009], ["No Country for Old Men", 2008], ["Les Infiltrés", 2007], ["Collision", 2006], ["Million Dollar Baby", 2005], ["Chicago", 2003], ["Un homme d'exception", 2002], ["Gladiator", 2001], ["American Beauty", 2000], ["Shakespeare in Love", 1999], ["Le Patient anglais", 1997], ["Braveheart", 1996], ["Forrest Gump", 1995], ["La Liste de Schindler", 1994], ["Impitoyable", 1993], ["Le Silence des agneaux", 1992], ["Danse avec les loups", 1991], ["Miss Daisy et son chauffeur", 1990], ["Rain Man", 1989], ["Le Dernier Empereur", 1988], ["Platoon", 1987], ["Out of Africa", 1986], ["Amadeus", 1985], ["Tendres Passions", 1984], ["Gandhi", 1983], ["Les Chariots de feu", 1982], ["Des gens comme les autres", 1981], ["Kramer contre Kramer", 1980], ["Voyage au bout de l'enfer", 1979], ["Annie Hall", 1978], ["Rocky", 1977], ["Vol au-dessus d'un nid de coucou", 1976], ["Le Parrain, 2e partie", 1975], ["L'Arnaque", 1974], ["Le Parrain", 1973], ["French Connection", 1972], ["Patton", 1971], ["Macadam Cowboy", 1970], ["Oliver !", 1969], ["Dans la chaleur de la nuit", 1968], ["Un homme pour l'éternité", 1967], ["La Mélodie du bonheur", 1966], ["My Fair Lady", 1965], ["Tom Jones", 1964], ["Lawrence d'Arabie", 1963], ["West Side Story", 1962], ["La Garçonnière", 1961], ["Ben-Hur", 1960], ["Gigi", 1959], ["Le Pont de la rivière Kwaï", 1958], ["Le Tour du monde en quatre-vingts jours", 1957], ["Marty", 1956], ["Sur les quais", 1955], ["Tant qu'il y aura des hommes", 1954], ["Sous le plus grand chapiteau du monde", 1953], ["Un Américain à Paris", 1952], ["Ève", 1951], ["Les Fous du roi", 1950]]], "foot": ["Total de buts au Mondial masculin", "buts", [["Mondial 1930", 70], ["Mondial 1934", 70], ["Mondial 1938", 84], ["Mondial 1950", 88], ["Mondial 1954", 140], ["Mondial 1958", 126], ["Mondial 1962", 89], ["Mondial 1966", 89], ["Mondial 1970", 95], ["Mondial 1974", 97], ["Mondial 1978", 102], ["Mondial 1982", 146], ["Mondial 1986", 132], ["Mondial 1990", 115], ["Mondial 1994", 141], ["Mondial 1998", 171], ["Mondial 2002", 161], ["Mondial 2006", 147], ["Mondial 2010", 145], ["Mondial 2014", 171], ["Mondial 2018", 169], ["Mondial 2022", 172]]], "wil": ["Algérie · numéro de wilaya", "", [["Adrar", 1], ["Chlef", 2], ["Laghouat", 3], ["Oum El Bouaghi", 4], ["Batna", 5], ["Béjaïa", 6], ["Biskra", 7], ["Béchar", 8], ["Blida", 9], ["Bouira", 10], ["Tamanrasset", 11], ["Tébessa", 12], ["Tlemcen", 13], ["Tiaret", 14], ["Tizi Ouzou", 15], ["Alger", 16], ["Djelfa", 17], ["Jijel", 18], ["Sétif", 19], ["Saïda", 20], ["Skikda", 21], ["Sidi Bel Abbès", 22], ["Annaba", 23], ["Guelma", 24], ["Constantine", 25], ["Médéa", 26], ["Mostaganem", 27], ["M'Sila", 28], ["Mascara", 29], ["Ouargla", 30], ["Oran", 31], ["El Bayadh", 32], ["Illizi", 33], ["Bordj Bou Arréridj", 34], ["Boumerdès", 35], ["El Tarf", 36], ["Tindouf", 37], ["Tissemsilt", 38], ["El Oued", 39], ["Khenchela", 40], ["Souk Ahras", 41], ["Tipaza", 42], ["Mila", 43], ["Aïn Defla", 44], ["Naâma", 45], ["Aïn Témouchent", 46], ["Ghardaïa", 47], ["Relizane", 48], ["Timimoun", 49], ["Bordj Badji Mokhtar", 50], ["Ouled Djellal", 51], ["Béni Abbès", 52], ["In Salah", 53], ["In Guezzam", 54], ["Touggourt", 55], ["Djanet", 56], ["El M'Ghair", 57], ["El Meniaa", 58]]], "hist": ["Histoire · année de l’événement", "", [["la toute première Coupe du monde de football", 1930], ["la prise de la Bastille", 1789], ["la Révolution française", 1789], ["la découverte de la tombe de Toutânkhamon par Howard Carter", 1922], ["la défaite de l’Invincible Armada espagnole", 1588], ["le début de la Révolution culturelle chinoise", 1966], ["l’arrivée du Mayflower en Nouvelle-Angleterre", 1620], ["la première exposition universelle, à Londres", 1851], ["l’assassinat d’Abraham Lincoln", 1865], ["l’élection de Nelson Mandela à la présidence sud-africaine", 1994], ["le retour en Espagne de l’expédition partie avec Magellan", 1522], ["la proclamation de la Première République française", 1792], ["la signature du traité de Portsmouth mettant fin à la guerre russo-japonaise", 1905], ["la nationalisation du canal de Suez par Nasser", 1956], ["le début conventionnel de la guerre de Cent Ans", 1337], ["la création du syndicat Solidarność en Pologne", 1980], ["la bataille d’Azincourt", 1415], ["le coup d’État contre Salvador Allende au Chili", 1973], ["la rétrocession de Macao à la Chine", 1999], ["le grand incendie de Londres", 1666], ["la proclamation de l’Empire allemand à Versailles", 1871], ["la chute de Grenade, dernier royaume musulman de la péninsule Ibérique", 1492], ["la proclamation de la République populaire de Chine", 1949], ["le premier passage européen du cap de Bonne-Espérance par Bartolomeu Dias", 1488], ["le début du shogunat Tokugawa", 1603], ["la signature de l’édit de Nantes", 1598], ["la dissolution officielle du pacte de Varsovie", 1991], ["l’abolition définitive de l’esclavage dans les colonies françaises", 1848], ["le début du règne de Louis XIV", 1643], ["l’arrivée de Vasco de Gama à Calicut", 1498], ["le discours I Have a Dream à Washington", 1963], ["le premier voyage de Jacques Cartier au Canada", 1534], ["la signature des traités de Westphalie", 1648], ["la première version de la Magna Carta", 1215], ["la première mise en service du Shinkansen japonais", 1964], ["le début de l’installation des papes à Avignon", 1309], ["la prise de Constantinople par les Ottomans", 1453], ["le traité de Paris mettant fin à la guerre de Sept Ans", 1763], ["la proclamation de l’indépendance d’Haïti", 1804], ["l’entrée en fonction de l’Organisation mondiale du commerce", 1995], ["la chute de Tenochtitlan", 1521], ["la révolution iranienne", 1979], ["l’accession du Nigeria à l’indépendance", 1960], ["l’indépendance de Singapour", 1965], ["la capitulation allemande à Stalingrad", 1943], ["la chute de Saint-Jean-d’Acre aux mains des Mamelouks", 1291], ["le début de la guerre des Malouines", 1982], ["l’exécution de Jeanne d’Arc à Rouen", 1431], ["la signature des accords de Matignon sur la Nouvelle-Calédonie", 1988], ["l’armistice du 11 novembre à Compiègne", 1918], ["la première réunion de l’Assemblée générale des Nations unies", 1946], ["la proclamation de l’indépendance du Brésil", 1822], ["la publication de J’accuse…! par Émile Zola", 1898], ["le début de la construction du mur de Berlin", 1961], ["la signature de l’accord du Vendredi saint en Irlande du Nord", 1998], ["le reclassement de Pluton en planète naine", 2006], ["la libération de Paris pendant la Seconde Guerre mondiale", 1944], ["la naissance du Soudan du Sud comme État indépendant", 2011], ["le début de la conquête française de l’Algérie", 1830], ["l’arrivée de Mikhaïl Gorbatchev à la tête du Parti communiste soviétique", 1985], ["la partition des Indes britanniques", 1947], ["la création du royaume de Grande-Bretagne par union de l’Angleterre et de l’Écosse", 1707], ["la Boston Tea Party", 1773], ["la signature de la Constitution américaine à Philadelphie", 1787], ["le premier vol de la navette spatiale Columbia", 1981], ["la publication des 95 thèses de Martin Luther", 1517], ["l’adoption de la Déclaration universelle des droits de l’homme", 1948], ["le début des vols commerciaux du Concorde", 1976], ["la signature du protocole de Montréal sur la couche d’ozone", 1987], ["le Printemps de Prague", 1968], ["la conférence de Munich sur les Sudètes", 1938], ["le coup d’État du 18 Brumaire", 1799], ["la création de la République tchèque et de la Slovaquie comme États séparés", 1993], ["l’attaque japonaise contre Pearl Harbor", 1941], ["la victoire de la révolution cubaine", 1959]]], "duree": ["Durée du film · version cinéma", "min", [["The Dark Knight (2008)", 152], ["The Lord of the Rings: The Fellowship of the Ring (2001)", 178], ["Fight Club (1999)", 139], ["The Lord of the Rings: The Return of the King (2003)", 201], ["The Lord of the Rings: The Two Towers (2002)", 179], ["American Beauty (1999)", 118], ["Gladiator (2000)", 150], ["Memento (2001)", 113], ["Batman Begins (2005)", 140], ["Saving Private Ryan (1998)", 169], ["The Departed (2006)", 152], ["Titanic (1997)", 194], ["The Sixth Sense (1999)", 107], ["Pirates of the Caribbean: The Curse of the Black Pearl (2003)", 143], ["Kill Bill: Volume 1 (2003)", 111], ["Eternal Sunshine of the Spotless Mind (2004)", 108], ["The Prestige (2006)", 131], ["The Green Mile (1999)", 187], ["Transformers (2007)", 140], ["Inception (2010)", 147], ["Kill Bill: Volume 2 (2004)", 136], ["WALL-E (2008)", 97], ["Inglourious Basterds (2009)", 152], ["Slumdog Millionaire (2008)", 116], ["Iron Man (2008)", 126], ["Snatch (2000)", 103], ["Casino Royale (2006)", 144], ["Spider-Man (2002)", 121], ["L.A. Confidential (1997)", 137], ["Finding Nemo (2003)", 100], ["Shrek (2001)", 90], ["The Incredibles (2004)", 121], ["Children of Men (2006)", 114], ["The Truman Show (1998)", 102], ["I am Legend (2007)", 100], ["District 9 (2009)", 111], ["Jurassic Park 3 (2001)", 92], ["Trainspotting (1996)", 94], ["Pirates of the Caribbean: Dead Man's Chest (2006)", 151], ["Good Will Hunting (1987)", 126], ["Juno (2007)", 95], ["Independence Day (1996)", 145], ["The Bourne Ultimatum (2007)", 114], ["Spider-Man 2 (2004)", 127], ["Spider-Man 3 (2007)", 139], ["Million Dollar Baby (2004)", 132], ["Big Fish (2003)", 125], ["Ocean's Eleven (2001)", 116], ["The Curious Case of Benjamin Button (2008)", 167], ["Minority Report (2002)", 145], ["The Pianist (2002)", 149], ["Superbad (2007)", 112], ["Pirates of the Caribbean: At World's End (2007)", 167], ["King Kong (2005)", 187], ["Harry Potter and the Sorcerer's Stone (2001)", 152], ["Ratatouille (2007)", 111], ["The Fifth Element (1997)", 105], ["Lost in Translation (2003)", 102], ["Live Free or Die Hard (2007)", 128], ["Hot Fuzz (2007)", 121], ["Troy (2004)", 163], ["The Hangover (2009)", 99], ["A Beautiful Mind (2001)", 135], ["The Bourne Identity (2002)", 110], ["Magnolia (1999)", 188], ["X-Men (2000)", 104], ["Harry Potter and the Chamber of Secrets (2002)", 161], ["Men in Black (1997)", 98], ["Mystic River (2003)", 137], ["Toy Story 2 (1999)", 92], ["Blood Diamond (2006)", 143], ["The Simpsons Movie (2007)", 86], ["Brokeback Mountain (2005)", 134], ["American Gangster (2007)", 157], ["Being John Malkovich (1999)", 112], ["Gangs of New York (2002)", 168], ["X2 (2003)", 133], ["Harry Potter and the Goblet of Fire (2005)", 157], ["Signs (2002)", 106], ["Knocked Up (2007)", 132], ["Up (2009)", 96], ["Harry Potter and the Prisoner of Azkaban (2004)", 141], ["The Rock (1996)", 136], ["Terminator 3: Rise of the Machines (2003)", 109], ["Sleepy Hollow (1999)", 105], ["Serenity (2005)", 119], ["American Pie (1999)", 95], ["The Last Samurai (2003)", 154], ["Collateral (2004)", 120], ["Tropic Thunder (2008)", 106], ["The Bourne Supremacy (2004)", 108], ["Harry Potter and the Order of the Phoenix (2007)", 138], ["28 Days Later... (2003)", 113], ["Cast Away (2000)", 144], ["Superman Returns (2006)", 157], ["Charlie and the Chocolate Factory (2005)", 115], ["Face/Off (1997)", 138], ["Dogma (1999)", 135], ["Into the Wild (2007)", 147], ["Black Hawk Down (2001)", 144], ["3:10 to Yuma (2007)", 117], ["Unbreakable (2000)", 107], ["There's Something About Mary (1998)", 119], ["Pearl Harbor (2001)", 183], ["The Notebook (2004)", 123], ["Transformers: Revenge of the Fallen (2009)", 149], ["The Mummy (1999)", 124], ["Shrek 2 (2004)", 92], ["The 40 Year-old Virgin (2005)", 111], ["Almost Famous (2000)", 123], ["Eyes Wide Shut (1999)", 159], ["The Wrestler (2008)", 109], ["Garden State (2004)", 109], ["Bruce Almighty (2003)", 101], ["The Day After Tomorrow (2004)", 124], ["As Good as it Gets (1997)", 138], ["Artificial Intelligence: AI (2001)", 146], ["Ocean's Twelve (2004)", 125], ["The Village (2004)", 108], ["Stardust (2007)", 128], ["Vanilla Sky (2001)", 136], ["The Passion of the Christ (2004)", 127], ["Finding Neverland (2004)", 106], ["Mission: Impossible (1996)", 110], ["Mission: Impossible 2 (2000)", 124], ["Traffic (2000)", 147], ["The Aviator (2004)", 170], ["Walk the Line (2005)", 80], ["Meet the Parents (2000)", 108], ["Jackie Brown (1997)", 154], ["National Treasure (2004)", 131], ["Starship Troopers (1997)", 129], ["Chicago (2002)", 113], ["The Island (1980)", 138], ["The Incredible Hulk (2008)", 112], ["The Royal Tenenbaums (2001)", 110], ["Apocalypto (2006)", 136], ["Training Day (2001)", 122], ["Zombieland (2009)", 87], ["Batman & Robin (1997)", 130]]], "budget": ["Budget de production estimé · millions de dollars", "M $", [["The Shawshank Redemption (1994)", 25], ["The Dark Knight (2008)", 185], ["Pulp Fiction (1994)", 8], ["The Godfather (1972)", 7], ["The Lord of the Rings: The Fellowship of the Ring (2001)", 109], ["Fight Club (1999)", 65], ["The Lord of the Rings: The Return of the King (2003)", 94], ["The Lord of the Rings: The Two Towers (2002)", 94], ["Forrest Gump (1994)", 55], ["American Beauty (1999)", 15], ["Gladiator (2000)", 103], ["Se7en (1995)", 30], ["Schindler's List (1993)", 25], ["Memento (2001)", 5], ["Batman Begins (2005)", 150], ["Saving Private Ryan (1998)", 65], ["The Usual Suspects (1995)", 6], ["The Departed (2006)", 90], ["Avatar (2009)", 237], ["The Godfather: Part II (1974)", 13], ["The Silence of the Lambs (1991)", 20], ["Raiders of the Lost Ark (1981)", 20], ["Titanic (1997)", 200], ["Braveheart (1995)", 72], ["The Sixth Sense (1999)", 40], ["Terminator 2: Judgment Day (1991)", 100], ["Pirates of the Caribbean: The Curse of the Black Pearl (2003)", 125], ["Kill Bill: Volume 1 (2003)", 55], ["Goodfellas (1990)", 25], ["V for Vendetta (2006)", 50], ["Eternal Sunshine of the Spotless Mind (2004)", 20], ["One Flew Over the Cuckoo's Nest (1975)", 4], ["Reservoir Dogs (1992)", 1], ["Donnie Darko (2001)", 4], ["The Prestige (2006)", 40], ["Back to the Future (1985)", 19], ["The Green Mile (1999)", 60], ["Transformers (2007)", 151], ["Inception (2010)", 160], ["Blade Runner (1982)", 28], ["Requiem for a Dream (2000)", 4], ["Kill Bill: Volume 2 (2004)", 55], ["WALL-E (2008)", 180], ["Alien (1979)", 9], ["The Terminator (1984)", 6], ["Inglourious Basterds (2009)", 70], ["The Shining (1980)", 19], ["Slumdog Millionaire (2008)", 14], ["Iron Man (2008)", 186], ["Snatch (2000)", 10], ["Apocalypse Now (1979)", 32], ["Casino Royale (1967)", 12], ["Casino Royale (2006)", 102], ["Indiana Jones and the Last Crusade (1989)", 48], ["Twelve Monkeys (1995)", 29], ["Spider-Man (2002)", 139], ["Cidade de Deus (2003)", 3], ["L.A. Confidential (1997)", 35], ["Finding Nemo (2003)", 94], ["Shrek (2001)", 50], ["2001: A Space Odyssey (1968)", 10], ["The Incredibles (2004)", 92], ["Children of Men (2006)", 76], ["The Truman Show (1998)", 60], ["Taxi Driver (1976)", 1], ["El Laberinto del Fauno (2006)", 16], ["I am Legend (2007)", 150], ["Scarface (1983)", 25], ["District 9 (2009)", 30], ["Jurassic Park (1993)", 63], ["Jurassic Park 3 (2001)", 93], ["Toy Story (1995)", 30], ["Trainspotting (1996)", 3], ["Pirates of the Caribbean: Dead Man's Chest (2006)", 225], ["Good Will Hunting (1987)", 10], ["Juno (2007)", 7], ["Independence Day (1996)", 75], ["The Bourne Ultimatum (2007)", 130], ["Spider-Man 2 (2004)", 200], ["Spider-Man 3 (2007)", 258], ["Million Dollar Baby (2004)", 30], ["Big Fish (2003)", 70], ["Ocean's Eleven (2001)", 110], ["Jaws (1975)", 12], ["The Curious Case of Benjamin Button (2008)", 160], ["Cloverfield (2008)", 25], ["Minority Report (2002)", 102], ["Indiana Jones and the Kingdom of the Crystal Skull (2008)", 185], ["Groundhog Day (1993)", 15], ["Shaun of the Dead (2004)", 5], ["The Pianist (2002)", 35], ["Superbad (2007)", 18], ["Star Trek (2009)", 140], ["Pirates of the Caribbean: At World's End (2007)", 300], ["King Kong (1976)", 23], ["King Kong (2005)", 207], ["Watchmen (2009)", 138], ["Harry Potter and the Sorcerer's Stone (2001)", 125], ["Ratatouille (2007)", 150], ["The Fifth Element (1997)", 95], ["Lost in Translation (2003)", 4], ["Live Free or Die Hard (2007)", 110], ["Hot Fuzz (2007)", 16], ["Troy (2004)", 150], ["The Hangover (2009)", 35], ["A Beautiful Mind (2001)", 78], ["The Princess Bride (1987)", 15], ["The Bourne Identity (2002)", 60], ["Magnolia (1999)", 37], ["X-Men (2000)", 75], ["Harry Potter and the Chamber of Secrets (2002)", 100], ["Men in Black (1997)", 90], ["Mystic River (2003)", 30], ["Toy Story 2 (1999)", 90], ["Blood Diamond (2006)", 100], ["The Simpsons Movie (2007)", 72], ["The Da Vinci Code (2006)", 125], ["Brokeback Mountain (2005)", 14], ["American Gangster (2007)", 100], ["Being John Malkovich (1999)", 13], ["Gangs of New York (2002)", 97], ["X2 (2003)", 125], ["Harry Potter and the Goblet of Fire (2005)", 150], ["Signs (2002)", 71], ["Batman (1989)", 35], ["Knocked Up (2007)", 28], ["Indiana Jones and the Temple of Doom (1984)", 28], ["Up (2009)", 175], ["X-Men: The Last Stand (2006)", 150], ["Harry Potter and the Prisoner of Azkaban (2004)", 130]]], "sortie": ["Année de sortie américaine du film", "", [["The Shawshank Redemption · Frank Darabont", 1994], ["The Dark Knight · Christopher Nolan", 2008], ["Pulp Fiction · Quentin Tarantino", 1994], ["The Godfather · Francis Ford Coppola", 1972], ["The Lord of the Rings: The Fellowship of the Ring · Peter Jackson", 2001], ["Fight Club · David Fincher", 1999], ["The Lord of the Rings: The Return of the King · Peter Jackson", 2003], ["The Lord of the Rings: The Two Towers · Peter Jackson", 2002], ["Forrest Gump · Robert Zemeckis", 1994], ["American Beauty · Sam Mendes", 1999], ["Gladiator · Ridley Scott", 2000], ["Se7en · David Fincher", 1995], ["Schindler's List · Steven Spielberg", 1993], ["Memento · Christopher Nolan", 2001], ["Batman Begins · Christopher Nolan", 2005], ["Saving Private Ryan · Steven Spielberg", 1998], ["The Usual Suspects · Bryan Singer", 1995], ["The Departed · Martin Scorsese", 2006], ["Avatar · James Cameron", 2009], ["The Godfather: Part II · Francis Ford Coppola", 1974], ["The Silence of the Lambs · Jonathan Demme", 1991], ["Raiders of the Lost Ark · Steven Spielberg", 1981], ["Titanic · James Cameron", 1997], ["Braveheart · Mel Gibson", 1995], ["The Sixth Sense · M. Night Shyamalan", 1999], ["Terminator 2: Judgment Day · James Cameron", 1991], ["Pirates of the Caribbean: The Curse of the Black Pearl · Gore Verbinski", 2003], ["Kill Bill: Volume 1 · Quentin Tarantino", 2003], ["Goodfellas · Martin Scorsese", 1990], ["V for Vendetta · James McTeigue", 2006], ["Eternal Sunshine of the Spotless Mind · Michel Gondry", 2004], ["One Flew Over the Cuckoo's Nest · Milos Forman", 1975], ["Reservoir Dogs · Quentin Tarantino", 1992], ["Donnie Darko · Richard Kelly", 2001], ["The Prestige · Christopher Nolan", 2006], ["Back to the Future · Robert Zemeckis", 1985], ["The Green Mile · Frank Darabont", 1999], ["Transformers · Michael Bay", 2007], ["Inception · Christopher Nolan", 2010], ["Blade Runner · Ridley Scott", 1982], ["Requiem for a Dream · Darren Aronofsky", 2000], ["Kill Bill: Volume 2 · Quentin Tarantino", 2004], ["WALL-E · Andrew Stanton", 2008], ["Alien · Ridley Scott", 1979], ["The Terminator · James Cameron", 1984], ["Inglourious Basterds · Quentin Tarantino", 2009], ["The Shining · Stanley Kubrick", 1980], ["Slumdog Millionaire · Danny Boyle", 2008], ["Iron Man · Jon Favreau", 2008], ["Snatch · Guy Ritchie", 2000], ["Apocalypse Now · Francis Ford Coppola", 1979], ["Casino Royale · John Huston", 1967], ["Casino Royale · Martin Campbell", 2006], ["Indiana Jones and the Last Crusade · Steven Spielberg", 1989], ["Twelve Monkeys · Terry Gilliam", 1995], ["Casablanca · Michael Curtiz", 1941], ["Spider-Man · Sam Raimi", 2002], ["Cidade de Deus · Katia Lund", 2003], ["L.A. Confidential · Curtis Hanson", 1997], ["Finding Nemo · Andrew Stanton", 2003], ["Shrek · Andrew Adamson", 2001], ["2001: A Space Odyssey · Stanley Kubrick", 1968], ["The Incredibles · Brad Bird", 2004], ["Children of Men · Alfonso Cuaron", 2006], ["The Truman Show · Peter Weir", 1998], ["Taxi Driver · Martin Scorsese", 1976], ["El Laberinto del Fauno · Guillermo Del Toro", 2006], ["I am Legend · Francis Lawrence", 2007], ["Scarface · Brian De Palma", 1983], ["District 9 · Neill Blomkamp", 2009], ["Jurassic Park · Steven Spielberg", 1993], ["Jurassic Park 3 · Joe Johnston", 2001], ["Toy Story · John Lasseter", 1995], ["Trainspotting · Danny Boyle", 1996], ["Pirates of the Caribbean: Dead Man's Chest · Gore Verbinski", 2006], ["Good Will Hunting · Gus Van Sant", 1987], ["Juno · Jason Reitman", 2007], ["Independence Day · Roland Emmerich", 1996], ["The Bourne Ultimatum · Paul Greengrass", 2007], ["Spider-Man 2 · Sam Raimi", 2004], ["Spider-Man 3 · Sam Raimi", 2007], ["Million Dollar Baby · Clint Eastwood", 2004], ["Big Fish · Tim Burton", 2003], ["Ocean's Eleven · Steven Soderbergh", 2001], ["Jaws · Steven Spielberg", 1975], ["The Curious Case of Benjamin Button · David Fincher", 2008], ["Cloverfield · Matt Reeves", 2008], ["Minority Report · Steven Spielberg", 2002], ["Indiana Jones and the Kingdom of the Crystal Skull · Steven Spielberg", 2008], ["Groundhog Day · Harold Ramis", 1993], ["Shaun of the Dead · Edgar Wright", 2004], ["The Pianist · Roman Polanski", 2002], ["Superbad · Greg Mottola", 2007], ["Star Trek · J.J. Abrams", 2009], ["Pirates of the Caribbean: At World's End · Gore Verbinski", 2007], ["King Kong · John Guillermin", 1976], ["King Kong · Peter Jackson", 2005], ["Watchmen · Zack Snyder", 2009], ["Harry Potter and the Sorcerer's Stone · Chris Columbus", 2001], ["Ratatouille · Brad Bird", 2007], ["The Fifth Element · Luc Besson", 1997], ["Lost in Translation · Sofia Coppola", 2003], ["Live Free or Die Hard · Len Wiseman", 2007], ["Hot Fuzz · Edgar Wright", 2007], ["Troy · Wolfgang Petersen", 2004], ["The Hangover · Todd Phillips", 2009], ["A Beautiful Mind · Ron Howard", 2001], ["The Princess Bride · Rob Reiner", 1987], ["The Bourne Identity · Doug Liman", 2002], ["Magnolia · Paul Thomas Anderson", 1999], ["X-Men · Bryan Singer", 2000], ["Harry Potter and the Chamber of Secrets · Chris Columbus", 2002], ["Men in Black · Barry Sonnenfeld", 1997], ["Mystic River · Clint Eastwood", 2003], ["Toy Story 2 · John Lasseter", 1999], ["12 Angry Men · Sidney Lumet", 1957], ["Blood Diamond · Edward Zwick", 2006], ["The Simpsons Movie · David Silverman", 2007], ["The Da Vinci Code · Ron Howard", 2006], ["Brokeback Mountain · Ang Lee", 2005], ["American Gangster · Ridley Scott", 2007], ["Being John Malkovich · Spike Jonze", 1999], ["Gangs of New York · Martin Scorsese", 2002], ["X2 · Bryan Singer", 2003], ["Harry Potter and the Goblet of Fire · Mike Newell", 2005], ["Signs · M. Night Shyamalan", 2002], ["Batman · Tim Burton", 1989], ["Knocked Up · Judd Apatow", 2007], ["Indiana Jones and the Temple of Doom · Steven Spielberg", 1984], ["Up · Pete Docter", 2009], ["X-Men: The Last Stand · Brett Ratner", 2006], ["Harry Potter and the Prisoner of Azkaban · Alfonso Cuaron", 2004], ["Platoon · Oliver Stone", 1986], ["Casino · Martin Scorsese", 1995], ["The Rock · Michael Bay", 1996], ["Terminator 3: Rise of the Machines · Jonathan Mostow", 2003], ["Sleepy Hollow · Tim Burton", 1999], ["Serenity · Joss Whedon", 2005], ["American Pie · Paul Weitz", 1999], ["Rain Man · Barry Levinson", 1988], ["The Last Samurai · Edward Zwick", 2003], ["Shutter Island · Martin Scorsese", 2010], ["Collateral · Michael Mann", 2004], ["ET: The Extra-Terrestrial · Steven Spielberg", 1982], ["Tropic Thunder · Ben Stiller", 2008], ["The Bourne Supremacy · Paul Greengrass", 2004], ["Harry Potter and the Order of the Phoenix · David Yates", 2007], ["28 Days Later... · Danny Boyle", 2003], ["The Exorcist · William Friedkin", 1973], ["Mulholland Drive · David Lynch", 2001], ["Cast Away · Robert Zemeckis", 2000], ["Superman Returns · Bryan Singer", 2006], ["Edward Scissorhands · Tim Burton", 1990], ["Charlie and the Chocolate Factory · Tim Burton", 2005], ["Face/Off · John Woo", 1997], ["It's a Wonderful Life · Frank Capra", 1945], ["Hancock · Peter Berg", 2008], ["Dogma · Kevin Smith", 1999], ["Into the Wild · Sean Penn", 2007], ["American Psycho · Mary Harron", 2000]]], "hit": ["Billboard Hot 100 · rang annuel aux États-Unis", "ᵉ", [["Bridge Over Troubled Water · 1970", 1], ["Raindrops Keep Fallin' on My Head · 1970", 4], ["I'll Be There · 1970", 7], ["Band of Gold · 1970", 10], ["Make It with You · 1970", 13], ["Cracklin' Rosie · 1970", 17], ["Spill the Wine · 1970", 20], ["Lay Down (Candles in the Rain) · 1970", 23], ["Which Way You Goin' Billy? · 1970", 26], ["Julie, Do Ya Love Me · 1970", 29], ["Ride Captain Ride · 1970", 32], ["Patches · 1970", 35], ["Something's Burning · 1970", 38], ["The Long and Winding Road · 1970", 41], ["Hey There Lonely Girl · 1970", 44], ["Tighter, Tighter · 1970", 47], ["Love Land · 1970", 50], ["Philadelphia Freedom · 1975", 3], ["Some Kind of Wonderful · 1975", 6], ["Laughter in the Rain · 1975", 9], ["Jive Talkin' · 1975", 12], ["Kung Fu Fighting · 1975", 15], ["(Hey Won't You Play) Another Somebody Done Somebody Wrong Song · 1975", 18], ["Pick Up the Pieces · 1975", 21], ["Why Can't We Be Friends? · 1975", 24], ["Wasted Days and Wasted Nights · 1975", 27], ["Jackie Blue · 1975", 30], ["Please Mr. Postman · 1975", 33], ["Mandy · 1975", 36], ["Cat's in the Cradle · 1975", 39], ["Listen to What the Man Said · 1975", 42], ["Fallin' in Love · 1975", 45], ["Chevy Van · 1975", 48], ["Call Me · 1980", 1], ["Rock with You · 1980", 4], ["Coming Up · 1980", 7], ["The Rose · 1980", 10], ["Cruisin · 1980", 13], ["Ride Like the Wind · 1980", 17], ["Babe · 1980", 20], ["Still · 1980", 23], ["Steal Away · 1980", 26], ["Let's Get Serious · 1980", 30], ["Longer · 1980", 33], ["Take Your Time (Do It Right) · 1980", 37], ["Pop Muzik · 1980", 40], ["Send One Your Love · 1980", 43], ["Stomp! · 1980", 46], ["Better Love Next Time · 1980", 49], ["Like a Virgin · 1985", 2], ["I Feel for You · 1985", 5], ["Money for Nothing · 1985", 8], ["Everytime You Go Away · 1985", 11], ["We Built This City · 1985", 14], ["Cherish · 1985", 17], ["We Are the World · 1985", 20], ["Saving All My Love for You · 1985", 23], ["Cool It Now · 1985", 26], ["Lovergirl · 1985", 29], ["Rhythm of the Night · 1985", 32], ["A View to a Kill · 1985", 35], ["Neutron Dance · 1985", 38], ["Things Can Only Get Better · 1985", 41], ["Never Surrender · 1985", 44], ["You Give Good Love · 1985", 47], ["Separate Lives · 1985", 50], ["Nothing Compares 2 U · 1990", 3], ["Vision of Love · 1990", 6], ["Cradle of Love · 1990", 9], ["How Am I Supposed to Live Without You · 1990", 12], ["Escapade · 1990", 15], ["Black Velvet · 1990", 18], ["All Around the World · 1990", 21], ["She Ain't Worth It · 1990", 24], ["(Can't Live Without Your) Love and Affection · 1990", 27], ["Two to Make It Right · 1990", 30], ["Step by Step · 1990", 33], ["I Don't Have the Heart · 1990", 36], ["I'll Be Your Everything · 1990", 39], ["Back to Life (However Do You Want Me) · 1990", 42], ["Ice Ice Baby · 1990", 45], ["With Every Beat of My Heart · 1990", 48], ["Gangsta's Paradise · 1995", 1], ["On Bended Knee · 1995", 5], ["Take a Bow · 1995", 8], ["I Know · 1995", 11], ["Run-Around · 1995", 14], ["Always · 1995", 17], ["You Are Not Alone · 1995", 21], ["Candy Rain · 1995", 25], ["Red Light Special · 1995", 28], ["Colors of the Wind · 1995", 31], ["If You Love Me · 1995", 34], ["Baby · 1995", 37], ["He's Mine · 1995", 40], ["I'm the Only One · 1995", 44], ["Sukiyaki · 1995", 48], ["Breathe · 2000", 1], ["I Wanna Know · 2000", 4], ["I Knew I Loved You · 2000", 7], ["He Wasn't Man Enough · 2000", 10], ["Jumpin', Jumpin' · 2000", 13], ["There You Go · 2000", 16], ["What a Girl Wants · 2000", 19], ["You Sang to Me · 2000", 22], ["I Try · 2000", 26], ["Country Grammar (Hot Shit) · 2000", 29], ["Hot Boyz · 2000", 32], ["Absolutely (Story of a Girl) · 2000", 35], ["Come On Over Baby (All I Want Is You) · 2000", 38], ["The Way You Love Me · 2000", 41], ["I Need You · 2000", 44], ["My Love Is Your Love · 2000", 47], ["Desert Rose · 2000", 50], ["Let Me Love You · 2005", 3], ["Gold Digger · 2005", 6], ["Don't Cha · 2005", 9], ["You and Me · 2005", 12], ["Shake It Off · 2005", 15], ["Pon de Replay · 2005", 18], ["Oh · 2005", 21], ["Hate It or Love It · 2005", 24], ["Breakaway · 2005", 27], ["Like You · 2005", 30], ["Obsession (No Es Amor) · 2005", 33], ["Scars · 2005", 36], ["Holiday · 2005", 39], ["Run It! · 2005", 42], ["Collide · 2005", 45], ["Over and Over · 2005", 48], ["Tik Tok · 2010", 1], ["California Gurls · 2010", 4], ["Love the Way You Lie · 2010", 7], ["Break Your Heart · 2010", 10], ["BedRock · 2010", 13], ["Telephone · 2010", 16], ["Cooler Than Me · 2010", 19], ["DJ Got Us Fallin' in Love · 2010", 22], ["Replay · 2010", 25], ["Your Love Is My Drug · 2010", 28], ["Say Aah · 2010", 31], ["Ridin' Solo · 2010", 34], ["Like a G6 · 2010", 37], ["Club Can't Handle Me · 2010", 40], ["Whatcha Say · 2010", 43], ["Mine · 2010", 46], ["Hard · 2010", 49], ["Thinking Out Loud · 2015", 2], ["Sugar · 2015", 5], ["Watch Me · 2015", 8], ["Can't Feel My Face · 2015", 12], ["Bad Blood · 2015", 15], ["Shake It Off · 2015", 18], ["679 · 2015", 21], ["Post to Be · 2015", 24], ["Good for You · 2015", 27], ["Hotline Bling · 2015", 30], ["What Do You Mean? · 2015", 33], ["Stitches · 2015", 36], ["Time of Our Lives · 2015", 39], ["FourFiveSeconds · 2015", 42], ["Take Your Time · 2015", 45], ["Bitch Better Have My Money · 2015", 48], ["Blinding Lights · 2020", 1], ["Don't Start Now · 2020", 4], ["Life Is Good · 2020", 7], ["Someone You Loved · 2020", 10], ["Whats Poppin · 2020", 13], ["Roxanne · 2020", 16], ["Roses (Imanbek remix) · 2020", 19], ["Falling · 2020", 22], ["Ballin' · 2020", 25], ["Heartless · 2020", 28], ["Good as Hell · 2020", 31], ["Chasin' You · 2020", 34], ["My Oh My · 2020", 37], ["High Fashion · 2020", 40], ["Death Bed · 2020", 43], ["Bad Guy · 2020", 46], ["For the Night · 2020", 49]]], "buts": ["Buts au Mondial masculin hors tirs au but", "buts", [["Brésil · 1930", 5], ["France · 1930", 4], ["Argentine · 1930", 18], ["Uruguay · 1930", 15], ["Mexique · 1930", 4], ["Brésil · 1934", 1], ["France · 1934", 2], ["Argentine · 1934", 2], ["Italie · 1934", 12], ["Espagne · 1934", 4], ["Pays-Bas · 1934", 2], ["Belgique · 1934", 2], ["Suède · 1934", 4], ["Brésil · 1938", 14], ["France · 1938", 4], ["Italie · 1938", 11], ["Belgique · 1938", 1], ["Suède · 1938", 11], ["Brésil · 1950", 22], ["Italie · 1950", 4], ["Angleterre · 1950", 2], ["Espagne · 1950", 10], ["Uruguay · 1950", 15], ["Suède · 1950", 11], ["Mexique · 1950", 2], ["Brésil · 1954", 8], ["France · 1954", 3], ["Italie · 1954", 6], ["Angleterre · 1954", 8], ["Belgique · 1954", 5], ["Uruguay · 1954", 16], ["Mexique · 1954", 2], ["Brésil · 1958", 16], ["France · 1958", 23], ["Argentine · 1958", 5], ["Angleterre · 1958", 4], ["Suède · 1958", 12], ["Mexique · 1958", 1], ["Brésil · 1962", 14], ["Argentine · 1962", 2], ["Italie · 1962", 3], ["Angleterre · 1962", 5], ["Espagne · 1962", 2], ["Uruguay · 1962", 4], ["Mexique · 1962", 3], ["Brésil · 1966", 4], ["France · 1966", 2], ["Argentine · 1966", 4], ["Italie · 1966", 2], ["Angleterre · 1966", 11], ["Portugal · 1966", 17], ["Espagne · 1966", 4], ["Uruguay · 1966", 2], ["Mexique · 1966", 1], ["Brésil · 1970", 19], ["Italie · 1970", 10], ["Angleterre · 1970", 4], ["Maroc · 1970", 2], ["Belgique · 1970", 4], ["Uruguay · 1970", 4], ["Suède · 1970", 2], ["Mexique · 1970", 6], ["Brésil · 1974", 6], ["Argentine · 1974", 9], ["Italie · 1974", 5], ["Pays-Bas · 1974", 15], ["Uruguay · 1974", 1], ["Suède · 1974", 7], ["Brésil · 1978", 10], ["France · 1978", 5], ["Argentine · 1978", 15], ["Italie · 1978", 9], ["Espagne · 1978", 2], ["Pays-Bas · 1978", 15], ["Suède · 1978", 1], ["Mexique · 1978", 2], ["Brésil · 1982", 15], ["France · 1982", 16], ["Argentine · 1982", 8], ["Algérie · 1982", 5], ["Italie · 1982", 12], ["Angleterre · 1982", 6], ["Espagne · 1982", 4], ["Belgique · 1982", 3], ["Brésil · 1986", 10], ["France · 1986", 12], ["Argentine · 1986", 14], ["Algérie · 1986", 1], ["Italie · 1986", 5], ["Angleterre · 1986", 7], ["Portugal · 1986", 2], ["Espagne · 1986", 11], ["Maroc · 1986", 3], ["Belgique · 1986", 12], ["Uruguay · 1986", 2], ["Mexique · 1986", 6], ["Brésil · 1990", 4], ["Argentine · 1990", 5], ["Italie · 1990", 10], ["Angleterre · 1990", 8], ["Espagne · 1990", 6], ["Pays-Bas · 1990", 3], ["Belgique · 1990", 6], ["Uruguay · 1990", 2], ["Suède · 1990", 3], ["Brésil · 1994", 11], ["Argentine · 1994", 8], ["Italie · 1994", 8], ["Espagne · 1994", 10], ["Maroc · 1994", 2], ["Pays-Bas · 1994", 8], ["Belgique · 1994", 4], ["Suède · 1994", 15], ["Mexique · 1994", 4], ["Brésil · 1998", 14], ["France · 1998", 15], ["Argentine · 1998", 10], ["Italie · 1998", 8], ["Angleterre · 1998", 7], ["Espagne · 1998", 8], ["Maroc · 1998", 5], ["Pays-Bas · 1998", 13], ["Belgique · 1998", 3], ["Croatie · 1998", 11], ["Mexique · 1998", 8], ["Japon · 1998", 1], ["Brésil · 2002", 18], ["Argentine · 2002", 2], ["Italie · 2002", 5], ["Angleterre · 2002", 6], ["Portugal · 2002", 6], ["Espagne · 2002", 10], ["Belgique · 2002", 6], ["Uruguay · 2002", 4], ["Croatie · 2002", 2], ["Suède · 2002", 5], ["Mexique · 2002", 4], ["Japon · 2002", 5], ["Brésil · 2006", 10], ["France · 2006", 9], ["Argentine · 2006", 11], ["Italie · 2006", 12], ["Angleterre · 2006", 6], ["Portugal · 2006", 7], ["Espagne · 2006", 9], ["Pays-Bas · 2006", 3], ["Croatie · 2006", 2], ["Suède · 2006", 3], ["Mexique · 2006", 5], ["Japon · 2006", 2], ["Brésil · 2010", 9], ["France · 2010", 1], ["Argentine · 2010", 10], ["Italie · 2010", 4], ["Angleterre · 2010", 3], ["Portugal · 2010", 7], ["Espagne · 2010", 8], ["Pays-Bas · 2010", 12], ["Uruguay · 2010", 11], ["Mexique · 2010", 4], ["Japon · 2010", 4], ["Brésil · 2014", 11], ["France · 2014", 10], ["Argentine · 2014", 8], ["Algérie · 2014", 7], ["Italie · 2014", 2], ["Angleterre · 2014", 2], ["Portugal · 2014", 4], ["Espagne · 2014", 4], ["Pays-Bas · 2014", 15], ["Belgique · 2014", 6], ["Uruguay · 2014", 4], ["Croatie · 2014", 6], ["Mexique · 2014", 5], ["Japon · 2014", 2], ["Brésil · 2018", 8], ["France · 2018", 14], ["Argentine · 2018", 6], ["Angleterre · 2018", 12], ["Portugal · 2018", 6], ["Espagne · 2018", 7], ["Maroc · 2018", 2], ["Belgique · 2018", 16], ["Uruguay · 2018", 7], ["Croatie · 2018", 14], ["Suède · 2018", 6], ["Mexique · 2018", 3], ["Japon · 2018", 6], ["Brésil · 2022", 8], ["France · 2022", 16], ["Argentine · 2022", 15], ["Angleterre · 2022", 13], ["Portugal · 2022", 12], ["Espagne · 2022", 9], ["Maroc · 2022", 6], ["Pays-Bas · 2022", 10], ["Belgique · 2022", 1], ["Uruguay · 2022", 2], ["Croatie · 2022", 8], ["Mexique · 2022", 2], ["Japon · 2022", 5]]], "romain": ["Valeur en chiffres romains", "", [["CLXIX", 169], ["CDXLVIII", 448], ["CCCVII", 307], ["DCXXXI", 631], ["MCDXLI", 1441], ["CDXCVIII", 498], ["MXXVII", 1027], ["LX", 60], ["MCDLXXXVI", 1486], ["LXXXIX", 89], ["CCXVI", 216], ["DCLXXVI", 676], ["MLIII", 1053], ["DCLXXXVII", 687], ["CXXVII", 127], ["MLXXXI", 1081], ["MCDXXV", 1425], ["CMLXXI", 971], ["DCCLXX", 770], ["MCCXLII", 1242], ["XII", 12], ["MCXXI", 1121], ["MDLVII", 1557], ["CCLXIX", 269], ["MLXXXV", 1085], ["XXX", 30], ["MV", 1005], ["MDVII", 1507], ["MDXCIV", 1594], ["CDXXVI", 426], ["DC", 600], ["CDXXIV", 424], ["CMXXIV", 924], ["CLXXVII", 177], ["DCXCV", 695], ["CCLVIII", 258], ["LXXXIII", 83], ["MLXXXVII", 1087], ["CCXL", 240], ["MDI", 1501], ["CCCXXXVII", 337], ["CMIX", 909], ["LII", 52], ["DCCCXCIV", 894], ["CXII", 112], ["MCXLVIII", 1148], ["DCCXXXIV", 734], ["CDLXXV", 475], ["CCCXLV", 345], ["CMLXIX", 969], ["DCXLV", 645], ["MDII", 1502], ["MXIX", 1019], ["CCCLIV", 354], ["MCV", 1105], ["MDXXIII", 1523], ["DCXXIII", 623], ["MCLXXV", 1175], ["MCXC", 1190], ["CLXXIX", 179], ["MDLXXXVIII", 1588], ["LXXVIII", 78], ["MCCXIII", 1213], ["DCV", 605], ["CDLXXX", 480], ["DCI", 601], ["DCLXXXV", 685], ["CLXXII", 172], ["DX", 510], ["MCCCLXVIII", 1368], ["DCCCXXXI", 831], ["DCIII", 603], ["DCCCLXXXIV", 884], ["MCDXXXVII", 1437], ["CLIII", 153], ["CMLXXXVII", 987], ["XXIX", 29], ["CCCLXXIX", 379], ["CMXXIII", 923], ["CCCXLIV", 344], ["MCDXLIX", 1449], ["CXCVII", 197], ["CXXXVIII", 138], ["CCLXXXI", 281], ["MCCCLXVI", 1366], ["DXLIII", 543], ["CIX", 109], ["MCXLI", 1141], ["DCXXIX", 629], ["CCCIX", 309], ["DCCXCVIII", 798], ["CXXV", 125], ["CDVII", 407], ["MCCXVIII", 1218], ["LXXXV", 85], ["MXIII", 1013], ["XXIV", 24], ["MXLIII", 1043], ["MCDXXI", 1421], ["DCLXXXI", 681], ["DCCXLIX", 749], ["MXVIII", 1018], ["CMXCI", 991], ["DXXII", 522], ["MCCLXXVI", 1276]]], "horloge": ["Durée totale", "min", [["13 500 secondes", 225], ["5 h 28", 328], ["19 200 secondes", 320], ["2 h 59", 179], ["10 500 secondes", 175], ["4 h 16", 256], ["15 120 secondes", 252], ["4 h 09", 249], ["9 540 secondes", 159], ["5 h 21", 321], ["7 500 secondes", 125], ["3 h 59", 239], ["20 520 secondes", 342], ["2 h 10", 130], ["11 160 secondes", 186], ["1 h 00", 60], ["18 900 secondes", 315], ["1 h 14", 74], ["6 900 secondes", 115], ["5 h 34", 334], ["8 700 secondes", 145], ["3 h 41", 221], ["16 380 secondes", 273], ["5 h 45", 345], ["17 580 secondes", 293], ["4 h 25", 265], ["6 120 secondes", 102], ["3 h 43", 223], ["16 920 secondes", 282], ["5 h 29", 329], ["14 820 secondes", 247], ["3 h 35", 215], ["19 380 secondes", 323], ["2 h 47", 167], ["7 560 secondes", 126], ["4 h 19", 259], ["14 220 secondes", 237], ["3 h 29", 209], ["7 620 secondes", 127], ["3 h 03", 183], ["14 040 secondes", 234], ["4 h 52", 292], ["9 180 secondes", 153], ["2 h 36", 156], ["4 980 secondes", 83], ["4 h 30", 270], ["20 640 secondes", 344], ["1 h 08", 68], ["19 080 secondes", 318], ["4 h 43", 283], ["6 360 secondes", 106], ["4 h 46", 286], ["19 800 secondes", 330], ["1 h 12", 72], ["17 100 secondes", 285], ["3 h 33", 213], ["14 640 secondes", 244], ["1 h 50", 110], ["13 920 secondes", 232], ["3 h 15", 195], ["18 180 secondes", 303], ["2 h 22", 142], ["18 360 secondes", 306], ["1 h 56", 116], ["5 340 secondes", 89], ["2 h 42", 162], ["8 460 secondes", 141], ["1 h 48", 108], ["13 620 secondes", 227], ["1 h 39", 99], ["7 080 secondes", 118], ["3 h 38", 218], ["10 380 secondes", 173], ["5 h 32", 332], ["19 560 secondes", 326], ["5 h 09", 309], ["3 960 secondes", 66], ["1 h 01", 61], ["10 680 secondes", 178], ["2 h 04", 124], ["3 840 secondes", 64], ["3 h 20", 200], ["4 620 secondes", 77], ["1 h 33", 93], ["8 940 secondes", 149], ["1 h 21", 81], ["14 760 secondes", 246], ["1 h 30", 90], ["11 280 secondes", 188], ["4 h 58", 298], ["13 980 secondes", 233], ["2 h 26", 146], ["20 580 secondes", 343], ["5 h 22", 322], ["4 740 secondes", 79]]], "calcul": ["Résultat du calcul", "", [["4 × 13", 52], ["4 × 14", 56], ["4 × 15", 60], ["4 × 16", 64], ["4 × 17", 68], ["4 × 18", 72], ["4 × 19", 76], ["4 × 20", 80], ["4 × 21", 84], ["5 × 13", 65], ["5 × 14", 70], ["5 × 15", 75], ["5 × 16", 80], ["5 × 17", 85], ["5 × 18", 90], ["5 × 19", 95], ["5 × 20", 100], ["5 × 21", 105], ["6 × 13", 78], ["6 × 14", 84], ["6 × 15", 90], ["6 × 16", 96], ["6 × 17", 102], ["6 × 18", 108], ["6 × 19", 114], ["6 × 20", 120], ["6 × 21", 126], ["7 × 13", 91], ["7 × 14", 98], ["7 × 15", 105], ["7 × 16", 112], ["7 × 17", 119], ["7 × 18", 126], ["7 × 19", 133], ["7 × 20", 140], ["7 × 21", 147], ["8 × 13", 104], ["8 × 14", 112], ["8 × 15", 120], ["8 × 16", 128], ["8 × 17", 136], ["8 × 18", 144], ["8 × 19", 152], ["8 × 20", 160], ["8 × 21", 168], ["9 × 13", 117], ["9 × 14", 126], ["9 × 15", 135], ["9 × 16", 144], ["9 × 17", 153], ["9 × 18", 162], ["9 × 19", 171], ["9 × 20", 180], ["9 × 21", 189], ["10 × 13", 130], ["10 × 14", 140], ["10 × 15", 150], ["10 × 16", 160], ["10 × 17", 170], ["10 × 18", 180], ["10 × 19", 190], ["10 × 20", 200], ["10 × 21", 210], ["11 × 13", 143], ["11 × 14", 154], ["11 × 15", 165], ["11 × 16", 176], ["11 × 17", 187], ["11 × 18", 198], ["11 × 19", 209], ["11 × 20", 220], ["11 × 21", 231], ["12 × 13", 156], ["12 × 14", 168], ["12 × 15", 180], ["12 × 16", 192], ["12 × 17", 204], ["12 × 18", 216], ["12 × 19", 228], ["12 × 20", 240], ["12 × 21", 252], ["13 × 13", 169], ["13 × 14", 182], ["13 × 15", 195], ["13 × 16", 208], ["13 × 17", 221], ["13 × 18", 234], ["13 × 19", 247], ["13 × 20", 260], ["13 × 21", 273], ["14 × 14", 196], ["14 × 15", 210], ["14 × 16", 224], ["14 × 17", 238], ["14 × 18", 252], ["14 × 19", 266], ["14 × 20", 280], ["14 × 21", 294], ["15 × 15", 225], ["15 × 16", 240], ["15 × 17", 255], ["15 × 18", 270], ["15 × 19", 285], ["15 × 20", 300], ["15 × 21", 315]]], "puiss": ["Valeur de la puissance", "", [["2²", 4], ["2³", 8], ["2⁴", 16], ["2⁵", 32], ["3²", 9], ["3³", 27], ["3⁴", 81], ["3⁵", 243], ["4²", 16], ["4³", 64], ["4⁴", 256], ["4⁵", 1024], ["5²", 25], ["5³", 125], ["5⁴", 625], ["5⁵", 3125], ["6²", 36], ["6³", 216], ["6⁴", 1296], ["6⁵", 7776], ["7²", 49], ["7³", 343], ["7⁴", 2401], ["7⁵", 16807], ["8²", 64], ["8³", 512], ["8⁴", 4096], ["8⁵", 32768], ["9²", 81], ["9³", 729], ["9⁴", 6561], ["9⁵", 59049], ["10²", 100], ["10³", 1000], ["10⁴", 10000], ["10⁵", 100000], ["11²", 121], ["11³", 1331], ["11⁴", 14641], ["12²", 144], ["12³", 1728], ["12⁴", 20736], ["13²", 169], ["13³", 2197], ["13⁴", 28561], ["14²", 196], ["14³", 2744], ["14⁴", 38416], ["15²", 225], ["15³", 3375], ["15⁴", 50625], ["16²", 256], ["16³", 4096], ["16⁴", 65536], ["17²", 289], ["17³", 4913], ["17⁴", 83521], ["18²", 324], ["18³", 5832], ["19²", 361], ["19³", 6859], ["20²", 400], ["20³", 8000]]], "vitesse": ["Distance parcourue à vitesse constante", "km", [["30 km/h pendant 12 min", 6], ["30 km/h pendant 24 min", 12], ["30 km/h pendant 36 min", 18], ["30 km/h pendant 48 min", 24], ["30 km/h pendant 60 min", 30], ["30 km/h pendant 72 min", 36], ["30 km/h pendant 90 min", 45], ["30 km/h pendant 120 min", 60], ["30 km/h pendant 150 min", 75], ["40 km/h pendant 12 min", 8], ["40 km/h pendant 24 min", 16], ["40 km/h pendant 36 min", 24], ["40 km/h pendant 48 min", 32], ["40 km/h pendant 60 min", 40], ["40 km/h pendant 72 min", 48], ["40 km/h pendant 90 min", 60], ["40 km/h pendant 120 min", 80], ["40 km/h pendant 150 min", 100], ["50 km/h pendant 12 min", 10], ["50 km/h pendant 24 min", 20], ["50 km/h pendant 36 min", 30], ["50 km/h pendant 48 min", 40], ["50 km/h pendant 60 min", 50], ["50 km/h pendant 72 min", 60], ["50 km/h pendant 90 min", 75], ["50 km/h pendant 120 min", 100], ["50 km/h pendant 150 min", 125], ["60 km/h pendant 12 min", 12], ["60 km/h pendant 24 min", 24], ["60 km/h pendant 36 min", 36], ["60 km/h pendant 48 min", 48], ["60 km/h pendant 60 min", 60], ["60 km/h pendant 72 min", 72], ["60 km/h pendant 90 min", 90], ["60 km/h pendant 120 min", 120], ["60 km/h pendant 150 min", 150], ["70 km/h pendant 12 min", 14], ["70 km/h pendant 24 min", 28], ["70 km/h pendant 36 min", 42], ["70 km/h pendant 48 min", 56], ["70 km/h pendant 60 min", 70], ["70 km/h pendant 72 min", 84], ["70 km/h pendant 90 min", 105], ["70 km/h pendant 120 min", 140], ["70 km/h pendant 150 min", 175], ["80 km/h pendant 12 min", 16], ["80 km/h pendant 24 min", 32], ["80 km/h pendant 36 min", 48], ["80 km/h pendant 48 min", 64], ["80 km/h pendant 60 min", 80], ["80 km/h pendant 72 min", 96], ["80 km/h pendant 90 min", 120], ["80 km/h pendant 120 min", 160], ["80 km/h pendant 150 min", 200], ["90 km/h pendant 12 min", 18], ["90 km/h pendant 24 min", 36], ["90 km/h pendant 36 min", 54], ["90 km/h pendant 48 min", 72], ["90 km/h pendant 60 min", 90], ["90 km/h pendant 72 min", 108], ["90 km/h pendant 90 min", 135], ["90 km/h pendant 120 min", 180], ["90 km/h pendant 150 min", 225], ["100 km/h pendant 12 min", 20], ["100 km/h pendant 24 min", 40], ["100 km/h pendant 36 min", 60], ["100 km/h pendant 48 min", 80], ["100 km/h pendant 60 min", 100], ["100 km/h pendant 72 min", 120], ["100 km/h pendant 90 min", 150], ["100 km/h pendant 120 min", 200], ["100 km/h pendant 150 min", 250], ["110 km/h pendant 12 min", 22], ["110 km/h pendant 24 min", 44], ["110 km/h pendant 36 min", 66], ["110 km/h pendant 48 min", 88], ["110 km/h pendant 60 min", 110], ["110 km/h pendant 72 min", 132], ["110 km/h pendant 90 min", 165], ["110 km/h pendant 120 min", 220], ["110 km/h pendant 150 min", 275], ["120 km/h pendant 12 min", 24], ["120 km/h pendant 24 min", 48], ["120 km/h pendant 36 min", 72], ["120 km/h pendant 48 min", 96], ["120 km/h pendant 60 min", 120], ["120 km/h pendant 72 min", 144], ["120 km/h pendant 90 min", 180], ["120 km/h pendant 120 min", 240], ["120 km/h pendant 150 min", 300], ["130 km/h pendant 12 min", 26], ["130 km/h pendant 24 min", 52], ["130 km/h pendant 36 min", 78], ["130 km/h pendant 48 min", 104], ["130 km/h pendant 60 min", 130], ["130 km/h pendant 72 min", 156], ["130 km/h pendant 90 min", 195], ["130 km/h pendant 120 min", 260], ["130 km/h pendant 150 min", 325]]], "scrabble": ["Scrabble français · points hors bonus", "pts", [["CROCODILE", 14], ["PARAPLUIE", 13], ["TOURNESOL", 9], ["AVALANCHE", 17], ["TONNERRE", 8], ["SAXOPHONE", 23], ["HARMONICA", 15], ["COURGETTE", 12], ["AUBERGINE", 12], ["ARTICHAUT", 14], ["CORNICHON", 16], ["BRACELET", 12], ["CEINTURE", 10], ["CASQUETTE", 18], ["LUNETTES", 8], ["CARAMBOLE", 14], ["SCHNITZEL", 23], ["MANDARINE", 11], ["LENTILLES", 9], ["CARDAMOME", 14], ["BOUQUETIN", 18], ["CARBONARA", 13], ["MADELEINE", 11], ["MANGOUSTE", 11], ["GUACAMOLE", 13], ["CONCOMBRE", 16], ["CORNEMUSE", 12], ["ROSSIGNOL", 10], ["TARENTULE", 9], ["DORYPHORE", 24], ["GUIMBARDE", 14], ["RAMBOUTAN", 12], ["CROISSANT", 11], ["CHAT", 9], ["CHIEN", 10], ["LION", 4], ["TIGRE", 6], ["POMME", 9], ["POIRE", 7], ["MELON", 6], ["RAISIN", 6], ["TABLE", 7], ["LAMPE", 8], ["CHAISE", 11], ["TAPIS", 7], ["PORTE", 7], ["MAIN", 5], ["BRAS", 6], ["BOUCHE", 13], ["JAMBE", 15], ["ARBRE", 7], ["FLEUR", 8], ["PLAGE", 8], ["SABLE", 7], ["LUNE", 4], ["SOLEIL", 6], ["NUAGE", 6], ["AVION", 8], ["JUPE", 13], ["ROBE", 6], ["VESTE", 8], ["PULL", 6], ["SHORT", 8], ["LIVRE", 8], ["STYLO", 14], ["GOMME", 8], ["CRAIE", 7], ["POMELO", 9], ["PAON", 6], ["PIZZA", 25], ["PAELLA", 8], ["KAKI", 22], ["NAAN", 4], ["AIGLE", 6], ["NANDOU", 7], ["GOYAVE", 19], ["MORSE", 6], ["RENNE", 5], ["TRUITE", 6], ["MANGUE", 8], ["RATEL", 5], ["AVIRON", 9], ["TACOS", 7], ["CONGAS", 9], ["MORUE", 6], ["ROTULE", 6], ["HERTZ", 17], ["MOUTON", 7], ["PRUNE", 7], ["ORGUE", 6], ["LAITUE", 6], ["SAUMON", 7], ["SEICHE", 11], ["SUSHI", 8], ["GIRAFE", 10], ["RENARD", 7], ["DAUPHIN", 13], ["TORTUE", 6], ["REQUIN", 13], ["SALADE", 7], ["COUTEAU", 9], ["ASSIETTE", 8], ["POIVRE", 11], ["VOITURE", 10], ["CAMION", 9], ["BATEAU", 8], ["TRAMWAY", 26], ["POMPIER", 12], ["FACTEUR", 12], ["PEINTRE", 9], ["BOULANGER", 12], ["GUITARE", 8], ["VIOLON", 9], ["TAMBOUR", 10], ["TROMPETTE", 12], ["CLAVIER", 12], ["FROMAGE", 12], ["CHOCOLAT", 15], ["CAROTTE", 9], ["ANANAS", 6], ["CERISE", 8], ["VOLCAN", 11], ["MONTAGNE", 10], ["CASCADE", 12], ["BALLON", 8], ["RAQUETTE", 15], ["PISCINE", 11], ["MAILLOT", 8], ["PATINS", 8], ["DARBOUKA", 20], ["PICCOLO", 13], ["SAMOUSSA", 9], ["GORILLE", 8], ["COUSCOUS", 12], ["ANCHOIS", 12], ["CLAVECIN", 15], ["CORBEAU", 11], ["BRETZEL", 18], ["BASILIC", 11], ["TIMBALES", 11], ["GLOUTON", 8], ["KANGOUROU", 19], ["PHYSALIS", 22], ["OUISTITI", 8], ["MANDOLE", 9], ["FENOUIL", 10], ["BAKLAVA", 21], ["CHURROS", 12], ["ARANCINI", 10], ["CIGOGNE", 11], ["MANCHOT", 13], ["OPOSSUM", 10], ["GOULASH", 11], ["NEPTUNE", 9], ["MONARQUE", 16], ["TEMPURA", 10], ["HANDPAN", 13], ["GERBOISE", 11]]], "matches": ["Matchs disputés en phase finale du Mondial masculin de 1930 à 2022", "matchs", [["Brésil", 114], ["France", 73], ["Argentine", 88], ["Algérie", 13], ["Italie", 83], ["Angleterre", 74], ["Portugal", 35], ["Espagne", 67], ["Maroc", 23], ["Pays-Bas", 55], ["Belgique", 51], ["Uruguay", 59], ["Croatie", 30], ["Suède", 51], ["Mexique", 60], ["Japon", 25], ["Corée du Sud", 38], ["Ghana", 15], ["Sénégal", 12], ["Tunisie", 18], ["Cameroun", 26], ["Australie", 20], ["Danemark", 23], ["Grèce", 10], ["Chili", 33], ["Paraguay", 27], ["Nigeria", 21], ["Pologne", 38], ["Norvège", 8], ["Colombie", 22], ["Costa Rica", 21], ["Équateur", 13], ["Pérou", 18], ["Égypte", 7], ["Arabie saoudite", 19], ["Iran", 18], ["Turquie", 10], ["Qatar", 3], ["Hongrie", 32], ["Autriche", 29], ["Roumanie", 21], ["Suisse", 41], ["Écosse", 23], ["Pays de Galles", 8], ["Islande", 3], ["Panama", 3], ["Cuba", 3], ["Haïti", 3], ["Jamaïque", 3], ["Honduras", 9], ["Bulgarie", 26]]], "flechettes": ["Fléchettes · score des trois lancers", "pts", [["Triple 10 + double 19 + simple 6", 74], ["Triple 8 + double 17 + simple 3", 61], ["Triple 4 + double 6 + simple 1", 25], ["Triple 1 + double 8 + simple 11", 30], ["Triple 12 + double 17 + simple 20", 90], ["Triple 6 + double 1 + simple 12", 32], ["Triple 1 + double 20 + simple 18", 61], ["Triple 17 + double 1 + simple 6", 59], ["Triple 4 + double 3 + simple 8", 26], ["Triple 13 + double 19 + simple 16", 93], ["Triple 2 + double 17 + simple 5", 45], ["Triple 15 + double 9 + simple 7", 70], ["Triple 7 + double 10 + simple 3", 44], ["Triple 13 + double 8 + simple 2", 57], ["Triple 11 + double 15 + simple 18", 81], ["Triple 9 + double 5 + simple 7", 44], ["Triple 16 + double 10 + simple 18", 86], ["Triple 4 + double 1 + simple 17", 31], ["Triple 12 + double 15 + simple 5", 71], ["Triple 9 + double 10 + simple 19", 66], ["Triple 8 + double 1 + simple 15", 41], ["Triple 5 + double 20 + simple 2", 57], ["Triple 8 + double 14 + simple 20", 72], ["Triple 3 + double 1 + simple 20", 31], ["Triple 10 + double 5 + simple 20", 60], ["Triple 13 + double 17 + simple 16", 89], ["Triple 12 + double 16 + simple 1", 69], ["Triple 19 + double 16 + simple 13", 102], ["Triple 9 + double 5 + simple 12", 49], ["Triple 12 + double 17 + simple 4", 74], ["Triple 12 + double 13 + simple 7", 69], ["Triple 4 + double 1 + simple 12", 26], ["Triple 19 + double 20 + simple 1", 98], ["Triple 18 + double 19 + simple 9", 101], ["Triple 9 + double 3 + simple 8", 41], ["Triple 20 + double 15 + simple 10", 100], ["Triple 14 + double 1 + simple 4", 48], ["Triple 13 + double 12 + simple 2", 65], ["Triple 3 + double 18 + simple 1", 46], ["Triple 12 + double 14 + simple 7", 71], ["Triple 6 + double 4 + simple 3", 29], ["Triple 18 + double 6 + simple 13", 79], ["Triple 3 + double 6 + simple 18", 39], ["Triple 20 + double 6 + simple 19", 91], ["Triple 5 + double 14 + simple 15", 58], ["Triple 18 + double 20 + simple 13", 107], ["Triple 6 + double 20 + simple 10", 68], ["Triple 5 + double 15 + simple 18", 63], ["Triple 1 + double 4 + simple 6", 17], ["Triple 9 + double 11 + simple 4", 53], ["Triple 17 + double 5 + simple 12", 73], ["Triple 16 + double 5 + simple 18", 76], ["Triple 14 + double 3 + simple 12", 60], ["Triple 14 + double 4 + simple 8", 58], ["Triple 5 + double 15 + simple 8", 53], ["Triple 15 + double 4 + simple 18", 71], ["Triple 7 + double 10 + simple 15", 56], ["Triple 7 + double 11 + simple 8", 51], ["Triple 9 + double 2 + simple 8", 39], ["Triple 14 + double 18 + simple 11", 89], ["Triple 3 + double 17 + simple 15", 58], ["Triple 3 + double 15 + simple 7", 46], ["Triple 3 + double 1 + simple 9", 20], ["Triple 12 + double 14 + simple 4", 68], ["Triple 14 + double 17 + simple 7", 83], ["Triple 3 + double 16 + simple 2", 43], ["Triple 13 + double 15 + simple 14", 83], ["Triple 2 + double 7 + simple 10", 30], ["Triple 6 + double 11 + simple 15", 55], ["Triple 5 + double 16 + simple 15", 62], ["Triple 9 + double 12 + simple 3", 54], ["Triple 10 + double 2 + simple 9", 43], ["Triple 2 + double 16 + simple 5", 43], ["Triple 3 + double 13 + simple 7", 42], ["Triple 7 + double 2 + simple 10", 35], ["Triple 2 + double 15 + simple 12", 48], ["Triple 2 + double 7 + simple 19", 39], ["Triple 16 + double 3 + simple 19", 73], ["Triple 9 + double 3 + simple 6", 39], ["Triple 13 + double 7 + simple 8", 61], ["Triple 17 + double 15 + simple 12", 93], ["Triple 7 + double 1 + simple 15", 38], ["Triple 10 + double 1 + simple 14", 46], ["Triple 10 + double 11 + simple 7", 59], ["Triple 7 + double 15 + simple 14", 65], ["Triple 14 + double 15 + simple 7", 79], ["Triple 18 + double 10 + simple 2", 76], ["Triple 3 + double 5 + simple 6", 25], ["Triple 17 + double 2 + simple 6", 61]]]}
MOTS_INTERDITS = """Algérie/Algeria|Afrique|Alger|Sahara|Mahrez|Maghreb
Pizza|Italie|pâte|fromage|tomate|four
Couscous|semoule|légumes|vendredi|sauce|plat
Ramadan|jeûne|mois|manger|soleil|Aïd
Sahara|désert|sable|chaleur|dune|chameau
Football/foot/soccer|ballon|but|joueur|match|stade
Lion|roi|jungle|crinière|rugir|félin
Éléphant/elephant|trompe|oreille|Afrique|gris|défense
Girafe/giraffe|cou|Afrique|grand|tache|animal
Requin/shark|mer|dent|poisson|attaque|aileron
Dauphin/dolphin|mer|sauter|mammifère|intelligent|nage
Panda|Chine|ours|bambou|noir|blanc
Abeille/bee|miel|piquer|ruche|insecte|fleur
Pingouin/penguin|glace|oiseau|noir|blanc|froid
Banane/banana|jaune|singe|fruit|peau|courbe
Chocolat/chocolate|cacao|lait|noir|tablette|sucre
Café/coffee|boire|matin|tasse|noir|expresso
Hamburger/burger|pain|viande|McDonald’s|frites|steak
Glace/ice cream|froid|cornet|été|vanille|fondre
Pastèque/watermelon|été|rouge|vert|pépin|fruit
Téléphone/phone/smartphone/telephone|appeler|écran|portable|message|numéro
Internet|réseau|Wi-Fi|connexion|web|Google
YouTube|vidéo|abonné|chaîne|rouge|regarder
Instagram|photo|story|réseau|social|abonné
Netflix|série|film|rouge|abonnement|streaming
WhatsApp|message|vert|groupe|appel|téléphone
Google|recherche|moteur|Internet|Chrome|site
PlayStation/PS|console|Sony|manette|jeu|Xbox
Minecraft|cube|bloc|jeu|construction|pioche
Échecs/chess|roi|reine|pion|plateau|mat
Basket-ball/basket/basketball|panier|NBA|ballon|Jordan|dunk
Tennis|raquette|balle|filet|Nadal|court
Piscine/pool/swimming pool|eau|nager|plonger|chlore|été
Avion/plane/airplane/aeroplane|voler|ciel|pilote|aile|aéroport
Train|rail|gare|wagon|voyage|locomotive
Taxi|voiture|chauffeur|jaune|course|transport
Vélo/bicyclette/bike/bicycle|roue|pédale|guidon|selle|cycliste
Ascenseur/elevator/lift|étage|monter|descendre|bouton|escalier
Parapluie/umbrella|pluie|eau|mouillé|ouvrir|abriter
Miroir/mirror|reflet|voir|glace|regarder|salle de bain
Réveil/alarm clock|matin|sonner|dormir|heure|alarme
Frigo/réfrigérateur/fridge/refrigerator|froid|cuisine|aliment|congélateur|porte
Oreiller/pillow|lit|tête|dormir|nuit|coussin
Clé/key|porte|serrure|ouvrir|fermer|maison
Lunettes/glasses|yeux|voir|soleil|verre|vue
Dentiste/dentist|dent|carie|bouche|douleur|médecin
Pompier/firefighter/fireman|feu|camion|rouge|incendie|échelle
Astronaute/astronaut|espace|Lune|fusée|NASA|combinaison
Pyramide/pyramid|Égypte|pharaon|triangle|Gizeh|tombeau
Tour Eiffel/Eiffel Tower|Paris|France|fer|monument|Gustave
Lune/moon|nuit|ciel|Terre|soleil|satellite
Volcan/volcano|lave|éruption|montagne|feu|cratère
Plage/beach|mer|sable|été|soleil|vacances
Cinéma/cinema/movie theater|film|écran|pop-corn|salle|séance
Mariage/wedding|robe|fête|couple|bague|amour
Anniversaire/birthday|gâteau|bougie|cadeau|âge|fête
Guitare/guitar|corde|musique|instrument|jouer|rock
Piano|touche|noir|blanc|musique|instrument
Arc-en-ciel/rainbow|couleur|pluie|soleil|sept|ciel
Oran|Algérie|ouest|raï|ville|Santa Cruz
Tigre/tiger|rayures|félin|orange|animal|sauvage
Zèbre/zebra|rayures|cheval|noir|animal|sauvage
Rhinocéros/rhino|corne|gris|Afrique|animal|sauvage
Hippopotame/hippo|rivière|bouche|Afrique|animal|sauvage
Guépard/cheetah|rapide|course|taches|animal|sauvage
Léopard/leopard|taches|félin|arbre|animal|sauvage
Gorille/gorilla|singe|forêt|puissance|animal|sauvage
Chimpanzé/chimpanzee|singe|banane|humain|animal|sauvage
Kangourou/kangaroo|poche|Australie|sauter|animal|sauvage
Koala|eucalyptus|Australie|arbre|animal|sauvage
Ours/bear|miel|forêt|brun|animal|sauvage
Loup/wolf|hurler|meute|lune|animal|sauvage
Renard/fox|rusé|roux|queue|animal|sauvage
Cerf/deer|bois|forêt|biche|animal|sauvage
Sanglier/boar|cochon|forêt|défense|animal|sauvage
Paresseux/sloth|lent|arbre|dormir|animal|sauvage
Hérisson/hedgehog|piquant|boule|jardin|animal|sauvage
Écureuil/squirrel|noisette|arbre|queue|animal|sauvage
Chameau/camel/bactrian camel|bosses|désert|Sahara|animal|sauvage
Dromadaire/dromedary/arabian camel|bosse|désert|caravane|animal|sauvage
Chat/cat|miauler|moustaches|souris|animal|maison
Chien/dog|aboyer|laisse|os|animal|maison
Lapin/rabbit|carotte|oreilles|sauter|animal|maison
Hamster|roue|cage|graines|animal|maison
Perroquet/parrot|parler|oiseau|répéter|animal|maison
Canari/canary|jaune|cage|chanter|animal|maison
Poisson rouge/goldfish|aquarium|eau|bocal|animal|maison
Tortue/turtle/tortoise|carapace|lent|mer|animal|maison
Cheval/horse|selle|galop|cavalier|animal|maison
Âne/donkey|oreilles|têtu|cheval|animal|maison
Vache/cow|lait|meugler|pré|animal|maison
Mouton/sheep|laine|Aïd|agneau|animal|maison
Chèvre/goat|lait|fromage|cornes|animal|maison
Cochon/pig|rose|boue|groin|animal|maison
Poule/hen|œuf|coq|plumes|animal|maison
Coq/rooster|matin|chanter|poule|animal|maison
Canard/duck|mare|bec|coin|animal|maison
Oie/goose|plumes|cou|foie|animal|maison
Souris/mouse|fromage|chat|trou|animal|maison
Pigeon|ailes|ville|graines|animal|maison
Papillon/butterfly|ailes|chenille|fleur|nature|vivant
Fourmi/ant|insecte|colonie|travail|nature|vivant
Moustique/mosquito|piquer|sang|nuit|nature|vivant
Mouche/fly|insecte|voler|poubelle|nature|vivant
Araignée/spider|toile|huit|pattes|nature|vivant
Scorpion|queue|venin|désert|nature|vivant
Serpent/snake|ramper|venin|langue|nature|vivant
Crocodile|dents|rivière|alligator|nature|vivant
Grenouille/frog|sauter|mare|vert|nature|vivant
Hibou/owl|nuit|yeux|chouette|nature|vivant
Aigle/eagle|rapace|ailes|ciel|nature|vivant
Flamant rose/flamingo|oiseau|patte|couleur|nature|vivant
Autruche/ostrich|courir|oiseau|tête|nature|vivant
Baleine/whale|mer|géant|mammifère|nature|vivant
Pieuvre/octopus|tentacules|huit|mer|nature|vivant
Crabe/crab|pinces|plage|côté|nature|vivant
Méduse/jellyfish|mer|piquer|transparent|nature|vivant
Étoile de mer/starfish|branches|plage|océan|nature|vivant
Escargot/snail|coquille|lent|bave|nature|vivant
Coccinelle/ladybug|rouge|points|insecte|nature|vivant
Pomme/apple|rouge|arbre|jus|fruit|manger
Poire/pear|pomme|vert|forme|fruit|manger
Orange|jus|couleur|agrume|fruit|manger
Citron/lemon|jaune|acide|limonade|fruit|manger
Fraise/strawberry|rouge|crème|confiture|fruit|manger
Cerise/cherry|rouge|noyau|gâteau|fruit|manger
Raisin/grape|grappe|vigne|sec|fruit|manger
Ananas/pineapple|tropical|couronne|jaune|fruit|manger
Mangue/mango|tropical|jus|jaune|fruit|manger
Kiwi|vert|poils|graines|fruit|manger
Melon|été|orange|pastèque|fruit|manger
Pêche/peach|noyau|peau|velours|fruit|manger
Abricot/apricot|orange|confiture|noyau|fruit|manger
Datte/date|palmier|Ramadan|désert|fruit|manger
Figue/fig|sèche|arbre|violette|fruit|manger
Grenade/pomegranate|graines|rouge|jus|fruit|manger
Noix de coco/coconut|lait|palmier|île|fruit|manger
Framboise/raspberry|rouge|baie|confiture|fruit|manger
Mandarine/mandarin|orange|hiver|éplucher|fruit|manger
Avocat/avocado|vert|noyau|guacamole|fruit|manger
Carotte/carrot|orange|lapin|râper|cuisine|légume
Tomate/tomato|rouge|sauce|salade|cuisine|légume
Concombre/cucumber|vert|long|salade|cuisine|légume
Courgette/zucchini|vert|couscous|longue|cuisine|légume
Aubergine/eggplant|violet|gratin|longue|cuisine|légume
Oignon/onion|pleurer|couper|couches|cuisine|légume
Ail/garlic|gousse|odeur|haleine|cuisine|légume
Pomme de terre/patate/potato|frites|purée|terre|cuisine|légume
Poivron/pepper|rouge|vert|farci|cuisine|légume
Piment/chili|piquant|rouge|brûle|cuisine|légume
Brocoli/broccoli|vert|arbre|chou|cuisine|légume
Chou-fleur/cauliflower|blanc|gratin|bouquet|cuisine|légume
Épinards/spinach|Popeye|vert|fer|cuisine|légume
Champignon/mushroom|forêt|chapeau|pizza|cuisine|légume
Maïs/corn|jaune|épi|popcorn|cuisine|légume
Olive|huile|verte|noire|cuisine|légume
Petits pois/peas|vert|carotte|rond|cuisine|légume
Lentilles/lentils|soupe|graines|fer|cuisine|légume
Pois chiche/chickpea|houmous|couscous|rond|cuisine|légume
Betterave/beetroot|rouge|salade|tache|cuisine|légume
Pain/bread|baguette|farine|boulanger|cuisine|manger
Beurre/butter|lait|tartine|fondre|cuisine|manger
Fromage/cheese|lait|souris|fondre|cuisine|manger
Yaourt/yogurt/yoghurt|lait|pot|cuillère|cuisine|manger
Œuf/oeuf/egg|poule|jaune|omelette|cuisine|manger
Riz/rice|blanc|grains|Asie|cuisine|manger
Pâtes/pasta|Italie|spaghetti|sauce|cuisine|manger
Spaghetti|Italie|long|pâtes|cuisine|manger
Lasagnes/lasagna|couches|Italie|béchamel|cuisine|manger
Sushi|Japon|poisson|riz|cuisine|manger
Kebab|viande|broche|sandwich|cuisine|manger
Tacos|Mexique|galette|sauce|cuisine|manger
Frites/fries|patate|huile|Belgique|cuisine|manger
Omelette/omelet|œufs|poêle|battre|cuisine|manger
Soupe/soup|bol|chaud|cuillère|cuisine|manger
Salade/salad|verte|vinaigrette|feuilles|cuisine|manger
Sandwich|pain|garniture|jambon|cuisine|manger
Mayonnaise|huile|œuf|sauce|cuisine|manger
Ketchup|tomate|rouge|sauce|cuisine|manger
Moutarde/mustard|jaune|Dijon|piquant|cuisine|manger
Chorba|soupe|Ramadan|frik|Algérie|plat
Bourek|feuille|farce|friture|Algérie|plat
Rechta|nouilles|Alger|blanche|Algérie|plat
Chakhchoukha|galette|sauce|Biskra|Algérie|plat
Mhadjeb|farce|oignon|semoule|Algérie|plat
Kesra|pain|galette|semoule|Algérie|plat
Matlouh|pain|levure|semoule|Algérie|plat
Garantita|pois chiche|Oran|four|Algérie|plat
Tajine|Maroc|pot|terre|Algérie|plat
Baghrir|trous|crêpe|miel|Algérie|plat
Harira|soupe|Ramadan|Oran|Algérie|plat
Loubia|haricots|sauce|blanc|Algérie|plat
Dolma|farci|courgette|viande|Algérie|plat
Mechoui|mouton|grillé|broche|Algérie|plat
Merguez|saucisse|piquant|grillade|Algérie|plat
Zviti|Bou Saâda|pilon|piment|Algérie|plat
Tamina|naissance|semoule|miel|Algérie|plat
Berkoukes|grains|gros|sauce|Algérie|plat
Trida|carrés|pâtes|sauce|Algérie|plat
Hmiss|poivron|grillé|tomate|Algérie|plat
Gâteau/cake|anniversaire|bougie|farine|sucre|dessert
Crêpe/pancake|poêle|Nutella|pâte|sucre|dessert
Gaufre/waffle|carrés|Belgique|chocolat|sucre|dessert
Croissant|lune|beurre|boulangerie|sucre|dessert
Macaron|France|amande|couleur|sucre|dessert
Tiramisu|café|Italie|crème|sucre|dessert
Flan|caramel|vanille|lait|sucre|dessert
Biscuit/cookie|thé|sec|chocolat|sucre|dessert
Bonbon/candy|enfant|papier|carie|sucre|dessert
Sucette/lollipop|bâton|enfant|lécher|sucre|dessert
Miel/honey|abeille|ruche|jaune|sucre|dessert
Confiture/jam|fruit|tartine|pot|sucre|dessert
Caramel|brun|fondre|flan|sucre|dessert
Nutella|noisette|chocolat|tartine|sucre|dessert
Baklava/baklawa|miel|amandes|feuilleté|sucre|dessert
Makrout|dattes|semoule|miel|sucre|dessert
Zlabia|Ramadan|orange|miel|sucre|dessert
Kalb el louz|Ramadan|amande|semoule|sucre|dessert
Beignet/donut/doughnut|huile|trou|friture|sucre|dessert
Cheesecake|fromage|biscuit|crème|sucre|dessert
Eau/water|soif|transparente|bouteille|boire|liquide
Lait/milk|vache|blanc|calcium|boire|liquide
Thé/tea|menthe|chaud|tasse|boire|liquide
Jus/juice/fruit juice|fruit|orange|presser|boire|liquide
Limonade/lemonade|citron|gazeux|sucre|boire|liquide
Coca-Cola/Coca/coke|rouge|soda|Pepsi|boire|liquide
Pepsi|bleu|soda|Coca|boire|liquide
Fanta|orange|soda|gazeux|boire|liquide
Sprite|citron|soda|vert|boire|liquide
Hamoud Boualem|Selecto|limonade|Algérie|boire|liquide
Milkshake|lait|glace|paille|boire|liquide
Smoothie|fruit|mixeur|frais|boire|liquide
Expresso/espresso|café|court|tasse|boire|liquide
Cappuccino|café|mousse|lait|boire|liquide
Sirop/syrup|médicament|sucre|diluer|boire|liquide
Huile/oil|olive|friture|gras|boire|liquide
Vinaigre/vinegar|salade|acide|bouteille|boire|liquide
Soda/soft drink|bulles|gazeux|canette|boire|liquide
Chocolat chaud/hot chocolate|cacao|hiver|lait|boire|liquide
Eau gazeuse/sparkling water|bulles|bouteille|pétillante|boire|liquide
Four/oven|cuire|chaleur|gâteau|objet|cuisine
Micro-ondes/microwave|chauffer|rapide|assiette|objet|cuisine
Grille-pain/toaster|tartine|matin|chaud|objet|cuisine
Bouilloire/kettle|eau|chaud|thé|objet|cuisine
Cafetière/coffee maker|café|machine|filtre|objet|cuisine
Mixeur/blender|jus|tourner|lame|objet|cuisine
Casserole/saucepan|eau|manche|cuire|objet|cuisine
Poêle/pan/frying pan|frire|œuf|manche|objet|cuisine
Cocotte-minute/pressure cooker|pression|vapeur|siffler|objet|cuisine
Passoire/colander|trous|pâtes|égoutter|objet|cuisine
Couteau/knife|couper|lame|tranchant|objet|cuisine
Fourchette/fork|dents|manger|piquer|objet|cuisine
Cuillère/spoon|soupe|manger|café|objet|cuisine
Assiette/plate|ronde|repas|table|objet|cuisine
Verre/glass|boire|eau|casser|objet|cuisine
Tasse/cup|café|anse|thé|objet|cuisine
Bol/bowl|céréales|lait|soupe|objet|cuisine
Bouteille/bottle|bouchon|eau|plastique|objet|cuisine
Tire-bouchon/corkscrew|ouvrir|bouteille|vis|objet|cuisine
Louche/ladle|soupe|servir|cuillère|objet|cuisine
Canapé/sofa/couch|salon|asseoir|coussin|maison|objet
Chaise/chair|asseoir|dossier|pieds|maison|objet
Table|repas|pieds|manger|maison|objet
Lit/bed|dormir|matelas|chambre|maison|objet
Armoire/wardrobe|vêtements|ranger|portes|maison|objet
Rideau/curtain|fenêtre|tissu|lumière|maison|objet
Tapis/carpet/rug|sol|pieds|salon|maison|objet
Lampe/lamp|lumière|allumer|ampoule|maison|objet
Bougie/candle|flamme|cire|anniversaire|maison|objet
Télévision/TV|écran|chaîne|télécommande|maison|objet
Télécommande/remote/remote control|télévision|bouton|zapper|maison|objet
Ventilateur/fan|air|tourner|chaleur|maison|objet
Climatiseur/air conditioner|froid|chaud|été|maison|objet
Radiateur/heater|hiver|chaleur|chauffer|maison|objet
Aspirateur/vacuum/vacuum cleaner|poussière|sol|bruit|maison|objet
Balai/broom|poussière|sol|sorcière|maison|objet
Poubelle/bin/trash can/garbage can/dustbin|déchets|sac|jeter|maison|objet
Machine à laver/washing machine|linge|tourner|lessive|maison|objet
Fer à repasser/iron|vêtements|plis|chaleur|maison|objet
Cadenas/padlock|clé|fermer|code|maison|objet
Main/hand|doigts|tenir|bras|corps|humain
Pied/foot|marcher|chaussures|jambe|corps|humain
Nez/nose|sentir|visage|odeur|corps|humain
Œil/oeil/eye|yeux|voir|regard|corps|humain
Oreille/ear|écouter|entendre|son|corps|humain
Bouche/mouth|lèvres|manger|parler|corps|humain
Langue/tongue|bouche|goût|parler|corps|humain
Dent/tooth|sourire|blanche|brosse|corps|humain
Cheveux/hair|tête|coiffeur|couper|corps|humain
Barbe/beard|visage|rasoir|menton|corps|humain
Cœur/coeur/heart|sang|battre|amour|corps|humain
Cerveau/brain|tête|penser|mémoire|corps|humain
Poumon/lung|respirer|air|poitrine|corps|humain
Estomac/stomach|digestion|ventre|manger|corps|humain
Coude/elbow|bras|plier|table|corps|humain
Genou/knee|jambe|plier|articulation|corps|humain
Pouce/thumb|doigt|like|main|corps|humain
Épaule/shoulder|bras|cou|sac|corps|humain
Ongle/nail|doigt|vernis|couper|corps|humain
Squelette/skeleton|os|mort|crâne|corps|humain
Chemise/shirt|boutons|col|manches|porter|vêtement
Pantalon/trousers/pants|jambes|jean|ceinture|porter|vêtement
Jean/jeans|bleu|pantalon|denim|porter|vêtement
Robe/dress|jupe|mariage|femme|porter|vêtement
Jupe/skirt|robe|jambes|courte|porter|vêtement
Veste/jacket|manches|manteau|costume|porter|vêtement
Manteau/coat|hiver|froid|veste|porter|vêtement
Pull/sweater/jumper|laine|hiver|chaud|porter|vêtement
Pyjama/pajamas|dormir|nuit|lit|porter|vêtement
Maillot/jersey|équipe|foot|numéro|porter|vêtement
Chaussette/sock|pied|chaussure|paire|porter|vêtement
Chaussure/shoe|pied|lacets|marcher|porter|vêtement
Casquette/cap|tête|visière|soleil|porter|vêtement
Chapeau/hat|tête|soleil|magicien|porter|vêtement
Écharpe/scarf|cou|froid|laine|porter|vêtement
Gants/gloves|doigts|mains|hiver|porter|vêtement
Ceinture/belt|taille|pantalon|boucle|porter|vêtement
Cravate/tie|costume|cou|nœud|porter|vêtement
Montre/watch|heure|poignet|aiguilles|porter|vêtement
Bague/ring|doigt|mariage|or|porter|vêtement
Stylo/pen|encre|écrire|bille|école|classe
Crayon/pencil|mine|papier|tailler|école|classe
Gomme/eraser|effacer|erreur|crayon|école|classe
Règle/ruler|mesurer|droite|centimètre|école|classe
Compas/compass|cercle|pointe|tracer|école|classe
Cahier/notebook|pages|écrire|lignes|école|classe
Livre/book|lire|pages|histoire|école|classe
Cartable/schoolbag|sac|dos|cahier|école|classe
Trousse/pencil case|stylos|ranger|fermeture|école|classe
Tableau/blackboard|craie|écrire|professeur|école|classe
Craie/chalk|blanc|tableau|poussière|école|classe
Calculatrice/calculator|chiffres|calcul|machine|école|classe
Examen/exam|note|réviser|épreuve|école|classe
Diplôme/diploma|réussite|études|papier|école|classe
Récréation/recess|cour|pause|jouer|école|classe
Devoirs/homework|maison|exercices|faire|école|classe
Bibliothèque/library|livres|lire|silence|école|classe
Directeur/principal|bureau|chef|établissement|école|classe
Élève/student|professeur|apprendre|leçon|école|classe
Baccalauréat/bac/baccalaureate|lycée|diplôme|examen|école|classe
Médecin/doctor|malade|hôpital|soigner|métier|travail
Infirmier/nurse|piqûre|hôpital|médecin|métier|travail
Policier/policeman/police officer|uniforme|arrêter|voleur|métier|travail
Procureur/prosecutor|tribunal|accuser|juge|métier|travail
Juge/judge|tribunal|procès|justice|métier|travail
Professeur/teacher|école|élèves|enseigner|métier|travail
Boulanger/baker|pain|four|farine|métier|travail
Boucher/butcher|viande|couteau|boutique|métier|travail
Cuisinier/chef|restaurant|plat|cuisine|métier|travail
Serveur/waiter|restaurant|commande|table|métier|travail
Coiffeur/hairdresser|cheveux|ciseaux|couper|métier|travail
Pilote/pilot|avion|voler|ciel|métier|travail
Mécanicien/mechanic|voiture|réparer|moteur|métier|travail
Architecte/architect|plan|maison|construire|métier|travail
Journaliste/journalist|information|article|interview|métier|travail
Photographe/photographer|photo|appareil|image|métier|travail
Chanteur/singer|musique|voix|chanson|métier|travail
Acteur/actor|cinéma|film|rôle|métier|travail
Peintre/painter|tableau|pinceau|couleur|métier|travail
Facteur/postman/mailman/mail carrier|courrier|lettre|poste|métier|travail
Hôpital/hospital|malade|médecin|urgence|ville|lieu
Pharmacie/pharmacy|médicaments|ordonnance|croix|ville|lieu
Banque/bank|argent|compte|retirer|ville|lieu
Poste/post office|lettre|courrier|timbre|ville|lieu
Restaurant|repas|serveur|menu|ville|lieu
Hôtel/hotel|chambre|dormir|vacances|ville|lieu
Aéroport/airport|avion|voyage|valise|ville|lieu
Gare/station/train station/railway station|train|quai|billet|ville|lieu
Stade/stadium|foot|match|supporters|ville|lieu
Musée/museum|art|tableau|exposition|ville|lieu
Zoo|animaux|cage|lion|ville|lieu
Jardin/garden|fleurs|plantes|vert|ville|lieu
Marché/market|acheter|légumes|prix|ville|lieu
Supermarché/supermarket|courses|caisse|chariot|ville|lieu
Mosquée/mosque|prière|minaret|imam|ville|lieu
Église/church|cloche|croix|prière|ville|lieu
Prison|cellule|barreaux|voleur|ville|lieu
Usine/factory|ouvriers|fabriquer|machines|ville|lieu
Port/harbor/harbour|bateau|mer|quai|ville|lieu
Pont/bridge|rivière|traverser|route|ville|lieu
Voiture/car|moteur|roues|conduire|transport|route
Camion/truck/lorry|marchandises|lourd|chauffeur|transport|route
Bus/autobus|arrêt|passagers|public|transport|route
Moto/motorcycle|casque|roues|moteur|transport|route
Trottinette/scooter|électrique|guidon|roues|transport|route
Métro/subway/underground/metro|souterrain|train|station|transport|route
Tramway/tram|rails|ville|arrêt|transport|route
Ambulance|sirène|hôpital|urgence|transport|route
Tracteur/tractor|ferme|champ|roues|transport|route
Caravane/caravan|camping|vacances|remorque|transport|route
Feu rouge/traffic light|arrêter|vert|orange|transport|route
Rond-point/roundabout|tourner|cercle|priorité|transport|route
Tunnel|sombre|montagne|traverser|transport|route
Autoroute/highway|vitesse|péage|voie|transport|route
Parking/parking lot/car park|stationner|voiture|place|transport|route
Essence/gasoline/petrol/gas|carburant|station|réservoir|transport|route
Pneu/tire/tyre|roue|crever|caoutchouc|transport|route
Volant/steering wheel|conduire|tourner|mains|transport|route
Frein/brake|arrêter|pédale|ralentir|transport|route
Klaxon/horn|bruit|voiture|appuyer|transport|route
Soleil/sun|chaud|lumière|ciel|nature|dehors
Nuage/cloud|blanc|pluie|ciel|nature|dehors
Pluie/rain|eau|tomber|parapluie|nature|dehors
Neige/snow|blanc|froid|hiver|nature|dehors
Vent/wind|souffler|air|feuilles|nature|dehors
Orage/storm|éclair|tonnerre|pluie|nature|dehors
Brouillard/fog|voir|brume|route|nature|dehors
Tornade/tornado|vent|tourner|tempête|nature|dehors
Séisme/earthquake|terre|trembler|secousse|nature|dehors
Montagne/mountain|sommet|neige|grimper|nature|dehors
Rivière/river|eau|couler|fleuve|nature|dehors
Lac/lake|eau|montagne|poisson|nature|dehors
Cascade/waterfall|eau|tomber|chute|nature|dehors
Océan/ocean|mer|vague|eau|nature|dehors
Île/island|mer|terre|eau|nature|dehors
Forêt/forest|arbres|bois|vert|nature|dehors
Rose|fleur|rouge|épine|nature|dehors
Cactus|désert|piquant|plante|nature|dehors
Palmier/palm tree|dattes|plage|arbre|nature|dehors
Grotte/cave|montagne|sombre|trou|nature|dehors
Handball|main|ballon|but|sport|jouer
Volley-ball/volleyball|filet|ballon|plage|sport|jouer
Rugby|ballon|ovale|essai|sport|jouer
Golf|balle|trou|club|sport|jouer
Boxe/boxing|gants|ring|combat|sport|jouer
Judo|kimono|tatami|ceinture|sport|jouer
Karaté/karate|combat|ceinture|arts martiaux|sport|jouer
Natation/swimming|eau|piscine|nage|sport|jouer
Ski/skiing|neige|montagne|glisser|sport|jouer
Surf/surfing|vague|planche|mer|sport|jouer
Cyclisme/cycling|vélo|course|Tour|sport|jouer
Marathon|course|kilomètres|courir|sport|jouer
Badminton|volant|raquette|filet|sport|jouer
Ping-pong/table tennis|table|raquette|balle|sport|jouer
Billard/billiards|boule|queue|table|sport|jouer
Bowling|quilles|boule|piste|sport|jouer
Fléchettes/darts|cible|lancer|pointe|sport|jouer
Escrime/fencing|épée|masque|duel|sport|jouer
Gymnastique/gymnastics|souplesse|barre|équilibre|sport|jouer
Formule 1/F1|voiture|pilote|course|sport|jouer
Gardien/goalkeeper/goalie/keeper|gants|but|arrêter|football|match
Arbitre/referee|sifflet|carton|faute|football|match
Penalty/penalty kick|surface|tirer|faute|football|match
Corner/corner kick|coin|ballon|sortie|football|match
Hors-jeu/offside|ligne|défense|attaquant|football|match
Carton rouge/red card|expulsion|arbitre|faute|football|match
Coup franc/free kick|mur|faute|tirer|football|match
But/goal|marquer|filet|gardien|football|match
Prolongations/extra time|minutes|égalité|temps|football|match
Tirs au but/penalty shootout|penalty|égalité|gardien|football|match
Coupe du monde/world cup|FIFA|trophée|pays|football|match
Ligue des champions/champions league|UEFA|Europe|clubs|football|match
Real Madrid|Espagne|blanc|Bernabéu|football|match
FC Barcelone/Barça/Barcelona|Catalogne|Messi|Espagne|football|match
Liverpool|Anfield|rouge|Angleterre|football|match
Arsenal|Londres|Gunners|Angleterre|football|match
Juventus|Turin|Italie|zèbre|football|match
PSG|Paris|France|capitale|football|match
Bayern Munich/Bayern|Allemagne|rouge|Bavière|football|match
Manchester United|Old Trafford|rouge|Angleterre|football|match
Ordinateur/computer|clavier|souris|écran|technologie|numérique
Clavier/keyboard|touches|écrire|lettres|technologie|numérique
Écran/screen|image|ordinateur|regarder|technologie|numérique
Imprimante/printer|papier|encre|feuille|technologie|numérique
Casque audio/headphones|oreilles|musique|son|technologie|numérique
Chargeur/charger|batterie|téléphone|câble|technologie|numérique
Batterie/battery|énergie|pourcentage|charger|technologie|numérique
Mot de passe/password|secret|compte|connexion|technologie|numérique
Wi-Fi/wifi|Internet|réseau|sans fil|technologie|numérique
Bluetooth|connexion|écouteurs|sans fil|technologie|numérique
Caméra/camera|filmer|vidéo|objectif|technologie|numérique
Drone|voler|caméra|télécommande|technologie|numérique
Robot|machine|humain|automatique|technologie|numérique
Satellite|espace|Terre|orbite|technologie|numérique
GPS|route|carte|navigation|technologie|numérique
QR code/code QR|scanner|carré|téléphone|technologie|numérique
Emoji|smiley|visage|message|technologie|numérique
Selfie|photo|téléphone|visage|technologie|numérique
Hashtag|dièse|mot|réseau|technologie|numérique
Podcast|écouter|épisode|audio|technologie|numérique
Violon/violin|cordes|archet|orchestre|musique|instrument
Flûte/flute|souffler|trous|vent|musique|instrument
Trompette/trumpet|cuivre|souffler|pistons|musique|instrument
Cymbales/cymbals|métal|baguettes|rythme|musique|instrument
Saxophone|jazz|souffler|cuivre|musique|instrument
Accordéon/accordion|soufflet|clavier|bal|musique|instrument
Harpe/harp|cordes|ange|doigts|musique|instrument
Darbouka/darbuka|rythme|main|percussion|musique|instrument
Oud/luth|cordes|arabe|guitare|musique|instrument
Tambour/drum|baguettes|percussion|rythme|musique|instrument
Microphone/micro|voix|chanter|son|musique|instrument
Enceinte/speaker|son|volume|haut-parleur|musique|instrument
Partition/sheet music|notes|lire|papier|musique|instrument
Métronome/metronome|tempo|rythme|temps|musique|instrument
Orchestre/orchestra|chef|concert|symphonie|musique|instrument
DJ/disc jockey|mixer|platine|soirée|musique|instrument
Rap|rime|flow|paroles|musique|instrument
Raï|Oran|Khaled|Algérie|musique|instrument
Jazz|saxophone|improvisation|américain|musique|instrument
Opéra/opera|voix|scène|classique|musique|instrument""".splitlines()
PICTOS = [
    ("animaux","🐶🐱🐸🐢🦁🐘🐵🐧🐬🐍🐙🦋🦊🐰🐼🐴🐝🐌🐳🐊"),
    ("fruits et légumes","🍏🍎🍐🍊🍋🍌🍉🍇🍓🍒🍑🥭🍍🥝🍈🥥🥕🍆🍅🌽"),
    ("véhicules","🚗🚕🚙🚌🚑🚒🚜🚲🚁🚂🚀🚢🚓🚚🚄🛶🚎🚐🚅🚠"),
    ("sports","⚽🏀🏈⚾🎾🏐🏉🎱🏓🏸🥊🎳🏒🏹🥋🏆🏏🥅🥌🥇"),
    ("visages","😀😂😅😍😎😇😋😴😱😭😡🤔🤐🤠🤓🤡🤯🥳🤩🤢"),
    ("plats et desserts","🍕🍔🍟🌭🍿🥐🥨🍞🍗🍣🍤🍜🍩🍪🎂🧁🍦🍫🍭🥞"),
    ("vêtements et accessoires","👕👔👖👗👘👙👚👛👜🎒👞👟👠👡👢👑👒🎩👓🧤"),
    ("fleurs et plantes","🌵🌲🌳🌴🌱🌿🍀🍁🍂🍃🌾💐🌷🌹🌻🌼🌸🌺🥀🎋"),
    ("bâtiments","🏠🏡🏢🏣🏤🏥🏦🏨🏪🏫🏬🏭🏯🏰🕌🕍⛪🗼🗽🏟"),
    ("musique","🎵🎶🎼🎧🎤🎷🎸🎹🎺🎻🥁🪕📻📯🔔🔊💿📀🎙🪗")]
SYMBOLS = "".join(pool for _,pool in PICTOS)


def comparables(salon,mode,theme,n):
    label,unite,paires=ECHELLES[theme]

    # Pas d’égalité de valeur, même pour deux films sortis la même année.
    par_valeur={}
    for k,v in paires:
        par_valeur.setdefault(v,[]).append(k)
    valeurs=tirer(salon,"valeurs_"+theme,dict.fromkeys(par_valeur),n)
    return [(tirer(salon,"items_"+theme+str(v),dict.fromkeys(par_valeur[v]),1)[0],v) for v in valeurs]

def legende(theme,item):
    return f"{item[0]} · {item[1]} {ECHELLES[theme][1]}".strip()

def cartes_six(salon,mode,n):
    if mode in ("expert","dilemme"):
        banque,themes=banque_confiance()
        with sqlite3.connect(BASE) as db:
            cartes=[]
            for ident in lot_filtre(salon,mode,"quiz_partage",themes,n if mode=="expert" else salon.tours_fete):
                if ident in CARTES_BONUS:
                    q,r,_=CARTES_BONUS[ident]
                else:
                    q,r=db.execute("SELECT question,reponse FROM questions WHERE id=?",(ident,)).fetchone()
                faux=banque[ident].split("|") if ident in DISTRACTEURS else random.sample(banque[ident],3)
                options=random.sample([r]+faux,4)
                cartes.append(dict(question=q,options=options,solution=options.index(r),
                                   defense=random.choice([r,random.choice(faux)])))
            return cartes
    if mode=="interdit":
        return [dict(question="Fais deviner le mot",mot=x.split("|")) for x in
                tirer(salon,mode,dict.fromkeys(MOTS_INTERDITS),n)]
    if mode=="memoire":
        return [dict(question="Mémorise la grille") for _ in range(3)]
    if mode=="plusmoins":
        t=tirer(salon,"themes",dict.fromkeys(ECHELLES),1)[0]
        items=comparables(salon,mode,t,11)
        return [dict(question=ECHELLES[t][0],ref=legende(t,a),cible=b[0],
                     solution=int(b[1]>a[1]),detail=legende(t,b)) for a,b in zip(items,items[1:])]
    cartes=[]
    for t in lot_filtre(salon,mode,"themes",dict.fromkeys(ECHELLES),salon.tours_fete):
        items=comparables(salon,mode,t,4)
        tri=sorted(range(4),key=lambda j:items[j][1])
        cartes.append(dict(question=ECHELLES[t][0],options=[x[0] for x in items],
                           solution=tri,detail=[legende(t,items[j]) for j in tri]))
    return cartes

class Nouveaux(Fete):
    def suivante(self):
        self.numero+=1
        self.q=self.sujets[self.numero]
        self.rep,self.bilan={},[]
        self.depart=self.points.copy()
        if not self.numero:
            self.ordre=random.sample(self.groupe,len(self.groupe))
            self.series=[0]*len(self.ids)
            if self.mode=="dilemme": self.tours=rotations(self.groupe,len(self.sujets))
        self.chef=self.ordre[self.numero%len(self.ids)]
        self.juge=self.ordre[(self.numero+1)%len(self.ids)]
        if self.mode=="memoire":
            if not self.numero:
                formats=["voisin","ligne","colonne","absent","présent","position","case","nombre"]
                self.formats=random.sample(formats,8)
                self.formats.append(random.choice(self.formats[:5]))
                self.symboles=tirer(self.s,"symboles_memoire",dict.fromkeys(SYMBOLS),48)
            self.grille=self.symboles[self.numero*16:self.numero*16+16]
            self.etape=0
            self.phase("observer",15-3*self.numero)
        elif self.mode=="dilemme":
            self.equipes=self.tours[self.numero]
            self.phase("duelprive",25)
        elif self.mode=="interdit":
            self.faute=False
            self.essais={}
            self.phase("interdit",45)
        else:
            self.phase(self.mode,dict(expert=45,plusmoins=12,ordre=30)[self.mode])

    def souvenir(self):
        self.rep={}
        cases=list(range(16))
        j=random.choice(cases)
        pos=lambda k:"ABCD"[k//4]+str(k%4+1)
        genre=self.formats[self.numero*3+self.etape]
        if genre=="voisin":
            direction,delta=random.choice([("à droite",1),("à gauche",-1),("au-dessus",-4),("en dessous",4)])
            j=random.choice([i for i in cases if i+delta in cases and (abs(delta)==4 or i//4==(i+delta)//4)])
            question=f"Quel symbole était juste {direction} de {self.grille[j]} ?"
            bon=self.grille[j+delta]
            choix=[bon]+random.sample([x for x in self.grille if x!=bon and x!=self.grille[j]],3)
        elif genre in ("ligne","colonne"):
            ligne=genre=="ligne"
            question="Sur quelle "+genre+" se trouvait "+self.grille[j]+" ?"
            bon=pos(j)[0 if ligne else 1]
            choix=list("ABCD" if ligne else "1234")
        elif genre in ("absent","présent"):
            question="Quel symbole était "+genre+" de la grille ?" if genre=="absent" else "Quel symbole figurait dans la grille ?"
            oui,non=self.grille,[x for x in SYMBOLS if x not in self.grille]
            if genre=="absent": oui,non=non,oui
            bon=random.choice(oui)
            choix=[bon]+random.sample(non,3)
        elif genre=="position":
            question="Quel symbole était en "+pos(j)+" ?"
            choix=[self.grille[j]]+random.sample([x for x in self.grille if x!=self.grille[j]],3)
            bon=choix[0]
        elif genre=="case":
            question="Où était "+self.grille[j]+" ?"
            bon=pos(j)
            choix=[bon]+random.sample([pos(k) for k in cases if k!=j],3)
        else:
            nom,pool=random.choice([p for p in PICTOS[:8] if any(v in p[1] for v in self.grille)] or PICTOS[:8])
            question="Combien de symboles de la catégorie « "+nom+" » ?"
            bon=str(sum(v in pool for v in self.grille))
            mini=max(0,int(bon)-random.randrange(4))
            choix=[str(x) for x in range(mini,mini+4)]
        random.shuffle(choix)
        self.q.update(question=question,options=choix,solution=choix.index(bon))
        self.phase("souvenir",10)

    def vue(self,i):
        m=super().vue(i)
        if self.nom in ("bilan","fin"): return m
        m.pop("bilan",None)
        m.update(envoye=i in self.rep,nb=len(self.rep))
        q=self.q
        if self.nom=="observer": m.update(grille=self.grille)
        if self.nom=="souvenir": m.update(etape=self.etape+1)
        if self.nom in ("duelprive","ordre","souvenir"): m.update(options=q["options"])
        if self.mode=="dilemme":
            m.update(equipe=next(g for g in self.equipes if i in g))
        if self.nom=="expert":
            m.update(chef=self.chef)
            if i==self.chef: m.update(vrai=q["options"][q["solution"]],defense=q["defense"])
        if self.nom=="plusmoins": m.update(ref=q["ref"],cible=q["cible"],serie=self.series[i])
        if self.mode=="interdit":
            m.update(chef=self.chef,juge=self.juge,essai=self.essais.get(i,""))
            if i in (self.chef,self.juge): m.update(mot=q["mot"])
            if self.nom=="arbitrage": m.update(gagnant=self.gagnant)
        return m

    def avancer(self):
        q=self.q
        if self.nom=="bilan": return super().avancer()
        if self.nom=="observer": return self.souvenir()
        if self.nom=="duelprive":
            self.reponses=self.rep
            self.rep={}
            return self.phase("choixsecret",15)
        if self.nom=="souvenir":
            for i,v in self.rep.items():
                if v==q["solution"]: self.points[i]+=5
            self.bilan.append(q["question"]+" → "+q["options"][q["solution"]])
            self.etape+=1
            if self.etape<3: return self.souvenir()
            q["question"]="Les trois souvenirs"
        elif self.nom=="plusmoins":
            self.bilan=[q["ref"],("Plus ↑ " if q["solution"] else "Moins ↓ ")+q["detail"]]
            for i in self.groupe:
                self.series[i]=min(3,self.series[i]+1) if self.rep.get(i)==q["solution"] else 0
                self.points[i]+=5*self.series[i]
        elif self.nom=="ordre":
            self.bilan=[str(j+1)+". "+x for j,x in enumerate(q["detail"])]
            for i,(v,rapide) in self.rep.items():
                self.points[i]+=3*sum(a==b for a,b in zip(v,q["solution"]))+(rapide if v==q["solution"] else 0)
        elif self.nom=="expert":
            vrai=q["options"][q["solution"]]
            mensonge=int(vrai!=q["defense"])
            self.bilan=[self.noms[self.chef]+(" bluffait !" if mensonge else " disait vrai !"),"Réponse · "+vrai]
            for i,v in self.rep.items():
                if v==mensonge: self.points[i]+=10
                else: self.points[self.chef]+=5
        elif self.nom=="choixsecret":
            self.bilan=["Réponse · "+q["options"][q["solution"]]]
            for g in self.equipes:
                valides=[i for i in g if self.reponses.get(i)==q["solution"] and i in self.rep]
                for i in valides:
                    for j in valides:
                        if i!=j and self.rep[j]==0:
                            self.points[i]+=(20 if self.rep[i] else 10)//(len(g)-1)
                self.bilan.append(" • ".join(self.noms[i]+(" ✓" if self.reponses.get(i)==q["solution"] else " ✗")+
                    (" coopère" if self.rep.get(i)==0 else " trahit" if i in self.rep else " sans choix") for i in g))
        else:
            self.bilan=["Mot · "+q["mot"][0].split("/")[0]]
            if self.faute:
                self.bilan.append("Faute signalée par l’arbitre. Manche annulée.")
            elif self.nom=="arbitrage":
                self.points[self.chef]+=10
                self.points[self.gagnant]+=10
                self.bilan.append(self.noms[self.gagnant]+" a trouvé !")
            else: self.bilan.append("Temps écoulé !")
        self.bilan_manche()
        self.fin=time.monotonic()+(4 if self.mode=="plusmoins" else 8)


    def action(self,k,msg):
        if k not in self.ids or msg.get("cle")!=self.cle or self.nom in ("fin","bilan","observer"): return
        i=self.ids.index(k)
        op,v=msg.get("op"),str(msg.get("val","")).strip()[:100]
        if time.monotonic()>=self.fin: self.avancer()
        elif self.mode=="interdit":
            if i==self.juge and (op=="faute" or (op=="ok" and self.nom=="arbitrage")):
                self.faute=op=="faute"
                self.avancer()
                self.faute=False
            elif self.nom=="interdit" and i not in (self.juge,self.chef) and op=="texte" and normaliser(v):
                mots=self.q["mot"][0].split("/")
                if verifier_reponse(v,mots[0],mots[1:]):
                    self.gagnant=i
                    self.phase("arbitrage",6)
                else: self.essais[i]=v
            else: return
        elif i in self.rep or op!="jouer": return
        else:
            if self.nom=="ordre":
                if sorted(v)!=list("0123"): return
                self.rep[i]=(list(map(int,v)),max(0,min(5,int((self.fin-time.monotonic())/5))))
            else:
                if self.nom=="expert" and i==self.chef: return
                if v not in (("0","1","2","3") if self.nom in ("duelprive","souvenir") else ("0","1")): return
                self.rep[i]=int(v)
            if len(self.rep)==len(self.ids)-(self.nom=="expert"): self.avancer()
        self.reveil.set()




class Salon:
    mission = None
    def __init__(self, code):
        self.code = code
        self.joueurs = {}          # jeton -> dict
        self.hote = None
        self.tours_fete=5
        self.filtres_fete={}
        self.categories = list(CATEGORIES_DEFAUT)
        self.difficultes = list(DIFFICULTES)
        self.duree = DUREE_MANCHE       # chrono par question (reglable par l'hote)
        self.objectif = OBJECTIF        # score qui met fin a la partie
        self.manches_max = 0            # 0 = illimite (fin au score) ; sinon nb de manches
        self.equipes = False            # mode 2 equipes (Rouge vs Bleu)
        self.mode = "basique"           # basique|equipes|survie|blitz|coop|chacun|tournoi
        self.duree_courante = DUREE_MANCHE
        self.repondeurs = None          # None = tout le monde ; sinon set de jetons autorises
        self.tour_i = 0                 # index du joueur actif en mode "chacun son tour"
        self.mises = {}                 # jeton -> mise (mode quitte ou double)
        self.phase_mise = False         # True pendant la fenetre de mise (QD)
        self.etat = "salon"        # salon | manche | pause | fini
        self.question = None
        self.debut = 0
        self.fin_prevue = 0
        self.premier = None
        self.deja_posees = []
        self.numero = 0
        self.boucle = None
        self.indice_envoye = False
        self.stats = None
        # -- nouveautes --
        self.flou = False               # images floues qui se precisent
        self.speciales = True           # questions "Citez-en un" / "Lequel est le plus"
        self.solo = False               # partie solo (personne ne peut rejoindre)
        self.defi = None                # dict du defi du jour (mode "defi")
        self.revision = []              # ids a revoir (mode "revision")
        self.ordre_chrono = None        # chrono : ordre d'affichage des evenements
        self.fin_montre = 0             # contre-la-montre : heure de fin
        self.pris = {}                  # citez : index de groupe -> pseudo
        self.ctx_manche = {}
        self.historique = []            # recap de fin : une entree par question posee
        self.prochaine = None           # question deja tiree pendant la pause (image prechargee)
        self.dernier_fin = None         # dernier message fin_manche (pour ceux qui reviennent)
        self.dernier_precharge = None   # dernier message precharger

    # -- joueurs --

    def liste_joueurs(self):
        return [
            {"pseudo": j["pseudo"], "score": j["score"],
             "connecte": j["ws"] is not None, "hote": jeton == self.hote,
             "trouve": j.get("trouve", False), "equipe": j.get("equipe"),
             "vies": j.get("vies"), "elimine": j.get("elimine", False),
             "charges": j.get("charges", 0), "avatar": j.get("avatar", "")}
            for jeton, j in sorted(self.joueurs.items(),
                                   key=lambda x: -x[1]["score"])
        ]

    def actifs(self):
        return [j for j in self.joueurs.values() if j["ws"] is not None]

    def equilibrer(self):
        """Donne une equipe (A/B) a ceux qui n'en ont pas, en equilibrant."""
        for j in self.joueurs.values():
            if j.get("equipe") not in ("A", "B"):
                a = sum(1 for x in self.joueurs.values() if x.get("equipe") == "A")
                b = sum(1 for x in self.joueurs.values() if x.get("equipe") == "B")
                j["equipe"] = "A" if a <= b else "B"

    def scores_equipes(self):
        a = sum(j["score"] for j in self.joueurs.values() if j.get("equipe") == "A")
        b = sum(j["score"] for j in self.joueurs.values() if j.get("equipe") == "B")
        return {"A": a, "B": b}

    # -- modes --

    def duree_effective(self):
        if self.mode == "montre":
            return max(1, round(self.fin_montre - time.time()))
        if self.mode == "defi":
            return DEFI_DUREE
        if self.mode == "revision":
            return REVISION_DUREE
        base = DUREE_BLITZ if self.mode == "blitz" else self.duree
        qt = (self.question or {}).get("qtype")
        if qt == "chrono":
            return max(base, DUREE_CHRONO)
        if qt == "nombre":
            return max(base, DUREE_NOMBRE)
        return base

    def pause_effective(self):
        if self.mode == "montre":
            return PAUSE_MONTRE
        return PAUSE_SOLO if self.solo else PAUSE_ENTRE_MANCHES

    def fenetre_effective(self):
        return FENETRE_BLITZ if self.mode == "blitz" else FENETRE_APRES_PREMIER

    def score_collectif(self):
        return sum(j["score"] for j in self.joueurs.values())

    def en_jeu(self, j):
        """Un joueur qui peut encore repondre (non elimine en survie)."""
        return not (self.mode == "survie" and j.get("elimine"))

    def evaluer_fin(self):
        """Renvoie (fini?, extra) selon le mode."""
        if self.mode == "survie":
            vivants = [j for j in self.joueurs.values() if not j.get("elimine")]
            if len(vivants) == 0 or (len(self.joueurs) >= 2 and len(vivants) <= 1):
                return True, {"survivant": vivants[0]["pseudo"] if vivants else None}
            return False, {}
        if self.mode == "coop":
            s = self.score_collectif()
            if s >= self.objectif:
                return True, {"coop_reussi": True, "collectif": s}
            if self.manches_max and self.numero >= self.manches_max:
                return True, {"coop_reussi": False, "collectif": s}
            return False, {}
        if self.mode == "blitz":
            return (self.numero >= (self.manches_max or MANCHES_BLITZ)), {}
        if self.mode == "defi":
            return self.numero >= len(self.defi["ids"]), {}
        if self.mode == "revision":
            return self.numero >= len(self.revision), {}
        if self.mode == "montre":
            if time.time() < self.fin_montre - 0.5:
                return False, {}
            bonnes = {}
            for ent in self.historique:
                for ps, r in ent["joueurs"].items():
                    bonnes[ps] = bonnes.get(ps, 0) + (1 if r["trouve"] else 0)
            return True, {"montre": {"bonnes": bonnes, "questions": self.numero,
                                     "duree": TEMPS_MONTRE}}
        # basique / equipes
        if self.equipes:
            meilleur = max(self.scores_equipes().values(), default=0)
        else:
            meilleur = max((j["score"] for j in self.joueurs.values()), default=0)
        if meilleur >= self.objectif:
            return True, {}
        if self.manches_max and self.numero >= self.manches_max:
            return True, {}
        return False, {}

    # -- envoi --

    async def envoyer(self, joueur, message, texte=None):
        ws = joueur.get("ws")
        if ws is None:
            return
        try:
            await asyncio.wait_for(
                ws.send_text(texte or json.dumps(message, ensure_ascii=False)),
                timeout=DELAI_ENVOI)
        except Exception:
            # Connexion morte ou bloquee : on la ferme pour que le telephone
            # se reconnecte tout seul (il recuperera la manche en cours).
            if joueur.get("ws") is ws:
                joueur["ws"] = None
                asyncio.create_task(fermer_ws(ws))

    async def diffuser(self, message):
        # Envoi en parallele : un telephone lent ne retarde plus les autres.
        texte = json.dumps(message, ensure_ascii=False)
        await asyncio.gather(*(self.envoyer(j, message, texte)
                               for j in list(self.joueurs.values())))

    async def diffuser_etat(self):
        await self.diffuser({
            "type": "salon",
            "code": self.code,
            "etat": self.etat,
            "joueurs": self.liste_joueurs(),
            "configFete": config_mode(self), "categories": self.categories,
            "difficultes": self.difficultes,
            "objectif": self.objectif,
            "duree": self.duree,
            "manches_max": self.manches_max,
            "equipes": self.equipes,
            "mode": self.mode,
            "scores_equipes": self.scores_equipes() if self.equipes else None,
            "flou": self.flou, "speciales": self.speciales, "solo": self.solo,
        })

    # -- questions --

    def _piocher(self):
        """Choisit la prochaine question (file du defi, ou tirage au sort avec
        une part de questions speciales si l'option est active)."""
        if self.mode == "defi":
            i = self.numero
            ids = self.defi["ids"]
            return question_par_id(ids[i]) if i < len(ids) else None
        if self.mode == "revision":
            i = self.numero
            return question_par_id(self.revision[i]) if i < len(self.revision) else None
        if self.mode in MODES_FORMAT:
            return self._piocher_format()
        speciaux = (TYPES_SPECIAUX if self.mode in MODES_FORMATS_OK
                    else tuple(t for t in TYPES_SPECIAUX if t in ("citez", "duel")))
        if self.speciales and self.mode != "montre" and random.random() < PART_SPECIALES:
            types = [random.choice(speciaux)]
        else:
            types = ["normal"]
        q = piocher(self.categories, self.difficultes, self.deja_posees, types)
        if q is None and self.speciales:          # rien dans ce type : on elargit
            q = piocher(self.categories, self.difficultes, self.deja_posees,
                        ["normal"] + list(speciaux))
        if q is None:
            self.deja_posees = []
            q = piocher(self.categories, self.difficultes, [],
                        ["normal"] + (list(speciaux) if self.speciales else []))
        return q

    def _piocher_format(self):
        """Modes sonore / chronologie / proche / carte : un seul genre de question.
        On elargit (toutes difficultes, puis questions deja vues) si besoin."""
        qt = MODES_FORMAT[self.mode]
        cats = ["sons"] if self.mode == "sonore" else None
        types = ["normal"] if self.mode == "sonore" else [qt]
        tous = ["facile", "moyen", "difficile"]
        for difs, deja in ((self.difficultes, self.deja_posees), (tous, self.deja_posees),
                           (tous, [])):
            q = piocher(cats, difs or tous, deja, types)
            if q is not None:
                if not deja:
                    self.deja_posees = []
                return q
        return None

    def msg_manche(self, duree, ctx=None):
        """Message 'manche' envoye aux joueurs (aussi aux retardataires)."""
        q = self.question
        m = {
            "type": "manche", "numero": self.numero,
            "question": q["question"], "categorie": q["categorie"],
            "difficulte": q["difficulte"], "duree": duree,
            "image": q.get("image", ""), "mode": self.mode,
            "qtype": q.get("qtype", "normal"),
            "flou": bool(self.flou and q.get("image")),
            "ecoule": round(max(0.0, time.time() - self.debut), 1),
        }
        if self.mode == "defi":
            m["total"] = len(self.defi["ids"])
        if self.mode == "revision":
            m["total"] = len(self.revision)
        if m["qtype"] == "duel":
            m["options"] = [o[0] for o in q["extra"].get("options", [])]
        if q["extra"].get("audio"):
            m["audio"] = q["extra"]["audio"]
        if m["qtype"] == "chrono" and self.ordre_chrono:
            items = q["extra"].get("items", [])
            m["items"] = [items[k][0] for k in self.ordre_chrono]
        if m["qtype"] == "nombre":
            m["unite"] = q["extra"].get("unite", "")
        if m["qtype"] == "carte":
            mode = q["extra"].get("mode", "nommer")
            m["carte"] = {"mode": mode,
                          "iso": q["extra"].get("iso") if mode == "nommer" else None}
        if m["qtype"] == "citez":
            m["nb_reponses"] = len(q["extra"].get("groupes", []))
            m["pris"] = [[q["extra"]["groupes"][i][0], p]
                         for i, p in self.pris.items()]
        m.update(ctx or {})
        return m

    def _reset_manche(self, question):
        self.numero += 1
        self.question = question
        self.deja_posees.append(question["id"])
        self.ordre_chrono = None
        if question.get("qtype") == "chrono":
            n = len(question["extra"].get("items", []))
            perm = list(range(n))
            while n > 1 and perm == list(range(n)):
                random.shuffle(perm)
            self.ordre_chrono = perm
        self.premier = None
        self.indice_envoye = False
        self.pris = {}
        for j in self.joueurs.values():
            j["trouve"] = False
            j["bloque"] = False
            j["passe"] = False
            j["estimation"] = None
            j["gel_jusqua"] = 0
            j["double_arme"] = False
            j["t_trouve"] = None
            j["derniere_saisie"] = ""

    # -- partie --

    async def _run_manche(self, repondeurs=None, ctx=None):
        """Joue UNE manche (pioche, diffusion, attente, pause). repondeurs =
        set de jetons autorises a repondre (None = tous). ctx = champs ajoutes
        aux messages manche/fin_manche. Renvoie False si la banque est vide."""
        ctx = ctx or {}
        question, deja_prechargee = self.prochaine, self.prochaine is not None
        self.prochaine = None
        if question is None:
            question = self._piocher()
        if (question is not None and question.get("image") and not deja_prechargee
                and self.mode != "montre"):
            # Premiere question (ou pas tiree a l'avance) : on laisse les
            # telephones charger l'image avant de lancer le chrono.
            await self.diffuser(self.msg_precharger(question))
            await asyncio.sleep(ATTENTE_IMAGE)
        if question is None:
            await self.diffuser({"type": "erreur",
                                 "message": "Aucune question pour ces categories."})
            self.etat = "salon"
            await self.diffuser_etat()
            return False

        self._reset_manche(question)
        self.repondeurs = repondeurs
        duree = self.duree_effective()
        self.duree_courante = duree
        self.debut = time.time()
        self.fin_prevue = self.debut + duree
        self.etat = "manche"
        self.ctx_manche = ctx

        await self.diffuser(self.msg_manche(duree, ctx))

        def concernes():
            if repondeurs is not None:
                return [self.joueurs[k] for k in repondeurs
                        if k in self.joueurs and self.joueurs[k]["ws"] is not None]
            return [j for j in self.actifs() if self.en_jeu(j)]

        mi_temps = self.debut + duree / 2
        while time.time() < self.fin_prevue:
            presents = concernes()
            if presents and all(j.get("trouve") or j.get("bloque") for j in presents):
                break
            if (not self.indice_envoye and self.premier is None
                    and time.time() >= mi_temps):
                self.indice_envoye = True
                ind = indice_question(question, self.pris)
                if ind:
                    await self.diffuser({"type": "indice", "indice": ind})
            await asyncio.sleep(0.1)

        estimations = None
        if question.get("qtype") == "nombre":
            estimations = self._resoudre_nombre(question)

        if self.premier is None:
            self.stats["colles"] += 1

        # Defi du jour : on note le resultat de la question (pour la grille).
        if self.mode == "defi":
            for j in self.joueurs.values():
                if j.get("trouve"):
                    t = j.get("t_trouve") or 99
                    self.defi["grille"].append("vite" if t <= DEFI_RAPIDE else "ok")
                else:
                    self.defi["grille"].append("rate")
                break

        # Survie : perte de vie pour les connectes qui n'ont pas trouve.
        elimines_ce_tour = []
        if self.mode == "survie":
            for j in self.joueurs.values():
                if j.get("elimine") or j["ws"] is None:
                    continue
                if not j.get("trouve"):
                    j["vies"] = max(0, j.get("vies", VIES_SURVIE) - 1)
                    if j["vies"] == 0:
                        j["elimine"] = True
                        elimines_ce_tour.append(j["pseudo"])

        self._noter_historique(question, elimines_ce_tour)

        self.etat = "pause"
        extra_fin = {}
        if question.get("qtype") == "citez":
            extra_fin["trouvees"] = [[question["extra"]["groupes"][i][0], p]
                                     for i, p in self.pris.items()]
        if estimations is not None:
            extra_fin["estimations"] = estimations
            extra_fin["valeur"] = question["extra"].get("valeur")
        if question.get("qtype") == "carte":
            extra_fin["carte_iso"] = question["extra"].get("iso")
        if question["extra"].get("audio"):
            extra_fin["audio"] = question["extra"]["audio"]
        self.dernier_fin = {
            "type": "fin_manche", "reponse": question["reponse"],
            "qtype": question.get("qtype", "normal"), **extra_fin,
            "joueurs": self.liste_joueurs(), "mode": self.mode,
            "collectif": (self.score_collectif() if self.mode == "coop" else None),
            "elimines": elimines_ce_tour or None,
            "scores_equipes": (self.scores_equipes() if self.equipes else None),
            **ctx,
        }
        await self.diffuser(self.dernier_fin)
        # On tire tout de suite la question suivante pour que les telephones
        # chargent son image pendant la pause : plus de retard sur l'image.
        self.prochaine = self._piocher()
        if self.prochaine is not None and (self.prochaine.get("image")
                                           or self.prochaine["extra"].get("audio")):
            await self.diffuser(self.msg_precharger(self.prochaine))
        return True

    def msg_precharger(self, question):
        self.dernier_precharge = {"type": "precharger",
                                  "image": question.get("image", ""),
                                  "audio": question["extra"].get("audio", "")}
        return self.dernier_precharge

    async def resynchroniser(self, jeton):
        if self.mission and self.etat=="manche":
            self.mission.reveil.set()
            return
        """Remet a niveau un joueur qui (re)arrive en cours de partie."""
        j = self.joueurs.get(jeton)
        if not j or not self.question:
            return
        if self.etat == "manche":
            m = self.msg_manche(self.duree_courante, self.ctx_manche)
            if j.get("trouve"):
                m["deja_trouve"] = True
            elif j.get("bloque"):
                m["deja_bloque"] = True
            await self.envoyer(j, m)
        elif self.etat == "pause" and self.dernier_fin:
            m = self.msg_manche(self.duree_courante, self.ctx_manche)
            m["ecoule"] = self.duree_courante
            await self.envoyer(j, m)
            await self.envoyer(j, dict(self.dernier_fin, joueurs=self.liste_joueurs()))
            if self.dernier_precharge and self.prochaine is not None:
                await self.envoyer(j, self.dernier_precharge)

    async def jouer(self):
        self.stats = {"rapide_pseudo": None, "rapide_temps": None,
                      "firsts": {}, "colles": 0}
        self.tour_i = 0
        try:
            while self.etat != "fini":
                repondeurs, ctx = None, {}
                if self.mode == "chacun":
                    ordre = [k for k in self.joueurs
                             if self.joueurs[k]["ws"] is not None]
                    if not ordre:
                        await asyncio.sleep(0.3)
                        continue
                    actif = ordre[self.tour_i % len(ordre)]
                    self.tour_i += 1
                    repondeurs = {actif}
                    ctx = {"tour": self.joueurs[actif]["pseudo"]}

                ok = await self._run_manche(repondeurs, ctx)
                if not ok:
                    return

                fini, extra = self.evaluer_fin()
                if fini:
                    # On laisse le temps de lire la derniere reponse avant le score.
                    await asyncio.sleep(self.pause_effective())
                    self.etat = "fini"
                    if self.mode == "defi":
                        g = self.defi["grille"]
                        extra["defi"] = {
                            "numero": self.defi["numero"],
                            "date": self.defi["date"],
                            "grille": g, "total": len(self.defi["ids"]),
                            "trouves": sum(1 for x in g if x != "rate"),
                        }
                    await self.diffuser({
                        "type": "fin_partie", "joueurs": self.liste_joueurs(),
                        "stats": self.bilan_stats(), "mode": self.mode,
                        "scores_equipes": (self.scores_equipes()
                                           if self.equipes else None),
                        "manches": self.numero, "solo": self.solo,
                        "recap": self.historique,
                        **extra,
                    })
                    return

                await asyncio.sleep(self.pause_effective())
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await self.diffuser({"type": "erreur", "message": str(e)})
            self.etat = "salon"
            await self.diffuser_etat()

    async def jouer_tournoi(self):
        """Bracket a elimination directe. Matches joues l'un apres l'autre ;
        tout le monde regarde, seuls les 2 duellistes repondent."""
        self.stats = {"rapide_pseudo": None, "rapide_temps": None,
                      "firsts": {}, "colles": 0}
        try:
            vivants = [k for k in self.joueurs if self.joueurs[k]["ws"] is not None]
            if len(vivants) < 2:
                await self.diffuser({"type": "erreur",
                    "message": "Il faut au moins 2 joueurs pour un tournoi."})
                self.etat = "salon"
                await self.diffuser_etat()
                return

            tour = 1
            while len(vivants) > 1:
                random.shuffle(vivants)
                paires, byes, i = [], [], 0
                while i < len(vivants):
                    if i + 1 < len(vivants):
                        paires.append((vivants[i], vivants[i + 1])); i += 2
                    else:
                        byes.append(vivants[i]); i += 1

                self.etat = "pause"
                await self.diffuser({
                    "type": "tournoi_tour", "tour": tour,
                    "paires": [[self.joueurs[a]["pseudo"], self.joueurs[b]["pseudo"]]
                               for a, b in paires],
                    "byes": [self.joueurs[b]["pseudo"] for b in byes],
                })
                await asyncio.sleep(DELAI_ANNONCE)

                gagnants = list(byes)
                for p1, p2 in paires:
                    g = await self._jouer_match(p1, p2)
                    if g is None:
                        return          # partie interrompue (banque vide)
                    gagnants.append(g)
                vivants = [k for k in gagnants if k in self.joueurs]
                if not vivants:
                    break
                tour += 1

            champion = vivants[0] if vivants else None
            self.etat = "fini"
            await self.diffuser({
                "type": "fin_partie", "joueurs": self.liste_joueurs(),
                "stats": self.bilan_stats(), "mode": "tournoi",
                "recap": self.historique,
                "champion": self.joueurs[champion]["pseudo"] if champion else None,
            })
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await self.diffuser({"type": "erreur", "message": str(e)})
            self.etat = "salon"
            await self.diffuser_etat()

    async def _jouer_match(self, p1, p2):
        """Duel best-of-3 (premier a 2 manches gagnees). Renvoie le jeton
        gagnant, ou None si la banque est vide."""
        self.joueurs[p1]["match"] = 0
        self.joueurs[p2]["match"] = 0
        noms = [self.joueurs[p1]["pseudo"], self.joueurs[p2]["pseudo"]]
        q = 0
        while True:
            q += 1
            avant = {p1: self.joueurs[p1]["score"], p2: self.joueurs[p2]["score"]}
            ctx = {"match": noms,
                   "match_score": [self.joueurs[p1]["match"], self.joueurs[p2]["match"]],
                   "match_q": q}
            ok = await self._run_manche({p1, p2}, ctx)
            if not ok:
                return None
            d1 = self.joueurs[p1]["score"] - avant[p1]
            d2 = self.joueurs[p2]["score"] - avant[p2]
            if d1 > d2:
                self.joueurs[p1]["match"] += 1
            elif d2 > d1:
                self.joueurs[p2]["match"] += 1
            m1, m2 = self.joueurs[p1]["match"], self.joueurs[p2]["match"]
            await asyncio.sleep(PAUSE_ENTRE_MANCHES)   # lire la reponse avant la suite
            if (m1 >= 2 or m2 >= 2 or q >= 3) and (m1 != m2 or q >= 6):
                break

        gagnant = p1 if self.joueurs[p1]["match"] >= self.joueurs[p2]["match"] else p2
        perdant = p2 if gagnant == p1 else p1
        self.joueurs[perdant]["elimine"] = True
        self.etat = "pause"
        await self.diffuser({
            "type": "tournoi_match_fin", "noms": noms,
            "gagnant": self.joueurs[gagnant]["pseudo"],
            "perdant": self.joueurs[perdant]["pseudo"],
            "score": [self.joueurs[p1]["match"], self.joueurs[p2]["match"]],
        })
        await asyncio.sleep(DELAI_ANNONCE)
        return gagnant

    async def _manche_bombe(self, holder, bomb_end):
        """Une question posee au porteur de la bombe. La meche (bomb_end) est
        partagee : elle NE se reinitialise PAS entre les passes. Renvoie
        'passed' (bonne reponse), 'timeout' (meche ecoulee) ou 'empty'."""
        question = self._piocher()
        if question is None:
            await self.diffuser({"type": "erreur",
                                 "message": "Aucune question pour ces categories."})
            self.etat = "salon"
            await self.diffuser_etat()
            return "empty"

        self._reset_manche(question)
        self.repondeurs = {holder}
        reste = max(1.0, bomb_end - time.time())
        self.debut = time.time()
        self.duree_courante = reste
        self.fin_prevue = bomb_end
        self.etat = "manche"
        self.ctx_manche = {"tour": self.joueurs[holder]["pseudo"]}

        await self.diffuser(self.msg_manche(reste, self.ctx_manche))

        while time.time() < bomb_end:
            h = self.joueurs.get(holder)
            if h and h.get("trouve"):
                return "passed"
            if h and h.get("bloque"):        # duel rate : nouvelle question, meme porteur
                await asyncio.sleep(0.6)
                return "retry"
            await asyncio.sleep(0.05)
        return "timeout"

    async def jouer_bombe(self):
        """Patate chaude : le porteur doit repondre pour refiler la bombe. Quand
        la meche (cachee, aleatoire) explose, le porteur du moment perd une vie.
        Dernier joueur en vie gagne."""
        self.stats = {"rapide_pseudo": None, "rapide_temps": None,
                      "firsts": {}, "colles": 0}
        try:
            if len([k for k in self.joueurs if self.joueurs[k]["ws"] is not None]) < 2:
                await self.diffuser({"type": "erreur",
                    "message": "Il faut au moins 2 joueurs pour le mode Bombe."})
                self.etat = "salon"
                await self.diffuser_etat()
                return

            idx = 0
            while True:
                encore = [k for k in self.joueurs if not self.joueurs[k].get("elimine")]
                if len(encore) <= 1:
                    break
                fuse = random.uniform(FUSE_MIN, FUSE_MAX)
                bomb_end = time.time() + fuse
                exploded = None
                while time.time() < bomb_end:
                    vivants = [k for k in self.joueurs
                               if not self.joueurs[k].get("elimine")]
                    if len(vivants) <= 1:
                        break
                    holder = vivants[idx % len(vivants)]
                    res = await self._manche_bombe(holder, bomb_end)
                    if res == "empty":
                        return
                    if res == "passed":
                        idx += 1
                        continue
                    if res == "retry":
                        continue
                    exploded = holder     # timeout : la bombe pete sur le porteur
                    break

                if exploded is not None:
                    h = self.joueurs[exploded]
                    h["vies"] = max(0, h.get("vies", VIES_SURVIE) - 1)
                    if h["vies"] == 0:
                        h["elimine"] = True
                    self.etat = "pause"
                    await self.diffuser({
                        "type": "bombe_explose", "pseudo": h["pseudo"],
                        "vies": h["vies"], "elimine": h["elimine"],
                        "joueurs": self.liste_joueurs(),
                    })
                    await asyncio.sleep(DELAI_ANNONCE)
                    idx += 1

            vivants = [k for k in self.joueurs if not self.joueurs[k].get("elimine")]
            champion = vivants[0] if vivants else None
            self.etat = "fini"
            await self.diffuser({
                "type": "fin_partie", "joueurs": self.liste_joueurs(),
                "stats": self.bilan_stats(), "mode": "bombe",
                "survivant": self.joueurs[champion]["pseudo"] if champion else None,
            })
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await self.diffuser({"type": "erreur", "message": str(e)})
            self.etat = "salon"
            await self.diffuser_etat()

    async def jouer_quittedouble(self):
        """Quitte ou double : chacun part de START_QD points. Avant chaque
        question, on mise une part de son capital ; bonne reponse -> on gagne
        la mise, sinon on la perd (plancher a 0). Meilleur score a la fin."""
        self.stats = {"rapide_pseudo": None, "rapide_temps": None,
                      "firsts": {}, "colles": 0}
        try:
            for j in self.joueurs.values():
                j["score"] = START_QD
            n_max = self.manches_max or MANCHES_QD
            while self.numero < n_max and self.etat != "fini":
                # -- phase de mise --
                self.mises = {}
                self.phase_mise = True
                self.etat = "pause"
                await self.diffuser({
                    "type": "mise_debut", "duree": DUREE_MISE,
                    "manche": self.numero + 1, "manches_max": n_max,
                    "joueurs": self.liste_joueurs(),
                })
                t_fin = time.time() + DUREE_MISE
                while time.time() < t_fin:
                    presents = [k for k, j in self.joueurs.items()
                                if j["ws"] is not None and j["score"] > 0]
                    if presents and all(k in self.mises for k in presents):
                        break
                    await asyncio.sleep(0.1)
                self.phase_mise = False

                # clamp des mises au capital courant (defaut 0 si pas de mise)
                mise_tour = {}
                for k, j in self.joueurs.items():
                    m = max(0, min(int(self.mises.get(k, 0)), j["score"]))
                    mise_tour[k] = m

                # -- question --
                ctx = {"mises": {self.joueurs[k]["pseudo"]: v
                                 for k, v in mise_tour.items() if v > 0}}
                ok = await self._run_manche(None, ctx)
                if not ok:
                    return

                # -- application des mises --
                details = []
                for k, j in self.joueurs.items():
                    m = mise_tour.get(k, 0)
                    if j.get("trouve"):
                        j["score"] += m
                        delta = m
                    else:
                        j["score"] = max(0, j["score"] - m)
                        delta = -m
                    if m > 0 or j["ws"] is not None:
                        details.append({"pseudo": j["pseudo"], "mise": m,
                                        "trouve": bool(j.get("trouve")),
                                        "delta": delta, "score": j["score"]})
                await self.diffuser({
                    "type": "qd_resultat", "details": details,
                    "joueurs": self.liste_joueurs(),
                })
                await asyncio.sleep(self.pause_effective())

            self.etat = "fini"
            await self.diffuser({
                "type": "fin_partie", "joueurs": self.liste_joueurs(),
                "stats": self.bilan_stats(), "mode": "quittedouble",
                "solo": self.solo, "recap": self.historique,
            })
        except asyncio.CancelledError:
            raise
        except Exception as e:
            await self.diffuser({"type": "erreur", "message": str(e)})
            self.etat = "salon"
            await self.diffuser_etat()

    def bilan_stats(self):
        s = self.stats or {}
        firsts = s.get("firsts") or {}
        roi = max(firsts.items(), key=lambda x: x[1]) if firsts else None
        return {
            "plus_rapide": ({"pseudo": s["rapide_pseudo"],
                             "temps": round(s["rapide_temps"], 1)}
                            if s.get("rapide_pseudo") else None),
            "roi_premier": ({"pseudo": roi[0], "n": roi[1]} if roi else None),
            "colles": s.get("colles", 0),
        }

    async def traiter_reponse(self, jeton, texte):
        if self.etat != "manche" or not self.question:
            return
        joueur = self.joueurs.get(jeton)
        if not joueur or joueur.get("trouve") or joueur.get("bloque"):
            return
        if not self.en_jeu(joueur):        # elimine (survie/tournoi) : spectateur
            return
        if self.repondeurs is not None and jeton not in self.repondeurs:
            return                          # pas ton tour (chacun / duel tournoi)
        if time.time() < joueur.get("gel_jusqua", 0):   # gele par un adversaire
            await self.envoyer(joueur, {"type": "gele"})
            return

        joueur["derniere_saisie"] = (texte or "").strip()[:60]
        q = self.question
        qtype = q.get("qtype", "normal")
        texte_public = None          # citez : la reponse prise est montree a tous

        if qtype == "citez":
            groupes = q["extra"].get("groupes", [])
            g = groupe_correspondant(texte, groupes)
            if g is not None and g in self.pris:
                await self.envoyer(joueur, {"type": "deja_pris",
                                            "texte": groupes[g][0],
                                            "par": self.pris[g]})
                return
            bon = g is not None
            if bon:
                self.pris[g] = joueur["pseudo"]
                texte_public = groupes[g][0]
        elif qtype == "duel":
            options = q["extra"].get("options", [])
            g = groupe_correspondant(texte, options)
            bon = (g is not None and g == q["extra"].get("bonne"))
            if g is not None and not bon:
                # Un seul essai : mauvaise option = bloque pour la manche.
                joueur["bloque"] = True
                joueur["serie"] = 0
                await self.envoyer(joueur, {"type": "duel_rate"})
                await self.diffuser({"type": "essai", "pseudo": joueur["pseudo"],
                                     "bon": False, "bloque": True, "texte": ""})
                return
        elif qtype == "chrono":
            ordre = self.ordre_chrono or []
            try:
                idx = [int(x) for x in (texte or "").split(",")]
            except ValueError:
                return
            if sorted(idx) != list(range(len(ordre))):
                return
            # les evenements sont ranges du plus ancien au plus recent en base
            bon = [ordre[i] for i in idx] == list(range(len(ordre)))
            if not bon:
                await self._un_seul_essai_rate(joueur, {"type": "chrono_rate"})
                return
        elif qtype == "nombre":
            v = lire_nombre(texte)
            # "42.195" : milliers ou decimales ? On garde la lecture la plus proche.
            brut = (texte or "").strip().replace(" ", "")
            if v is not None and re.match(r"^-?\d+\.\d{3}(?!\d)", brut):
                alt = float(re.match(r"^-?\d+\.\d{3}", brut).group(0))
                cible = float(q["extra"].get("valeur", 0))
                if abs(alt - cible) < abs(v - cible):
                    v = alt
            if v is None:
                await self.envoyer(joueur, {"type": "rate"})
                return
            joueur["estimation"] = v
            joueur["t_estim"] = time.time() - self.debut
            joueur["bloque"] = True              # une seule estimation par question
            await self.envoyer(joueur, {"type": "estimation_ok", "valeur": v})
            await self.diffuser({"type": "essai", "pseudo": joueur["pseudo"],
                                 "bon": False, "texte": "🔒 a donné son estimation"})
            return
        elif qtype == "carte" and q["extra"].get("mode") == "cliquer":
            bon = (texte or "").strip() == str(q["extra"].get("iso"))
            if not bon:
                await self._un_seul_essai_rate(
                    joueur, {"type": "carte_rate", "clic": (texte or "")[:4]})
                return
        else:
            bon = verifier_reponse(texte, q["reponse"], q["alias"])

        if not bon:
            await self.envoyer(joueur, {"type": "rate"})
            joueur["serie"] = 0            # une erreur casse la serie
            # On montre l'essai rate a tout le monde (le fil des reponses).
            essai = (texte or "").strip()[:40]
            if essai and qtype != "duel":
                await self.diffuser({
                    "type": "essai",
                    "pseudo": joueur["pseudo"],
                    "texte": essai,
                    "bon": False,
                })
            return

        joueur["t_trouve"] = time.time() - self.debut

        # Mode "quitte ou double" : une bonne reponse marque seulement "trouve".
        # La mise est appliquee en fin de manche (aucun point de vitesse, aucune
        # charge de pouvoir).
        if self.mode == "quittedouble":
            joueur["trouve"] = True
            premier = self.premier is None
            if premier:
                self.premier = jeton
                self.fin_prevue = min(time.time() + self.fenetre_effective(),
                                      self.debut + self.duree_courante)
            if self.stats is not None:
                ec = time.time() - self.debut
                if (self.stats["rapide_temps"] is None
                        or ec < self.stats["rapide_temps"]):
                    self.stats["rapide_temps"] = ec
                    self.stats["rapide_pseudo"] = joueur["pseudo"]
                if premier:
                    self.stats["firsts"][joueur["pseudo"]] = (
                        self.stats["firsts"].get(joueur["pseudo"], 0) + 1)
            await self.diffuser({"type": "essai", "pseudo": joueur["pseudo"],
                                 "bon": True, "texte": texte_public})
            await self.envoyer(joueur, {"type": "trouve", "points": 0,
                                        "premier": premier, "double": False})
            await self.diffuser({
                "type": "quelquun_a_trouve", "pseudo": joueur["pseudo"],
                "premier": premier,
                "fin_dans": max(0, round(self.fin_prevue - time.time())),
                "joueurs": self.liste_joueurs(),
            })
            return

        ecoule = time.time() - self.debut
        gagnes = points_pour(ecoule, self.duree_courante)
        premier = self.premier is None
        if premier:
            self.premier = jeton
            gagnes += BONUS_PREMIER
            # La manche se termine plus tard, sans depasser la duree prevue.
            self.fin_prevue = min(time.time() + self.fenetre_effective(),
                                  self.debut + self.duree_courante)

        # Pouvoir "double ou rien" arme : points de la manche doubles.
        double = joueur.get("double_arme")
        if double:
            gagnes *= 2
            joueur["double_arme"] = False

        joueur["score"] += gagnes
        joueur["trouve"] = True

        # Serie de bonnes reponses -> charges de pouvoir (mode "pouvoirs" seul).
        if self.mode == "pouvoirs":
            joueur["serie"] = joueur.get("serie", 0) + 1
            if joueur["serie"] % SERIE_POUR_CHARGE == 0:
                joueur["charges"] = min(3, joueur.get("charges", 0) + 1)
                await self.envoyer(joueur, {"type": "charge_gagnee",
                                            "charges": joueur["charges"]})

        # Stats de la partie (podium + faits rigolos).
        if self.stats is not None:
            if (self.stats["rapide_temps"] is None
                    or ecoule < self.stats["rapide_temps"]):
                self.stats["rapide_temps"] = ecoule
                self.stats["rapide_pseudo"] = joueur["pseudo"]
            if premier:
                self.stats["firsts"][joueur["pseudo"]] = (
                    self.stats["firsts"].get(joueur["pseudo"], 0) + 1)

        # Bonne reponse : on l'annonce dans le fil SANS reveler le mot.
        await self.diffuser({
            "type": "essai",
            "pseudo": joueur["pseudo"],
            "bon": True,
            "texte": texte_public,
        })

        await self.envoyer(joueur, {
            "type": "trouve", "points": gagnes, "premier": premier,
            "double": double})
        await self.diffuser({
            "type": "quelquun_a_trouve",
            "pseudo": joueur["pseudo"],
            "premier": premier,
            "fin_dans": max(0, round(self.fin_prevue - time.time())),
            "joueurs": self.liste_joueurs(),
        })

    async def _un_seul_essai_rate(self, joueur, message):
        """Formats a un seul essai (chrono, carte a toucher) : rate = bloque."""
        joueur["bloque"] = True
        joueur["serie"] = 0
        await self.envoyer(joueur, message)
        await self.diffuser({"type": "essai", "pseudo": joueur["pseudo"],
                             "bon": False, "bloque": True, "texte": ""})

    def _resoudre_nombre(self, question):
        """Plus proche gagne : points selon la precision de chaque estimation,
        bonus pour le plus proche. Renvoie [[pseudo, estimation, points, meilleur]]."""
        ex = question["extra"]
        v = float(ex.get("valeur", 0))
        annee = ex.get("mode") == "annee"
        res = []
        for jeton, j in self.joueurs.items():
            e = j.get("estimation")
            if e is None:
                continue
            err = abs(e - v)
            if annee:
                pts = (10 if err < 0.5 else 8 if err <= 2 else 6 if err <= 5
                       else 4 if err <= 10 else 2 if err <= 25 else 0)
            else:
                r = err / abs(v) if v else (0 if err == 0 else 1)
                pts = (10 if r <= 0.02 else 8 if r <= 0.05 else 6 if r <= 0.10
                       else 4 if r <= 0.25 else 2 if r <= 0.5 else 0)
            res.append([jeton, j, e, err, pts])
        if not res:
            return []
        meilleur = min(r[3] for r in res)
        sortie = []
        for jeton, j, e, err, pts in res:
            top = (err == meilleur and pts > 0)
            if top:
                pts += BONUS_PREMIER
                if self.premier is None:
                    self.premier = jeton
            j["score"] += pts
            j["trouve"] = pts >= 4               # assez proche pour compter "trouve"
            j["t_trouve"] = j.get("t_estim")
            sortie.append([j["pseudo"], e, pts, top])
        sortie.sort(key=lambda x: -x[2])
        return sortie

    def _noter_historique(self, question, elimines_ce_tour=()):
        """Garde la question, la bonne reponse et le resultat de chacun (recap)."""
        ent = {
            "id": question.get("id"), "n": self.numero, "question": question["question"],
            "categorie": question["categorie"], "image": question.get("image", ""),
            "qtype": question.get("qtype", "normal"), "reponse": question["reponse"],
            "joueurs": {},
        }
        if ent["qtype"] == "citez":
            ent["trouvees"] = [[question["extra"]["groupes"][i][0], p]
                               for i, p in self.pris.items()]
        for k, j in self.joueurs.items():
            if self.repondeurs is not None and k not in self.repondeurs:
                continue
            if (self.repondeurs is None and not self.en_jeu(j)
                    and j["pseudo"] not in (elimines_ce_tour or ())):
                continue
            ent["joueurs"][j["pseudo"]] = {
                "trouve": bool(j.get("trouve")),
                "temps": (round(j["t_trouve"], 1) if j.get("trouve") and j.get("t_trouve")
                          else None),
                "saisie": "" if j.get("trouve") else j.get("derniere_saisie", ""),
                "passe": bool(j.get("passe")),
            }
        self.historique.append(ent)
        if len(self.historique) > 60:          # parties tres longues : on garde la fin
            self.historique = self.historique[-60:]

    def lancer(self):
        """Remet les compteurs a zero et lance la boucle du mode choisi.
        Renvoie False si une partie tourne deja (verrou anti double-lancement)."""
        if not (self.etat in ("salon", "fini")
                and (self.boucle is None or self.boucle.done())):
            return False
        for j in self.joueurs.values():
            j["score"] = 0
            j["trouve"] = False
            j["bloque"] = False
            j["vies"] = VIES_SURVIE
            j["elimine"] = False
            j["charges"] = 0
            j["serie"] = 0
            j["cooldown"] = 0
            j["gel_jusqua"] = 0
            j["double_arme"] = False
            j["match"] = 0
        self.deja_posees = []
        self.numero = 0
        self.repondeurs = None
        self.historique = []
        self.prochaine = None
        self.dernier_fin = None
        self.dernier_precharge = None
        if self.mode == "montre":
            self.fin_montre = time.time() + TEMPS_MONTRE
        if self.mode == "defi":
            self.defi["grille"] = []
        self.question = None
        fabrique = Nouveaux if self.mode in SIX else Defis if self.mode in TRIO else Fete if self.mode in FETE else Mission
        self.mission = fabrique(self) if self.mode in MISSIONS else None
        self.etat = "manche"   # verrou synchrone anti double-lancement
        if self.mission:
            self.boucle = asyncio.create_task(self.mission.jouer())
        elif self.mode == "tournoi":
            self.boucle = asyncio.create_task(self.jouer_tournoi())
        elif self.mode == "bombe":
            self.boucle = asyncio.create_task(self.jouer_bombe())
        elif self.mode == "quittedouble":
            self.boucle = asyncio.create_task(self.jouer_quittedouble())
        else:
            self.boucle = asyncio.create_task(self.jouer())
        return True

    async def utiliser_pouvoir(self, jeton, pouvoir, cible=None):
        """Depense 1 charge pour declencher un pouvoir (conditions: manche en
        cours, joueur en jeu qui n'a pas encore trouve, charge dispo, recharge
        ecoulee)."""
        if self.mode != "pouvoirs":
            return                          # pouvoirs reserves au mode dedie
        if self.etat != "manche" or pouvoir not in POUVOIRS:
            return
        j = self.joueurs.get(jeton)
        if (not j or j.get("trouve") or j.get("bloque") or not self.en_jeu(j)
                or j["ws"] is None):
            return
        if self.repondeurs is not None and jeton not in self.repondeurs:
            return                          # pouvoir reserve aux repondeurs actifs
        maintenant = time.time()
        if j.get("charges", 0) < 1 or maintenant < j.get("cooldown", 0):
            await self.envoyer(j, {"type": "pouvoir_refuse"})
            return

        if pouvoir == "indice":
            ind = indice_question(self.question, self.pris)
            if not ind:                     # pas d'indice possible (duel)
                await self.envoyer(j, {"type": "pouvoir_refuse",
                                       "raison": "Pas d'indice sur cette question"})
                return
            await self.envoyer(j, {"type": "indice", "indice": ind})
        elif pouvoir == "gel":
            for k, autre in self.joueurs.items():
                if (k != jeton and autre["ws"] is not None
                        and self.en_jeu(autre) and not autre.get("trouve")):
                    autre["gel_jusqua"] = maintenant + DUREE_GEL
                    await self.envoyer(autre, {"type": "gele_debut",
                                               "duree": DUREE_GEL,
                                               "par": j["pseudo"]})
        elif pouvoir == "double":
            j["double_arme"] = True
        elif pouvoir == "skip":
            # Passe la manche sans penalite : compte comme "traite" (protege
            # d'une perte de vie en survie) mais ne rapporte aucun point.
            j["trouve"] = True

        j["charges"] = j.get("charges", 0) - 1
        j["cooldown"] = maintenant + COOLDOWN_POUVOIR
        await self.envoyer(j, {"type": "pouvoir_ok", "pouvoir": pouvoir,
                               "charges": j["charges"]})
        # Petit avis public que quelqu'un a joue un pouvoir (ambiance).
        await self.diffuser({"type": "pouvoir_joue",
                             "pseudo": j["pseudo"], "pouvoir": pouvoir})


async def fermer_ws(ws):
    try:
        await asyncio.wait_for(ws.close(), timeout=3)
    except Exception:
        pass


def nouveau_code():
    while True:
        code = "".join(random.choices(string.ascii_uppercase, k=4))
        if code not in salons:
            return code


# --- Routes ----------------------------------------------------------------

# Version de la page : change a chaque mise en ligne. L'appli installee sur le
# telephone la compare pour se recharger toute seule quand le site a change.
PAS_DE_CACHE = {"Cache-Control": "no-cache"}
_page = {"mtime": None, "html": "", "version": ""}


def page_accueil():
    m = os.path.getmtime("index.html")
    if _page["mtime"] != m:
        brut = open("index.html", encoding="utf-8").read()
        v = hashlib.sha1(brut.encode("utf-8")).hexdigest()[:10]
        _page.update(mtime=m, version=v, html=brut.replace("__VERSION__", v))
    return _page


@app.get("/")
async def accueil():
    return HTMLResponse(page_accueil()["html"].replace("location.href='/escales/'","location.href='/escales/?via=accueil'"), headers=PAS_DE_CACHE)


@app.get("/version")
async def version():
    return JSONResponse({"v": page_accueil()["version"]},
                        headers={"Cache-Control": "no-store"})


# --- Appli installable (PWA) ---
# Fichiers a plat dans le dossier (pwa-*.png, pwa-sw.js, pwa-manifest.webmanifest)
# pour rester simples a envoyer sur GitHub.
FICHIERS_PWA = {"icon-192.png", "icon-512.png", "icon-maskable-512.png",
                "apple-touch-icon.png", "favicon-48.png"}


@app.get("/pwa/{nom}")
async def fichier_pwa(nom: str):
    if nom not in FICHIERS_PWA:
        return Response(status_code=404)
    return FileResponse(f"pwa-{nom}", media_type="image/png",
                        headers={"Cache-Control": "public, max-age=604800"})


@app.get("/manifest.webmanifest")
async def manifeste():
    return FileResponse("pwa-manifest.webmanifest",
                        media_type="application/manifest+json")


@app.get("/carte.json")
async def carte_monde():
    # Carte du monde pre-projetee (Natural Earth, domaine public) : chemins SVG par pays.
    return FileResponse("pwa-carte.json", media_type="application/json",
                        headers={"Cache-Control": "public, max-age=604800"})


@app.get("/sw.js")
async def service_worker():
    # Servi a la racine pour que le service worker couvre tout le site.
    return FileResponse("pwa-sw.js", media_type="application/javascript",
                        headers={"Cache-Control": "no-cache"})


@app.websocket("/ws")
async def websocket(ws: WebSocket):
    await ws.accept()
    salon = None
    jeton = None

    try:
        while True:
            try:
                message = json.loads(await ws.receive_text())
            except (ValueError, TypeError):
                continue
            if not isinstance(message, dict):
                continue
            action = message.get("type")

            # --- battement de coeur : le telephone verifie que la connexion vit ---
            if action == "ping":
                if salon is not None and jeton in salon.joueurs \
                        and salon.joueurs[jeton]["ws"] is not ws:
                    # Le serveur avait lache ce telephone : on le force a se reconnecter.
                    await fermer_ws(ws)
                    break
                await ws.send_text('{"type":"pong"}')
                continue

            # --- entrer dans un salon ---
            if action in ("creer", "rejoindre") and salon is None:
                pseudo = (message.get("pseudo") or "").strip()[:16]
                jeton = message.get("jeton") or ""
                if not pseudo or not jeton:
                    await ws.send_text(json.dumps({
                        "type": "erreur", "message": "Choisis un pseudo."}))
                    continue

                ids_rev = []
                if action == "creer" and isinstance(message.get("revision"), list):
                    for x in message["revision"][:REVISION_MAX]:
                        try:
                            x = int(x)
                        except (TypeError, ValueError):
                            continue
                        if x not in ids_rev and question_par_id(x):
                            ids_rev.append(x)
                    if not ids_rev:
                        await ws.send_text(json.dumps({
                            "type": "erreur",
                            "message": "Rien à réviser pour l'instant."}))
                        continue

                if action == "creer":
                    code = nouveau_code()
                    salons[code] = Salon(code)
                    salon = salons[code]
                    salon.hote = jeton
                    if message.get("solo") or message.get("defi"):
                        salon.solo = True
                    if message.get("defi"):
                        jour = date_algerie()
                        salon.mode = "defi"
                        salon.defi = {"date": jour.isoformat(),
                                      "numero": numero_defi(jour),
                                      "ids": choisir_defi(jour), "grille": []}
                    elif ids_rev:
                        salon.solo = True
                        salon.mode = "revision"
                        salon.revision = ids_rev
                else:
                    code = (message.get("code") or "").strip().upper()
                    salon = salons.get(code)
                    if salon is None:
                        await ws.send_text(json.dumps({
                            "type": "erreur",
                            "message": "Ce code ne correspond a aucun salon."}))
                        continue
                    if salon.solo and jeton not in salon.joueurs:
                        await ws.send_text(json.dumps({
                            "type": "erreur",
                            "message": "Ce salon est une partie solo."}))
                        salon = None
                        continue
                    if (jeton not in salon.joueurs
                            and len(salon.joueurs) >= JOUEURS_MAX):
                        await ws.send_text(json.dumps({
                            "type": "erreur", "message": "Le salon est plein."}))
                        salon = None
                        continue

                if salon.mission and salon.etat=="manche" and jeton not in salon.mission.ids:
                    await ws.send_text(json.dumps(dict(type="erreur",message="Mission en cours. Reviens à la prochaine partie.")))
                    salon=None
                    continue
                avatar = (message.get("avatar") or "").strip()[:8]
                if jeton in salon.joueurs:
                    # Reconnexion : on recupere le score. L'ancienne connexion
                    # (souvent morte sans le savoir) est fermee proprement.
                    ancien = salon.joueurs[jeton].get("ws")
                    if ancien is not None and ancien is not ws:
                        asyncio.create_task(fermer_ws(ancien))
                    salon.joueurs[jeton]["ws"] = ws
                    salon.joueurs[jeton]["pseudo"] = pseudo
                    salon.joueurs[jeton]["avatar"] = avatar
                else:
                    salon.joueurs[jeton] = {
                        "pseudo": pseudo, "score": 0, "ws": ws,
                        "trouve": False, "equipe": None, "avatar": avatar}
                    if salon.equipes:
                        salon.equilibrer()
                if salon.hote not in salon.joueurs:
                    salon.hote = jeton

                await ws.send_text(json.dumps({
                    "type": "entre", "code": salon.code, "jeton": jeton,
                    "solo": salon.solo, "mode": salon.mode, "etat": salon.etat,
                    "defi": ({"numero": salon.defi["numero"]}
                             if salon.defi else None),
                    "revision": len(salon.revision) or None}, ensure_ascii=False))
                await salon.diffuser_etat()

                # Le defi demarre tout seul des l'arrivee du joueur.
                if salon.mode in ("defi", "revision") and salon.etat == "salon":
                    salon.lancer()
                    continue

                # Le retardataire (ou celui qui revient) recupere la manche en cours.
                await salon.resynchroniser(jeton)
                continue

            if salon is None:
                continue

            if salon.joueurs[jeton]["ws"] is not ws:
                break
            if salon.mission and salon.etat=="manche":
                if action=="mission":
                    erreur=salon.mission.action(jeton,message)
                    if erreur:
                        await salon.envoyer(salon.joueurs[jeton],dict(type="alerte",message=erreur))
                continue
            if action=="retour" and salon.etat=="fini" and salon.mission:
                salon.etat="salon"
                salon.mission=None
                await salon.diffuser_etat()
                continue
            if action=="demarrer" and salon.mode in MISSIONS:
                minimum=MISSIONS[salon.mode]
                maximum=JOUEURS_MAX if salon.mode in FETE else 8
                if not minimum<=len(salon.actifs())<=maximum:
                    await salon.envoyer(salon.joueurs[jeton],dict(type="alerte",message=f"Il faut de {minimum} à {maximum} joueurs connectés."))
                    continue
            # --- reglages, reserves a l'hote ---
            if action=="optionsFete" and jeton==salon.hote and salon.mode in PERSONNALISABLES and salon.etat in ("salon","fini") and message.get("mode")==salon.mode:
                nb=message.get("nb")
                if type(nb)==int: salon.tours_fete=max(5,min(50,nb))
                selection=message.get("choix")
                valid=disponibles(salon.mode)
                if isinstance(selection,list):
                    choix=[k for k in valid if k in selection]
                    if len(choix)==len(valid):salon.filtres_fete.pop(salon.mode,None)
                    elif choix:salon.filtres_fete[salon.mode]=choix
                await salon.diffuser_etat()
            elif action == "reglages" and jeton == salon.hote:
                cats = [c for c in message.get("categories", [])
                        if c in CATEGORIES]
                difs = [d for d in message.get("difficultes", [])
                        if d in DIFFICULTES]
                salon.categories = cats or list(CATEGORIES_DEFAUT)
                salon.difficultes = difs or list(DIFFICULTES)
                if "duree" in message:
                    try:
                        salon.duree = max(10, min(40, int(message["duree"])))
                    except (TypeError, ValueError):
                        pass
                if "objectif" in message:
                    try:
                        salon.objectif = max(20, min(300, int(message["objectif"])))
                    except (TypeError, ValueError):
                        pass
                if "manches_max" in message:
                    try:
                        salon.manches_max = max(0, min(50, int(message["manches_max"])))
                    except (TypeError, ValueError):
                        pass
                if "flou" in message:
                    salon.flou = bool(message["flou"])
                if "speciales" in message:
                    salon.speciales = bool(message["speciales"])
                await salon.diffuser_etat()

            elif action == "mode" and jeton == salon.hote:
                m = message.get("mode")
                if salon.solo and m not in MODES_SOLO:
                    m = None
                if salon.mode in ("defi", "revision"):
                    m = None
                if m in MODES and salon.etat in ("salon", "fini"):
                    salon.mode = m
                    salon.equipes = (m == "equipes")
                    if salon.equipes:
                        salon.equilibrer()
                    await salon.diffuser_etat()

            elif action == "pouvoir":
                await salon.utiliser_pouvoir(jeton, message.get("pouvoir"),
                                             message.get("cible"))

            elif action == "choisir_equipe":
                e = message.get("equipe")
                if e in ("A", "B") and jeton in salon.joueurs:
                    salon.joueurs[jeton]["equipe"] = e
                    await salon.diffuser_etat()

            elif action == "demarrer":
                # N'importe quel joueur peut (re)lancer : le gagnant n'est pas
                # forcement l'hote. Le defi du jour ne se rejoue pas.
                if salon.mode not in ("defi", "revision"):
                    salon.lancer()

            elif action == "miser":
                if (salon.mode == "quittedouble" and salon.phase_mise
                        and jeton in salon.joueurs):
                    try:
                        salon.mises[jeton] = max(0, int(message.get("mise", 0)))
                    except (TypeError, ValueError):
                        pass

            elif action == "reponse":
                await salon.traiter_reponse(jeton, message.get("texte", ""))

            elif action == "passer":
                # Solo uniquement (pas le defi) : on abandonne la question en
                # cours au lieu d'attendre la fin du chrono.
                j = salon.joueurs.get(jeton)
                if (salon.solo and salon.mode != "defi" and salon.etat == "manche"
                        and j and not j.get("trouve")):
                    j["passe"] = True
                    j["bloque"] = True

            elif action == "signaler":
                q = salon.question
                j = salon.joueurs.get(jeton)
                deja = j.setdefault("signales", set()) if j else set()
                if q and j and q["id"] not in deja:
                    deja.add(q["id"])
                    signaler_question(q["id"])
                    asyncio.create_task(envoyer_signalement(
                        q, message.get("raison", "autre"), j["pseudo"],
                        j.get("derniere_saisie", "")))

            elif action == "reaction":
                emo = message.get("emoji")
                j = salon.joueurs.get(jeton)
                maintenant = time.time()
                if (j and emo in REACTIONS and not salon.solo
                        and maintenant - j.get("t_reaction", 0) >= DELAI_REACTION):
                    j["t_reaction"] = maintenant
                    await salon.diffuser({"type": "reaction", "emoji": emo,
                                          "pseudo": j["pseudo"],
                                          "avatar": j.get("avatar", "")})

    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        # Seulement si c'est bien CETTE connexion qui est enregistree : si le
        # joueur s'est deja reconnecte, on ne coupe pas sa nouvelle connexion.
        if salon and jeton in salon.joueurs:
            if salon.joueurs[jeton]["ws"] is ws:
                salon.joueurs[jeton]["ws"] = None
                if salon.mission:
                    salon.mission.reveil.set()
                try:
                    await salon.diffuser_etat()
                except Exception:
                    pass
            # Salon vide : on le supprime apres le delai de reconnexion.
            if not salon.actifs():
                await asyncio.sleep(DELAI_RECONNEXION)
                if salon.code in salons and not salon.actifs():
                    if salon.boucle:
                        salon.boucle.cancel()
                    salons.pop(salon.code, None)


from hotel404 import install as installer_hotel
installer_hotel(app)
from escales import install as installer_escales
installer_escales(app)
app.include_router(_modules["cinema"].router)
app.include_router(_modules["amnesie"].router)
app.include_router(_modules["barrage"].router)
app.include_router(_modules["regards"].router)
app.include_router(_modules["rail"].router)
app.include_router(_modules["echo"].router)
app.include_router(_modules["phare"].router)
app.include_router(_modules["cite"].router)
app.include_router(_modules["souk"].router)
app.include_router(_modules["zero"].router)

if __name__ == "__main__":
    import socket
    import uvicorn

    try:
        ip = socket.gethostbyname(socket.gethostname())
    except Exception:
        ip = "ton-ip-locale"

    print("\n" + "=" * 52)
    print("  Serveur lance.")
    print(f"  Sur ce PC        : http://localhost:8000")
    print(f"  Sur le wifi      : http://{ip}:8000")
    print("  Arreter          : Ctrl + C")
    print("=" * 52 + "\n")

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")
