const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.garden||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
function dialog(title,body,zoom=''){
 document.body.append($('toast'));$('toast').hidden=true
 box.innerHTML='<button class="close" onclick="box.close()">✕</button>'+zoom+'<h2>'+title+'</h2>'+body
 if(!box.open)box.showModal()
 box.scrollTop=0
}
box.onclose=()=>{pulse++;active='';document.body.append($('toast'))}
function btn(label,js,cls=''){return '<button class="'+cls+'" onclick="'+js+'">'+label+'</button>'}
const action=(label,k,v='')=>btn(label,"send('"+k+"','"+v+"')",'primary')
const recovery=gameRecovery('garden'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>S-07 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 1931</small>
 <h1>${L('La Serre de minuit','The Midnight Greenhouse')}</h1>
 <p>${L('Alger, 1931. Les racines ont englouti les grilles du jardin. Seul le lys de lune peut les faire reculer. Il ne fleurit qu’une minute par siècle.','Algiers, 1931. Roots have swallowed the garden gates. Only the moon lily can force them back. It blooms for one minute each century.')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · S-07" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Une graine est restée dans ta poche. Elle bat au rythme de ton cœur.','A seed remains in your pocket. It beats in time with your heart.'):L('🔒 Dernière graine','🔒 Last seed')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/garden',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>S-07 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans La Serre de minuit.','Share this code in The Midnight Greenhouse.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/garden',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(!prev?.bag){home.hidden=true;$('game').hidden=false;draw();if(op!=='resume')intro();tone(820,.65);tone(870,.7,.8)}
 if(s.wrong){tone(88,.6);toast(L('Ça bloque. Réessaie.','Still locked. Try again.'))}
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Panne générale…','Blackout…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 if(active&&(has(active)||active==='log'))box.close()
 else if(op!=='poll')box.close()
 tone(560,.25);tone(880,.32,.13)
 draw();toast(L('Progression enregistrée · ','Progress saved · ')+label[s.bag.find(k=>!prev.bag.includes(k))])
 }
 if(op==='hint')showHint()
 if(op==='dark')box.close()
 hud()
 }catch(e){console.warn(e);toast(L('Connexion interrompue','Connection interrupted'))}finally{busy=false}
}
setInterval(()=>{if(s&&s.winner===undefined)send('poll')},1400)
function end(){
 box.close();home.hidden=false;$('game').hidden=true
 if(gain)gain.gain.value=0
 const win=s.spy?s.winner===-1:s.winner===s.team
 if(win&&!s.spy)home.classList.add('victory')
 const id=s.code+auth.token
 if(save.last!==id){
 save.last=id;save.played++
 if(win){save.wins++;save.stars+=s.spy?1:s.stars;if(!s.spy)save.best[s.mode]=Math.min(save.best[s.mode]||Infinity,s.elapsed)}
 localStorage.garden=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>S-07 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Floraison','In bloom')):L('Jardin scellé','Garden sealed')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Le portail s’ouvre. Tu emportes un souvenir dans ton carnet.','The gate opens. A keepsake awaits in your journal.'):L('La serre se referme pour cent ans.','The greenhouse closes for a hundred years.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=garden">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
const views=L(['Atelier','Pompe','Dôme','Jardin'],['Study','Pump','Dome','Garden'])
const zones=[[[0,54,52,34,'leaf'],[63,4,36,71,'wood']],[[4,28,40,41,'valve'],[62,30,37,41,'pour']],[[2,16,53,64,'star'],[66,27,30,57,'beam']],[[1,6,49,64,'lily'],[54,9,44,82,'win']]]
const steps=['leaf','wood','valve','pour','star','beam','lily','win']
const titles=Object.fromEntries([...steps,'log'].map((k,i)=>[k,L(['Herbier','Tiroirs','Vannes','Éprouvettes','Lunette','Miroirs','Lys de lune','Portail','Sceaux'][i],['Herbarium','Drawers','Valves','Cylinders','Telescope','Mirrors','Moon lily','Gate','Seals'][i])]))
const label=titles
const hints={
leaf:L('Commence par le chiffre sous la graine solitaire.','Start with the digit under the single seed.'),
wood:L('Chaque ligne doit contenir les quatre motifs une seule fois.','Each row needs all four shapes exactly once.'),
valve:L('Teste la première rangée, puis touche juste sous chaque fuite restante, de haut en bas. Si le bas fuit, change le premier rang.','Try a top row, then press below each leak from top to bottom. If the bottom leaks, change the first row.'),
pour:L('Commence par remplir B. Vide B dans C, puis C dans A. Essaie de conserver un reste dans B.','Fill B. Pour B into C, then C into A. Try keeping a remainder in B.'),
star:L('À chaque quart de tour, le coin supérieur gauche passe en haut à droite.','Each quarter turn moves the top left corner to the top right.'),
beam:L('Le rayon doit passer par les deux miroirs de gauche avant de rejoindre la paire du milieu.','The beam must visit both mirrors on the left before crossing the middle pair.'),
lily:L('Le pétale de départ compte pour zéro. Après chaque saut, repars du dernier pétale atteint.','The starting petal counts as zero. Start each jump from the last landing.'),
win:L('Lis les chiffres des sceaux dans l’ordre des symboles gravés, de gauche à droite.','Read the seal digits in the order of the engraved symbols, left to right.')}

const roomFor=k=>zones.findIndex(a=>a.some(z=>z[4]===k))
const objective=()=>views[roomFor(s.stage)]+' → '+titles[s.stage]
function intro(){
 dialog(s.spy?L('Tu es le saboteur','You are the saboteur'):L('Sous la verrière','Under glass'),
 '<p>'+L('Fais fleurir le lys avant minuit. Ouvre le livre à gauche. Utilise ‹ › pour explorer et ◎ pour repérer les objets. Les sceaux sont conservés dans ton carnet.','Make the lily bloom before midnight. Open the book on the left. Explore with ‹ › and reveal objects with ◎. Your seals are saved automatically.')+'</p>'+strip(objective())+
 '<p>'+(s.spy?L('Empêche la floraison. Deux coupures de 10 s à 90 s d’intervalle.','Stop the crew. Two 10s blackouts, 90s apart.'):s.mode==='spy'?L('Un saboteur est dans la serre.','A saboteur is in the greenhouse.'):s.mode==='race'?L('La première équipe à sortir gagne.','First team out wins.'):'')+'</p>'+
 (s.spy&&s.uses&&!s.cool?action(L('Coupure','Blackout')+' ×'+s.uses,'dark'):s.spy&&s.uses?Math.ceil(s.cool)+' s ':'')+btn(L('Explorer','Explore'),'sound();box.close()','primary'))
}

function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/8').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 const chips=steps.filter(has).map(k=>btn(label[k],"inspect('log')")).join('')
 if($('bag').dataset.items!==chips){$('bag').innerHTML=chips;$('bag').dataset.items=chips}
}
function showHint(){
 if(!s.left||s.dark>0||s.winner!==undefined)return
 dialog(L('Indice','Hint'),s.hints.includes(s.stage)?'<p>'+hints[s.stage]+'</p>':action(L('Révéler · −60 s pour l’équipe','Reveal · −60s for the team'),'hint'))
}
$('hint').onclick=showHint
setInterval(()=>{
 if(!s?.bag||s.winner!==undefined)return
 const t=Math.max(0,Math.ceil((until-Date.now())/1000))
 $('time').textContent=clock(t)
 if(lastBeat===t)return
 lastBeat=t
 if(t<60){tone(65,.34,0,.55);tone(57,.3,.24,.38)}
},200)


function draw(){ $('sweep').style.setProperty('--progress',s.bag.length*45+'deg');$('sweep').textContent=s.bag.length+'/8'
 $('navSub').innerHTML='<small>'+L('ZONES','AREAS')+' / 04</small>'+views.map((v,i)=>btn('0'+(i+1)+'　'+v,'turn('+(i-wall+4)%4+')',i===wall?'on':'')).join('')
 $('objective').innerHTML=views[roomFor(s.stage)]+'<strong>'+titles[s.stage]+'</strong>' 
 scene.style.backgroundPosition=(wall%2*100)+'% '+(wall>1?100:0)+'%'
 scene.innerHTML=zones[wall].map(([x,y,w,h,k])=>'<button aria-label="'+titles[k]+'" class="hot" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%" onclick="inspect(\''+k+'\')"></button>').join('')
 $('view').textContent=(wall+1)+'/4 · '+views[wall]
}
$('prev').onclick=()=>turn(3);$('next').onclick=()=>turn(1)
function turn(i){wall=(wall+i)%4;recovery.remember();draw();tone(92,.24)}
$('scan').onclick=()=>{scene.classList.add('lit');setTimeout(()=>scene.classList.remove('lit'),2600)}
$('quit').onclick=()=>dialog('S-07',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function pad(k,n){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="numeric" pattern="[0-9]{${n}}"><button class="primary">OK</button></form>`
}
const strip=t=>'<output>'+t+'</output>'
let pulse=0,seq='',src=-1
const row=x=>'<div class="row">'+x+'</div>'
const symbols=['◆','●','▲','✦']
const seals=()=>strip(s.seals.map((x,i)=>symbols[i]+' '+x).join('　'))
const grid=(n,list)=>'<div class="tiles" style="--n:'+n+'">'+list.join('')+'</div>'
function change(i){
 if(active==='valve'||active==='beam')seq=seq.slice(0,i)+(1-seq[i])+seq.slice(i+1)
 else if(active==='pour'){
 if(src<0){if(volumes()[i])src=i}
 else{
 if(src!==i&&seq.length<24)seq+=routes.findIndex(([a,b])=>a===src&&b===i)
 src=-1
 }
 }else if(seq.length<4)seq+=i
 tone(360+40*i);inspect(active)
}
const routes=[[0,1],[0,2],[1,0],[1,2],[2,0],[2,1]]
function volumes(){
 const v=[8,0,0]
 for(let m of seq){
 const [a,b]=routes[m],d=Math.min(v[a],[8,5,3][b]-v[b])
 v[a]-=d;v[b]+=d
 }
 return v
}
function mirror(){
 const mirrors=[[1,2],[1,0],[3,0],[3,4],[4,4],[4,2]]
 let x=0,y=2,dx=1,dy=0,path='-0.2,2.5',seen=new Set()
 for(let n=0;n<50&&x>=0&&x<5&&y>=0&&y<5;n++){
 path+=' '+(x+.5)+','+(y+.5)
 const i=mirrors.findIndex(([a,b])=>a===x&&b===y)
 if(i>=0){seen.add(i);[dx,dy]=(+seq[i]^s.flip)?[dy,dx]:[-dy,-dx]}
 x+=dx;y+=dy
 }
 path+=' '+(x+.5)+','+(y+.5)
 return '<div class="optics"><svg style="transform:scaleY('+ (s.flip?-1:1) +')" viewBox="0 0 5 5"><polyline stroke="#ffdf7d" stroke-width=".055" fill="none" points="'+path+'"/></svg>'+mirrors.map(([a,b],i)=>'<button style="top:'+20*(s.flip?4-b:b)+'%;left:'+20*a+'%" onclick="change('+i+')">'+(+seq[i]?'╲':'╱')+'</button>').join('')+'</div>'+strip(seen.size+' / 6')
}
function inspect(k){
 if(k!==active){seq=k==='valve'?'000000000':k==='beam'?'000000':'';src=-1}
 active=k
 let p='',b='',manual=false
 if(has(k)||k==='log'){p=objective();b=seals()}
 else if(k!==s.stage){p=L('Prochaine étape','Next task');b=strip(objective())}
 else if(k==='leaf'){
 p=L('Les racines ont scellé la grille. Dans l’herbier, classe les sachets du moins rempli au plus rempli et saisis leurs chiffres.','Roots sealed the gate. Sort the packets from fewest seeds to most and enter their digits.')
 b=grid(5,s.seeds.map((n,i)=>'<span class="packet">'+ '•'.repeat(n)+'<br><b>'+s.digits[i]+'</b></span>'))+pad(k,5)
 }else if(k==='wood'){
 p=L('Un motif par espèce et par rangée. Reconstitue les quatre plaques manquantes de haut en bas.','One symbol per species per row. Restore the four missing plates from top to bottom.')
 let j=0
 b=grid(4,s.tiles.map(x=>'<span>'+(x===null?'<b>'+(symbols[seq[j++]]||'?')+'</b>':symbols[x])+'</span>'))+row(symbols.map((x,i)=>btn(x,'change('+i+')')).join(''));manual=true
 }else if(k==='valve'){
 p=L('Stoppe toutes les fuites ≋. Chaque vanne inverse son état et celui de ses voisines directes, sans diagonales.','Stop every leak ≋. A valve toggles itself and its neighbours, excluding diagonals.')
 b=grid(3,s.lights.map((v,i)=>{
 for(let j=0;j<9;j++)if(Math.abs(i%3-j%3)+Math.abs(Math.floor(i/3)-Math.floor(j/3))<=1)v^=seq[j]
 return btn(v?'≋':'✓','change('+i+')',v?'leak':'on')
 }));manual=true
 }else if(k==='pour'){
 p=L('Dose la sève. Touche la source puis la destination. Verse jusqu’à épuisement ou remplissage complet. Objectif A, B, C','Measure the sap. Tap source then destination. Pour until empty or full. Target A, B, C')
 b=strip(s.target.join(' / ')) +row(volumes().map((v,i)=>btn('ABC'[i]+'<div class="tube" style="--fill:'+100*v/[8,5,3][i]+'%"></div>'+v+' / '+[8,5,3][i],'change('+i+')',src===i?'on':'')).join(''))+strip(seq.length+' / 24');manual=true
 }else if(k==='star'){
 p=L('Tourne mentalement la carte vers la droite de ','Rotate the chart clockwise by ')+90*s.turn+L('°. Sur la grille vide, touche les nouvelles positions de 1 à 4.','°. Tap the new positions on the blank grid in order from 1 to 4.')
 const cells=Array.from({length:9},(_,i)=>i)
 b=row(grid(3,cells.map(i=>'<span>'+(s.stars.indexOf(i)+1||'·')+'</span>'))+grid(3,cells.map(i=>btn([...seq].indexOf(String(i))+1||'·','change('+i+')'))));manual=true
 }else if(k==='beam'){
 p=L('Touche les miroirs pour guider la lumière de ☾ vers ✿ en passant par les six miroirs.','Tap mirrors to steer light from ☾ to ✿ via all six mirrors.')
 b=mirror();manual=true
 }else if(k==='lily'){
 p=L('Le lys s’ouvre. Pars du pétale doré, avance dans le sens horaire et saisis les chiffres atteints après chaque saut.','The lily opens. Start at the gold petal, move clockwise and enter the digit reached after each jump.')
 b='<div class="flower">'+s.petals.map((x,i)=>'<b style="transform:rotate('+45*i+'deg) translateY(-60px) rotate('+-45*i+'deg);'+(i===s.start?'background:#ffd36c;color:black':'')+'">'+x+'</b>').join('')+'</div>'+strip(s.jumps.map(x=>'+'+x).join('　'))+pad(k,4)
 }else if(k==='win'){
 p=L('Les racines reculent. Aligne tes sceaux sur la gravure du portail.','The roots retreat. Match your seals to the engraving on the gate.')
 b=strip(s.order.map(i=>symbols[i]).join('　'))+seals()+pad(k,4)
 }
 if(manual)b+=row(btn('↺',"active='';inspect(s.stage)")+action(L('Valider','Confirm'),k,seq))
 const pos=box.scrollTop
 dialog(titles[k],'<p>'+p+'</p>'+b)
 box.scrollTop=pos
}