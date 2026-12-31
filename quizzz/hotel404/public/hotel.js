const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false, fear=false, active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.hotel404||'{"played":0,"wins":0,"stars":0,"best":{}}')
function sound(){
 if(!audio){
 audio=new AudioContext();gain=audio.createGain();gain.connect(audio.destination);gain.gain.value=.32
 const b=audio.createBuffer(1,audio.sampleRate*4,audio.sampleRate),d=b.getChannelData(0)
 for(let i=0;i<d.length;i++)d[i]=(Math.random()-.5)*.09
 const rain=audio.createBufferSource(), filter=audio.createBiquadFilter()
 rain.buffer=b;rain.loop=true;filter.frequency.value=2100;rain.connect(filter).connect(gain);rain.start()
 }
 audio.resume()
}
function tone(f=290,len=.09,delay=0,vol=.25,type='sine'){
 if(!audio||muted)return
 const o=audio.createOscillator(),g=audio.createGain(),t=audio.currentTime+delay
 o.type=type;o.frequency.value=f;g.gain.setValueAtTime(vol,t);g.gain.exponentialRampToValueAtTime(.0001,t+len)
 o.connect(g).connect(gain);o.start(t);o.stop(t+len)
}
function speak(x,soft=false){
 if(muted||!window.speechSynthesis)return
 speechSynthesis.cancel();let u=new SpeechSynthesisUtterance(x);u.lang=en?'en-US':'fr-FR';u.rate=.82;u.pitch=.66;u.volume=soft?.24:.95;speechSynthesis.speak(u)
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
box.onclose=()=>{active='';document.body.append($('toast'))}
function btn(label,js,cls=''){return '<button class="'+cls+'" onclick="'+js+'">'+label+'</button>'}
const action=(label,k,v='')=>btn(label,"send('"+k+"','"+v+"')",'primary')
const recovery=gameRecovery('h404'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="/">← Break the Quiz</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>HÔTEL BELLEVUE &nbsp; / &nbsp; PARIS • 1997</small>
 <h1>${L('Chambre','Room')} 404</h1>
 <p>${L('« Notre hôtel n’a que trois étages. Où êtes-vous exactement ? »','“Our hotel only has three floors. Where exactly are you?”')}</p>
 <small>${L('Intermédiaire · 20 à 30 min · Horreur, sursauts et sons soudains','Intermediate · 20–30 min · Horror, jump scares and sudden sounds')}</small>
 <div class="row"><input id="nick" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · 404" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('🔓 Archives 404 · Épilogue','🔓 404 Archives · Epilogue')+'<br>'+L('Le lendemain, sur la photo de votre départ, la réception est vide. Dans le miroir, vous êtes toujours au quatrième.','In your checkout photo the lobby is empty. In the mirror, you are still on the fourth floor.'):L('🔒 Évade-toi pour ouvrir les archives.','🔒 Escape to open the archives.')}</p></details></article>`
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
 localStorage.pseudo=name;auth={name,code:$('code').value.trim()}
 }
 if(matchMedia('(pointer:coarse)').matches)full()
 send(op,$('mode').value)
}
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>404 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Escape Game.','Share this code in Escape Game.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/hotel404',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Courant coupé…','Blackout…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 box.close();tone(560,.25);tone(880,.32,.13)
 if(!fear&&has('power')&&!prev.bag.includes('power'))scare()
 else toast(L('Progression enregistrée · ','Progress saved · ')+label[s.bag.find(k=>!prev.bag.includes(k))])
 }
 if(op==='hint')showHint()
 if(op==='dark')box.close()
 hud()
 }catch(e){console.warn(e);toast(L('Connexion interrompue','Connection interrupted'))}finally{busy=false}
}
setInterval(()=>{if(s&&s.winner===undefined)send('poll')},1400)
function scare(){
 fear=true;let v=$('veil');v.hidden=false;v.className='fear';v.textContent=''
 tone(123,.7,0,.44,'sawtooth');tone(507,.55,0,.25,'sawtooth')
 setTimeout(()=>{v.className='';v.hidden=true;speak(L('Derrière toi','Behind you'),true)},620)
}
function end(){
 box.close();home.hidden=false;$('game').hidden=true
 if(gain)gain.gain.value=0
 const win=s.spy?s.winner===-1:s.winner===s.team
 const id=s.code+auth.token
 if(save.last!==id){
 save.last=id;save.played++
 if(win){save.wins++;save.stars+=s.spy?1:s.stars;if(!s.spy)save.best[s.mode]=Math.min(save.best[s.mode]||Infinity,s.elapsed)}
 localStorage.hotel404=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>404 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Porte ouverte','Door open')):L('Pris au piège','Trapped')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win?L('Archives débloquées dans ton carnet.','Archives unlocked in your journal.'):L('Le téléphone sonne à nouveau…','The phone rings again…')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/yacine.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=hotel">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — Le Bureau du Détective ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const label={lamp:L('Lampe UV','UV lamp'),cell:L('Pile','Battery'),uv:L('UV prête','UV ready'),drawer:L('Fusible','Fuse'),power:L('Courant','Power'),pc:L('Dossier','File'),key:L('Clé','Key')}
const has=k=>s.bag.includes(k)
const views=L(['Lit','Bureau','Sortie','Fenêtre'],['Bed','Desk','Exit','Window'])
const zones=[
 [[3,56,20,19,'phone'],[27,58,47,22,'cell'],[28,2,45,48,'art'],[6,76,16,22,'drawer']],
 [[17,36,24,38,'pc'],[55,61,28,15,'note'],[43,1,22,37,'clock'],[76,79,19,20,'desk']],
 [[4,12,23,43,'power'],[34,5,32,93,'exit'],[69,14,24,83,'lamp']],
 [[2,9,19,69,'mirror'],[30,2,35,92,'rain'],[72,22,25,73,'safe']]]
const titles=L({phone:'Réception',cell:'Oreillers',art:'Paris sous la pluie',drawer:'Table de nuit',pc:'Terminal 404',note:'Lettre scellée',clock:'Minuit',desk:'Tiroir du bureau',power:'Disjoncteur',exit:'Porte 404',lamp:'Manteau',mirror:'Miroir',rain:'Orage',safe:'Coffre',uv:'Lampe UV'}, {phone:'Reception',cell:'Pillows',art:'Paris in the rain',drawer:'Nightstand',pc:'Terminal 404',note:'Sealed letter',clock:'Midnight',desk:'Desk drawer',power:'Breaker',exit:'Door 404',lamp:'Coat',mirror:'Mirror',rain:'Storm',safe:'Safe',uv:'UV lamp'})
function draw(){
 scene.style.backgroundPosition=(wall%2*100)+'% '+(wall>1?100:0)+'%'
 scene.innerHTML=zones[wall].map(([x,y,w,h,k])=>'<button aria-label="'+titles[k]+'" class="hot" style="left:'+x+'%;top:'+y+'%;width:'+w+'%;height:'+h+'%" onclick="inspect(\''+k+'\')"></button>').join('')
 $('view').textContent=(wall+1)+'/4 · '+views[wall]
}
$('prev').onclick=()=>turn(3);$('next').onclick=()=>turn(1)
function turn(i){wall=(wall+i)%4;recovery.remember();draw();tone(92,.24)}
$('scan').onclick=()=>{scene.classList.add('lit');setTimeout(()=>scene.classList.remove('lit'),2600)}
$('quit').onclick=()=>dialog('404',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
function intro(){
 dialog(s.spy?L('Tu es le saboteur','You are the saboteur'):L('Le quatrième étage','The fourth floor'),
 '<p>'+L('La réception appelle. Décroche près du lit. Fouille les quatre vues avec ‹ › et utilise ◎ pour repérer les objets. Assemble tes trouvailles depuis la barre du bas.','Reception is calling. Pick up by the bed. Search four views with ‹ › and use ◎ to spot objects. Combine items from the bottom bar.')+'</p><p>'+
 (s.spy?L('Empêche la fuite. Tu peux provoquer deux pannes de 10 s, espacées de 90 s.','Prevent escape. Trigger two 10s blackouts, 90s apart.'):(s.mode==='race'?L('Première équipe dehors, victoire ! ','First team out wins! '):s.mode==='spy'?L('Un saboteur se cache parmi vous. ','There is a saboteur among you. '):'')+L('Ouvre la porte avant la fin du temps. Inventaire partagé par équipe.','Unlock the door before time runs out. Inventory is shared within your team.'))+'</p>'+
 (s.spy&&s.uses&&!s.cool?action(L('Couper le courant','Blackout')+' ×'+s.uses,'dark'):s.spy?Math.ceil(s.cool)+' s':'')+btn(L('Explorer','Explore'),'sound();box.close()','primary'))
}
function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/8').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 const chips=s.bag.filter(k=>!has('uv')||!['lamp','cell'].includes(k)).map(k=>btn(label[k],"inspect('"+({key:'exit',drawer:'power',power:'pc',pc:'pc',cell:'uv',lamp:'uv'}[k]||k)+"')")).join('')
 if($('bag').dataset.items!==chips){$('bag').innerHTML=chips;$('bag').dataset.items=chips}
}
setInterval(()=>{
 if(!s?.bag||s.winner!==undefined)return
 const t=Math.max(0,Math.ceil((until-Date.now())/1000))
 $('time').textContent=clock(t)
 if(lastBeat===t)return
 lastBeat=t
 if(t<90){tone(65,.34,0,.55);tone(57,.3,.24,.38)}
 if(t%53===1)for(let i=0;i<5;i++)tone(82,.24,i*.52,.19,'triangle')
 if(t%81===7)tone(37,3,0,.34,'sawtooth')
},200)
const hints={
 lamp:L('Regarde dans le manteau à droite de la porte.','Check the coat next to the door.'),
 cell:L('Soulève les oreillers.','Lift the pillows.'),
 uv:L('Touche la pile dans ton inventaire et assemble la lampe.','Tap the battery in your inventory to assemble the lamp.'),
 drawer:L('Éclaire le miroir. Inverse les chiffres et ouvre le tiroir sous le téléphone.','Light up the mirror. Reverse its digits and open the drawer under the phone.'),
 power:L('Près de la porte, commence par la plus grosse valeur inférieure ou égale au total demandé, puis complète.','At the door, start with the largest switch no greater than the target, then fill the difference.'),
 pc:L('Le téléphone émet trois lettres. Décode chaque groupe avec le tableau du bureau et saisis-les sur le PC.','Decode three groups on the phone using the desk chart, then enter them on the PC.'),
 key:L('Associe les chiffres du tableau au-dessus du lit aux symboles du PC, dans l’ordre du PC. Ouvre le coffre.','Match the painting digits to the symbols on the PC in PC order. Open the safe.'),
 win:L('La clé est à toi. Ouvre la porte !','You have the key. Open the door!')}
function showHint(){
 let paid=s.hints.includes(s.stage)
 dialog(L('Indice','Hint'),paid?'<p>'+hints[s.stage]+'</p>':action(L('Révéler · −60 s pour l’équipe','Reveal · −60s for the team'),'hint'))
}
$('hint').onclick=showHint
function pad(k,n,letters=false){
 return `<form class="row" onsubmit="event.preventDefault();send('${k}',this.elements.pass.value)"><input name="pass" maxlength="${n}" required autocomplete="off" placeholder="${'•'.repeat(n)}" inputmode="${letters?'text':'numeric'}"><button class="primary">OK</button></form>`
}
const chart='<output>S ...　O ---　L .-..<br>M --　T -</output>'
const symbols=['◆','▲','●','■']
function playCode(){
 let d=0
 for(let a of s.signal){if(a!==' ')tone(730,a==='.'?.22:.65,d,.55);d+=a==='.'?.26:.55}
}
function inspect(k){
 active=k;tone()
 let i=zones.findIndex(z=>z.some(x=>x[4]===k)),z=zones[i]?.find(x=>x[4]===k),zoom=''
 if(z){
 let [x,y,w,h]=z,px=(i%2*100+x+w/2)/2,py=((i>1?100:0)+y+h/2)/2
 zoom='<div class="zoom" style="background-size:480% auto;background-position:'+Math.max(0,Math.min(100,(px-10.42)*4.8/3.8))+'% '+Math.max(0,Math.min(100,(py-6)*100/88))+'%"></div>'
 }
 let p='',b='',done=L('Déjà récupéré.','Already collected.')
 switch(k){
 case 'lamp':case 'cell':
 p=has(k)?done:k==='lamp'?L('Une lampe UV sans pile dans la poche.','An empty UV flashlight in the pocket.'):L('Une pile est glissée sous la taie.','A battery under the pillowcase.')
 if(!has(k))b=action('+ '+label[k],k);break
 case 'uv':p=has('uv')?L('Essaie le miroir.','Try the mirror.'):L('Il faut une lampe et une pile.','You need a flashlight and a battery.')
 if(!has('uv')&&has('lamp')&&has('cell'))b=action(L('Insérer la pile','Insert battery'),'uv');break
 case 'mirror':p=has('uv')?L('Sous les UV, une inscription apparaît à l’envers.','UV reveals a reversed inscription.'):L('Des traces invisibles à la lumière ordinaire.','Marks invisible in normal light.')
 if(has('uv'))b='<output style="color:#ca9aff">'+s.mirror+'</output>';break
 case 'note':p=L('« À minuit, la lumière violette réveille le miroir. Lis-le de droite à gauche. La première serrure se cache sous le téléphone. »','“At midnight, violet light wakes the mirror. Read it from right to left. The first lock is beneath the phone.”');break
 case 'clock':p=L('Les deux aiguilles sont figées sur douze. La seconde trotte à reculons.','Both hands are frozen at twelve. The second hand ticks backwards.');break
 case 'drawer':p=has('drawer')?L('Le fusible va dans le disjoncteur près de la porte.','Take the fuse to the breaker by the door.'):L('Le miroir garde les quatre chiffres.','The mirror holds four digits.')
 if(!has('drawer'))b=pad(k,4);break
 case 'desk':p=L('Télégraphie · un groupe par lettre.','Telegraphy · one group per letter.');b=chart;break
 case 'power':p=has(k)?L('Le terminal est alimenté.','Terminal online.'):!has('drawer')?L('Fusible manquant. Cherche sous le téléphone.','Missing fuse. Look under the phone.'):L('Fusible en place. Additionne les interrupteurs actifs pour obtenir ','Fuse installed. Switch on values adding up to ')+s.watt+' W.'
 if(has('drawer')&&!has(k))b='<div class="row" id="bits">'+[1,2,4,8,16].map(n=>btn(n+' W',"this.classList.toggle('primary')")).join('')+'</div>'+btn(L('Alimenter','Connect'),"send('power',Array.from($('bits').children,x=>+x.classList.contains('primary')).join(''))");break
 case 'phone':p=has('power')?L('Message reçu · trois lettres pour le terminal.','Message received · three letters for the terminal.'):L('Notre hôtel n’a que trois étages. La chambre 404 n’existe pas. Cherchez ma lettre sur le bureau.','Our hotel only has three floors. Room 404 does not exist. Find my letter on the desk.')
 if(has('power')){playCode();b=btn('▶ Morse','playCode()')+'<details><summary>'+L('Transcription','Transcript')+'</summary><output>'+s.signal+'</output></details>'}else speak(p);break
 case 'pc':p=!has('power')?L('Hors tension.','No power.'):has('pc')?L('Client 404 · disparu en 1997. Sa clé est au coffre. Ordre des symboles du tableau :','Guest 404 · missing since 1997. His key is in the safe. Painting symbol order:'):L('Identifiant · décode le téléphone.','Login · decode the phone.')
 if(has('pc'))b='<output>'+s.order.map(i=>symbols[i]).join(' ')+'</output>'
 else if(has('power'))b=chart+pad('pc',3,true);break
 case 'art':p=has('pc')?L('Le terminal a déverrouillé le cadre.','Terminal released the frame.'):L('Un verrou électronique derrière le cadre.','Electronic latch behind the frame.')
 if(has('pc'))b='<output>'+symbols.map((x,i)=>x+s.digits[i]).join(' ')+'</output>';break
 case 'rain':tone(45,2,0,.44,'sawtooth');p=L('La pluie remonte le long de la vitre. Il n’y a aucune rue en bas.','Rain crawls upwards on the glass. There is no street below.');break
 case 'safe':p=has('key')?done:L('Un cadran à quatre chiffres. L’ordre est dans le terminal.','Four digits. The terminal holds the order.');if(!has('key'))b=pad('key',4);break
 case 'exit':p=has('key')?L('La clé tourne. Des pas se rapprochent.','The key turns. Footsteps approach.'):L('La clé manque. Essaie le coffre.','Locked. Try the safe.')
 if(has('key'))b=action(L('Sortir','Escape'),'win');break
 }
 dialog(titles[k],'<p>'+p+'</p>'+b,zoom)
}
