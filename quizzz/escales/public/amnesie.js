const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.amnesie||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('amnesie'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 12 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 1989</small>
 <h1>${L('Protocole Amnésie','Protocol Amnesia')}</h1>
 <p>${L('Un bracelet à ton poignet. Aucun nom. Sous l’hôpital Mustapha, le protocole 12 efface tes souvenirs toutes les cinq minutes. Il reste cinq clichés dans le Polaroid.','A wristband. No name. Beneath Mustapha Hospital, Protocol 12 erases your memories every five minutes. Your Polaroid has five shots left.')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 12" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Le dossier porte ta signature.','The file bears your signature.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/amnesie',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 12 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Protocole Amnésie.','Share this code in Protocol Amnesia.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/amnesie',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(!prev?.bag){home.hidden=true;$('game').hidden=false;draw();if(s.locked)door();else if(op!=='resume')intro();tone(820,.65);tone(870,.7,.8)}
 if(prev?.bag&&prev.cycle!==s.cycle){box.close();active='';wall=0;draw();tone(88,1);if(s.locked)door()}
 if(prev?.locked&&!s.locked){box.close();active='';draw()}
 if(op==='capture'||prev?.photos?.length!==s.photos.length||op==='photo'||op==='recall'||op==='echo'||(prev?.bag&&JSON.stringify(prev.records)!==JSON.stringify(s.records))){if(active==='album')album();else if(active===s.stage)inspect(active);draw()}
 if(s.wrong){seq="";if(active)inspect(active);tone(88,.6);toast(L('Ça bloque. Réessaie.','Still locked. Try again.'))}
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Panne générale…','Blackout…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 if(active&&has(active)){box.close();active=''}
 else if(active==='log'||active==='win')inspect(active)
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
 if(win&&!s.spy)home.classList.add('victory')
 const id=s.code+auth.token
 if(save.last!==id){
 save.last=id;save.played++
 if(win){save.wins++;save.stars+=s.spy?1:s.stars;if(!s.spy)save.best[s.mode]=Math.min(save.best[s.mode]||Infinity,s.elapsed)}
 localStorage.amnesie=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 12 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Mémoire retrouvée','Memory restored')):L('Identité effacée','Identity erased')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Le dossier 12 porte vos signatures. Vous étiez les scientifiques. C’est vous qui avez demandé l’effacement. Cette fois, vous quittez le laboratoire avec les preuves.','File 12 bears your signatures. You were the scientists. You requested the wipe yourselves. This time you leave the lab with the evidence.'):L('Tu te réveilles. Un bracelet à ton poignet. Aucun nom.','You wake up. A wristband. No name.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=amnesie">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/10').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 $('scan').textContent='▣ '+(5-s.photos.length)+'/5'
 $('bag').innerHTML='<span>'+L('Effacement','Wipe')+' <b id="wipe">'+clock(s.remaining)+'</b></span>'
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

$('quit').onclick=()=>dialog('N° 12',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let pulse=0,seq='',part=0,run=0
const steps=['bracelet','pulse','lens','rotor','files','xray','tape','pod','chair','win']
const views=L(['Réveil','Laboratoire','Archives','Expérience'],['Recovery','Lab','Records','Experiment'])
const names=L(['Bracelet','Moniteur','Microscope','Centrifugeuse','Fichiers','Radios','Bande','Cuve','Fauteuil','Terminal'],['Wristband','Monitor','Microscope','Centrifuge','Files','X-rays','Tape','Pod','Chair','Terminal'])
const zones=[[0,6,53,28,38],[0,74,30,22,38],[1,6,22,23,59],[1,33,36,29,40],[2,6,20,28,65],[2,41,10,36,38],[2,79,29,18,49],[3,4,8,24,76],[3,36,26,27,62],[3,72,21,25,51]]
const idx=()=>steps.indexOf(s.stage),range=n=>Array.from({length:n},(_,i)=>i)
const row=x=>'<div class="row">'+x+'</div>',out=x=>'<output>'+x+'</output>',grid=(a,n)=>'<div class="marks" style="--n:'+n+'">'+a.join('')+'</div>'
const letters='ABCDE',marks='◆●▲■',tones=[295,390,480,570,690]
const loc=i=>{let [w,x,y,a,b]=zones[i];if(s.cycle%2===1&&[0,2,4,6].includes(i))return [[1,65,8,29,43],[0,6,53,28,38],[3,36,6,25,21],[2,38,54,34,36]][[0,2,4,6].indexOf(i)];return zones[i]}
const objective=()=>views[loc(idx())[0]]+' › '+names[idx()]
function intro(){
 active=''
 dialog('AMN'+(en?'E':'É')+'SIE　/　12','<p>'+L('Toutes les 5 minutes, les dossiers pâlissent, les objets bougent et le sas se verrouille. Tes réussites restent acquises.','Every 5 minutes files fade, objects move and the door locks. Solved puzzles stay solved.')+'</p><p>'+L('▣ Ouvre ton album après chaque découverte. Photographie les sceaux pour le terminal ou partage un indice. Cinq clichés en tout. Les clichés sont partagés. Compare les souvenirs I, II et III avec ton équipe.','▣ Open your album after each discovery. Save seals for the terminal or share a clue. Five shots total. Photos are shared. Compare memories I, II and III with your team.')+'</p>'+out(s.spy?L('Saboteur · empêche la sortie','Saboteur · prevent escape'):modes[s.mode])+(s.spy?row(btn(L('Couper le courant','Blackout')+' ×'+s.uses,"send('dark')")):'')+row(btn(L('Me réveiller','Wake up'),'box.close()','primary')))
}
function door(){
 active='door'
 dialog(L('Mémoire effacée','Memory wiped')+' · '+s.cycle,'<p>'+L('Le sas s’est refermé. Retrouve le numéro de ton bracelet sur le clavier. Tes clichés sont intacts.','The door locked again. Match your wristband number. Your photographs survived.')+'</p>'+out('ID / '+s.gate)+row([0,1,2,3].map(i=>{let n=10+(+s.gate-10+17*(i-(+s.gate%4))+90)%90;return btn(n,"send('unlock','"+n+"')")}).join('')))
}
function draw(){
 if(s.winner!==undefined)return
 let pos=(wall%2?'100%':'0%')+' '+(wall>1?'100%':'0%')
 scene.style.backgroundPosition=pos;$('stage').style.setProperty('--pos',pos)
 scene.innerHTML=steps.map((k,i)=>{let [w,x,y,a,b]=loc(i);return w!==wall?'':'<button class="hot '+(i===idx()?'target':has(k)?'done':'')+'" aria-label="'+names[i]+'" style="left:'+x+'%;top:'+y+'%;width:'+a+'%;height:'+b+'%" onclick="inspect(steps['+i+'])"></button>'}).join('')
 $('view').textContent=views[wall]
 $('memBar').innerHTML=btn('↳ '+(s.locked?L('Sas verrouillé','Locked door'):objective()),'go()')+btn(L('Dossiers','Files')+' '+Object.keys(s.records).length+'/5','album()')
 hud()
}
function go(){if(s.locked)return door();wall=loc(idx())[0];draw();recovery.remember();inspect(s.stage)}
function turn(n){if(s.locked)return door();wall=(wall+n+4)%4;recovery.remember();draw();tone(180)}
$('prev').onclick=()=>turn(-1);$('next').onclick=()=>turn(1);$('scan').onclick=album
function album(){
 active='album'
 const cards=Object.entries(s.records).map(([n,v])=>{
 let saved=s.photos.includes(+n),w=zones[2*n][0],pos=(w%2?'100%':'0%')+' '+(w>1?'100%':'0%')
 return '<section class="photo '+(saved?'saved':'')+'"><div style="background-position:'+pos+'"><strong>'+letters[n]+' · '+(v||'░')+'</strong></div>'+(saved?'✓ '+L('Protégé','Saved'):s.spy?'—':v&&s.photos.length>=5?'—':v?btn(L('Photographier','Capture'),"send('photo','"+n+"')"):btn(L('Rappel −30 s','Recall −30s'),"send('recall','"+n+"')"))+'</section>'
 }).join('')
 const extras=Object.entries(s.snaps).map(([id,v])=>'<section class="photo saved"><div style="background-position:100% 100%"><strong>'+v+'</strong></div>'+names[+id[0]]+(id.includes('-')?' · '+['I','II','III'][+id[2]]:'')+'</section>').join('')
 dialog('POLAROID　'+(5-s.photos.length)+'/5','<p>'+L('Garde les sceaux A à E pour le terminal. Après un effacement, restaure un sceau illisible pour 30 secondes.','Keep seals A to E for the terminal. After a wipe, restore a faded seal for 30 seconds.')+'</p><div class="photos">'+(cards+extras||L('Aucun dossier découvert.','No files yet.'))+'</div>'+row(btn('➜ '+objective(),'go()','primary')))
}
function choose(n){
 let i=idx(),limit=i===9?9:i===6?5:4
 if(i===2){seq=seq.includes(String(n))?seq.replace(String(n),''):[...seq+String(n)].sort().join('').slice(0,4)}
 else if(seq.length<limit)seq+=n
 tone(tones[n]||250);inspect(s.stage)
}
function change(n){part=n;inspect(active)}
function playSeq(){
 let stamp=++run,k=active,a=k==='bracelet'?s.beats:s.tape
 seq='';inspect(k)
 a.forEach((x,j)=>setTimeout(()=>{
 if(run!==stamp||!box.open||active!==k||!$('pulse'))return
 $('pulse').textContent=k==='bracelet'?'▮'.repeat(x):letters[x]
 tone(tones[x%5],.24)
 setTimeout(()=>{if(stamp===run&&$('pulse'))$('pulse').textContent='·'},680)
 },j*930))
}
const tips=L(['Compte les barres de chaque impulsion dans leur ordre d’apparition.','Sous chaque symbole de II, place le chiffre de I qui occupe la même position. Applique III.','Les quatre points lumineux sont à sélectionner, dans n’importe quel ordre.','Décode III avec I et II puis inverse la suite entière.','Le plus petit jour du mois vient en premier.','Pour ABCD, entre ACBD.','Observe les cinq lettres puis commence par la dernière.','Pour ABCD, entre BCDA.','Cherche la position de chaque signe demandé et touche le numéro correspondant.','Décode les quatre chiffres sans les modifier, puis ajoute les cinq sceaux dans l’ordre affiché.'],['Count bars in each pulse, in order.','Pair each II symbol with the digit in the same position in I. Apply III.','Select the four glowing dots in any order.','Decode III with I and II, then reverse the whole sequence.','Start with the smallest day of the month.','For ABCD, enter ACBD.','Watch five letters, then start with the last.','For ABCD, enter BCDA.','Find the position of each requested sign and tap the corresponding number.','Decode the four digits unchanged, then append the five seals in the indicated order.'])
function inspect(k){
 if(s.winner!==undefined||!s.left||s.dark>0)return
 if(s.locked)return door()
 if(k==='log'||has(k))return album()
 let i=steps.indexOf(k),same=k===active,top=same?box.scrollTop:0
 if(i!==idx()||wall!==loc(i)[0]){active='';return dialog(names[i],row(btn('➜ '+objective(),'go()','primary')))}
 if(!same){seq='';part=0;run++}
 active=k
 let p='',b='',limit=i===9?9:i===6?5:4
 const buttons=(list,n)=>grid(list.map((v,j)=>btn(v,'choose('+j+')',i===2&&seq.includes(j)?'primary':'')),n)
 if(i%2){
 const keys=Object.keys(s.parts)
 if(!keys.includes(String(part)))part=+keys[0]
 p=L('I = chiffres · II = symboles associés, colonne par colonne · III = ordre de lecture.','I = digits · II = matching symbols by column · III = reading order.')
 b=row(keys.map(n=>btn(L('Souvenir ','Memory ')+['I','II','III'][n],'change('+n+')',part===+n?'primary':'')).join(''))+out(s.parts[part])
 if(keys.length<3)b+='<p>'+L('Échangez vos fragments à voix haute.','Share fragments aloud.')+'</p>'+(!s.spy?btn(L('Réunir les fragments −60 s','Merge memories −60s'),"send('echo')"):'')
 b+='<p>'+L(['Lis la suite normalement.','Le rotor tourne à rebours. Inverse la suite.','Lis les positions impaires, puis les paires.','Décale la suite d’un cran vers la gauche. Le premier chiffre passe à la fin.','Lis la suite normalement puis ajoute les sceaux.'],['Read in order.','The rotor spins backwards. Reverse the sequence.','Read odd positions, then even ones.','Rotate left once. The first digit becomes the last.','Read in order, then append the seals.'])[Math.floor(i/2)]+'</p>'
 if(i===9)b+=out(s.final.map(n=>letters[n]).join(' '))+row(btn(L('Consulter les sceaux','View seals'),'album()'))+'<small>'+Object.entries(s.records).map(([n,v])=>letters[n]+' = '+(v||'?')).join('　')+'</small>'
 b+=buttons(range(10),5)
 }else if(i===0||i===6){
 p=i===0?L('Rejoue le signal. Combien de barres à chaque pulsation ?','Play the signal. How many bars in each pulse?'):L('La bande est montée à l’envers. Restitue les lettres dans l’ordre inverse.','The tape is backwards. Enter the letters in reverse order.')
 b='<output id="pulse">·</output>'+row(btn('▶ '+L('Lecture','Play'),'playSeq()'))+(i?buttons([...letters],5):grid(range(6).map(n=>btn(n+1,'choose('+(n+1)+')')),6))
 }else if(i===2){
 p=L('Observe la lame puis marque les quatre cellules lumineuses de mémoire.','Study the slide, then mark the four glowing cells from memory.')
 b=row(btn(L('Observer 2 s','View for 2s'),'reveal()'))+buttons(range(9).map(()=> '○'),3)
 }else if(i===4){
 p=L('Range les fiches de mars 1989, de la plus ancienne à la plus récente.','File March 1989 records from earliest to latest.')
 b=buttons(s.dates.map((d,n)=>letters[n]+' · '+d+'/03'),2)
 }else{
 p=L('Les prises sont numérotées de 1 à 4 de gauche à droite. Branche-les dans cet ordre.','Sockets run 1 to 4 from left to right. Connect them in this order.')
 b=out('◆ ● ▲ ■')+buttons(s.links.map((v,n)=>(n+1)+' '+marks[v]),4)
 }
 let display=[...seq].map(n=>[4,6].includes(i)?letters[n]:[8,2].includes(i)?Number(n)+1:n).join('')
 b+=out(display.padEnd(limit,'·'))+row(btn('⌫','seq=seq.slice(0,-1);inspect(active)')+btn('↺','seq="";inspect(active)'.replace('""',"''"))+(seq.length===limit?btn(L('Valider','Confirm'),'send(active,seq)','primary'):''))
 let shotId=i%2?i+'-'+part:String(i)
 if(s.snaps[shotId])b+='<small>▣ '+s.snaps[shotId]+'</small> '
 else if(!s.spy&&s.photos.length<5&&(i%2||[0,2,6].includes(i)))b+=row(btn('▣ '+L('Partager cet indice · 1 cliché','Share clue · 1 shot'),"send('capture','"+(i%2?part:'signal')+"')"))
 if(!s.spy)b+=s.hints.includes(k)?'<p class="tip">'+tips[i]+'</p>':btn(L('Indice −60 s','Hint −60s'),"send('hint')",'tip')
 dialog(names[i],'<p>'+p+'</p>'+b);box.scrollTop=top
}
function reveal(){let a=box.querySelectorAll('.marks button');s.tiles.forEach(n=>a[n].classList.add('glow'));setTimeout(()=>a.forEach(el=>el.classList.remove('glow')),2000)}
