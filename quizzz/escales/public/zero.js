const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.zero||'{"played":0,"wins":0,"stars":0,"best":{}}')
function sound(){
 if(!window.AudioContext)return
 if(!audio){
 audio=new AudioContext();gain=audio.createGain();gain.connect(audio.destination);gain.gain.value=.32
 const b=audio.createBuffer(1,audio.sampleRate*4,audio.sampleRate),d=b.getChannelData(0)
 for(let i=0;i<d.length;i++)d[i]=(Math.random()-.5)*.09
 const rain=audio.createBufferSource(), filter=audio.createBiquadFilter()
 rain.buffer=b;rain.loop=true;filter.frequency.value=380;const surf=audio.createOscillator(),depth=audio.createGain();surf.frequency.value=.42;depth.gain.value=420;surf.connect(depth).connect(filter.frequency);surf.start();rain.connect(filter).connect(gain);rain.start()
 }
 audio.resume()
}
function tone(f=290,len=.09,delay=0,vol=.25,type='sine'){
 if(!audio||muted)return
 const o=audio.createOscillator(),g=audio.createGain(),t=audio.currentTime+delay
 o.type=type;o.frequency.value=f;g.gain.setValueAtTime(vol,t);g.gain.exponentialRampToValueAtTime(.0001,t+len)
 o.connect(g).connect(gain);o.start(t);o.stop(t+len)
}
function toast(x){
 let a=$('toast');(box.open?box:document.body).append(a);a.hidden=false;a.textContent=x;clearTimeout(timer);timer=setTimeout(()=>a.hidden=true,2700)
}
function dialog(title,body,zoom=''){box.classList.remove('editFilm');
 document.body.append($('toast'));$('toast').hidden=true
 box.innerHTML='<button class="close" onclick="box.close()">✕</button>'+zoom+'<h2>'+title+'</h2>'+body
 if(!box.open)box.showModal()
 box.scrollTop=0
}
box.onclose=()=>{clearInterval(tick);active='';document.body.append($('toast'))}
function btn(label,js,cls=''){return '<button class="'+cls+'" onclick="'+js+'">'+label+'</button>'}
const action=(label,k,v='')=>btn(label,"send('"+k+"','"+v+"')",'primary')
const recovery=gameRecovery('zero'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 20 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 23 H 59</small>
 <h1>${L('La Bobine zéro','Reel Zero')}</h1>
 <p>${L('Une séance sans public. Neuf scènes coupées. À l’écran, tu entres dans la salle avec une minute d’avance sur tes propres gestes. Qui tient la caméra ?','An empty cinema. Nine missing scenes. On screen, you enter the theatre one minute before you actually do. Who is behind the camera?')}</p>
 <small>${L('Difficile · 20 à 35 min · Sans sursaut','Hard · 20–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 20" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Le projecteur tourne encore.','The projector is still running.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
}

let auth={}
function enter(op){
 sound()
 if(op==='resume'){
 const saved=recovery.read()
 if(!saved)return landing()
 auth={code:saved.code,token:saved.token}
 wall=[0,1,2,3].includes(saved.wall)?saved.wall:0
 }
 else{
 let name=$('nick').value.trim()
 if(!name)return $('nick').focus()
 if(recovery.read()&&!confirm(L('Remplacer la partie sauvegardée ?','Replace your saved game?')))return
 wall=0
 localStorage.pseudo=name;auth={name,code:$('code').value.trim().toUpperCase()}
 }
 if(matchMedia('(pointer:coarse)').matches)full()
 send(op,$('mode').value)
}
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/zero',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 20 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans La Bobine zéro.','Share this code in Reel Zero.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/zero',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v,step:s?.stage}),signal:AbortSignal.timeout(8000)})
 const d=await res.json()
 if(d.error){
 if(d.error==='missing'){recovery.forget();s=null;$('game').hidden=true;home.hidden=false;box.close();landing();return toast(L('Partie expirée ou serveur redémarré.','Game expired or server restarted.'))}
 return toast(L('Vérifie le code, le pseudo et les places disponibles.','Check the code, name and availability.'))
 }
 if(d.token){auth={code:d.code,token:d.token};}
 const prev=s;s=d
 if(d.token||(!prev?.bag&&s.bag))recovery.remember()
 if(!s.bag){if(JSON.stringify(prev)!==JSON.stringify(s))lobby();return}
 until=Date.now()+s.left*1000
 if(s.winner!==undefined){if(prev?.winner===undefined)end();else $('board').innerHTML=ranks();return}
 if(!prev?.bag){home.hidden=true;$('game').hidden=false;draw();if(op!=='resume')intro();tone(820,.65)}
 if(s.wrong)toast(L('Faux raccord · réessaie','Mismatch · try again'))
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Panne générale…','Blackout…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 if(box.open){box.close();active=''};wall=Math.floor(s.bag.length/3);recovery.remember()

 tone(560,.25);tone(880,.32,.13)
 draw();toast('✦ '+s.bag.length+' / 10 · '+objective())
 }
 if(active&&s.hints.includes(active)&&!prev?.hints?.includes(active)&&!has(active)&&s.left&&s.dark<=0)inspect(active)
 if(op==='dark')box.close()
 hud()
 }catch(e){console.warn(e);toast(L('Connexion interrompue','Connection interrupted'))}finally{busy=false}
}
setInterval(()=>{if(s&&s.winner===undefined)send('poll')},1400)
function end(){
 box.close();home.hidden=false;$('game').hidden=true
 if(gain)gain.gain.value=0
 const win=s.spy?s.winner===-1:s.winner===s.team
 if(win&&!s.spy){home.classList.add('victory');home.scrollTop=0}
 const id=s.code+auth.token
 if(save.last!==id){
 save.last=id;save.played++
 if(win){save.wins++;save.stars+=s.spy?1:s.stars;if(!s.spy)save.best[s.mode]=Math.min(save.best[s.mode]||Infinity,s.elapsed)}
 localStorage.zero=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 20 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Le dernier raccord','The last splice')):L('Écran noir','Blackout')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('La caméra pivote. Le projectionniste, c’est toi. Tu avais coupé ces neuf scènes pour empêcher la prochaine séance de recommencer. Que fais-tu de la bobine ?','The camera turns. You are the projectionist. You cut those nine scenes to keep the next screening from repeating. What will you do with the reel?'):L('Le rideau tombe. Il est à nouveau 23 h 59.','The curtain falls. It is 11:59 pm again.')}</p>${win&&!s.spy?ending(id):''}<p></p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=zero">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/10').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 $('scan').textContent=L('Bobine','Reel')
}
$('hint').onclick=()=>{if(s.left&&s.dark<=0&&!s.spy)inspect(s.stage)}
setInterval(()=>{
 if(!s?.bag||s.winner!==undefined)return
 const t=Math.max(0,Math.ceil((until-Date.now())/1000))
 $('time').textContent=clock(t)
 if(lastBeat===t)return
 lastBeat=t
 if(t<60){tone(65,.34,0,.55);tone(57,.3,.24,.38)}
},200)

$('quit').onclick=()=>dialog('N° 20',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let tick,seq='',reverse=false,lastLook=0,photo=0
const names=L(['La Dernière Séance','Protocole Amnésie','Le Barrage','Le Musée des Regards','Le Dernier Aiguillage','La Chambre des Échos','Le Phare des Brumes','La Cité renversée','Le Souk des Ombres','La Bobine zéro'],['The Last Screening','Protocol Amnesia','The Dam','The Museum of Eyes','The Last Switch','The Echo Chamber','Beacon in the Mist','The Inverted City','Market of Shadows','Reel Zero'])
const views=L(['Cabine','Hall','Toit','Grande salle'],['Booth','Lobby','Roof','Auditorium'])
const idx=()=>s.bag.length,objective=()=>names[idx()],row=t=>'<div class="row">'+t+'</div>',out=t=>'<output>'+t+'</output>',grid=(x,n)=>'<div class="marks" style="--n:'+n+'">'+x.join('')+'</div>'
const arrow=d=>({L:'←',U:'↑',R:'→',D:'↓',W:'Ⅱ','/':' ↶ '})[d],arrows=v=>[...v].map(arrow).join(''),sym='◆✦☾☀'
function ending(id){return '<div id="choice">'+row(btn(L('Brûler','Burn'),'finishReel(0)')+btn(L('Projeter','Project'),'finishReel(1)','primary'))+'</div>'}
function finishReel(n){
 home.classList.add(n?'projected':'burned');save.ends=(save.ends||0)|(1<<n);localStorage.zero=JSON.stringify(save)
 $('choice').innerHTML='<div class="credit"><small>'+ (n?L('ACTE II · LES TÉMOINS','ACT II · WITNESSES'):L('00 H 00 · DEMAIN','00:00 · TOMORROW'))+'</small><br>'+(n?L('La salle se remplit. Au premier rang, neuf inconnus te reconnaissent. Cette fois, tu les laisses raconter la suite.','The house fills. Nine strangers in the front row know you. This time you let them tell the rest.'):L('Le film se consume. Pour la première fois, minuit sonne. Dehors, Alger se réveille sans savoir que tu lui as rendu demain.','The film burns. For the first time, midnight strikes. Outside, Algiers wakes unaware you gave it back tomorrow.'))+'<br>◆ '+(save.ends===3?2:1)+' / 2</div>';tone(n?520:210,.7)
}
function intro(){
 active='';dialog(L('Séance privée','Private screening'),'<p>'+L('Neuf scènes ont été coupées de ta vie. Explore les quatre décors. Le repère doré ouvre la scène suivante. Chaque réussite ajoute une bande au montage.','Nine scenes have been cut from your life. Explore four sets. The gold marker opens the next scene. Each success adds a film strip.')+'</p><p>'+L('Les scènes 11 à 19 se jouent ici sans prérequis. En équipe, une réussite suffit pour tous.','Scenes 11–19 need no prior knowledge. One success advances the team.')+'</p>'+(s.spy?btn(L('Saboteur · Panne','Saboteur · Blackout')+' ×'+s.uses,"send('dark')"):'')+btn(L('Moteur !','Action!'),'box.close()','primary'))
}
function logbook(){
 active='';dialog(L('Table de montage','Editing desk'),grid(s.film.map((a,i)=>'<div class="clip">'+(11+i)+'<br>'+a.join('　')+'</div>'),3)+btn('→ '+objective(),'go()','primary'))
}
function turn(d){wall=(wall+d+4)%4;draw();recovery.remember()}
function go(){wall=Math.floor(idx()/3);draw();recovery.remember();inspect(s.stage)}
function draw(){
 const pos=(wall%2?'100%':'0%')+' '+(wall>1?'100%':'0%')
 scene.style.backgroundPosition=pos;$('stage').style.setProperty('--pos',pos)
 scene.innerHTML=[[17,45],[47,39],[82,48],[15,41],[54,57],[91,49],[12,50],[49,20],[84,57],[50,72]].map(([x,y],j)=>Math.floor(j/3)!==wall?'':'<button class="hot '+(j===idx()?'target':j<idx()?'done':'')+'" aria-label="'+names[j]+'" style="left:'+(x-9)+'%;top:'+(y-17)+'%;width:18%;height:34%" onclick="visit('+j+')"></button>').join('')
 $('eyeBar').innerHTML=btn('▶ '+(11+idx())+' · '+objective(),'go()')
 $('view').textContent=views[wall];$('bag').textContent='▤ '+s.film.length+' / 9';hud()
}
function visit(j){if(j===idx())go();else if(j<idx())logbook();else toast(L('Scène verrouillée','Scene locked'))}
$('prev').onclick=()=>turn(-1);$('next').onclick=()=>turn(1);$('scan').onclick=logbook
function inspect(k){
 if(active!==k){seq=idx()===6?s.map.initial:'';reverse=false;photo=0;lastLook=Date.now()}
 active=k;render()
}
const tips=L(['Du plus négatif au plus positif.','Lis la photo de droite à gauche.','Remplis le grand, verse dans le petit, vide le petit.','Clique sur Veiller entre les symboles.','Le feu indique le prochain pas. Ⅱ inverse sa couleur.','Tu peux attendre avant le premier pas.','Les prismes violets laissent passer un rayon supplémentaire.','Utilise ton partenaire comme butée.','Cherche la lettre qui gagne tous ses duels, puis celle qui les perd.','Commence par ▶. Retourne une bande si le symbole voulu est à droite.'],['Lowest to highest.','Read the photo right to left.','Fill the large tank, pour into the small one, empty the small one.','Watch between symbols.','The signal shows the next step. Ⅱ flips its color.','You can wait before your first step.','Purple prisms also let a beam through.','Use your partner as a stop.','Find the letter that wins all comparisons and the one that loses them.','Start at ▶. Reverse a strip if the needed symbol is on its right.'])
function guide(i){
 let v=s.guide
 if(!v)return ''
 const text=i===9?Array.from({length:4},(_,j)=>String(11+Number(v[j*2]))+(v[j*2+1]==='1'?'↶':'→')).join(' '):[4,5,7].includes(i)?arrows(v.slice(0,-2)):i===6?[...v].map((d,j)=>d!==s.map.initial[j]?j+1:'').filter(Boolean).join(' '):''
 return '<p class="tip">'+tips[i]+' '+(text?(i===6?L('À pivoter au départ · ','Turn from start · '):L('Début · ','First · '))+text:'')+'</p>'
}
function reset(){active='';inspect(s.stage)}
function glimpse(){photo=Date.now()+4000;render()}
function watch(){lastLook=Date.now();render()}
function change(x){
 let i=idx()
 if(i===6)seq=[...seq].map((c,j)=>x===j?String(1-c):c).join('')
 else if(i===9){
 if(x==='flip')reverse=!reverse
 else if(![...seq].some((c,j)=>j%2===0&&c===String(x))){seq+=String(x)+Number(reverse);reverse=false}
 }else if(i===5&&x==='/'&&seq.includes('/'))return
 else if((i===0||i===8)&&seq.includes(String(x)))return
 else if(seq.length<24)seq+=x
 tone(340);render()
}
function undo(){seq=seq.slice(0,idx()===9?-2:-1);render()}
const key=(label,x,cls='')=>btn(label,'change('+JSON.stringify(x).replaceAll('"',"'")+')',cls)
function render(){
 clearInterval(tick)
 const i=idx(),a=s.map,top=box.open?box.scrollTop:0
 let p='',b='',ready=false
 if(i===0){
 p=L('Le film traverse minuit. Classe les plans du plus ancien au plus récent. Les nombres sont des secondes avant ou après minuit.','The film crosses midnight. Sort shots from earliest to latest. Numbers are seconds before or after midnight.')
 b=grid(a.reels.map((v,j)=>key((v>0?'+':'')+v,j,seq.includes(j)?'primary':'')),5)+out([...seq].map(j=>a.reels[j]).join('　')||'···');ready=seq.length===5
 }
 if(i===1){
 p=L('Le bracelet apparaît quatre secondes. Entre ses cinq chiffres en sens inverse.','The bracelet appears for four seconds. Enter its five digits in reverse.')
 b=(photo>Date.now()?out(a.memory):btn(L('Voir le cliché','Show photo'),'glimpse()'))+out(seq.padEnd(5,'·'))+grid([1,2,3,4,5,6,7,8,9].map(j=>key(j,j)),3)
 if(photo>Date.now())tick=setTimeout(render,photo-Date.now()+5)
 ready=seq.length===5
 }
 if(i===2){
 let x=0,y=0
 for(let d of seq){
 if(d==='0')x=5
 if(d==='1')y=3
 if(d==='2'){let t=Math.min(x,3-y);x-=t;y+=t}
 if(d==='3')y=0
 if(d==='4')x=0
 if(d==='5'){let t=Math.min(y,5-x);x+=t;y-=t}
 }
 p=L('Verse exactement 4 L dans la cuve de 5 L. Chaque transfert continue jusqu’à vider la source ou remplir la destination.','Get exactly 4 L in the 5 L tank. Pour until empty or full.')
 b=grid([x,y].map((v,j)=>'<div class="tank" style="--f:'+v/(j?3:5)*100+'%">'+v+' / '+(j?3:5)+' L</div>'),2)+grid(L(['Remplir 5','Remplir 3','5 → 3','3 → 5','Vider 5','Vider 3'],['Fill 5','Fill 3','5 → 3','3 → 5','Drain 5','Drain 3']).map((t,j)=>key(t,[0,1,2,5,4,3][j])),2);ready=x===4
 }
 if(i===3){
 p=L('Reproduis la frise. Veille sur la gardienne avant que les 8 secondes passent, sinon elle efface ta saisie.','Copy the frieze. Watch the guardian before 8 seconds pass or she erases your input.')
 b=out([...a.guard].map(c=>sym[c]).join(' '))+row(btn(L('Veiller','Watch'),'watch()','primary')+'<strong id="guard"></strong>')+grid([...sym].map((c,j)=>key(c,j)),4)+out([...seq].map(c=>sym[c]).join(' ')||'···')
 ready=seq.length===5
 tick=setInterval(()=>{let t=8-Math.floor((Date.now()-lastLook)/1000);if(t<=0){seq='';lastLook=Date.now();render();tone(80)}else if($('guard'))$('guard').textContent=t+' s'},150)
 }
 if(i>=4&&i<=7){
 const game=mini(i,a);p=game[0];b=game[1];ready=game[2]
 }
 if(i===8){
 p=L('Le marchand a pesé cinq coffres. Un seul est plus lourd, un seul plus léger. Désigne le lourd, puis le léger. A > B signifie que A pèse plus.','One chest is heavy, one light. Pick heavy then light. A > B means A weighs more.')
 b=grid(a.rows.map(r=>'<span>'+r.join(' ')+'</span>'),2)+grid([...'ABCDE'].map(c=>key(c,c)),5)+out(seq.padEnd(2,'·'));ready=seq.length===2
 }
 if(i===9){
 p=L('Relie ▶ à ■ en utilisant tes neuf bandes. Les symboles voisins doivent coïncider. Inverser retourne la prochaine bande.','Join ▶ to ■ with all nine strips. Adjacent symbols must match. Reverse flips the next strip.')
 let clips=[],bad=false,last='▶'
 for(let j=0;j<seq.length;j+=2){
 let pair=a.tiles[seq[j]].slice();if(seq[j+1]==='1')pair.reverse()
 bad=bad||pair[0]!==last;last=pair[1];clips.push(pair.join(''))
 }
 b=out(clips.join(' · ')||'▶ … ■')+row(key(L('↶ Inverser','↶ Reverse'),'flip',reverse?'primary':''))+grid(a.tiles.map((v,j)=>key((11+j)+'<br>'+(reverse?v.slice().reverse():v).join('　'),j,[...seq].some((c,n)=>n%2===0&&c===String(j))?'used':'clip')),3)
 ready=seq.length===18&&!bad&&last==='■'
 if(bad)b+='<p>'+L('Faux raccord · annule avec ↶','Mismatch · undo with ↶')+'</p>'
 }
 b+=row(btn('↺','reset()')+(i!==6?btn('↶','undo()'):'')+(ready?btn(i===9?L('Projeter','Project'):L('Valider','Confirm'),"send(s.stage,seq)",'primary'):''))
 if(!s.spy)b+=s.guide?guide(i):btn(L('Indice −60 s','Hint −60s'),"send('hint')",'tip')
 dialog((11+i)+' · '+objective(),'<p>'+p+'</p>'+b);box.classList.toggle('editFilm',i===9);box.scrollTop=top
}
function mini(i,a){
 const cells=Array(30).fill(''),dir=(p,d)=>p+({L:-1,R:1,U:-6,D:6,W:0})[d],ok=(p,q)=>q>=0&&q<30&&Math.abs(p%6-q%6)<=1
 let p='',b='',ready=false,invalid=false,lines=''
 const keys=()=>grid([...(i===7?'LURD':'LURDW')].map(d=>key(arrow(d),d)),i===7?4:5)
 if(i===4){
 p=L('Passe par 1 puis ⚑. Les flèches imposent la sortie. Le feu indique la couleur du prochain pas et alterne. Ⅱ attend.','Visit 1 then ⚑. Arrows force exits. The light shows the next step and alternates. Ⅱ waits.')
 let x=a.start,j=0,t=0
 for(let d of seq){
 let y=dir(x,d)
 if(!ok(x,y)||!a.track.includes(y)||(d!=='W'&&((a.arrows[x]&&a.arrows[x]!==d)||(y in a.gates&&a.gates[y]!==((t+1)%2))))){invalid=true;break}
 x=y;t++;if(x===a.stops[j])j++
 }
 for(let q of a.track)cells[q]=a.arrows[q]?arrow(a.arrows[q]):q in a.gates?(a.gates[q]===(t+1)%2?'🟢':'🔴'):'·'
 a.stops.forEach((q,k)=>cells[q]=k<j?'✓':k===a.stops.length-1?'⚑':k+1)
 cells[x]='🚂';ready=j===a.stops.length&&seq.length<=a.limit&&!invalid
 b=keys()+out(arrows(seq)+' '+seq.length+'/'+a.limit)
 if(seq.length>a.limit)invalid=true
 }
 if(i===5){
 p=L('Trace le trajet de ◆ vers les ◇ turquoise, puis remonte le temps. Avance ● vers les ○ or. Occupez les deux 1 ensemble, puis les deux 2. Ⅱ attend.','Record ◆ to cyan ◇, then rewind. Move ● to gold ○. Match both 1s then both 2s together. Ⅱ waits.')
 let [first,second]=seq.split('/'),live=second!==undefined,x=a.start,y=x,j=0
 const moves=live?second:first
 for(let t=0;t<moves.length;t++){
 const u=dir(x,first[t]||'W'),v=live?dir(y,second[t]):y
 if(!ok(x,u)||!ok(y,v)||!a.floor.includes(u)||!a.floor.includes(v)){invalid=true;break}
 x=u;y=v
 if(live&&a.pairs[j]?.[0]===x&&a.pairs[j][1]===y)j++
 }
 for(let q of a.floor)cells[q]='·'
 a.pairs.forEach(([q,r],k)=>{cells[q]='<b>◇'+(k+1)+'</b>';cells[r]='<em>○'+(k+1)+'</em>'})
 cells[x]='<b>◆</b>';if(live)cells[y]='<em>●</em>'
 invalid=invalid||moves.length>a.limit||first.length>a.limit
 b=keys()+(!live&&first?key(L('Remonter le temps','Rewind'),'/','primary'):'')+out(arrows(seq)+' '+moves.length+'/'+a.limit+' · '+j+'/2')
 ready=!invalid&&j===a.pairs.length
 }
 if(i===6){
 p=L('Pivote les miroirs pour éclairer toutes les balises ◎. Le prisme violet laisse aussi passer un rayon tout droit.','Rotate mirrors to light all ◎ beacons. The violet prism also passes a beam straight through.')
 let stack=[[a.source,a.dir]],seen=new Set(),hits=new Set()
 while(stack.length){
 let [q,d]=stack.pop()
 if(seen.has(q*4+d))continue
 seen.add(q*4+d)
 let r=q+[1,6,-1,-6][d],len=ok(q,r)?100:50
 lines+='<path d="M'+(q%6*100+50)+' '+(Math.floor(q/6)*100+50)+'l'+[1,0,-1,0][d]*len+' '+[0,1,0,-1][d]*len+'"/>'
 if(!ok(q,r)||a.rocks.includes(r)||r===a.source)continue
 if(a.targets.includes(r)){hits.add(r);continue}
 const j=a.glass.indexOf(r)
 if(j>=0){if(a.split.includes(r))stack.push([r,d]);d^=seq[j]==='1'?1:3}
 stack.push([r,d])
 }
 cells.fill('·');cells[a.source]='▶▼◀▲'[a.dir];a.rocks.forEach(q=>cells[q]='✕');a.targets.forEach(q=>cells[q]=hits.has(q)?'✦':'◎')
 a.glass.forEach((q,j)=>cells[q]=key('<small>'+(j+1)+'</small>'+(seq[j]==='1'?'╲':'╱'),j,a.split.includes(q)?'violet':'blue'))
 ready=hits.size===a.targets.length
 }
 if(i===7){
 p=L('Change la gravité. Les deux pions glissent ensemble jusqu’à un obstacle. Arrête ● sur ○ et ◆ sur ◇.','Tilt gravity. Both slide until blocked. Stop ● on ○ and ◆ on ◇.')
 let pos=a.start.slice()
 for(let d of seq){
 let delta=dir(0,d)
 for(let j of [0,1].sort((m,n)=>delta*(pos[n]-pos[m]))){
 while(true){let q=dir(pos[j],d);if(!ok(pos[j],q)||a.walls.includes(q)||pos.includes(q))break;pos[j]=q}
 }}
 cells.fill('·');a.walls.forEach(q=>cells[q]='▧');cells[a.target[0]]='<em>○</em>';cells[a.target[1]]='<b>◇</b>'
 pos.forEach((q,j)=>cells[q]=(j?'<b>◆':'<em>●')+(q===a.target[j]?'✓':'')+(j?'</b>':'</em>'))
 invalid=seq.length>a.limit;ready=!invalid&&pos.every((q,j)=>q===a.target[j]);b=keys()+out(arrows(seq)+' '+seq.length+'/'+a.limit)
 }
 let board='<div class="plate">'+cells.map(v=>'<div class="'+(v?'slab':'')+'">'+v+'</div>').join('')+(lines?'<svg viewBox="0 0 600 500">'+lines+'</svg>':'')+'</div>'
 return [p,'<div class="mini">'+board+'<div>'+b+(invalid?L('Impasse · annule ↶','Blocked · undo ↶'):'')+'</div></div>',ready]
}
