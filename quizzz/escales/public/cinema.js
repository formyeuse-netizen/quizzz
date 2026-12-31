const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.cinema||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
const recovery=gameRecovery('cinema'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 11 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 23:55</small>
 <h1>${L('La Dernière Séance','The Last Screening')}</h1>
 <p>${L('À 23 h 55, tu te réveilles dans un cinéma condamné. Sur l’écran, tu entres dans la salle… cinq minutes dans le futur. À minuit, la dernière image brûlera.','At 11:55 pm you wake up inside a condemned cinema. On screen you walk in… five minutes in the future. At midnight the final frame will burn.')}</p>
 <small>${L('Difficile · 30 à 40 min · Sans sursaut','Hard · 30–40 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 11" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Une place vide. Ton nom au générique.','An empty seat. Your name in the credits.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/cinema',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 11 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans La Dernière Séance.','Share this code in The Last Screening.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/cinema',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v}),signal:AbortSignal.timeout(8000)})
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
 if(s.wrong){seq="";if(active)inspect(active);tone(88,.6);toast(L('Ça bloque. Réessaie.','Still locked. Try again.'))}
 if(s.dark>0||!s.left){box.close();$('veil').hidden=false;$('veil').textContent=s.left?L('Panne générale…','Blackout…'):L('Temps écoulé · Autre équipe en jeu','Time up · Other team playing')}
 else if(!$('veil').className)$('veil').hidden=true
 if(prev?.bag&&s.bag.length>prev.bag.length){
 if(active&&has(active)){box.close();active=''}
 else if(active==='log'||active==='win')inspect(active)
 tone(560,.25);tone(880,.32,.13)
 draw();if(has('coat')&&!prev.bag.includes('coat'))dialog(L('Le projectionniste','The projectionist'),'<p>'+esc(s.players[s.operator][0])+L('… Le costume est à ta taille. Dans la poche, une note de ta main « Ouvre la malle à minuit. Cette fois, coupe le film avant le feu. »','… The suit fits you. A note in your handwriting reads “Open the trunk at midnight. This time, cut the film before the fire.”')+'</p>');else toast('✦ '+s.bag.length+' / 10 · '+objective())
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
 localStorage.cinema=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 11 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('Hors champ','Out of frame')):L('Générique de fin','End credits')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('Le film s’arrête. La porte s’ouvre sur Alger au petit matin. Sur le dernier ticket, la date de demain.','The film stops. Beyond the door, dawn breaks over Algiers. The last ticket bears tomorrow’s date.'):L('La pellicule prend feu. Vous voilà de nouveau assis dans le noir, cinq minutes plus tôt.','The film burns. You are back in the dark, five minutes earlier.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=cinema">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/10').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 const chips=steps.filter(has).map(k=>btn(label[k],"inspect('log')")).join('')
 if($('bag').dataset.items!==chips){$('bag').innerHTML=chips;$('bag').dataset.items=chips}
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

$('quit').onclick=()=>dialog('N° 11',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let pulse=0,seq='',frame=0,mask=0,shift=0,light=false
const views=L(['Salle','Cabine','Hall','Loge'],['Auditorium','Booth','Foyer','Dressing room'])
const steps=['seat','till','splice','lamp','poster','mirror','coat','chest','cut','win']
const names=L(['Fauteuils','Guichet','Montage','Projecteur','Affiche','Miroir','Costume','Malle','Écran','Sortie'],['Seats','Ticket booth','Splicer','Projector','Poster','Mirror','Suit','Trunk','Screen','Exit'])
const label=Object.fromEntries(steps.map((k,i)=>[k,names[i]]))
const zones=[[0,8,66,80,32],[2,5,16,28,55],[1,7,58,32,36],[1,61,5,34,87],[2,54,25,20,43],[3,4,8,23,55],[3,40,18,23,48],[3,72,58,24,41],[0,31,24,38,37],[2,78,22,20,58]]
const when=[0,0,0,0,5,-5,0,5,-5,0],symbols=['◆','●','▲','■']
const period=()=>frame<0?'23:50':frame?'00:00':'23:55'
const range=n=>Array.from({length:n},(_,i)=>i)
const row=x=>'<div class="row">'+x+'</div>', output=x=>'<output>'+x+'</output>'
const idx=()=>steps.indexOf(s.stage),objective=()=>views[zones[idx()][0]]+' › '+label[s.stage]
const sendVal=v=>send(active,frame+':'+v)
const marks=(a,n=5)=>'<div class="marks" style="--n:'+n+'">'+a.join('')+'</div>'
const hintText=L([
'En partant du premier rang A, descends du nombre de rangs indiqué. Les places sont numérotées de gauche à droite.',
'Fais glisser la lumière sur la souche. Lis le premier et le troisième chiffre, puis le deuxième et le quatrième.',
'Commence avant minuit. Les deux fragments 00:… viennent à la fin.',
'Règle les lampes de gauche à droite. Change la suivante si la précédente est incorrecte. Si la dernière reste fausse, inverse ton premier choix.',
'Avance à minuit. Fais coïncider le cercle ajouré et le point fixe.',
'À 23 h 50, lis les quatre chiffres de droite à gauche.',
'À 23 h 55, compare le numéro cousu au col avec les badges des spectateurs.',
'À minuit, utilise les chiffres du ticket original dans l’ordre des symboles de la malle.',
'À 23 h 50, conserve toutes les images sauf celle où la flamme apparaît pour la première fois.',
'À 23 h 55, prends les chiffres tels qu’ils apparaissent dans le miroir. Lis les symboles de la malle de droite à gauche.'
],[
'Count rows down from A. Seats run left to right.',
'Drag the beam over the stub. Read digits one and three, then two and four.',
'Start before midnight. The 00:… pieces go last.',
'Work left to right, pressing the next lamp if its neighbour is wrong. If the last one is wrong, reverse your first choice.',
'Advance to midnight. Align the hollow ring with the fixed dot.',
'At 23:50, read all four digits from right to left.',
'At 23:55, match the stitched number with an audience badge.',
'At midnight, use the original ticket digits in trunk symbol order.',
'At 23:50, cut only the first frame showing a flame.',
'At 23:55, use digits as displayed in the mirror. Follow the trunk symbols from right to left.'
])
function intro(){
 active=''
 dialog(L('La Dernière Séance','The Last Screening'),'<p>'+L('La projection a cinq minutes d’avance. Trouve la bobine sous un fauteuil et répare le projecteur pour remonter le temps. Empêche le film de brûler.','The projection runs five minutes ahead. Find the reel under a seat and repair the projector to rewind time. Stop the film from burning.')+'</p><p>'+L('‹ › Explorer · ◎ Lampe · ? Objectif et indice. Le chrono ne recule jamais.','‹ › Explore · ◎ Flashlight · ? Objective and hint. The timer never rewinds.')+'</p>'+output(s.spy?L('Tu es le saboteur.','You are the saboteur.'):modes[s.mode])+(s.spy?row(btn(L('Couper le courant','Blackout')+' ×'+s.uses,"send('dark')")):'')+row(btn(L('En piste','Begin'),'box.close()','primary')))
}
function turn(n){wall=(wall+n+4)%4;draw();recovery.remember();tone(132)}
function seek(f){frame=f;sessionStorage['cineTime'+auth.code]=String(f);draw();tone(156,.18);tone(220,.14,.13)}
function draw(){
 if(!s.bag||s.winner!==undefined)return
 if(!scene.dataset.era)frame=has('lamp')?Number(sessionStorage['cineTime'+auth.code]||0):0;scene.style.backgroundPosition=(wall%2?'100%':'0%')+' '+(wall>1?'100%':'0%')
 scene.dataset.era=frame;$('stage').style.setProperty('--pos',scene.style.backgroundPosition)
 scene.innerHTML=zones.map(([w,x,y,a,b],i)=>w===wall?'<button class="hot '+(i===idx()?'target':has(steps[i])?'done':'')+'" aria-label="'+names[i]+'" style="left:'+x+'%;top:'+y+'%;width:'+a+'%;height:'+b+'%" onclick="inspect(steps['+i+'])"></button>':'').join('')+'<div id="beamShade"></div>'
 if(wall===0)scene.insertAdjacentHTML('beforeend','<div class="screen">'+(frame===5?(has('cut')?'FIN':'🔥'):frame<0?'◀◀ 23:50':has('lamp')?'▶ 00:00':'A'+s.col+' ↓ '+s.row)+'</div>')
 if(wall===2&&frame===5)scene.insertAdjacentHTML('beforeend','<div class="projection">◉<br>1974</div>')
 if(wall===3&&frame===-5&&s.reflection)scene.insertAdjacentHTML('beforeend','<div class="ghost">'+s.reflection?.split('').join(' ')+'</div>')
 $('view').textContent=views[wall]
 $('filmbar').innerHTML='<span>'+(wall===zones[idx()][0]?objective():views[wall]+'　·　➜ '+objective())+'</span>'+(has('lamp')?[-5,0,5].map((f,i)=>btn(['◀◀ 23:50','● 23:55','00:00 ▶▶'][i],'seek('+f+')',frame===f?'primary':'')).join(''):'')
 scene.classList.toggle('lit',light)
 hud()
}
$('prev').onclick=()=>turn(-1);$('next').onclick=()=>turn(1)
$('scan').onclick=()=>{light=!light;draw();$('scan').classList.toggle('primary',light)}
function beam(e){let el=e.currentTarget,b=el.getBoundingClientRect();el.style.setProperty('--x',e.clientX-b.left+'px');el.style.setProperty('--y',e.clientY-b.top+'px')}
scene.onpointermove=beam
function go(i){box.close();wall=zones[i][0];draw();recovery.remember()}
function typeNum(n){seq=(seq+n).slice(0,4);inspect(active)}
function pad(){return output((seq+'····').slice(0,4))+marks(range(10).map(n=>btn(n,'typeNum('+n+')')))+row(btn('⌫',"seq=seq.slice(0,-1);inspect(active)")+btn(L('Valider','Confirm'),'if(seq.length===4)sendVal(seq)','primary'))}
function reel(n){if(!seq.includes(String(n)))seq+=n;tone(240+n*70);inspect(active)}
function toggle(i){mask^=(7<<i>>1)&31;tone(172);inspect(active)}
function moveFilm(n){shift=(shift+n+10)%10;inspect(active)}
const stamps=d=>output(symbols.map((v,i)=>v+d[i]).join(' '))
const order=()=>s.order.map(i=>symbols[i]).join(' ')
function inspect(k){
 if(!s.left||s.dark>0||s.winner!==undefined)return
 let i=steps.indexOf(k),same=active===k,top=same?box.scrollTop:0
 if(!same){seq='';mask=0;shift=0}
 active=k
 let b='',p='',title=label[k]
 const jump=()=>row(btn('➜ '+objective(),'go('+idx()+')','primary'))
 if(k==='log'||has(k)){
 title=L('Carnet de tournage','Production notes')
 b=output('A'+s.col+' ↓ '+s.row)
 if(s.slip)b+='<p>'+L('Ticket original','Original ticket')+'</p>'+stamps(s.slip)
 if(s.reflection)b+='<p>'+L('Reflet brut','Raw reflection')+'</p>'+stamps(s.reflection)
 if(s.order)b+='<p>'+L('Malle','Trunk')+'</p>'+output(order())
 if(has('coat'))b+='<p>'+L('Projectionniste','Projectionist')+' · '+esc(s.players[s.operator][0])+'</p>'
 b+=jump()
 }else if(i!==idx()){
 p=L('Il manque une pièce.','Something is missing.');b=jump()
 }else if(wall!==zones[i][0]){
 p=L('Cherche dans cette zone.','Look in this area.');b=jump()
 }else if(frame!==when[i]){
 p=L('Cet objet ne réagit pas à cette heure. Ferme et change la bobine.','This object is inert at this hour. Close and change the film time.')
 b=output(when[i]<0?'◀◀ 23:50':when[i]?'00:00 ▶▶':'● 23:55')
 }else if(i===0){
 p=L('Sur l’écran, une place et une flèche. Chaque cran descend d’un rang. Quel siège cache la lampe et le ticket ?','A seat and an arrow on screen. Each step goes down one row. Which seat hides the flashlight and ticket?')
 b=output('A'+s.col+' ↓ '+s.row)+marks(range(30).map(n=>btn('ABCDE'[Math.floor(n/6)]+(n%6+1),'sendVal('+n+')','seat')),6)
 }else if(i===1){
 p=L('Balaye le ticket avec ta lampe. Le guichetier lisait les positions impaires avant les paires.','Sweep the ticket with your flashlight. The cashier read odd positions before even ones.')
 b='<div class="stub" onpointerdown="beam(event)" onpointermove="beam(event)">'+symbols.map((x,j)=>x+s.slip[j]).join('　')+'</div>'+pad()
 }else if(i===2){
 p=L('Recoller les cinq fragments par ordre de tournage. La séance traverse minuit.','Splice five fragments in shooting order. The screening spans midnight.')
 b=output(seq.split('').map(n=>'ABCDE'[n]).join(' ')||'—')+row(s.times.map((v,n)=>btn('ABCDE'[n]+' '+(v<0?'23:'+(60+v):'00:0'+v),'reel('+n+')',seq.includes(String(n))?'primary':'')).join(''))+row(btn('↺',"seq='';inspect(active)")+(seq.length===5?btn(L('Coller','Splice'),'sendVal(seq)','primary'):''))
 }else if(i===3){
 p=L('Reproduis le schéma du fusible. Chaque bouton inverse sa lampe et ses voisines immédiates.','Match the fuse diagram. Each switch flips its lamp and the adjacent ones.')
 b=output(range(5).map(n=>s.lamps>>n&1?'●':'○').join(' '))+marks(range(5).map(n=>btn(mask>>n&1?'●':'○','toggle('+n+')',mask>>n&1?'primary':'')))+row(btn('↺','mask=0;inspect(active)')+btn(L('Allumer','Power on'),'sendVal(mask)','primary'))
 }else if(i===4){
 p=L('Superpose les repères de la projection et de l’affiche pour faire apparaître le message du miroir.','Align the projection and poster marks to expose the mirror message.')
 b='<div class="overlay"><i style="left:45%">●</i><i style="left:'+((4+s.offset+shift)%10*10+5)+'%">◎</i></div>'+row(btn('◀','moveFilm(-1)')+btn(L('Exposer','Expose'),'sendVal(shift)','primary')+btn('▶','moveFilm(1)'))
 }else if(i===5){
 p=L('Le reflet montre les chiffres dans le sens inverse du cadran. Rétablis le code du vestiaire.','The reflection reverses the order of the dial. Restore the wardrobe code.')
 b=stamps(s.reflection)+pad()
 }else if(i===6){
 p=L('Le numéro brodé se lit depuis l’intérieur du col, de droite à gauche. À qui appartient le costume du projectionniste ?','Read the number inside the collar from right to left. Who owns the projectionist’s suit?')
 b=output('N° '+String(s.badge).split('').reverse().join(''))+row(range(Math.max(4,s.players.length)).sort((a,b)=>s.badges[a]-s.badges[b]).map(j=>btn(esc(s.players[j]?.[0]||['Nadia','Samir','Leïla','Idris'][j])+' · '+s.badges[j],'sendVal('+j+')')).join(''))
 }else if(i===7){
 p=L('La malle du projectionniste exige le ticket du guichet. Suis ses emblèmes.','The projectionist’s trunk needs the original ticket. Follow its emblems.')
 b=output(order())+stamps(s.slip)+pad()
 }else if(i===8){
 p=L('La malle contient des ciseaux. Coupe la première image où le feu apparaît pour empêcher l’incendie de minuit.','The trunk holds scissors. Cut the first frame showing fire to prevent the midnight blaze.')
 b='<div class="still" style="--flame:'+Math.max(0,shift-s.snap+1)+';--zoom:'+(200+shift*3)+'%"></div>'+output('35 mm · '+(shift+1)+' / 10')+row(btn('◀','moveFilm(-1)')+btn(L('✂ Couper','✂ Cut'),'sendVal(shift)','primary')+btn('▶','moveFilm(1)'))
 }else{
 p=L('Le feu a disparu. La serrure porte ces mots « Reflet brut, malle à rebours ». Le projectionniste '+esc(s.players[s.operator][0])+' t’a laissé une issue.','The fire is gone. The lock reads “Raw reflection, trunk in reverse”. Projectionist '+esc(s.players[s.operator][0])+' left a way out.')
 b=stamps(s.reflection)+output(order())+pad()
 }
 if(i===idx()&&!s.spy)b+=s.hints.includes(k)?'<p class="tip">'+hintText[i]+'</p>':row(btn(L('Indice · −60 s','Hint · −60s'),"send('hint')",'tip'))
 dialog(title,'<p>'+p+'</p>'+b);box.scrollTop=top
}

