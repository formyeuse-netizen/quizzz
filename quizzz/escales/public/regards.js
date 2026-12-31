const $=id=>document.getElementById(id), box=$('box'), home=$('home'), scene=$('scene')
let en=localStorage.lang404==='en', L=(a,b)=>en?b:a, s, wall=0, audio, gain, muted=false, timer, until=0, busy=false,  active='', lastBeat=0
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const modes={solo:'Solo · 1',coop:L('Coopération','Co-op')+' · 2–6',spy:L('Saboteur','Saboteur')+' · 3–6',race:L('Course','Race')+' · 4–10'}
const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(x=>String(x).padStart(2,'0')).join(':')
let save=JSON.parse(localStorage.regards||'{"played":0,"wins":0,"stars":0,"best":{}}')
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
box.onclose=()=>{let stop=active==='watch';pulse++;active='';document.body.append($('toast'));if(stop)send('poll')}
function btn(label,js,cls=''){return '<button class="'+cls+'" onclick="'+js+'">'+label+'</button>'}
const action=(label,k,v='')=>btn(label,"send('"+k+"','"+v+"')",'primary')
const recovery=gameRecovery('regards'), full=recovery.full
$('fit').onclick=()=>document.fullscreenElement?document.exitFullscreen():full()
function landing(){
 document.documentElement.lang=en?'en':'fr'
 home.innerHTML=`<article><a href="./">← Escape Game</a> <button style="float:right" onclick="localStorage.lang404=en?'fr':'en';location.reload()">${en?'FR':'EN'}</button>
 <br><br><small>N° 14 &nbsp; / &nbsp; ${L('ALGER','ALGIERS')} • 1928</small>
 <h1>${L('Le Musée des Regards','The Museum of Eyes')}</h1>
 <p>${L('Une statue manque à l’appel. Sur le registre de nuit, une seule consigne à l’encre fraîche. « Ne la quittez jamais des yeux. »','One statue is missing. A single instruction in fresh ink fills the night register. “Never take your eyes off her.”')}</p>
 <small>${L('Difficile · 25 à 35 min · Sans sursaut','Hard · 25–35 min · No jump scares')}</small>
 <div class="row"><input id="nick" aria-label="Pseudo" maxlength="16" placeholder="${L('Pseudo','Name')}" value="${esc(localStorage.pseudo||'')}"><select aria-label="Mode" id="mode">${Object.keys(modes).map(k=>'<option value="'+k+'">'+modes[k]+'</option>').join('')}</select></div>
 <div class="row">${btn(L('Créer la partie','Create game'),"enter('create')",'primary')}</div>
 <div class="row"><input id="code" maxlength="5" placeholder="Code · N° 14" style="text-transform:uppercase">${btn(L('Rejoindre','Join'),"enter('join')")}</div>
 ${recovery.read()?btn(L('▶ Reprendre ma partie','▶ Resume game'),"enter('resume')",'primary'):''}
 <details><summary>${L('Mon carnet','My journal')} · ${save.wins}/${save.played} · ${save.stars} ★</summary>
 ${Object.keys(save.best).map(m=>modes[m]+' · '+clock(save.best[m])).join('<br>')}
 <p>${save.wins?L('Sous le marbre, un cœur bat encore.','A heart still beats beneath the marble.'):L('🔒 Dernière page','🔒 Final page')}</p></details></article>`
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
function leave(){if(s?.bag&&s.winner===undefined){recovery.remember();location.reload();return}if(s&&!s.bag)navigator.sendBeacon('/api/regards',new Blob([JSON.stringify({...auth,op:'leave'})],{type:'application/json'}));recovery.forget();location.reload()}
function lobby(){
 const a=s.players.map(([n,t])=>'<p>'+(s.mode==='race'?['🟠 ','🔵 '][t]:'• ')+esc(n)+'</p>').join('')
 home.innerHTML=`<article><small>N° 14 / ${modes[s.mode]}</small><h1>${s.code}</h1>${a}
 <p>${L('Partage ce code dans Le Musée des Regards.','Share this code in The Museum of Eyes.')} Min. ${s.min}</p>
 ${s.host&&s.players.length>=s.min?btn(L('Commencer','Start'),"full();send('start')",'primary'):L('En attente…','Waiting…')}
 ${btn(L('Quitter','Leave'),'leave()')}
 <h3>Top 5 · ${L('serveur actuel','current server')}</h3>${ranks()}</article>`
}
function ranks(){return s.ranks.map(r=>esc(r.names.join(' + '))+' · '+clock(r.seconds)).join('<br>')}
async function send(op,v=''){
 if(busy){if(op!=='poll')setTimeout(()=>send(op,v),120);return}
 busy=true
 try{
 const res=await fetch('/api/regards',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...auth,op,v,look:active==='watch'&&box.open&&!document.hidden}),signal:AbortSignal.timeout(8000)})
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
 if(prev?.bag&&s.strikes>prev.strikes){tone(63,.8);toast(L('Elle vous a trouvés · −25 s','She found you · −25s'))}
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
 localStorage.regards=JSON.stringify(save)
 }
 home.innerHTML=`<article><small>N° 14 · ${clock(s.elapsed)}</small><h1>${win?(s.spy?L('Sabotage réussi','Sabotage successful'):L('La garde est levée','The watch is over')):L('Figés à jamais','Frozen forever')}</h1>
 <h2>${win?'★'.repeat(s.spy?1:s.stars):'—'}</h2>
 ${s.traitor?'Saboteur · '+esc(s.traitor):''}
 <p>${win&&!s.spy?L('La gardienne franchit la porte avec toi. Elle était la première conservatrice. Le musée ne retenait pas les statues prisonnières, mais ceux qui les regardaient.','The guardian walks out beside you. She was the first curator. The museum imprisoned those who watched the statues.'):L('Au matin, le catalogue compte une statue de plus.','At dawn the catalogue lists one more statue.')}</p>
 ${btn(L('Retour','Back'),'leave()','primary')}${win&&!s.spy?`<a style="display:block;color:#ffca87;padding:16px 0" target="_blank" rel="noopener" href="https://breakthecodedz.com/prison.html?utm_medium=referral&utm_source=escape_virtuel&utm_campaign=regards">${clock(s.elapsed)} · ${L('Prochain défi à Draria','Next challenge in Draria')} — La Prison ↗</a>`:''}<h3>Top 5</h3><div id="board">${ranks()}</div></article>`
 recovery.forget()
}
landing()
const has=k=>s.bag.includes(k)
function hud(){
 $('team').textContent=s.mode==='race'?['🟠 A','🔵 B'][s.team]:s.code
 $('progress').textContent=s.progress.map(n=>n+'/10').join(' • ')
 $('role').textContent=L('Mission','Brief')
 $('hint').disabled=s.spy
 $('scan').textContent=L('Veiller','Watch')
 refresh()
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

$('quit').onclick=()=>dialog('N° 14',btn(L('Sauvegarder et quitter · le chrono continue','Save and leave · timer keeps running'),'leave()'))
$('role').onclick=()=>intro()
$('mute').onclick=()=>{sound();muted=!muted;gain.gain.value=muted?0:.32;$('mute').textContent=muted?'×♫':'♫';if(muted)window.speechSynthesis?.cancel()}
$('rotate').textContent=L('↻ Tourne ton téléphone en paysage','↻ Rotate your phone to landscape')
let pulse=0,seq='',lens=0,turns=0,glass='0000'
const steps=['clock','guest','beam','glass','focus','negative','stars','orbit','safe','win'],icons='◆●▲■✦'
const views=L(['Rotonde','Galerie','Chambre noire','Observatoire'],['Rotunda','Gallery','Darkroom','Observatory'])
const names=L(['Horloge','Registre','Rayon solaire','Reflet','Objectif','Négatifs','Constellation','Planétaire','Coffre','Porte bleue'],['Clock','Register','Sunbeam','Reflection','Lens','Negatives','Constellation','Orrery','Safe','Blue door'])
const zones=[[0,7,19,14,60],[0,72,49,26,40],[1,40,10,28,55],[1,6,14,24,60],[2,4,20,28,61],[2,38,14,32,39],[3,5,15,25,62],[3,34,53,30,40],[3,73,19,24,61],[0,36,27,28,45]]
const range=n=>Array.from({length:n},(_,i)=>i),idx=()=>steps.indexOf(s.stage),objective=()=>views[zones[idx()][0]]+' › '+names[idx()]
const row=t=>'<div class="row">'+t+'</div>',out=t=>'<output>'+t+'</output>',grid=(a,n)=>'<div class="marks" style="--n:'+n+'">'+a.join('')+'</div>'
const watchbar=()=>'<div class="gaze"><span class="count"></span>'+btn(L('Veiller','Watch'),'watch()')+'<button class="mirror" onclick="send(\'mirror\')"></button></div>'
function refresh(){
 if(!s?.bag||s.winner!==undefined)return
 let safe=s.guards||s.mirror,txt=s.guards?'◉ × '+s.guards:s.mirror?'◇ '+s.mirror+' s':'◉ '+(45-s.danger)+' s'
 document.querySelectorAll('.count').forEach(el=>{el.textContent=txt;el.classList.toggle('red',!safe&&s.danger>=30)})
 document.querySelectorAll('.mirror').forEach(el=>{el.disabled=!!s.mirror||!s.shards||s.spy||idx()===9;el.textContent=L('Miroir','Mirror')+' ×'+s.shards})
 $('bag').textContent=txt+'　'+s.plates.map((v,j)=>icons[j]+v).join(' ')
 document.documentElement.style.setProperty('--near',s.danger/45)
 if($('silence')){$('silence').textContent=safe?L('Un regard demeure…','Still watched…'):Math.min(s.danger,7)+' / 7 s';$('release').disabled=s.danger<7||!!safe}
 if($('distance'))$('distance').textContent=s.danger===0?L('Elle est au fond de la salle.','She is at the far end.'):L('Elle recule…','She retreats…')
}
function watch(){
 active='watch';dialog(L('Ne cligne pas des yeux','Do not blink'),'<div class="portrait"></div><p id="distance"></p>'+row(btn(L('Revenir','Return'),'box.close()','primary')))
 refresh();send('poll')
}
function intro(){active='';dialog(L('La gardienne','The guardian'),'<p>'+L('Sans surveillance, elle vous atteint en 45 secondes. Chaque rencontre coûte 25 secondes de jeu. Veiller la fait reculer tant que cette vue reste ouverte.','Unwatched, she reaches you in 45 seconds. Each encounter costs 25 seconds. Watch her to drive her back while the view stays open.')+'</p><p>'+L('En équipe, relayez-vous. Un miroir bloque son avancée pendant 25 secondes. Chaque énigme rend un miroir, jusqu’à trois.','Take turns watching. A mirror freezes her for 25 seconds. Each puzzle restores one mirror, up to three.')+'</p>'+out(s.spy?L('Saboteur · retiens les autres','Saboteur · delay the others'):modes[s.mode])+(s.spy?row(btn(L('Panne','Blackout')+' ×'+s.uses,"send('dark')")):'')+row(btn(L('Entrer','Enter'),'box.close()','primary')))}
function draw(){
 if(s.winner!==undefined)return
 const pos=(wall%2?'100%':'0%')+' '+(wall>1?'100%':'0%')
 scene.style.backgroundPosition=pos;$('stage').style.setProperty('--pos',pos)
 scene.innerHTML='<img class="guardian" src="gardienne.png" alt="" style="left:'+ [29,73,75,65][wall]+'%">'+zones.map(([w,x,y,a,b],i)=>w===wall?'<button class="hot '+(i===idx()?'target':has(steps[i])?'done':'')+'" aria-label="'+names[i]+'" style="left:'+x+'%;top:'+y+'%;width:'+a+'%;height:'+b+'%" onclick="inspect(steps['+i+'])"></button>':'').join('')
 $('view').textContent=views[wall]
 $('eyeBar').innerHTML=btn('➜ '+objective(),'go()')+'<button class="mirror" onclick="send(\'mirror\')"></button>'
 hud()
}
function turn(d){wall=(wall+d+4)%4;draw();recovery.remember();tone(140)}
function go(){wall=zones[idx()][0];draw();recovery.remember();inspect(s.stage)}
$('prev').onclick=()=>turn(-1);$('next').onclick=()=>turn(1);$('scan').onclick=watch
function choose(n){
 let i=idx()
 if(i===2)glass=glass.split('').map((v,j)=>j===n?String(1-v):v).join('')
 else if(i===3)seq=seq.includes(String(n))?seq.replace(String(n),''):[...seq+String(n)].sort().join('').slice(0,4)
 else if(i===4)lens=Math.min(10,Math.max(0,lens+n))
 else if(i===6){let a=seq?seq.split(','):[];if(a.length<5&&!a.includes(String(n)))a.push(n);seq=a.join(',')}
 else if(i===7)turns=(turns+n+12)%12
 else if(seq.length<4)seq+=n
 tone(280+n*21);inspect(active)
}
function reveal(){
 const nodes=box.querySelectorAll('.marks button'),stamp=++pulse
 s.sky.forEach((n,i)=>setTimeout(()=>{if(stamp!==pulse)return;nodes[n].classList.add('glow');tone(250+i*100);setTimeout(()=>nodes[n].classList.remove('glow'),550)},800*i))
}
const tips=L(['Soustrais le reflet de 12 h 00. Utilise quatre chiffres, par exemple 0305.','Trouve le numéro de chaque symbole dans la liste du haut, en partant de zéro.','Tourne chaque miroir pour que sa diagonale relie les deux coins éclairés.','Inverse gauche et droite dans chaque rangée.','Cherche la graduation qui rend le texte parfaitement net.','Pars du dernier chiffre. Pour chaque chiffre, calcule 9 moins sa valeur.','Sélectionne les étoiles dans leur ordre d’apparition. Rejoue le signal si besoin.','Les leviers avancent de 3 ou 5 positions. Après douze, le cycle recommence.','Les chiffres des plaques sont affichés avec leurs symboles. Suis la ligne du dessous.','Tout le monde doit quitter la veille. Attends la fin du miroir puis sept secondes sans regard.'],['Subtract the reflection from 12:00. Use four digits, e.g. 0305.','Look up each symbol in the top row. Numbering starts at zero.','Rotate each mirror to join the two lit corners.','Swap left and right in every row.','Find the sharpest setting.','Start with the last digit. Subtract each digit from nine.','Repeat the stars in order. Replay if needed.','The levers advance three or five positions. The cycle wraps after twelve.','Read plate digits in the order below.','Everyone must leave Watch. Wait out the mirror and look away for seven seconds.'])
function inspect(k){
 if(!s.left||s.dark>0||s.winner!==undefined)return
 let i=steps.indexOf(k),same=active===k,top=same?box.scrollTop:0
 if(i!==idx()||wall!==zones[i][0]){active='';return dialog(names[i],row(btn('➜ '+objective(),'go()','primary')))}
 if(!same){seq='';lens=turns=0;glass='0000';pulse++}
 active=k
 let p='',b='',val=seq,ready=seq.length===4
 const list=(a,n)=>grid(a.map((v,j)=>btn(v,'choose('+j+')',i===3&&seq.includes(j)?'primary':'')),n)
 const pad=()=>list(range(10),5)
 if(i===0){p=L('Le cadran est vu dans une glace. Quelle heure indique la vraie horloge ? HHMM','You see the clock in a mirror. What time is it really? HHMM');b=out('◷　'+clock(s.hour*60+s.minute))+pad()}
 if(i===1){p=L('Quatre visiteurs ont signé avec un sceau. Retrouve leurs numéros.','Four visitors signed with seals. Find their numbers.');b=out(s.keys.map((v,j)=>icons[v]+j).join(' '))+out(s.pattern.map(n=>icons[n]).join(' '))+list(range(5),5)}
 if(i===2){p=L('Pivote les quatre miroirs pour relier les coins dorés de chaque cadre.','Turn the four mirrors to join the golden corners in each frame.');b=grid([...s.path].map((v,j)=>btn('<span class="diagonal d'+v+'">'+(glass[j]==='1'?'╲':'╱')+'</span>','choose('+j+')')),2);val=glass;ready=true}
 if(i===3){p=L('Reproduis le motif comme dans un miroir vertical.','Recreate the pattern as seen in a vertical mirror.');b=grid(range(9).map(n=>'<b>'+(s.dots.includes(n)?'◆':'·')+'</b>'),3)+list(range(9).map(n=>seq.includes(String(n))?'◆':'·'),3)}
 if(i===4){p=L('Règle la mise au point pour révéler le mot caché.','Focus the lens to reveal the hidden word.');b='<div class="lens"><strong style="filter:blur('+Math.abs(s.focus-lens)*2+'px)">'+L('OUBLI','OBLIVION')+'</strong></div>'+row(btn('−','choose(-1)')+out(lens)+btn('+','choose(1)'));val=lens;ready=true}
 if(i===5){p=L('Retourne la bande de droite à gauche puis transforme le négatif en positif. Chaque paire doit donner 9.','Reverse the strip, then develop the negative. Each pair must add to nine.');b=out(s.strip.join('　'))+pad()}
 if(i===6){p=L('Observe la trajectoire de cinq étoiles, puis retrace-la.','Watch five stars light up and trace their path.');let a=seq?seq.split(','):[];b=row(btn('▶ '+L('Observer','Observe'),'reveal()'))+list(range(16).map(n=>a.includes(String(n))?a.indexOf(String(n))+1:'✧'),4);ready=a.length===5}
 if(i===7){p=L('Aligne la lune sur la graduation indiquée. Le planétaire compte douze positions.','Move the moon to the target mark. The orrery has twelve positions.');b=out('☾ '+(turns||12)+'　→　'+s.orbit)+'<div class="orbit" style="--angle:'+turns*30+'deg"></div>'+row(btn('+3','choose(3)')+btn('+5','choose(5)'));val=turns;ready=true}
 if(i===8){p=L('Recompose le code avec les quatre plaques.','Reconstruct the code with the four plates.');b=out(s.plates.map((v,j)=>icons[j]+v).join(' '))+out(s.order.map(n=>icons[n]).join(' '))+pad()}
 if(i===9){p=L('Au dos de la consigne, une seconde écriture. « La porte ne peut s’ouvrir que si personne ne me regarde pendant sept secondes. »','Another hand wrote on the back of the note. “The door can only open if nobody watches me for seven seconds.”');b='<output id="silence"></output><div class="row"><button id="release" class="primary" onclick="send(\'win\',\'open\')">'+L('Ouvrir','Open')+'</button></div>'}
 if([0,1,5,8].includes(i))b+=out(seq.padEnd(4,'·'))
 if(i!==9)b+=row(btn('↺',"active='';inspect('"+k+"')")+(ready?btn(L('Valider','Confirm'),"send('"+k+"','"+val+"')",'primary'):''))
 if(!s.spy)b+=s.hints.includes(k)?'<p class="tip">'+tips[i]+'</p>':btn(L('Indice −60 s','Hint −60s'),"send('hint')",'tip')
 dialog(names[i],watchbar()+'<p>'+p+'</p>'+b);box.scrollTop=top;refresh()
}
