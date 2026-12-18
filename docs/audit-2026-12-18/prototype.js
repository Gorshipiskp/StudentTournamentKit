const $=s=>document.querySelector(s), root=$('#root')
const logo=(n=0)=>`<svg aria-hidden="true" class="mark m${n}" viewBox="0 0 64 54" fill="currentColor"><path d="${[
'M2 44L23 7H36L15 44ZM21 44L42 7H55L34 44ZM40 44L56 16L63 28L53 44Z',
'M1 48L24 7L31 20L16 48ZM22 48L43 9L63 48H49L43 34L36 48Z',
'M0 8L62 8L49 22H30L42 28L23 48L27 32ZM5 27L20 34L16 46Z',
'M32 1L58 27L32 53L6 27ZM20 27L32 39L44 27L32 15Z',
'M4 8H22L32 28L42 8H60L37 48H27Z'][n]}" fill-rule="evenodd"/></svg>`
const names=['','NORTH','FLARE','PRISM','VECTOR'], left=['nix','art1k','karo','pace','mist'], right=['zeta','koda','ray','firefly','ion']
const pages={air:'Эфир',desk:'Режиссёр',cup:'Турнир',judge:'Судья',watch:'Комментатор',launch:'Запуск'}
const scenes=['Игра','Ожидание','Составы','Дуэль','Выбор карт','Пауза','Победа']
const btn=(a,t,c='')=>`<button class="${c}" data-act="${a}">${t}</button>`
const tag=(text,color='')=>`<span class="tag ${color}"><i></i>${text}</span>`
const team=n=>`<span class="team">${logo(n)}${names[n]}</span>`
const word=`<b class="brand">${logo()}STK</b>`
const title=(a,b,c='')=>`<div class="title"><div><small>${a}</small><h1>${b}</h1></div><div>${c}</div></div>`
const sceneButtons=(action,active)=>scenes.map((s,i)=>btn(action+i,s,i===active?'on':'')).join('')
const wave=()=>`<svg class="wave" viewBox="0 0 1200 670" preserveAspectRatio="none">${Array.from({length:42},(_,i)=>`<path d="M -90 ${440+i*10} Q 290 ${670-i*19} 580 ${380+i*4} T 1320 ${-340+i*17}" fill="none" stroke="currentColor" stroke-width="1.7"/>`).join('')}</svg>`
let phase=0
function state(){return read()==='air'?phase:0}
function moments(){
return `<div class="moments">${['Раунд','Закупка','Бомба','MVP'].map((t,n)=>btn('f'+n,t,n===phase?'on':'')).join('')}</div>`
}
function eventCard(){
return state()===1?'<div class="buyNote">ЗАКУПКА   /   РАУНД 19</div>':
 state()===2?'<div class="bomb"><b>А</b>БОМБА УСТАНОВЛЕНА<span>0:26</span><u></u></div>':
 state()===3?`<div class="medal">${logo(1)}<div><small>MVP   /   РАУНД 19</small><strong>art1k</strong></div><div>3 УБИЙСТВА<br>1 В ГОЛОВУ</div></div>`:''
}
let loser=1,scene=0,live=0,preview=5,cup=0,review=0,offline=false,thin=false,push=false,muted=true,launch=true,done=false,roster=0,health=false,choice=0
// Общие данные экранов «Составы», «Игра» и «Дуэль».
const roles=['Капитан','Снайпер','Стрелок','Стрелок','Поддержка']
const squads=[
  {side:'CT', nicks:left, hp:[100,74,26,0,0], cash:[650,1300,450,2500,900], guns:['M4A1-S','AWP','M4A1-S','MP9','FAMAS']},
  {side:'T', nicks:right, hp:[89,100,100,58,0], cash:[1150,400,250,850,1950], guns:['AK-47','AWP','AK-47','AK-47','MAC-10']}
]
// Боковые профили для компактного табло. Ствол направлен к центру кадра.
const weapons={
  'M4A1-S':'M2 9H11L18 11H25V8H30V4H46L49 8H74L78 11H82L85 5H87V11H94V9H119V16H94V14H80V17H55L58 28L48 30L45 20H39L36 18L32 29L25 27L29 17H20L5 24H2ZM33 8H43V6H33ZM37 16L40 19H44V16Z',
  'AWP':'M1 12H8V9H21L25 12H34V9H38V7H32V2H42L48 4H59L65 1H76V9H65L60 7H56V10H82V12H110V10H119V16H109V15H83V18H75L84 26H80L71 18H58V25H47V19H40L35 23H29L25 29H18L21 18L4 25H1ZM26 16L27 20H33L37 16Z',
  'AK-47':'M1 15L22 10H29L34 7H58V5H63V8H81L86 11H103L107 3H110V11H119V15H83L80 18H59L55 16Q57 23 67 26L63 32Q49 29 46 17H42L41 21H34L29 29L22 27L28 17H22L3 25ZM33 16L35 19H40V16Z',
  'MP9':'M20 9H41V6H48V3H60V6H67V9H85V12H98V16H84V20H78V26H72L67 18H60V21H55L54 31H45L46 18H41V13H25V24H20ZM55 16V19H59V16Z',
  'FAMAS':'M7 10H29L34 4H71L78 10H87V12H110V16H84V19H61L56 24H49L47 30H40L42 20H30L26 29H19L21 20H10V25H6ZM37 7L34 10H72L69 7ZM49 19V22H55L57 19Z',
  'MAC-10':'M25 10H46V6H51V9H75V6H78V11H90V15H79V20H66V23H60L58 31H48L50 20H46V14H29V24H25ZM60 18V21H64V18Z'
}
function weapon(name){
  return `<svg class="gun" role="img" aria-label="${name}" viewBox="0 0 120 33"><title>${name}</title><path fill="currentColor" fill-rule="evenodd" d="${weapons[name]}"/></svg>`
}
function hud(n){
  const buy=state()===1
  const {side,nicks,hp,cash,guns}=squads[n-1]
  const count=buy?5:hp.filter(Boolean).length
  const rows=nicks.map((nick,i)=>{
    const health=buy?100:hp[i]
    const balance=buy?`<span class="cash">$${cash[i]}</span>`:''
    return `<div class="pl ${health?'':'out'}">
      <b>${health||'×'}</b><div class="identity"><strong>${nick}</strong>${balance}</div>
      ${health?weapon(guns[i]):''}<u style="width:${health}%"></u>
    </div>`
  }).join('')
  return `<div class="hud h${n} ${buy?'buy':''}"><div class="hudTop"><b>${count} В ИГРЕ</b>${side}</div>${rows}</div>`
}
function lineups(){
  return `<div class="lineups">${squads.map(({nicks},i)=>`
    <section>${team(i+1)}${nicks.map((nick,j)=>`
      <div class="member"><span>0${j+1}</span><strong>${nick}</strong><em>${roles[j]}</em></div>`).join('')}
    </section>`).join('')}</div>`
}
const pool=['Inferno','Dust II','Ancient','Mirage','Nuke','Anubis','Train','Overpass']
function mapPool(){
  return `<h2>NORTH <em>БАНИТ КАРТЫ</em></h2><div class="maps">${pool.map((name,i)=>`
    <div class="mapCard ${i<2?'banned':''}" style="--column:${i%4};--row:${Math.floor(i/4)}">
      <div class="mapArt"><span>0${i+1}</span><strong>${name}</strong></div>
      <div class="mapStatus">${i<2?'×  БАН':'ДОСТУПНА'}</div>
    </div>`).join('')}</div>`
}
function board(duel=false){
return `<div class="board"><div>${logo(1)}${duel?left[0]:'NORTH'}<small>CT</small></div><b>${duel?2:state()===3?11:10}</b><section>${duel?'ДУЭЛЬ 01':'РАУНД 19'}<strong>${duel?'4 / 7':'MIRAGE'}</strong></section><b>${duel?1:8}</b><div><small>T</small>${duel?right[0]:'FLARE'}${logo(2)}</div></div>`
}
function frame(i,plain=false){
const play=i===0||i===3,caption=['','ДО НАЧАЛА','СТАРТОВЫЕ ПЯТЁРКИ','','ВЫБОР КАРТ','ТЕХНИЧЕСКАЯ ПАУЗА','ПОБЕДИТЕЛЬ МАТЧА'][i]
return `<div class="frame"><div class="cast ${play?'play':'studio s'+i} ${plain?'plain':''}">
${play?`${board(i===3)}<div class="corner"><b>WINTER OPEN</b>01  /  ПОЛУФИНАЛ</div>${i===0?eventCard()+(state()===3?'':hud(1)+hud(2)):`<div class="duel">${team(1)}<b>ДАЛЕЕ  /  БАН КАРТ</b>${team(2)}</div>`}<div class="xhair">+</div>`:`
${wave()}<div class="stamp">${word}  /  WINTER OPEN</div><div class="stage">ПОЛУФИНАЛ   01  /  BO1</div>
<div class="show"><small>${caption}</small>
${i===1?`<div class="vs">${team(1)}<em>VS</em>${team(2)}</div><h2>04:28</h2>`:
i===2?lineups():
i===4?mapPool():
i===5?`<h2>ИГРА НА ПАУЗЕ</h2><div class="result">${team(1)}<b>10 : 8</b>${team(2)}</div><p>Судья проверяет игровой эпизод</p>`:
`<div class="champ">${logo(1)}NORTH</div><div class="result">MIRAGE  <b>13 : 9</b>  FLARE</div>`}
</div><div class="base">${i===6?'ДАЛЕЕ   /   ПОЛУФИНАЛ 02':'CS2    /    WINTER OPEN    +    2026'}</div>`}
<div class="water">${word}</div></div></div>`
}
function air(){
return `<div class="air"><div class="bar"><div class="tabs">${sceneButtons('s',scene)}</div><div class="controls">${[0,3].includes(scene)?btn('bg',thin?'С фоном':'Без фона'):''}${btn('full','⛶  Во весь экран')}</div></div>${frame(scene,thin)}<div class="under">${scene===0?moments():''}<small class="${scene===0?'noshow':''}">${String(scene+1).padStart(2,'0')} / 07   +   1920 × 1080</small><span>${['Фон и события смоделированы.','Обратный отсчёт задаёт режиссёр.','Стартовые пятёрки · ники и роли игроков.','Отдельный формат репетиции.','Иллюстрации карт для дуэльного формата.','Сцена паузы не отправляет команду игре.','Итог появляется после подтверждения судьёй.'][scene]}</span><div>${btn('prev','←')}${btn('next','→')}</div></div></div>`
}
function director(){
return title('WINTER OPEN   /   ПОЛУФИНАЛ 01','Пульт режиссёра',btn('fault',offline?'Вернуть связь':'Имитировать сбой')+btn('check',health?'Скрыть проверку':'Проверить эфир','soft'))+
`<div class="strip">${tag(offline?'Сервер недоступен':'CS2 · 2 с',offline?'bad':'')}${tag('OBS · на связи')}${tag('Табло · 1 с')}${tag('Комментаторы · 2')}${tag('Задержка · цель 90 с','warn')}</div>${health?`<div class="notice">Проверьте картинку и обе дорожки звука на втором устройстве. Сравните время события в игре и на публичном канале. Цель не измеряется автоматически.</div>`:''}
<div class="two"><section><div class="label">${tag('В программе OBS','red')}<b>${scenes[live]}</b></div>${frame(live)}</section><section><div class="label">${tag('Предпросмотр','lime')}<b>${scenes[preview]}</b></div>${frame(preview)}</section></div>
<div class="bar switch"><div class="tabs">${sceneButtons('p',preview)}</div>${btn('cut',push?'Ожидаем OBS…':live===preview?'В программе':'Вывести в эфир →','accent')}</div>
<div class="two"><article><small>УПРАВЛЕНИЕ ИГРОЙ</small><h3>${offline?'Нет свежих данных':review===2?'Игра остановлена':review===1?'Судья запросил проверку':'Раунд 19  ·  Mirage'}</h3>${offline?'Сверьте счёт с сервером перед продолжением.':review===2?'Решение за судьёй. Сцена эфира меняется отдельно.':review===1?'Пауза ожидается в закупке.':'Матч идёт. Переход на другую сцену не остановит CS2.'}  ${btn('rolejudge','К судье ↗','soft')}</article><article><small>ЖУРНАЛ</small><p>18:42:05    ${offline?'Пропал сигнал CS2':push?'Смена сцены отправлена':'OBS подтвердил сцену «'+scenes[live]+'»'}</p><p>18:41:52    NORTH забрали раунд 18</p></article></div>`
}
const match=(n,m,meta,cls='')=>`<article class="match ${cls}"><small>${meta}</small>${n?team(n):'Победитель ПФ 1'}${m?team(m):'Победитель ПФ 2'}</article>`
function admin(){
return title('ОРГАНИЗАТОР   /   CS2   /   5 × 5','Winter Open',btn('roledesk','Открыть пульт ↗','ink'))+
`<div class="bar"><div class="tabs">${['Обзор','Сетка','Участники','Проверки'].map((v,i)=>btn('c'+i,v,cup===i?'on':'')).join('')}</div><small>4 КОМАНДЫ   /   3 МАТЧА</small></div>`+
[cup===0?`<div class="adminrow"><section class="feature">${wave()}<small>●   ИДЁТ МАТЧ   /   ПОЛУФИНАЛ 01</small><div class="face">${team(1)}<b>10:8</b>${team(2)}</div><div>Mirage  ·  Раунд 19  ·  BO1</div></section><article class="next"><small>СЛЕДУЮЩИЙ   /   19:30 МСК</small>${team(3)}${team(4)}<div>${done?'Составы подтверждены':'Осталось подтвердить 1 игрока'}</div>${btn('c2','Проверить составы →','soft')}</article></div>
<h3>Ход турнира</h3><div class="rows">${[['18:00','Полуфинал 01','NORTH  /  FLARE','В игре','roledesk'],['19:30','Полуфинал 02','PRISM  /  VECTOR',done?'Готов':'Сверить состав','c2'],['21:00','Финал','Победители полуфиналов','Ждём результаты','c1']].map(([t,s,v,f,a],i)=>`<button data-act="${a}"><b>${t}</b><span>${s}</span><strong>${v}</strong>${tag(f,i===2?'gray':i===1&&!done?'warn':'')}<b>↗</b></button>`).join('')}</div>`:'',
`<div class="tree"><div>${match(1,2,'18:00  ·  В ИГРЕ  ·  10 : 8','active')+match(3,4,'19:30  ·  ПОЛУФИНАЛ 02')}</div><div class="br"></div><div class="br2"></div>${match(0,0,'21:00  ·  ФИНАЛ')}</div><div class="notice">В финал перейдут победители после подтверждения результатов обоих матчей.</div>`,
`<div class="roster">${[1,2,3,4].map((n)=>btn('r'+n,team(n),roster===n?'on':'')).join('')}</div><h3>${names[roster||4]}  /  Заявка</h3><div class="rows">${[[],left,right,['foil','aqua','optic','prism','soul'],['rush','sage','kean','dune','sky']][roster||4].map((p,i)=>`<button data-act="${i===4&&(roster||4)===4?'confirm':'c3'}"><b>0${i+1}</b><strong>${p}</strong><span>${i===0?'Капитан':'Игрок'}</span>${i===4&&(roster||4)===4&&!done?tag('Сверить SteamID','warn'):tag('Подтверждён')}<b>↗</b></button>`).join('')}</div>${choice?`<div class="notice">Капитан VECTOR подтвердил SteamID игрока sky? ${btn('yes','Да, подтвердить','ink')} ${btn('cancel','Отмена')}</div>`:''}`,
`<h3>Перед вторым полуфиналом</h3>${[['Составы',done?'10 из 10':'9 из 10 · сверить sky','c2'],['Игровой сервер','Занят первым матчем','roledesk'],['Доступ судьи','Подключён к первому матчу','rolejudge'],['Программа OBS','Проверьте наружный сигнал','roledesk'],['Запись карты','Ожидается после старта','rolelaunch']].map(([a,b,c])=>`<div class="checkrow"><strong>${a}</strong><span>${b}</span>${btn(c,'Открыть ↗')}</div>`).join('')}`][cup]
}
function judge(){
return `<div class="judge"><article class="phone"><div class="bar">${word} <small>СУДЬЯ   /  ПФ 01</small></div><div class="mobileScore"><div>${team(1)}<b>10</b></div><div>${team(2)}<b>8</b></div></div><div>Mirage  /  Раунд 19</div><hr>
${tag(offline?'Сигнал потерян':['Матч идёт','Запрос отправлен','Пауза подтверждена','Решение принято','Техническое поражение','Подтвердите решение'][review],offline?'bad':[1,2,5].includes(review)?'warn':'')}
<h3>${offline?'Ждём связи с CS2':['Нужна проверка?','Ждём паузы','Игра на паузе','Матч продолжен','Победитель '+names[3-loser],'Поражение '+names[choice]][review]}</h3>
<p>${offline?'Последний известный счёт выше. Решение недоступно до сверки.':['Сервер получит запрос на паузу в начале следующего раунда.','Проверьте, что пауза наступила, прежде чем разбирать эпизод.','Выберите исход проверки. Для техпоражения укажите проигравших.','Обе команды могут продолжать.','Решение записано в протокол.','Подтверждение завершит матч и зафиксирует решение в протоколе.'][review]}</p>
<div class="cta">${offline?btn('fault','Повторить подключение','accent'):[btn('j1','Запросить проверку','accent'),btn('j0','Отменить запрос','soft'),btn('j3','Продолжить игру','accent')+btn('loss1','Техпоражение NORTH','danger')+btn('loss2','Техпоражение FLARE','danger'),btn('j0','Вернуться к игре','soft'),btn('j0','Сбросить пример','soft'),btn('j4','Подтвердить поражение','danger')+btn('j2','Назад','soft')][review]}</div></article>
<aside><small>МОБИЛЬНАЯ ПАНЕЛЬ   /   ДЕМО</small><h1>Решение судьи</h1><p>Запросите проверку, затем смоделируйте ответ игрового сервера. Выберите исход на телефоне.</p>${review===1&&!offline?btn('j2','Сервер подтвердил паузу','accent'):''} ${btn('fault',offline?'Вернуть связь':'Имитировать обрыв','soft')}<p>${btn('roledesk','К режиссёру ↗')}</p></aside></div>`
}
function watch(){
return title('КОММЕНТАТОР  /  КАНАЛ 01','NORTH  ×  FLARE',tag('Приём · WHEP'))+
`<div class="watch"><div>${frame(live)}<div class="bar">${btn('sound',muted?'▷  Включить звук':'Ⅱ  Выключить звук','soft')}<small>ДЕМО БЕЗ АУДИО</small>${btn('full','⛶ Развернуть')}</div></div><article><small>В СТУДИИ</small><h3>Матч 01</h3><p>Полуфинал  /  BO1</p><hr>${tag(offline?'Нет данных CS2':review===2?'Техническая пауза':'Раунд 19',offline?'bad':'')}<h3>${scenes[live]}</h3><p>Сцена программы OBS</p><hr><b>Для комментаторов</b><p>В этом окне сигнал приходит раньше публичного эфира. Говорите по картинке.</p>${btn('roledesk','Пульт демо ↗','soft')}</article></div>`
}
function launcher(){return title('DEV DESK   /   ЛОКАЛЬНАЯ РЕПЕТИЦИЯ','Запуск',btn('start',launch?'Остановить стенд':'Запустить стенд',launch?'soft':'accent'))+
`<div class="notice">Тестовый матч   /   CS2 эмулируется. Публикация выключена.</div>${['Платформа','Табло','Организатор','Судья','Видеосервер','Игровой сервер'].map((a,i)=>`<div class="checkrow"><strong>${a}</strong>${tag(launch?i===5?'Эмулятор':'Работает':'Остановлен',!launch?'gray':i===5?'warn':'')}${btn('role'+['desk','air','cup','judge','watch','desk'][i],'Демо ↗')}</div>`).join('')}`}
function read(){return Object.hasOwn(pages,location.hash.slice(1))?location.hash.slice(1):'air'}
function render(){
let page=read()
document.body.className=page==='cup'?'light':''
$('#logo').innerHTML=word
$('#nav').innerHTML=Object.entries(pages).map(([id,t])=>btn('role'+id,t,page===id?'on':'')).join('')
root.className=page
root.innerHTML=({air,desk:director,cup:admin,judge,watch,launch:launcher}[page])()
}
window.onhashchange=()=>{if(review!==4)choice=0;if(review===5)review=2;render();scrollTo(0,0)}
document.onclick=e=>{
const a=e.target.closest('button')?.dataset.act;if(!a)return
if(a.startsWith('role')){location.hash=a.slice(4);return}
if(/^[spcrj][0-9]$/.test(a)){
const n=Number(a.slice(1))
if(a[0]==='s')scene=n
if(a[0]==='p'&&!push)preview=n
if(a[0]==='c'){cup=n;choice=0}
if(a[0]==='r'){roster=n;choice=0}
if(a[0]==='j')review=n
}
if(a==='prev'||a==='next')scene=(scene+(a==='prev'?6:1))%7
if(a==='bg')thin=!thin
if(/^f[0-3]$/.test(a))phase=Number(a.slice(1))
if(a==='sound')muted=!muted
if(a==='check')health=!health
if(a==='fault')offline=!offline
if(a==='start')launch=!launch
if(a==='confirm')choice=!done
if(a==='yes'){done=true;choice=0}
if(a==='cancel')choice=0
if(a.startsWith('loss')){choice=loser=Number(a.slice(-1));review=5}
if(a==='full'){root.querySelector('.frame').requestFullscreen();return}
if(a==='cut'&&!push&&live!==preview){push=true;setTimeout(()=>{[live,preview]=[preview,live];push=false;render()},750)}
render()
}
$('#reset').onclick=()=>location.reload()
document.onkeydown=e=>{if(read()==='air'&&['ArrowRight','ArrowLeft'].includes(e.key)&&!document.fullscreenElement){scene=(scene+(e.key==='ArrowRight'?1:6))%7;render()}}
render()
