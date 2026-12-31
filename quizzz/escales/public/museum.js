const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.museum||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('museum'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 09 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 1936</small>
 <h1>${L('Le Vol du masque','The Stolen Mask')}</h1>
 <p>${L('Alger, 1936. Le masque a disparu sous les yeux de quatre invités. Les portes du musée se sont verrouillées. Une des quatre dépositions est fausse.','Algiers, 1936. A mask vanishes in front of four guests. The museum doors lock. One of the four statements is false.')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 09" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Au dos du masque, un mot gravé dans l’or. « Copie ».','A single word is engraved on the back of the mask. “Replica”.'):L('🔒 Rapport final','🔒 Final report')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/museum',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 09 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Le Vol du masque.','Share this code in The Stolen Mask.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/museum',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(active)box.close()
 else if(op!=='poll')box.close()
 tone(560,.25);tone(880,.32,.13)
 draw();toast((s.bag.length<=6?tags[s.bag.length-1]+' '+s.facts.at(-1)+' · ':'')+objective())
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
 localStorage.museum=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 09 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Affaire résolue','Case solved')):L('Affaire classée','Case closed')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?esc(names[s.culprit])+L(' a avoué. Le masque retrouvé, tu découvres un dernier détail dans ton carnet.',' confessed. With the mask recovered, a final detail appears in your journal.'):L('Le bateau quitte le port avec le masque.','The ship leaves port with the mask.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=museum">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
const views=L(['Galerie','Labo photo','Accueil','Bureau'],['Gallery','Darkroom','Reception','Office'])
const zones=[[[0,5,46,77,'glass'],[48,52,42,47,'sole']],[[0,16,54,43,'film'],[58,27,42,50,'lens']],[[0,65,66,30,'ledger'],[53,9,46,53,'keyset']],[[4,10,46,66,'casefile'],[60,16,36,60,'win']]]
const steps=['glass','sole','film','lens','ledger','keyset','casefile','win']
const titles=Object.fromEntries([...steps,'log'].map((k,i)=>[k,L(['Vitrine','Empreinte','Tirages','Objectif UV','Registre','Clés','Suspects','Masque','Preuves'][i],['Showcase','Footprint','Prints','UV lens','Register','Keys','Suspects','Mask','Evidence'][i])]))
const label=titles
const names=['Malik','Nora','Idris','Sami']
const tags=L(['Bague','Pointure','Pellicule','Appareil','Badge','Clé'],['Ring','Shoe size','Film','Camera','Badge','Key'])
const hints={
glass:L('Soustrais du total à droite les trois chiffres visibles sur la ligne.','Subtract the three visible digits from the total on the right.'),
sole:L('La première colonne devient la dernière et la deuxième devient la troisième. Garde les mêmes lignes.','Swap columns one and four, then two and three. Keep the rows.'),
film:L('Retire le délai à l’heure du tirage. Par exemple, 22 h 05 moins 12 minutes donne 21 h 53.','Subtract the delay from print time. For example, 22:05 minus 12 minutes gives 21:53.'),
lens:L('Balaie les quatre rangées. Les lettres A à D indiquent l’ordre des chiffres.','Sweep all four rows. Letters A through D give the digit order.'),
ledger:L('La sortie doit être strictement après le vol. Si une personne sort à la minute exacte du vol, elle est déjà dehors.','Exit must be later than the theft. Someone leaving at the exact minute is already outside.'),
keyset:L('Lis la serrure depuis la droite. Un creux de 2 demande une dent de 5.','Read the lock from the right. A depth of 2 needs a tooth of 5.'),
casefile:L('Écarte chaque suspect dès qu’une valeur diffère de la ligne des preuves.','Rule out a suspect as soon as one value differs from the evidence row.'),
win:L('Ne garde que le dernier chiffre de chaque preuve. Une pointure de 42 donne 2.','Use only the last digit of each clue. Shoe size 42 gives 2.')}

const roomFor=k=>zones.findIndex(a=>a.some(z=>z[4]===k))
const objective=()=>views[roomFor(s.stage)]+' → '+titles[s.stage]
function intro(){
 dialog(s.spy?L('Tu es le saboteur','You are the saboteur'):L('Sur les lieux','At the scene'),
 '<p>'+L('Examine la vitrine brisée à gauche. Utilise ‹ › pour explorer et ◎ pour repérer les objets. Touche une preuve en bas pour consulter le carnet de ton équipe.','Inspect the broken case on the left. Explore with ‹ › and find objects with ◎. Tap evidence below to read your team’s notebook.')+'</p>'+strip(objective())+
 '<p>'+(s.spy?L('Fais échouer l’enquête. Deux coupures de 10 s à 90 s d’intervalle.','Stop the crew. Two 10s blackouts, 90s apart.'):s.mode==='spy'?L('Un saboteur est dans le musée.','A saboteur is in the museum.'):s.mode==='race'?L('La première équipe à sortir gagne.','First team out wins.'):'')+'</p>'+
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
$('quit').onclick=()=>dialog('N° 09',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function pad(k,n){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="numeric" pattern="[0-9]{${n}}"><button class="primary">OK</button></form>`
}
const strip=t=>'<output>'+t+'</output>'
let pulse=0,seq='',found=new Set()
const row=x=>'<div class="row">'+x+'</div>'
const grid=(n,list)=>'<div class="marks" style="--n:'+n+'">'+list.join('')+'</div>'
const range=n=>Array.from({length:n},(_,i)=>i)
const stamp=m=>(21+Math.floor(m/60))+':'+String(m%60).padStart(2,'0')
function evidence(){
 return grid(3,s.facts.map((x,i)=>'<span><small>'+tags[i]+'</small><br>'+x+'</span>'))||''
}
function selectMark(i){
 const c=i.toString(16)
 if(active==='casefile')seq=c
 else if(active==='keyset'){
 let a=[...seq];a[i]=+a[i]%6+1;seq=a.join('')
 }else if(seq.includes(c))seq=seq.replace(c,'')
 else if(seq.length<({sole:6,film:5,ledger:3})[active])seq+=c
 if(active==='sole'||active==='ledger')seq=[...seq].sort().join('')
 tone(215+20*i,.055);inspect(active)
}
function reveal(i){
 if(active!=='lens'||!$('negative'))return
 const tile=$('negative').children[i],j=s.places.indexOf(i)
 if(tile.dataset.seen)return
 tile.dataset.seen='1'
 tile.textContent=j<0?'·':'ABCD'[j]+' '+s.digits[j]
 tile.className=j<0?'blank':'uv'
 if(j>=0){found.add(i);tone(690,.12);$('count').textContent=found.size+' / 4'}
}
function scanFilm(){
 const panel=$('negative')
 function sweep(e){
 const r=panel.getBoundingClientRect(),x=Math.floor(6*(e.clientX-r.left)/r.width),y=Math.floor(4*(e.clientY-r.top)/r.height)
 if(x>=0&&x<6&&y>=0&&y<4)reveal(x+6*y)
 }
 panel.onpointerdown=e=>{panel.setPointerCapture(e.pointerId);sweep(e)}
 panel.onpointermove=e=>{if(e.buttons)sweep(e)}
}
function inspect(k){
 const top=active===k?box.scrollTop:0
 if(active!==k){seq=k==='keyset'?'11111':'';found.clear()}
 active=k
 let p='',b='',manual=false
 if(k==='log'||has(k)||k!==s.stage){
 p=objective()
 b=evidence()+row(btn(L('Voir la suite','Next location'),"box.close();turn((roomFor(s.stage)-wall+4)%4)",'primary'))
 }else if(k==='glass'){
 p=L('Une bague a rayé le verre. Pour identifier son numéro, reconstitue les quatre éclats manquants de haut en bas. À droite, le total de chaque ligne.','A ring scratched the glass. Recover the four missing shards from top to bottom to identify it. Each total is on the right.')
 b=grid(5,s.glass.flatMap((r,i)=>[...r.map(x=>'<span>'+(x??'<b>?</b>')+'</span>'),'<b>= '+s.sums[i]+'</b>']))+pad(k,4)
 }else if(k==='sole'){
 p=L('La boue a gardé le motif. Sur la grille de droite, reproduis les six marques en miroir gauche-droite pour mesurer la pointure.','Mud preserved the tread. Mark six cells on the right grid, mirroring the pattern left to right to measure the shoe.')
 b='<div class="pair">'+grid(4,range(16).map(i=>'<span>'+(s.tracks.includes(i)?'◆':'·')+'</span>'))+grid(4,range(16).map(i=>btn(seq.includes(i.toString(16))?'◆':'·','selectMark('+i+')',seq.includes(i.toString(16))?'on':'')))+'</div>';manual=true
 }else if(k==='film'){
 p=L('Les tirages ont été mélangés. Touche les photos de la plus ancienne à la plus récente selon la prise de vue. Chaque fiche donne l’heure du tirage et le délai de développement.','Sort the photos by capture time, earliest first. Each label gives the print time and development delay.')
 b=grid(5,s.photos.map(([t,d],i)=>btn('ABCDE'[i]+'<br>'+stamp(t)+'<br><small>+'+d+' min</small>','selectMark('+i+')',seq.includes(i)?'on':'')))+strip([...seq].map(i=>'ABCDE'[i]).join(' → ')||'···');manual=true
 }else if(k==='lens'){
 p=L('Un message invisible sur le négatif. Glisse ton doigt ou clique pour l’éclairer aux UV. Entre les chiffres dans l’ordre A B C D.','A message is hidden on the negative. Drag or tap to shine UV light on it. Enter the digits in A B C D order.')
 b='<div id="negative">'+range(24).map(i=>btn('✧','reveal('+i+')')).join('')+'</div><div id="count">0 / 4</div>'+pad(k,4)
 }else if(k==='ledger'){
 p=L('Vol à ','Theft at ')+stamp(s.minute)+L('. Sélectionne les trois badges présents à cet instant. Entrée incluse, sortie exclue.','. Select the three badges inside at that moment. Entry counts, exit does not.')
 b=grid(2,s.visits.map(([a,z],i)=>btn('ABCDEF'[i]+'　'+stamp(a)+' – '+stamp(z),'selectMark('+i+')',seq.includes(i)?'on':'')));manual=true
 }else if(k==='keyset'){
 p=L('Recrée la clé manquante. Le moule du haut est inversé de gauche à droite. Chaque dent et son creux doivent totaliser 7. Touche les dents pour régler leur hauteur.','Rebuild the missing key. The upper mould is reversed left to right. Each tooth and its slot must total 7. Tap teeth to adjust height.')
 b=grid(5,s.teeth.map(x=>'<span>'+x+'<i style="height:'+x*7+'px"></i></span>'))+grid(5,[...seq].map((x,i)=>btn('<i style="height:'+x*7+'px"></i>'+x,'selectMark('+i+')')));manual=true
 }else if(k==='casefile'){
 p=L('Confronte les six preuves aux fiches. Qui a volé le masque ?','Compare all six pieces of evidence. Who stole the mask?')
 b='<table><tr><th></th>'+tags.map(t=>'<th>'+t+'</th>').join('')+'</tr>'+[s.facts,...s.people].map((a,i)=>'<tr><th>'+(i?names[i-1]:L('Preuves','Evidence'))+'</th>'+a.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</table>'+grid(4,names.map((x,i)=>btn(x,'selectMark('+i+')',seq===String(i)?'on':'')));manual=true
 }else if(k==='win'){
 p=names[s.culprit]+L(' a caché le masque dans la porte. Suis la gravure de gauche à droite. Entre le chiffre des unités de chaque preuve.',' hid the mask inside the door. Read the engraving left to right. Enter the units digit of each clue.')
 b='<div class="order">'+s.order.map(i=>tags[i]).join(' → ')+'</div>'+evidence()+pad(k,6)
 }
 if(manual)b+=row(btn('↺',"active='';inspect(s.stage)")+(seq.length===({film:5,sole:6,ledger:3,keyset:5,casefile:1})[k]?action(L('Valider','Confirm'),k,seq):''))
 dialog(titles[k],'<p>'+p+'</p>'+b)
 if($('negative'))scanFilm()
 box.scrollTop=top
}