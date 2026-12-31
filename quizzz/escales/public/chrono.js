const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.chrono||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('chrono'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>H-08 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 1926 ↔ 2026</small>
 <h1>${L('L’Horloger de la Casbah','The Casbah Watchmaker')}</h1>
 <p>${L('Casbah d’Alger, 2026. Dans un atelier condamné, tu trouves une lettre datée de 1926. Elle porte ta signature. Pour sortir, il va falloir l’écrire.','Casbah of Algiers, 2026. Inside a sealed workshop you find a letter dated 1926. It bears your signature. To escape, you must write it.')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · H-08" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('« À toi qui liras ceci dans cent ans. Ne remonte jamais la montre. »','“To whoever reads this a century from now. Never wind the watch.”'):L('🔒 La lettre','🔒 The letter')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/chrono',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>H-08 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans L’Horloger de la Casbah.','Share this code in The Casbah Watchmaker.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/chrono',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 draw();toast('→ '+objective())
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
 localStorage.chrono=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>H-08 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Boucle refermée','Loop closed')):L('Temps figé','Time stopped')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('La porte cède. Tu signes la lettre et la glisses dans le carnet de 1926. Derrière toi, quelqu’un tourne déjà la page.','The door gives way. You sign the letter and slip it into the 1926 notebook. Behind you, someone is already turning the page.'):L('Ton reflet vieillit de cent ans.','Your reflection ages a hundred years.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=chrono">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
const views=L(['Établi 1926','Coffre 1926','Établi 2026','Coffre 2026'],['Bench 1926','Vault 1926','Bench 2026','Vault 2026'])
const zones=[[[0,52,48,38,'ink'],[49,26,51,49,'drum']],[[15,1,30,90,'weight'],[52,18,48,62,'route']],[[0,55,48,38,'print'],[49,26,51,49,'echo']],[[15,1,30,90,'dial'],[52,18,48,62,'win']]]
const steps=['ink','print','drum','echo','weight','dial','route','win']
const titles=Object.fromEntries([...steps,'log'].map((k,i)=>[k,L(['Encre','Empreintes','Engrenages','Cylindre','Contrepoids','Reflets','Gravure','Porte','Journal'][i],['Ink','Imprints','Gears','Cylinder','Weights','Reflections','Engraving','Door','Journal'][i])]))
const label=titles
const hints={
ink:L('Les six pages totalisent 21. Écarte deux pages dont la somme vaut 21 moins la cible.','The pages total 21. Leave out two whose sum is 21 minus the target.'),
print:L('Les chiffres romains indiquent l’ordre de tes coups de tampon. Lis le grand chiffre sous I, puis II, III et IV.','Roman numerals show your stamping order. Read the digit under I, then II, III and IV.'),
drum:L('Règle C, puis B, puis A. Après 5, un cran ramène à 0.','Set C, then B, then A. One click after 5 returns to 0.'),
echo:L('Pars de la colonne de droite. Deux picots en haut et en bas donnent 4 + 1 = 5.','Start on the right. Pins at the top and bottom give 4 + 1 = 5.'),
weight:L('Déplace les trois petits disques sur la tige libre, puis le plus grand sur la cible. Commence par le petit sur la tige libre.','Move three small discs to the spare rod, then the largest to the target. Start with the smallest on the spare rod.'),
dial:L('Dans le miroir, 3 h devient 09 et 12 h reste 12. Pour les autres, soustrais l’heure lue de 12.','In the mirror, 3 becomes 09 and 12 stays 12. Otherwise subtract the displayed hour from 12.'),
route:L('Le chemin le plus court comporte trois pas à droite et trois vers le bas. Touche la dernière case pour revenir.','The shortest path has three steps right and three down. Tap the last tile to backtrack.'),
win:L('Pars de la sortie en bas à droite. Suis la gravure jusqu’au départ, sans compter les deux extrémités.','Start at the bottom right exit. Trace the engraving back without counting either endpoint.')}

const roomFor=k=>zones.findIndex(a=>a.some(z=>z[4]===k))
const objective=()=>views[roomFor(s.stage)]+' → '+titles[s.stage]
function intro(){
 dialog(s.spy?L('Tu es le saboteur','You are the saboteur'):L('Deux époques','Two eras'),
 '<p>'+L('Ouvre le carnet à gauche en 1926. Chaque geste dans le passé laisse une trace en 2026. Change de siècle avec ⇄, de pièce avec ‹ › et repère les objets avec ◎.','Open the notebook on the left in 1926. Actions in the past leave traces in 2026. Switch centuries with ⇄, change rooms with ‹ › and reveal objects with ◎.')+'</p>'+strip(objective())+
 '<p>'+(s.spy?L('Bloque la sortie. Deux coupures de 10 s à 90 s d’intervalle.','Stop the crew. Two 10s blackouts, 90s apart.'):s.mode==='spy'?L('Un saboteur est dans l’atelier.','A saboteur is in the workshop.'):s.mode==='race'?L('La première équipe à sortir gagne.','First team out wins.'):'')+'</p>'+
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


function draw(){
 $('era').textContent=wall<2?'⇄ 2026':'⇄ 1926'
 $('game').classList.toggle('future',wall>=2)
  $('sweep').style.setProperty('--progress',s.bag.length*45+'deg');$('sweep').textContent=wall<2?'1926':'2026'
 $('navSub').innerHTML='<small>'+L('ZONES','AREAS')+' / 04</small>'+views.map((v,i)=>btn('0'+(i+1)+'　'+v,'turn('+(i-wall+4)%4+')',i===wall?'on':'')).join('')
 $('objective').innerHTML=views[roomFor(s.stage)]+'<strong>'+titles[s.stage]+'</strong>' 
 scene.style.backgroundPosition=(wall%2*100)+'% '+(wall>1?100:0)+'%'
 scene.innerHTML=zones[wall].map(([x,y,w,h,k])=>'<button aria-label="'+titles[k]+'" class="hot" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%" onclick="inspect(\''+k+'\')"></button>').join('')
 $('view').textContent=(wall+1)+'/4 · '+views[wall]
}
$('prev').onclick=()=>turn(wall%2?3:1);$('next').onclick=()=>turn(wall%2?3:1)
$('era').onclick=()=>{turn(2);tone(740,.45);scene.animate([{opacity:.25},{opacity:1}],300)}
function turn(i){wall=(wall+i)%4;recovery.remember();draw();tone(92,.24)}
$('scan').onclick=()=>{scene.classList.add('lit');setTimeout(()=>scene.classList.remove('lit'),2600)}
$('quit').onclick=()=>dialog('H-08',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function pad(k,n){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="numeric" pattern="[0-9]{${n}}"><button class="primary">OK</button></form>`
}
const strip=t=>'<output>'+t+'</output>'
let pulse=0,seq='',src=-1
const row=x=>'<div class="row">'+x+'</div>'
const grid=(n,list)=>'<div class="marks" style="--n:'+n+'">'+list.join('')+'</div>'
const moves=[[0,1],[0,2],[1,0],[1,2],[2,0],[2,1]]
function rods(){
 const t=[[4,3,2,1],[],[]]
 for(const m of seq){const [a,b]=moves[m];t[b].push(t[a].pop())}
 return t
}
function operate(i){
 if(active==='ink'){
 if(seq.includes(i))seq=seq.replace(i,'')
 else if(seq.length<4)seq+=i
 }else if(active==='drum'){
 const v=[...seq];v[i]=(+v[i]+1)%6;seq=v.join('')
 }else if(active==='weight'){
 const t=rods()
 if(src<0){if(t[i].length)src=i}
 else if(src===i)src=-1
 else if(t[i].length&&t[i].at(-1)<t[src].at(-1))return toast(L('Disque trop grand','Disc too large'))
 else if(seq.length>=24)return toast(L('Annule un coup ou recommence','Undo or restart'))
 else{seq+=moves.findIndex(([a,b])=>src===a&&i===b);src=-1}
 }else if(active==='route'){
 const j=parseInt(seq.at(-1),16),c=i.toString(16)
 if(i===j&&i)seq=seq.slice(0,-1)
 else if(!s.blocked.includes(i)&&!seq.includes(c)&&seq.length<7&&Math.abs(i%4-j%4)+Math.abs(Math.floor(i/4)-Math.floor(j/4))===1)seq+=c
 }
 tone(250+i*14,.07);inspect(active)
}
function dial(h){
 return '<svg viewBox="-50 -50 100 100"><circle r="46" fill="#10202d" stroke="#f3cc94" stroke-width="2"/>'+Array.from({length:12},(_,i)=>'<path stroke="#ffe3a4" stroke-width="2" d="M0 -41v6" transform="rotate('+30*i+')"/>').join('')+'<path d="M0 0V-39" stroke="#91f0ff" stroke-width="3"/><path d="M0 0V-28" stroke="#ffb65f" stroke-width="6" transform="rotate('+30*h+')"/><circle r="4" fill="white"/></svg>'
}
function vault(path){
 const points=path.map(i=>[i%4+.5,Math.floor(i/4)+.5].join(','))
 return '<div class="vault">'+grid(4,Array.from({length:16},(_,i)=>btn(i===0?'●':i===15?'⚑':s.blocked.includes(i)?'×':active==='win'?s.face[i]:'·','operate('+i+')',path.includes(i)?'etched':'')))+'<svg viewBox="0 0 4 4"><polyline fill="none" stroke="#ffb74c" stroke-width=".065" points="'+points.join(' ')+'"/></svg></div>'
}
function inspect(k){
 const same=active===k,top=same?box.scrollTop:0
 if(!same){seq=k==='route'?'0':k==='drum'?'000':'';src=-1}
 active=k
 let p='',b='',manual=false
 if(has(k)||k==='log'||k!==s.stage){
 p=objective()
 b=row(btn(L('Aller à l’objet','Find object'),"box.close();turn((roomFor(s.stage)-wall+4)%4)",'primary'))
 }else if(k==='ink'){
 p=L('« À toi qui liras ceci dans cent ans. » Tamponne quatre pages différentes dont les numéros donnent la somme indiquée. Ton ordre restera gravé.','“To whoever reads this a century from now.” Stamp four different pages whose numbers add up to the target. Your order will be preserved.')
 b=grid(3,s.pages.map((x,i)=>btn(x+' '+(['Ⅰ','Ⅱ','Ⅲ','Ⅳ'][seq.indexOf(i)]||''),'operate('+i+')',seq.includes(i)?'on':'')))+strip([...seq].reduce((a,i)=>a+s.pages[i],0)+' / '+s.total);manual=true
 }else if(k==='print'){
 p=L('Tes tampons ont traversé le siècle. Lis les chiffres marqués dans l’ordre des empreintes.','Your ink survived a century. Read the marked digits in the order of your stamps.')
 b=grid(3,s.names.map((x,i)=>'<span><b>'+(['Ⅰ','Ⅱ','Ⅲ','Ⅳ'][s.ink.indexOf(i)]||'–')+'</b><br>'+x+'</span>'))+pad(k,4)
 }else if(k==='drum'){
 p=L('Règle les trois roues de 0 à 5. Une pression avance la roue et sa voisine de gauche d’un cran. Cible','Set the three wheels from 0 to 5. Each tap advances that wheel and its left neighbour one notch. Target')
 const [x,y,z]=[...seq].map(Number)
 b=strip(s.gears.join('　'))+row([(x+y)%6,(y+z)%6,z].map((n,i)=>btn('ABC'[i]+'<br>⚙ '+n,'operate('+i+')','gear')).join(''));manual=true
 }else if(k==='echo'){
 p=L('Le cylindre tourne à rebours. De droite à gauche, additionne les valeurs des picots pleins de chaque colonne.','The cylinder runs backwards. From right to left, add the values of the solid pins in each column.')
 b=grid(6,[4,2,1].flatMap(w=>['<b>'+w+'</b>',...s.pins.map(n=>'<span>'+(n&w?'●':'·')+'</span>')]))+pad(k,5)
 }else if(k==='weight'){
 p=L('Transfère toute la pile sur ','Move the stack to ')+ 'ABC'[s.post]+L('. Touche la source puis la destination. Un disque à la fois, jamais un grand sur un petit.','. Tap source then destination. One disc at a time, never larger on smaller.')
 b=row(rods().map((a,i)=>btn('<div class="rod">'+a.map(d=>'<i style="width:'+d*25+'%"></i>').join('')+'</div>'+'ABC'[i]+(i===s.post?' ⚑':''),'operate('+i+')',i===src?'on':'')).join(''))+strip(seq.length+' / 24');manual=true
 }else if(k==='dial'){
 p=L('Le verre brisé reflète les cadrans de gauche à droite comme un miroir vertical. Entre les quatre heures réelles sur deux chiffres chacune.','Each dial is reflected in a vertical mirror. Read left to right and enter the four true hours using two digits each.')
 b=grid(4,s.hours.map(dial))+pad(k,8)
 }else if(k==='route'){
 p=L('Grave un passage de ● à ⚑ en six pas. Évite les croix. Pas de diagonale. Ton tracé survivra cent ans.','Engrave a path from ● to ⚑ in six steps. Avoid crosses. No diagonals. Your path will last a century.')
 b=vault([...seq].map(c=>parseInt(c,16)))+strip((seq.length-1)+' / 6');manual=true
 }else if(k==='win'){
 p=L('La trace est encore chaude. Remonte ton chemin de ⚑ vers ● en lisant les cinq chiffres traversés.','The engraving is still warm. Retrace your steps from ⚑ to ● and enter the five digits you pass.')
 b=vault(s.route)+pad(k,5)
 }
 if(manual)b+=row(btn('↺',"active='';inspect(s.stage)")+(k==='weight'?btn('↶',"seq=seq.slice(0,-1);src=-1;inspect(active)"):'')+action(L('Valider','Confirm'),k,seq))
 dialog(titles[k],'<p>'+p+'</p>'+b)
 box.scrollTop=top
}