/* המלך · HaMelech – functions 7–25 (built 16.12.2026)
   Uses globals from index.html: CARDS, byId, B, esc, img, store, showTab, G, GX, gStep, GAMES, open, render, hmPrompt, Deck */
(function(){
const $=s=>document.querySelector(s);
const J=(k,d)=>{try{return JSON.parse(store(k)||'null')??d}catch(e){return d}};
const SJ=(k,v)=>store(k,JSON.stringify(v));
const today=()=>{const d=new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')};
const nowT=()=>{const d=new Date();return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')};
const dShow=s=>s?s.split('-').reverse().join('.'):'';
const ERAN=B('אם עולה משהו קשה: ער"ן 1201.','If something difficult comes up in Israel: ERAN 1201.');
const BOOK='https://bookpod.co.il/book/%D7%94%D7%9E%D7%9C%D7%9A-27438';
const APP='https://r0542829332-code.github.io/omdim-social/hamelech/';
const prof=()=>store('hm_prof')||'';
const profName=()=>{const p=J('hm_profiles',[]).find(x=>x.id===prof());return p?p.n:''};

/* ---------- styles ---------- */
const css=`
.xp h3{font-family:'Frank Ruhl Libre',serif;color:var(--navy);margin:16px 0 6px;font-size:1.25rem}
.xp .row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:8px 0}
.xp .btn .en,.xp button .en{display:inline;color:inherit;font-size:.85em;opacity:.9}
body.lang-both .xp .btn .en::before,body.lang-both .gplay .btn .en::before,body.lang-both .xbtn .en::before{content:" · "}
.xp textarea,.xp input[type=text],.xp select,.gplay textarea,.gplay input[type=text]{width:100%;font:inherit;padding:9px 11px;border:1px solid #d9d2c1;border-radius:10px;background:#fff}
.xp textarea,.gplay textarea{min-height:110px}
.xcard{background:#fff;border:1px solid #e7dfcc;border-radius:14px;padding:12px 14px;margin:10px 0}
.xcard.daily{display:grid;grid-template-columns:120px 1fr;gap:14px;align-items:start}
.xcard.daily img{width:100%;border-radius:10px;border:1px solid #e7dfcc;background:#fff}
@media(max-width:520px){.xcard.daily{grid-template-columns:90px 1fr}}
.xlist{list-style:none;padding:0;margin:0;display:grid;gap:8px}
.xlist li{background:#fff;border:1px solid #e7dfcc;border-radius:12px;padding:9px 12px}
.xlist .meta{font-size:.8rem;color:var(--muted)}
.xs{font-size:.85rem;color:var(--muted)}
.rng{display:grid;grid-template-columns:auto 1fr auto;gap:8px;align-items:center}
.rng input{width:100%;accent-color:var(--navy)}
.rng output{font-weight:700;min-width:2ch;text-align:center;font-size:1.2rem;color:var(--navy)}
table.xt{width:100%;border-collapse:collapse;font-size:.88rem;background:#fff}
table.xt th,table.xt td{border:1px solid #e7dfcc;padding:5px 6px;text-align:center}
table.xt th .en{display:block;font-weight:400}
.chips{display:flex;flex-wrap:wrap;gap:6px}
.chips button{font:inherit;font-size:.85rem;border:1px solid #d9d2c1;background:#fff;border-radius:16px;padding:5px 11px;cursor:pointer;color:var(--ink)}
.chips button[aria-pressed=true]{background:var(--navy);color:#fff;border-color:var(--navy)}
.groups{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px;margin:10px 0}
.grp{background:var(--paper);border:2px dashed #d9cfb6;border-radius:12px;padding:8px;min-height:70px}
.grp .gh{font-weight:700;font-size:.85rem;margin-bottom:4px}
.mini{display:flex;flex-wrap:wrap;gap:4px}
.mini img{width:38px;aspect-ratio:5/7;object-fit:contain;background:#fff;border:1px solid #e7dfcc;border-radius:4px}
.big1{max-width:210px;margin:0 auto 10px}
.big1 img{width:100%;border-radius:12px;border:1px solid #e7dfcc;background:#fff;display:block}
.score{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}
.score span{background:var(--gold2);border-radius:14px;padding:4px 12px;font-weight:700}
.pl{display:grid;gap:6px;margin:8px 0}
.study{border-inline-start:5px solid var(--mem)}
.study .ref{font-size:.8rem;color:var(--muted);direction:ltr;text-align:left}
.case{border-inline-start:5px solid var(--lev)}
.code{font-family:monospace;font-size:2rem;letter-spacing:.15em;text-align:center;background:var(--gold2);border-radius:12px;padding:8px;direction:ltr}
#sessBar{position:sticky;top:0;z-index:20;background:var(--navy);color:#fff;padding:8px 12px;display:none;gap:8px;align-items:center;justify-content:space-between;flex-wrap:wrap}
#sessBar .en{color:#dfe3f3;display:inline}
body.session #sessBar{display:flex}
body.session{font-size:1.18rem}
body.session .legend,body.session .box{display:none}
body.big{font-size:1.2rem}
body.contrast{--paper:#fff;--soft:#e6e6e6;--muted:#222;--ink:#000;--navy:#000044}
body.contrast .en{color:#222}
body.contrast .card,body.contrast .xcard,body.contrast .gitem{border:2px solid #000}
:focus-visible{outline:3px solid var(--gold);outline-offset:2px}
.tabs{flex-wrap:nowrap!important;overflow-x:auto;scrollbar-width:thin}.tabs button{white-space:nowrap;flex:none}
@media(max-width:520px){.gtable{grid-template-columns:repeat(2,minmax(0,1fr))}}
.say{border:1px solid #d9d2c1;background:#fff;border-radius:16px;padding:3px 10px;font:inherit;font-size:.8rem;cursor:pointer}
@media print{header,.tabs,#stopBtn,footer,.legend,.box,.noprint,#oa-apps,#sessBar{display:none!important}.panel{display:block!important}.panel:not(#session){display:none!important}}
`;
const st=document.createElement('style');st.textContent=css;document.head.appendChild(st);

/* ---------- new tabs ---------- */
const TABS=[
 ['today','קלף היום','Card of the Day'],
 ['session','מפגש ומעקב','Session & Tracker'],
 ['journal','יומן','Journal'],
 ['topics','נושאים','Topics'],
 ['research','מחקר','Research'],
 ['guide','מדריך','Guide'],
 ['settings','הגדרות','Settings']
];
const tl=$('.tabs');const safetyTab=$('#tab-safety');
TABS.forEach(t=>{const b=document.createElement('button');b.setAttribute('role','tab');b.id='tab-'+t[0];b.setAttribute('aria-controls',t[0]);b.setAttribute('aria-selected','false');b.innerHTML=B(t[1],t[2]);tl.insertBefore(b,safetyTab);b.onclick=()=>{showTab(t[0]);if(PANELS[t[0]])PANELS[t[0]]()};
 const s=document.createElement('section');s.id=t[0];s.className='panel xp';s.setAttribute('role','tabpanel');s.setAttribute('aria-labelledby','tab-'+t[0]);s.hidden=true;$('main').insertBefore(s,$('#library'))});
const PANELS={};

/* ---------- session bar (function 8) ---------- */
const bar=document.createElement('div');bar.id='sessBar';bar.innerHTML=`<span>${B('מצב מפגש','Session mode')} <b id="sbName"></b></span><span><button class="btn" id="sbEnd" style="background:var(--gold);color:var(--ink)">${B('סיום מפגש','End session')}</button></span>`;
document.body.insertBefore(bar,document.body.firstChild);

/* ===== 7 · Card of the Day / game 18 ===== */
function dailyId(){const t=today();let h=0;for(const ch of t)h=(h*31+ch.charCodeAt(0))%100003;return CARDS.length?CARDS[h%CARDS.length].id:1}
const DQ=[['k','איזו עשייה קטנה הקלף מזמין היום?','What small action does the card invite today?'],['m','איזו מחשבה הקלף מעורר?','Which thought does the card bring up?'],['l','מה אני מרגיש מול הקלף?','What do I feel facing this card?'],['s','מה הרוח של הקלף אומרת לי היום?','What does the spirit of the card tell me today?']];
function dailyHtml(){const id=dailyId(),c=byId(id);if(!c)return '';const q=DQ[(new Date().getDate())%4];
 const saved=J('hm_journal',[]).find(e=>e.daily===today()&&e.p===prof());
 return `<div class="xcard daily"><img src="${img(id)}" alt="${esc(c.he.t)}"><div><div class="xs">${B('קלף היום · '+dShow(today()),'Card of the day · '+today())}</div><h3 style="margin-top:2px">${B(esc(c.he.t),esc(c.en.t))}</h3><p>${B(esc(c.he.s),esc(c.en.s))}</p><p><b>${B(q[1],q[2])}</b></p><p class="xs">${B('מה כתוב בקלף: '+esc(c.he[q[0]]),'The card says: '+esc(c.en[q[0]]))}</p></div></div>
 <label for="dTxt"><b>${B('המילים שלי להיום (נשמר ביומן):','My words for today (saved in the journal):')}</b></label><textarea id="dTxt">${saved?esc(saved.txt):''}</textarea>
 <div class="row"><button class="btn" id="dSave">${B('שמירה ביומן','Save to journal')}</button><button class="btn alt" style="background:var(--soft);color:var(--ink)" data-say="${id}">${B('הקראה','Read aloud')}</button><span class="xs" id="dOk"></span></div>
 <p class="xs">${B('אותו קלף מופיע כל היום, ומחר מגיע קלף חדש. ','The same card shows all day, and tomorrow brings a new one. ')}${ERAN}</p>`}
function dailyBind(root){const b=root.querySelector('#dSave');if(!b)return;b.onclick=()=>{const txt=root.querySelector('#dTxt').value.trim();const j=J('hm_journal',[]).filter(e=>!(e.daily===today()&&e.p===prof()));if(txt)j.unshift({d:today(),t:nowT(),g:18,c:[dailyId()],txt,p:prof(),daily:today()});SJ('hm_journal',j);root.querySelector('#dOk').innerHTML=B('✓ נשמר','✓ Saved')}}
PANELS.today=()=>{const el=$('#today');el.innerHTML=`<h3>${B('קלף היום','Card of the Day')}</h3>`+dailyHtml();dailyBind(el)};
GX.daily=()=>{setTimeout(()=>dailyBind($('#gPlay')));return dailyHtml()};

/* ===== players / pass-and-play (function 16) ===== */
GX.players=st=>{G.players=G.players||[];const n=G.players.filter(x=>x.trim()).length;G.block=n<st.min;
 const rows=[...G.players,''].slice(0,st.max);
 return `<div class="gsay">${B(esc(st.he),esc(st.en))}</div><div class="pl">${rows.map((v,i)=>`<input type="text" data-pl="${i}" value="${esc(v)}" placeholder="${B('שם','Name').replace(/<[^>]+>/g,' ').trim()} ${i+1}" aria-label="שם משתתף ${i+1} · Player ${i+1}">`).join('')}</div><p class="xs">${B('מעבירים את המכשיר מיד ליד. כל אחד בתורו.','Pass the device from hand to hand. Each one in turn.')}</p>`};
document.addEventListener('input',e=>{const t=e.target;if(t.dataset&&t.dataset.pl!=null){const i=+t.dataset.pl;G.players[i]=t.value;const clean=()=>{G.players=G.players.filter((x,k)=>x.trim()||k===i)};
  const st=G.v.steps[G.i],n=G.players.filter(x=>x.trim()).length,nb=document.querySelector('[data-gnav=next]');if(nb)nb.disabled=n<st.min;
  if(i===G.players.length-1&&t.value.trim()&&G.players.length<st.max){const inp=document.createElement('input');inp.type='text';inp.dataset.pl=G.players.length;inp.placeholder=t.placeholder.replace(/\d+$/,G.players.length+1);t.parentNode.appendChild(inp);G.players.push('')}
 }
 if(t.dataset&&t.dataset.wk){G.notes[t.dataset.wk]=t.value}
});
/* names cleanup before leaving the players step */
document.addEventListener('click',e=>{const n=e.target.closest('[data-gnav=next]');if(n&&G.v&&G.v.steps[G.i]&&G.v.steps[G.i].type==='players'){G.players=G.players.map(x=>x.trim()).filter(Boolean)}},true);

/* ===== write step (journal / letter) ===== */
GX.write=st=>`<div class="gsay">${B(esc(st.he),esc(st.en))}</div>${G.deck.table.length?`<div class="mini" style="margin-bottom:8px">${G.deck.table.map(o=>`<img src="${img(o.id)}" alt="${esc(byId(o.id).he.t)}">`).join('')}</div>`:''}${st.small?`<input type="text" data-wk="${st.key}" value="${esc(G.notes[st.key]||'')}">`:`<textarea data-wk="${st.key}">${esc(G.notes[st.key]||'')}</textarea>`}<p class="xs">${B('נשמר רק במכשיר הזה, ביומן.','Saved only on this device, in the journal.')}</p>`;

/* ===== 5 sort ===== */
GX.sort=st=>{const x=G.x;x.groups=x.groups||[];if(x.cur==null&&G.deck.pile.length)x.cur=G.deck.pile.pop();
 const c=x.cur!=null?byId(x.cur):null;
 return `<div class="gsay">${B(esc(st.he),esc(st.en))}</div>${c?`<div class="big1"><img src="${img(c.id)}" alt=""></div><p style="text-align:center"><b>${B(esc(c.he.t),esc(c.en.t))}</b></p><div class="row" style="justify-content:center">${x.groups.map((g,k)=>`<button class="btn" data-sort="${k}">${B('לקבוצה '+(k+1),'To group '+(k+1))}</button>`).join('')}${x.groups.length<st.max?`<button class="btn" style="background:var(--kaf)" data-sort="new">${B('קבוצה חדשה','New group')}</button>`:''}<button class="btn" style="background:var(--soft);color:var(--ink)" data-sort="skip">${B('דלג על הקלף','Skip this card')}</button></div>`:''}
 <div class="groups">${x.groups.map((g,k)=>`<div class="grp"><div class="gh">${B('קבוצה '+(k+1),'Group '+(k+1))}</div><input type="text" data-gname="${k}" value="${esc(g.n||'')}" placeholder="נושא · Theme" style="font-size:.85rem;padding:4px 6px;margin-bottom:4px"><div class="mini">${g.c.map(id=>`<img src="${img(id)}" alt="${esc(byId(id).he.t)}">`).join('')}</div></div>`).join('')}</div>`};

/* ===== 7 piles ===== */
GX.piles=st=>{const x=G.x,P=G.players&&G.players.length?G.players:['אני'];
 if(!x.hands){x.hands=P.map(()=>G.deck.pile.splice(-st.n));x.pp=P.map(()=>({g:[],b:[]}));x.turn=0}
 let t=x.turn,guard=0;while(x.hands[t]&&!x.hands[t].length&&guard<P.length){t=(t+1)%P.length;guard++}x.turn=t;
 const done=x.hands.every(h=>!h.length);G.block=!done;
 const cur=!done?x.hands[t][x.hands[t].length-1]:null,c=cur?byId(cur):null;
 return `<div class="gsay">${B(esc(st.he),esc(st.en))}</div>${c?`<div class="tchip" style="background:var(--navy);color:#fff">${B('התור של '+esc(P[t]),esc(P[t])+"'s turn")} · ${B('נשארו '+x.hands[t].length,x.hands[t].length+' left')}</div><div class="big1"><img src="${img(c.id)}" alt=""></div><p style="text-align:center"><b>${B(esc(c.he.t),esc(c.en.t))}</b></p><div class="row" style="justify-content:center"><button class="btn" style="background:var(--kaf)" data-pile="g">${B('נעים','Pleasant')}</button><button class="btn" style="background:var(--lev)" data-pile="b">${B('פחות נעים','Less pleasant')}</button></div>`:`<div class="gsay">${B('כל הקלפים הונחו.','All the cards are placed.')}</div>`}
 <table class="xt"><tr><th>${B('שחקן','Player')}</th><th>${B('נעים','Pleasant')}</th><th>${B('פחות נעים','Less pleasant')}</th></tr>${P.map((p,k)=>`<tr><td>${esc(p)}</td><td><div class="mini">${x.pp[k].g.map(id=>`<img src="${img(id)}" alt="">`).join('')}</div></td><td><div class="mini">${x.pp[k].b.map(id=>`<img src="${img(id)}" alt="">`).join('')}</div></td></tr>`).join('')}</table>`};

/* ===== 9 flaw (scoring, function 17) ===== */
GX.flaw=st=>{const x=G.x,P=G.players;if(!x.sc){x.sc=P.map(()=>0);x.turn=0;x.aside=[];x.try=0}
 if(x.cur==null&&G.deck.pile.length){x.cur=G.deck.pile.pop();x.try=0}
 const c=x.cur!=null?byId(x.cur):null,who=(x.turn+x.try)%P.length;
 return `<div class="gsay">${B(esc(st.he),esc(st.en))}</div><div class="score">${P.map((p,k)=>`<span>${esc(p)}: ${x.sc[k]}</span>`).join('')}</div>${c?`<div class="tchip" style="background:var(--navy);color:#fff">${B('מחפש/ת: '+esc(P[who]),'Looking: '+esc(P[who]))}</div><div class="big1"><img src="${img(c.id)}" alt=""></div><p style="text-align:center"><b>${B(esc(c.he.t),esc(c.en.t))}</b></p><div class="row" style="justify-content:center"><button class="btn" style="background:var(--kaf)" data-flaw="yes">${B('מצאתי פגם (+1)','Found a flaw (+1)')}</button><button class="btn" style="background:var(--soft);color:var(--ink)" data-flaw="no">${B('לא מצאתי','Did not find')}</button></div>`:`<div class="gsay">${B('החפיסה נגמרה.','The deck is finished.')}</div>`}<p class="xs">${B('קלפים בצד: '+x.aside.length+' · בחפיסה: '+G.deck.pile.length,'Set aside: '+x.aside.length+' · In the deck: '+G.deck.pile.length)}</p>`};

/* ===== 10 chain ===== */
GX.chain=st=>{const x=G.x;x.ch=x.ch||[];const mine=x.ch.find(o=>o.i===G.i&&o.p===G.pi&&o.r===(x.round||0));G.block=!mine;
 return `<div class="gsay">${B(esc(st.he),esc(st.en))}</div>${!mine?`<div class="row" style="justify-content:center"><button class="btn" data-chain>${B('שלוף את הקלף שלי','Draw my card')}</button></div>`:''}<div class="gtable">${x.ch.map(o=>`<div class="slot"><div class="flip up" style="cursor:default"><div class="face front"><img src="${img(o.id)}" alt=""></div></div><div class="cap"><b>${esc(G.players[o.p])}</b>${B(esc(byId(o.id).he.t),esc(byId(o.id).en.t))}</div></div>`).join('')}</div>`};

/* ===== 13 deal ===== */
GX.deal=st=>{const x=G.x;if(!x.hands){x.hands=G.players.map(()=>G.deck.pile.splice(-st.n))}
 return `<div class="gsay">${B(esc(st.he),esc(st.en))}</div><div class="gtable">${x.hands[G.pi].map(id=>`<div class="slot"><div class="flip up" style="cursor:default"><div class="face front"><img src="${img(id)}" alt=""></div></div><div class="cap">${B(esc(byId(id).he.t),esc(byId(id).en.t))}</div></div>`).join('')}</div>`};

/* ===== 15 bowl ===== */
GX.bowl=st=>{const x=G.x;const c=x.cur?byId(x.cur):null;
 return `<div class="gsay">${B(esc(st.he),esc(st.en))}</div><div class="row" style="justify-content:center"><button class="btn" data-bowl style="font-size:1.1rem;padding:14px 22px">${B(c?'שליפת קלף נוסף':'שליפה מהקערה','Draw from the bowl')}</button></div>${c?`<div class="big1"><img src="${img(c.id)}" alt=""></div><p style="text-align:center"><b>${B(esc(c.he.t),esc(c.en.t))}</b><br>${B(esc(c.he.s),esc(c.en.s))}</p><div class="row" style="justify-content:center"><button class="btn" style="background:var(--soft);color:var(--ink)" data-bowl>${B('העבר הלאה','Pass it on')}</button></div>`:''}<p class="xs">${B('בקערה: '+G.deck.pile.length,'In the bowl: '+G.deck.pile.length)}</p>`};

document.addEventListener('click',e=>{const t=e.target;const gp=$('#gPlay');if(!gp||!gp.contains(t))return;const x=G.x;
 const s=t.closest('[data-sort]');if(s){const v=s.dataset.sort;if(v==='new')x.groups.push({n:'',c:[x.cur]});else if(v==='skip')G.deck.pile.unshift(x.cur);else x.groups[+v].c.push(x.cur);x.cur=null;gStep();return}
 const pl=t.closest('[data-pile]');if(pl){const h=x.hands[x.turn];const id=h.pop();x.pp[x.turn][pl.dataset.pile].push(id);x.turn=(x.turn+1)%x.hands.length;gStep();return}
 const fl=t.closest('[data-flaw]');if(fl){const P=G.players,who=(x.turn+x.try)%P.length;if(fl.dataset.flaw==='yes'){x.sc[who]++;x.cur=null;x.turn=(x.turn+1)%P.length}else{x.try++;if(x.try>=P.length){x.aside.push(x.cur);x.cur=null;x.turn=(x.turn+1)%P.length}}gStep();return}
 if(t.closest('[data-chain]')){const id=G.deck.pile.pop();x.ch.push({id,p:G.pi,i:G.i,r:x.round||0});gStep();return}
 if(t.closest('[data-bowl]')){if(x.cur)G.deck.pile.unshift(x.cur);x.cur=G.deck.pile.pop();gStep();return}
});
document.addEventListener('input',e=>{const t=e.target;if(t.dataset&&t.dataset.gname!=null){G.x.groups[+t.dataset.gname].n=t.value}});

/* ===== game end: save to journal (10, 18) ===== */
window.GXend=()=>{const txt=Object.entries(G.notes).filter(([k,v])=>v&&v.trim());if(!txt.length)return;
 const st=G.v.steps.find(s=>s.type==='write'&&s.letter);const j=J('hm_journal',[]);
 const e={d:today(),t:nowT(),g:G.g.n,c:G.deck.table.map(o=>o.id),txt:txt.map(([k,v])=>v.trim()).join('\n\n'),p:prof()};
 if(st){e.letter=1;const r=new Date();r.setDate(r.getDate()+30);e.rev=r.toISOString().slice(0,10)}
 j.unshift(e);SJ('hm_journal',j)};
window.GXendHtml=()=>{const has=Object.values(G.notes).some(v=>v&&v.trim());return has?`<p class="sfok">${B('✓ מה שכתבתם נשמר ביומן.','✓ What you wrote was saved in the journal.')}</p>`:''};

/* ===== 22 · multi-device reveal ===== */
const enc=id=>String((id*37+211)%997).padStart(3,'0');
const dec=c=>{c=String(c).trim();for(const x of CARDS)if(enc(x.id)===c.padStart(3,'0'))return x.id;return null};
function multiHtml(){return `<div class="xcard"><h3 style="margin-top:0">${B('משחק בכמה טלפונים','Play on several phones')}</h3><p class="xs">${B('למשחקי "המראה" ו"ההתאמה הזוגית": כל משתתף בוחר קלף בטלפון שלו ומקבל קוד. במכשיר המרכזי מקלידים את כל הקודים וחושפים יחד. בלי הרשמה ובלי שרת.','For "The Mirror" and "Couple Match": each player chooses a card on their own phone and gets a code. On the main device, type all the codes and reveal together. No sign-up, no server.')}</p>
 <div class="row"><button class="btn" id="mdPick">${B('אני בוחר/ת קלף בטלפון שלי','I choose a card on my phone')}</button></div><div id="mdOut"></div>
 <label for="mdIn"><b>${B('במכשיר המרכזי – הקלידו את הקודים, מופרדים ברווח:','On the main device – type the codes, separated by spaces:')}</b></label><input type="text" id="mdIn" inputmode="numeric" placeholder="123 456"><div class="row"><button class="btn" id="mdShow">${B('חשיפה יחד','Reveal together')}</button></div><div id="mdRev" class="gtable"></div></div>`}
document.addEventListener('click',e=>{
 if(e.target.closest('#mdPick')){$('#mdOut').innerHTML=`<p class="xs">${B('בחרו קלף (אף אחד לא מסתכל):','Choose a card (nobody is looking):')}</p><div class="gpick">${CARDS.map(c=>`<button data-md="${c.id}" aria-label="${esc(c.he.t)}"><img loading="lazy" src="${img(c.id)}" alt=""></button>`).join('')}</div>`;return}
 const m=e.target.closest('[data-md]');if(m){$('#mdOut').innerHTML=`<p>${B('הקוד שלכם – אמרו אותו בקול או כתבו אותו במכשיר המרכזי:','Your code – say it aloud or type it on the main device:')}</p><div class="code">${enc(+m.dataset.md)}</div><p class="xs">${B('הקלף לא מוצג כאן, כדי שאף אחד לא יראה.','The card is not shown here, so nobody can see it.')}</p>`;return}
 if(e.target.closest('#mdShow')){const ids=$('#mdIn').value.split(/[\s,]+/).filter(Boolean).map(dec);$('#mdRev').innerHTML=ids.map((id,k)=>id?`<div class="slot"><div class="flip up" style="cursor:default"><div class="face front"><img src="${img(id)}" alt=""></div></div><div class="cap">${B(esc(byId(id).he.t),esc(byId(id).en.t))}</div></div>`:`<div class="slot"><div class="cap">${B('קוד לא תקין','Invalid code')}</div></div>`).join('')}
});
function addMulti(){const gl=$('#gList');if(gl&&!$('#mdPick')){const d=document.createElement('div');d.innerHTML=multiHtml();gl.appendChild(d)}}

/* ===== 9 + 19 · tracker, session mode (8), report ===== */
function trackerHtml(){const T=J('hm_track',[]).filter(r=>(r.p||'')===prof());
 return `<h3>${B('מצב מפגש למטפל','Therapist session mode')}</h3><p class="xs">${B('מסך גדול ונקי למפגש. בפתיחה מדרגים את התחושה, ובסיום מדרגים שוב – הדירוג נשמר בטבלת המעקב.','A large, clean screen for a session. Rate the feeling at the start and again at the end – the rating is saved in the tracker.')}</p>
 ${sessOn()?`<div class="xcard">${B('המפגש פתוח מ-'+esc(J('hm_sess',{}).t||''),'Session open since '+esc(J('hm_sess',{}).t||''))}</div>`:`<div class="xcard"><div class="rng"><span>${B('איך המרגש בתחילת המפגש?','How is the feeling at the start?')}</span><input type="range" min="1" max="10" value="5" id="sB" aria-label="1-10"><output id="sBo">5</output></div><div class="row"><select id="sG" aria-label="משחק · Game"><option value="">${'משחק (לא חובה) · Game (optional)'}</option>${GAMES.map(g=>`<option value="${g.n}">${g.n}. ${esc(g.he)} · ${esc(g.en)}</option>`).join('')}</select></div><button class="btn" id="sStart">${B('פתיחת מפגש','Start session')}</button></div>`}
 <h3>${B('טופס מעקב (1–10)','Tracking form (1–10)')}</h3>
 <div class="xcard noprint"><div class="rng"><span>${B('בתחילת המשחק','At the start')}</span><input type="range" min="1" max="10" value="5" id="tB" aria-label="1-10"><output id="tBo">5</output></div><div class="rng"><span>${B('בסוף המשחק','At the end')}</span><input type="range" min="1" max="10" value="5" id="tA" aria-label="1-10"><output id="tAo">5</output></div><input type="text" id="tN" placeholder="הערה (לא חובה) · Note (optional)" style="margin-top:8px"><div class="row"><button class="btn" id="tSave">${B('הוספה לטבלה','Add to table')}</button></div></div>
 ${T.length?`<div style="overflow:auto"><table class="xt"><tr><th>${B('תאריך','Date')}</th><th>${B('שעה','Time')}</th><th>${B('לפני','Before')}</th><th>${B('אחרי','After')}</th><th>${B('שינוי','Change')}</th><th>${B('משחק / הערה','Game / note')}</th><th class="noprint"></th></tr>${T.map((r,k)=>`<tr><td>${dShow(r.d)}</td><td>${r.t}</td><td>${r.b}</td><td>${r.a??''}</td><td>${r.a!=null?(r.a-r.b>0?'+':'')+(r.a-r.b):''}</td><td>${r.g?esc((GAMES.find(g=>g.n==r.g)||{}).he||''):''} ${esc(r.n||'')}</td><td class="noprint"><button class="say" data-tdel="${r.k}">✕</button></td></tr>`).join('')}</table></div>
 <h3>${B('דוח התקדמות','Progress report')}</h3>${chart(T.slice().reverse())}<div class="row noprint"><button class="btn" id="tPrint">${B('הדפסה / שמירה כ-PDF','Print / save as PDF')}</button></div>`:`<p class="xs">${B('עוד אין רשומות. אחרי הרשומה הראשונה יופיע כאן גרף התקדמות.','No entries yet. After the first entry a progress chart will appear here.')}</p>`}
 <p class="xs">${B('"אם אדם חווה שהוא מרגיש טוב – אז הוא מרגיש טוב לתחושתו." הדירוג הוא תחושה אישית, לא מדד רפואי. הנתונים נשמרים רק במכשיר הזה.','"If a person experiences feeling good, then they feel good, by their own sense." The rating is a personal feeling, not a medical measure. The data stays only on this device.')}</p>`}
function chart(T){T=T.filter(r=>r.a!=null).slice(-20);if(T.length<1)return '';const W=600,H=220,pl=30,pr=10,pt=14,pb=30,n=T.length;
 const X=i=>pl+(n===1?(W-pl-pr)/2:i*(W-pl-pr)/(n-1)),Y=v=>pt+(10-v)*(H-pt-pb)/9;
 const line=(k,col)=>`<polyline fill="none" stroke="${col}" stroke-width="2.5" points="${T.map((r,i)=>X(i)+','+Y(r[k])).join(' ')}"/>${T.map((r,i)=>`<circle cx="${X(i)}" cy="${Y(r[k])}" r="4" fill="${col}"><title>${dShow(r.d)}: ${r[k]}</title></circle>`).join('')}`;
 return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="גרף לפני ואחרי · Before and after chart" style="width:100%;background:#fff;border:1px solid #e7dfcc;border-radius:12px" direction="ltr">${[1,5,10].map(v=>`<line x1="${pl}" x2="${W-pr}" y1="${Y(v)}" y2="${Y(v)}" stroke="#eee"/><text x="${pl-6}" y="${Y(v)+4}" font-size="11" text-anchor="end" fill="#777">${v}</text>`).join('')}${line('b','#a33a5c')}${line('a','#3b7a4a')}${T.map((r,i)=>(n<=8||i%Math.ceil(n/8)===0)?`<text x="${X(i)}" y="${H-10}" font-size="10" text-anchor="middle" fill="#777">${r.d.slice(5).split('-').reverse().join('.')}</text>`:'').join('')}</svg><p class="xs"><span style="color:#a33a5c">●</span> ${B('לפני','Before')} &nbsp; <span style="color:#3b7a4a">●</span> ${B('אחרי','After')}</p>`}
const sessOn=()=>!!J('hm_sess',null);
function sessUI(){document.body.classList.toggle('session',sessOn());$('#sbName').textContent=profName()?'· '+profName():''}
PANELS.session=()=>{const el=$('#session');el.innerHTML=trackerHtml();
 const rg=(i,o)=>{const a=el.querySelector(i);if(a)a.oninput=()=>el.querySelector(o).textContent=a.value};rg('#sB','#sBo');rg('#tB','#tBo');rg('#tA','#tAo');
 const ss=el.querySelector('#sStart');if(ss)ss.onclick=()=>{SJ('hm_sess',{b:+el.querySelector('#sB').value,g:el.querySelector('#sG').value,t:nowT(),d:today()});sessUI();const g=el.querySelector('#sG').value;if(g){showTab('games');const b=document.querySelector(`[data-g="${g}"]`);if(b)b.click()}else PANELS.session()};
 el.querySelector('#tSave').onclick=()=>{const T=J('hm_track',[]);T.unshift({k:Date.now(),d:today(),t:nowT(),b:+el.querySelector('#tB').value,a:+el.querySelector('#tA').value,n:el.querySelector('#tN').value.trim(),p:prof()});SJ('hm_track',T);PANELS.session()};
 el.querySelectorAll('[data-tdel]').forEach(b=>b.onclick=()=>{SJ('hm_track',J('hm_track',[]).filter(r=>String(r.k)!==b.dataset.tdel));PANELS.session()});
 const pr=el.querySelector('#tPrint');if(pr)pr.onclick=()=>window.print()};
$('#sbEnd').onclick=()=>{const s=J('hm_sess',null);if(!s)return;const d=document.createElement('dialog');d.className='xp';d.innerHTML=`<div class="dlg-body"><h3>${B('סיום מפגש','End session')}</h3><div class="rng"><span>${B('איך המרגש בסוף המפגש?','How is the feeling at the end?')}</span><input type="range" min="1" max="10" value="${s.b}" id="eA"><output id="eAo">${s.b}</output></div><input type="text" id="eN" placeholder="הערת מטפל (לא חובה) · Therapist note (optional)" style="margin-top:8px"><div class="row"><button class="btn" id="eOk">${B('שמירה וסיום','Save and finish')}</button><button class="btn" style="background:var(--soft);color:var(--ink)" id="eNo">${B('ביטול','Cancel')}</button></div></div>`;document.body.appendChild(d);d.showModal();
 d.querySelector('#eA').oninput=e=>d.querySelector('#eAo').textContent=e.target.value;
 d.querySelector('#eNo').onclick=()=>{d.close();d.remove()};
 d.querySelector('#eOk').onclick=()=>{const T=J('hm_track',[]);T.unshift({k:Date.now(),d:s.d,t:s.t,b:s.b,a:+d.querySelector('#eA').value,g:s.g,n:d.querySelector('#eN').value.trim(),p:prof()});SJ('hm_track',T);store('hm_sess','null');try{localStorage.removeItem('hm_sess')}catch(e){}d.close();d.remove();sessUI();showTab('session');PANELS.session()}};

/* ===== 10 + 18 · journal & letter vault ===== */
PANELS.journal=()=>{const el=$('#journal');const Jn=J('hm_journal',[]).filter(e=>(e.p||'')===prof());const due=Jn.filter(e=>e.letter&&e.rev&&e.rev<=today());
 el.innerHTML=`<h3>${B('יומן תובנות','Insights journal')}</h3>${due.length?`<div class="xcard" style="border-color:var(--gold);background:var(--gold2)">${B('הגיע הזמן לחזור למכתב שכתבתם לעצמכם. מה השתנה מאז?','It is time to return to the letter you wrote yourself. What has changed since?')}</div>`:''}
 <label for="jT"><b>${B('תובנה, ציטוט או שאלה שעלו:','An insight, quote or question that came up:')}</b></label><textarea id="jT"></textarea><div class="row"><button class="btn" id="jS">${B('שמירה','Save')}</button></div>
 <ul class="xlist">${Jn.map((e,k)=>`<li${e.letter?' style="border-inline-start:5px solid var(--gold)"':''}><div class="meta">${dShow(e.d)} ${e.t||''} · ${e.g?esc((GAMES.find(g=>g.n===e.g)||{}).he||''):B('רשומה חופשית','Free entry')}${e.letter?' · '+B('מכתב לעצמי','Letter to myself')+(e.rev?' · '+B('לחזור אליו ב-'+dShow(e.rev),'Revisit on '+e.rev):''):''}</div>${e.c&&e.c.length?`<div class="mini" style="margin:4px 0">${e.c.map(id=>`<img src="${img(id)}" alt="">`).join('')}</div>`:''}<div style="white-space:pre-wrap">${esc(e.txt)}</div>${e.letter?`<label class="xs">${B('מה השתנה מאז?','What changed since?')}<textarea data-jr="${e.d}${e.t}" style="min-height:60px">${esc(e.after||'')}</textarea></label>`:''}<div class="row"><button class="say" data-sayt="${esc(e.txt)}">${B('הקראה','Read aloud')}</button><button class="say" data-jdel="${k}">${B('מחיקה','Delete')}</button></div></li>`).join('')||`<li class="xs">${B('היומן ריק. מה שכותבים במשחקים ובקלף היום נשמר כאן.','The journal is empty. What you write in the games and the card of the day is saved here.')}</li>`}</ul>
 <p class="xs">${B('נשמר רק במכשיר הזה. ','Saved only on this device. ')}${ERAN}</p>`;
 el.querySelector('#jS').onclick=()=>{const v=el.querySelector('#jT').value.trim();if(!v)return;const A=J('hm_journal',[]);A.unshift({d:today(),t:nowT(),c:[],txt:v,p:prof()});SJ('hm_journal',A);PANELS.journal()};
 el.querySelectorAll('[data-jdel]').forEach(b=>b.onclick=()=>{const e=Jn[+b.dataset.jdel];SJ('hm_journal',J('hm_journal',[]).filter(x=>x!==e&&!(x.d===e.d&&x.t===e.t&&x.txt===e.txt)));PANELS.journal()});
 el.querySelectorAll('[data-jr]').forEach(t=>t.onchange=()=>{const A=J('hm_journal',[]);const e=A.find(x=>x.d+x.t===t.dataset.jr&&x.letter);if(e){e.after=t.value;e.rev=null;SJ('hm_journal',A)}})};

/* ===== 11 · topic index (book p. 62) ===== */
const TIDX=[
 ['כעס','Anger',[39,47,22,29],1,'הבעה','Expression'],
 ['אבל ואובדן','Grief and loss',[36,21,49,42],12,'ציר החיים','Life Line'],
 ['ביטחון עצמי','Self-confidence',[1,13,44,48],11,'המראה','The Mirror'],
 ['קונפליקט זוגי','Couple conflict',[9,26,17,25],14,'ההתאמה הזוגית','Couple Match'],
 ['פרידה','Separation',[20,38,45,37],16,'מכתב לעצמי','Letter to Myself'],
 ['פחד וחרדה','Fear and anxiety',[31,5,45,38],4,'מצפן','Compass']];
PANELS.topics=()=>{const el=$('#topics');el.innerHTML=`<h3>${B('אינדקס נושאים – מציאת קלף מהר','Topic index – find a card fast')}</h3><p class="xs">${B('כל הפניה היא הצעה בלבד. הקלף הנכון ביותר הוא תמיד זה שהמאומן עצמו בוחר.','Every suggestion is only a suggestion. The best card is always the one the person chooses.')}</p>${TIDX.map(t=>`<div class="xcard"><b>${B(t[0],t[1])}</b><div class="mini" style="margin:6px 0">${t[2].map(id=>`<button class="say" data-tcard="${id}" style="padding:0;border:none;background:none"><img src="${img(id)}" alt="${esc(byId(id).he.t)}" title="${esc(byId(id).he.t)}" style="width:52px"></button>`).join('')}</div><div class="xs">${t[2].map(id=>byId(id)?esc(byId(id).he.t):'').join(' · ')}</div><div class="row"><button class="btn" data-tgame="${t[3]}">▶ ${B('משחק '+t[3]+' – '+t[4],'Game '+t[3]+' – '+t[5])}</button></div></div>`).join('')}<p class="xs">${B('אפשר לבנות עם הזמן אינדקס אישי משלכם ביומן, לפי מה שעבד בפועל.','Over time you can build your own personal index in the journal, based on what actually worked.')}</p>`;
 el.querySelectorAll('[data-tcard]').forEach(b=>b.onclick=()=>{$('#q').value='';render();open(shown.findIndex(c=>c.id===+b.dataset.tcard))});
 el.querySelectorAll('[data-tgame]').forEach(b=>b.onclick=()=>{showTab('games');const x=document.querySelector(`[data-g="${b.dataset.tgame}"]`);if(x)x.click()})};

/* ===== 12 · research library ===== */
const RES=[
 ['Pennebaker & Beall (1986)','Journal of Abnormal Psychology, 95(3), 274–281','הבעה מקטינה מצוקה','Expression reduces distress','סטודנטים שכתבו ארבעה ימים על חוויה קשה פנו פחות למרפאות בחודשים שאחר כך, ודיווחו על מצב רוח טוב יותר.','Students who wrote for four days about a difficult experience visited health clinics less in the following months and reported better mood.',[1,16,12]],
 ['Frattaroli (2006)','Psychological Bulletin, 132(6), 823–865','הבעה כמנגנון ריפוי','Disclosure as a healing mechanism','ניתוח-על של 146 מחקרים ויותר מ-10,000 משתתפים: גילוי רגשי מכוון, בכתב או בעל פה, שיפר תוצאות נפשיות, גופניות וחברתיות.','A meta-analysis of 146 studies and over 10,000 participants: deliberate emotional disclosure, written or spoken, improved psychological, physical and social outcomes.',[14,18]],
 ['Gross & John (2003)','Journal of Personality and Social Psychology, 85(2), 348–362','המחיר של דיכוי ההבעה','The cost of suppressing expression','אנשים שנוטים להסתיר רגשות חווים פחות רגשות חיוביים, יותר שליליים ותפקוד חברתי חלש יותר.','People who tend to hide their emotions experience fewer positive and more negative emotions, and weaker social functioning.',[1,2]],
 ['Mueller & Dweck (1998)','Journal of Personality and Social Psychology, 75(1), 33–52','מיקוד בתהליך ולא בתוצאה','Process over outcome','ילדים ששובחו על המאמץ המשיכו להתמודד אחרי כישלון ופחדו פחות מכישלון – תמיכה בגישה של "אין תשובה נכונה".','Children praised for effort kept going after failure and feared failure less – support for the "no right answer" approach.',[6,8]],
 ['Bratton, Ray, Rhine & Jones (2005)','Professional Psychology: Research and Practice, 36(4), 376–390','משחק כערוץ טיפולי','Play as a therapeutic channel','ניתוח-על של 93 מחקרים על טיפול במשחק מצא השפעה חיובית גדולה (d≈0.80) על תפקוד רגשי והתנהגותי של ילדים.','A meta-analysis of 93 play therapy studies found a large positive effect (d≈0.80) on children\'s emotional and behavioral functioning.',[10,15]],
 ['Joschko et al. (2024)','JAMA Network Open, 7(9), e2428709','תמונה פותחת דלת רגשית','An image opens an emotional door','ניתוח-על של 50 מחקרים ו-2,766 משתתפים: טיפול אמנותי-חזותי פעיל קשור לשיפור בבריאות הנפשית והגופנית (אפקט ≈0.38).','A meta-analysis of 50 studies and 2,766 participants: active visual art therapy is linked to better mental and physical health (effect ≈0.38).',[6,5]],
 ['Vromans & Schweitzer (2011)','Psychotherapy Research, 21(1), 4–15','סיפור וחיצוניות','Story and externalization','טיפול נרטיבי במבוגרים עם דיכאון שיפר תסמינים ותפקוד בין-אישי, גם במעקב אחרי כמה חודשים.','Narrative therapy for adults with depression improved symptoms and interpersonal functioning, also at follow-up months later.',[3,10]],
 ['Kliem, Kröger & Kosfelder (2010)','Journal of Consulting and Clinical Psychology, 78(6), 936–951','פירוק לערוצים – ה-מ-ל-ך','Breaking down into channels – HMLKh','ניתוח-על של טיפול דיאלקטי-התנהגותי, הבנוי מערוצים נפרדים, מצא שיפור בוויסות רגשי – מקביל למבנה רוח, מחשבה, לב ועשייה.','A meta-analysis of dialectical behavior therapy, built from separate modules, found improved emotion regulation – parallel to the spirit, thought, heart and action structure.',[5,12]],
 ['Rutherford et al. (2020)','Autism, 24(2), 447–469','תמיכה חזותית לתקשורת','Visual supports for communication','סקירה של 34 מחקרים: תמונות וכרטיסים מסייעים בתקשורת ובוויסות אצל ילדים ומבוגרים על הרצף האוטיסטי.','A review of 34 studies: pictures and cards help communication and regulation in autistic children and adults.',[1,6]]];
PANELS.research=()=>{const el=$('#research');el.innerHTML=`<h3>${B('בסיס מחקרי','Research basis')}</h3><div class="xcard" style="background:var(--gold2)">${B('המחקרים תומכים בעקרונות שעליהם השיטה בנויה – הבעה, משחק, סיפור, תמונה ומבנה רב-ממדי. הם אינם מחקר על קלפי "המלך" עצמם, והשיטה אינה תחליף לטיפול מקצועי.','The studies support the principles the method is built on – expression, play, story, image and a multi-dimensional structure. They are not research on the HaMelech cards themselves, and the method is not a substitute for professional care.')}</div>${RES.map(r=>`<div class="xcard study"><b>${B(r[2],r[3])}</b><p>${B(r[4],r[5])}</p><div class="ref">${esc(r[0])} · ${esc(r[1])}</div><div class="row">${r[6].map(n=>{const g=GAMES.find(x=>x.n===n);return g?`<button class="say" data-tgame2="${n}">▶ ${B(esc(g.he),esc(g.en))}</button>`:''}).join('')}</div></div>`).join('')}`;
 el.querySelectorAll('[data-tgame2]').forEach(b=>b.onclick=()=>{showTab('games');const x=document.querySelector(`[data-g="${b.dataset.tgame2}"]`);if(x)x.click()})};
/* "why does it work?" in games */
function whyBtn(){const gp=$('#gPlay');if(!gp||gp.hidden||!G.g||gp.querySelector('.why'))return;const rs=RES.filter(r=>r[6].includes(G.g.n));if(!rs.length)return;const d=document.createElement('details');d.className='why hmp';d.innerHTML=`<summary>${B('למה זה עובד?','Why does it work?')}</summary>${rs.map(r=>`<p><b>${B(r[2],r[3])}</b><br>${B(r[4],r[5])}<br><span class="xs" dir="ltr">${esc(r[0])}</span></p>`).join('')}`;gp.appendChild(d)}
new MutationObserver(whyBtn).observe($('#gPlay'),{childList:true});

/* ===== 20 + 21 · guide: principles, case studies, suggest a game ===== */
const PRIN=[['לאפשר בריחה','Allow escape','מאפשרים לדלג ולעצור – זה מקטין את המתח.','Letting people skip and stop lowers the pressure.'],['הגדלת ההבעה','Expanding expression','ככל שמביעים יותר רגשות, מחשבות ועשייה – האיזון ביניהם משתפר.','The more feelings, thoughts and actions are expressed, the better their balance.'],['שינוי כיוון ההבעה','Turning expression outward','מתרגלים הבעה החוצה, במקום הבעה פנימה.','Practicing expression outward instead of inward.'],['הצטרפות והובלה','Joining and leading','מצטרפים לעולם של השחקן דרך הקלף, ומשם מובילים הלאה.','Join the player\'s world through the card, and lead on from there.'],['כוונה והדדיות','Intention and mutuality','לפני כל מפגש יוצקים כוונה שהמילים יהיו לטובת המטופל.','Before each session, set the intention that the words serve the client.'],['העברה מתחום לתחום','Transfer','מה שלומדים במשחק מיישמים בתחומים אחרים בחיים.','What is learned in the game is applied in other areas of life.']];
const CASES=[['נועה, 34 – כעס שלא מצא מילים','Noa, 34 – anger without words',39,'נועה מתארת שהיא "מתפוצצת" על אמה. היא בוחרת את הקלף "זועם" ואומרת: "אם אגיד את זה בקול, זה יהיה נורא." השאלה מהקלף – מה עומד מאחורי הכעס – מובילה אותה להבין שהיא רוצה שאמה תשמע אותה.','Noa describes "exploding" at her mother. She picks the card "Furious" and says: "If I say it out loud, it will be terrible." The card\'s question – what stands behind the anger – leads her to see that she wants her mother to hear her.','הקלף פותח את הדלת לשדות ה-מ-ל-ך בלי שאלות מכניות, ומזיז מהתפרצות להבעה מכוונת.','The card opens the HMLKh fields without mechanical questions, moving from outburst to intentional expression.'],
 ['אבי ורוני – חלוקת העומס בבית','Avi and Roni – sharing the load at home',28,'זוג ב"ההתאמה הזוגית": רוני בוחרת "רשת אנשים", אבי בוחר "פועלים יחד". כשהקלפים נחשפים יחד הם מגלים שהם לא רבים על אכפתיות, אלא על הדרך להראות אותה.','A couple in "Couple Match": Roni picks "Network of People", Avi picks "Working Together". When the cards are revealed together, they discover they are not fighting about caring, but about how to show it.','החשיפה הבו-זמנית מעבירה את הוויכוח מ"מי צודק" לצרכים משותפים.','Revealing at the same time moves the argument from "who is right" to shared needs.'],
 ['דורית, 58 – אבל','Dorit, 58 – grief',36,'בשיחה חודשיים אחרי מות בן הזוג, ב"ציר החיים", דורית מניחה את "חוליה חסרה" באמצע, את "כואב" בעבר ואת "להרפות" בעתיד: "לא לוותר עליו – להרפות מהאחיזה בכאב, קצת בכל פעם."','Two months after her husband died, in "Life Line", Dorit places "Missing Link" in the middle, "Hurting" in the past and "Letting Go" in the future: "Not giving him up – letting go of holding on to the pain, a little at a time."','פריסה על ציר נותנת צורה מוחשית לחוויה שהרגישה מבולגנת.','Laying cards on a line gives a tangible shape to an experience that felt chaotic.']];
PANELS.guide=()=>{const el=$('#guide');el.innerHTML=`<h3>${B('עקרונות השיטה','Principles of the method')}</h3><ul class="xlist">${PRIN.map(p=>`<li><b>${B(p[0],p[1])}</b><br>${B(p[2],p[3])}</li>`).join('')}</ul>
 <h3>${B('מקרי בוחן – מהתאוריה לחדר הטיפולים','Case studies – from theory to the therapy room')}</h3><p class="xs">${B('הדמויות דמיוניות לחלוטין, להמחשה בלבד.','The characters are entirely fictional, for illustration only.')}</p>${CASES.map(c=>`<div class="xcard case"><div style="display:flex;gap:10px;align-items:flex-start"><img src="${img(c[2])}" alt="" style="width:62px;border-radius:6px;border:1px solid #e7dfcc"><div><b>${B(c[0],c[1])}</b><p style="margin:4px 0">${B(c[3],c[4])}</p><p class="xs" style="margin:0"><b>${B('מה קרה כאן:','What happened here:')}</b> ${B(c[5],c[6])}</p></div></div></div>`).join('')}
 <p class="xs">${B('הקלף או המשחק אינם "פותרים" את הקושי – הם נותנים לו צורה שאפשר לדבר עליה. תפקיד המטפל נשאר מרכזי.','The card or game does not "solve" the difficulty – it gives it a shape that can be talked about. The therapist\'s role remains central.')}</p>
 <h3>${B('הציעו משחק חדש','Suggest a new game')}</h3><div class="xcard"><p class="xs">${B('המצאתם משחק עם הקלפים? שלחו לרם בוואטסאפ.','Invented a game with the cards? Send it to Ram on WhatsApp.')}</p><input type="text" id="sgN" placeholder="שם המשחק · Game name"><textarea id="sgT" placeholder="איך משחקים? · How do you play?" style="margin-top:6px"></textarea><div class="row"><button class="btn" id="sgS" style="background:#25D366">${B('שליחה בוואטסאפ','Send on WhatsApp')}</button></div></div>
 <h3>${B('על הספר','About the book')}</h3><div class="xcard" style="text-align:center"><p>${B('"המלך – מדריך למטפל" מאת רם שמריהו מנשה: שיטת העבודה, 17 משחקים, פרק מחקר ו-54 קלפי הבעה.','"HaMelech – A Therapist\'s Guide" by Ram Shmaryahu Menashe: the method, 17 games, a research chapter and 54 expression cards.')}</p><a class="buy" href="${BOOK}" target="_blank" rel="noopener">${B('לרכישת הספר','Buy the book')}</a> <a class="buy" style="background:#25D366;color:#fff" href="https://wa.me/?text=${encodeURIComponent('המלך – 54 קלפי הבעה ו-18 משחקים, בחינם בדפדפן · HaMelech – free expression cards app: '+APP)}" target="_blank" rel="noopener">${B('שיתוף בוואטסאפ','Share on WhatsApp')}</a></div>`;
 el.querySelector('#sgS').onclick=()=>{const t='הצעה למשחק חדש ב"המלך" · New game idea\n'+el.querySelector('#sgN').value+'\n'+el.querySelector('#sgT').value;window.open('https://wa.me/972542829332?text='+encodeURIComponent(t),'_blank','noopener')}};

/* ===== 13 · accessibility, 15 · offline, 23 · profiles, 24 · languages, 25 · research data ===== */
function applyA11y(){document.body.classList.toggle('big',store('hm_big')==='1');document.body.classList.toggle('contrast',store('hm_hc')==='1')}
const keepCls=()=>{const l=document.body.className.match(/lang-\w+/);return l?l[0]:'lang-both'};
/* setLang replaces className – re-apply our classes after it */
document.querySelectorAll('.langs button').forEach(b=>b.addEventListener('click',()=>{applyA11y();sessUI()}));
function speak(txt,lang){try{speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(txt);u.lang=lang;u.rate=.92;speechSynthesis.speak(u)}catch(e){}}
function sayCard(id){const c=byId(id);if(!c)return;const l=keepCls();if(l!=='lang-en')speak([c.he.t,c.he.s,c.he.m,c.he.l,c.he.k].join('. '),'he-IL');if(l!=='lang-he'){const go=()=>speak([c.en.t,c.en.s,c.en.m,c.en.l,c.en.k].join('. '),'en-US');if(l==='lang-en')go();else setTimeout(()=>{try{const u=new SpeechSynthesisUtterance([c.en.t,c.en.s,c.en.m,c.en.l,c.en.k].join('. '));u.lang='en-US';u.rate=.92;speechSynthesis.speak(u)}catch(e){}},50)}}
document.addEventListener('click',e=>{const s=e.target.closest('[data-say]');if(s){sayCard(+s.dataset.say);return}const t=e.target.closest('[data-sayt]');if(t)speak(t.dataset.sayt,/[א-ת]/.test(t.dataset.sayt)?'he-IL':'en-US')});
/* read-aloud button inside the card dialog */
const nav=$('#dlg .nav');if(nav){const b=document.createElement('button');b.className='skip';b.id='dlgSay';b.innerHTML=B('🔊 הקראה','Read aloud');nav.insertBefore(b,nav.children[1]);b.onclick=()=>{const c=shown[cur];if(c)sayCard(c.id)}}
const LANGS=[['ar','العربية','Arabic'],['ru','Русский','Russian'],['fr','Français','French'],['es','Español','Spanish'],['am','አማርኛ','Amharic']];
PANELS.settings=()=>{const el=$('#settings');const P=J('hm_profiles',[]);el.innerHTML=`
 <h3>${B('נגישות','Accessibility')}</h3><div class="xcard"><label class="row"><input type="checkbox" id="aBig" ${store('hm_big')==='1'?'checked':''}> ${B('טקסט גדול','Large text')}</label><label class="row"><input type="checkbox" id="aHc" ${store('hm_hc')==='1'?'checked':''}> ${B('ניגודיות גבוהה','High contrast')}</label><p class="xs">${B('בכל קלף יש כפתור 🔊 הקראה. אפשר לנווט עם המקלדת: Tab, Enter, והחצים בתוך קלף.','Every card has a 🔊 read-aloud button. You can navigate with the keyboard: Tab, Enter, and the arrows inside a card.')}</p></div>
 <h3>${B('שפות נוספות','More languages')}</h3><div class="xcard"><p class="xs">${B('האפליקציה כתובה בעברית ובאנגלית. לשפות נוספות אפשר לפתוח אותה דרך התרגום האוטומטי של Google (התרגום אינו בדוק).','The app is written in Hebrew and English. For more languages you can open it through Google\'s automatic translation (not reviewed).')}</p><div class="chips">${LANGS.map(l=>`<button data-tr="${l[0]}">${l[1]} · ${l[2]}</button>`).join('')}</div></div>
 <h3>${B('חשבון מטפל – מטופלים','Therapist account – clients')}</h3><div class="xcard"><p class="xs">${B('אפשר לפתוח פרופיל לכל מטופל (כינוי בלבד, בלי שם מלא). המעקב והיומן נשמרים לפי הפרופיל הפעיל, רק במכשיר הזה.','You can open a profile for each client (nickname only, no full name). Tracking and journal are saved per active profile, only on this device.')}</p>
 <div class="chips" role="group"><button data-prof="" aria-pressed="${!prof()}">${B('אני (ללא פרופיל)','Me (no profile)')}</button>${P.map(p=>`<button data-prof="${p.id}" aria-pressed="${prof()===p.id}">${esc(p.n)}</button>`).join('')}</div>
 <div class="row"><input type="text" id="pN" placeholder="כינוי חדש · New nickname" style="flex:1;min-width:150px"><button class="btn" id="pAdd">${B('הוספה','Add')}</button>${prof()?`<button class="btn" style="background:var(--he)" id="pDel">${B('מחיקת הפרופיל הפעיל','Delete active profile')}</button>`:''}</div>
 <div class="row"><button class="btn" id="xExp">${B('גיבוי – ייצוא קובץ','Backup – export file')}</button><label class="btn" style="background:var(--soft);color:var(--ink)">${B('שחזור מקובץ','Restore from file')}<input type="file" id="xImp" accept=".json" hidden></label></div><p class="xs">${B('קובץ הגיבוי מכיל מידע אישי – שמרו אותו במקום בטוח.','The backup file holds personal information – keep it somewhere safe.')}</p></div>
 <h3>${B('עבודה בלי אינטרנט','Offline use')}</h3><div class="xcard"><p class="xs">${B('אחרי הכניסה הראשונה, האפליקציה וכל 54 הקלפים נשמרים במכשיר ועובדים גם בלי חיבור. בטלפון: בתפריט הדפדפן בוחרים "הוספה למסך הבית" (Add to Home screen).','After the first visit, the app and all 54 cards are stored on the device and work without a connection too. On a phone: choose "Add to Home screen" in the browser menu.')}</p><p class="xs" id="swSt"></p></div>
 <h3>${B('נתוני מחקר בהסכמה','Research data with consent')}</h3><div class="xcard"><p class="xs">${B('החלום שבספר: מחקר על השיטה. כאן אפשר, רק אם בוחרים בכך, לייצא קובץ אנונימי של דירוגי לפני/אחרי (תאריך, משחק ודירוגים – בלי שמות, בלי טקסט). שום דבר לא נשלח אוטומטית; את הקובץ שולחים בעצמכם לחוקר, אם רוצים.','The dream in the book: research on the method. Here you can, only if you choose to, export an anonymous file of before/after ratings (date, game and ratings – no names, no text). Nothing is sent automatically; you send the file yourself to a researcher, if you wish.')}</p><label class="row"><input type="checkbox" id="rC"> ${B('אני מסכים/ה לייצא את הדירוגים שלי באופן אנונימי.','I agree to export my ratings anonymously.')}</label><div class="row"><button class="btn" id="rE" disabled>${B('ייצוא קובץ אנונימי (CSV)','Export anonymous file (CSV)')}</button></div></div>`;
 el.querySelector('#aBig').onchange=e=>{store('hm_big',e.target.checked?'1':'0');applyA11y()};
 el.querySelector('#aHc').onchange=e=>{store('hm_hc',e.target.checked?'1':'0');applyA11y()};
 el.querySelectorAll('[data-tr]').forEach(b=>b.onclick=()=>window.open('https://r0542829332--code-github-io.translate.goog/omdim-social/hamelech/?_x_tr_sl=iw&_x_tr_tl='+b.dataset.tr+'&_x_tr_hl='+b.dataset.tr,'_blank','noopener'));
 el.querySelectorAll('[data-prof]').forEach(b=>b.onclick=()=>{store('hm_prof',b.dataset.prof);sessUI();PANELS.settings()});
 el.querySelector('#pAdd').onclick=()=>{const n=el.querySelector('#pN').value.trim();if(!n)return;const A=J('hm_profiles',[]);const id='p'+Date.now();A.push({id,n});SJ('hm_profiles',A);store('hm_prof',id);sessUI();PANELS.settings()};
 const pd=el.querySelector('#pDel');if(pd)pd.onclick=()=>{if(!confirm('למחוק את הפרופיל ואת הנתונים שלו? · Delete this profile and its data?'))return;const id=prof();SJ('hm_profiles',J('hm_profiles',[]).filter(p=>p.id!==id));SJ('hm_track',J('hm_track',[]).filter(r=>r.p!==id));SJ('hm_journal',J('hm_journal',[]).filter(r=>r.p!==id));store('hm_prof','');sessUI();PANELS.settings()};
 const dl=(name,txt,type)=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type}));a.download=name;document.body.appendChild(a);a.click();a.remove()};
 el.querySelector('#xExp').onclick=()=>dl('hamelech-backup-'+today()+'.json',JSON.stringify({v:1,profiles:J('hm_profiles',[]),track:J('hm_track',[]),journal:J('hm_journal',[])}),'application/json');
 el.querySelector('#xImp').onchange=e=>{const f=e.target.files[0];if(!f)return;f.text().then(t=>{try{const d=JSON.parse(t);if(Array.isArray(d.profiles))SJ('hm_profiles',d.profiles);if(Array.isArray(d.track))SJ('hm_track',d.track);if(Array.isArray(d.journal))SJ('hm_journal',d.journal);PANELS.settings();alert('✓ שוחזר · Restored')}catch(x){alert('הקובץ לא תקין · Invalid file')}})};
 el.querySelector('#rC').onchange=e=>{el.querySelector('#rE').disabled=!e.target.checked};
 el.querySelector('#rE').onclick=()=>{const T=J('hm_track',[]);dl('hamelech-research-'+today()+'.csv','date,game,before,after,change\n'+T.filter(r=>r.a!=null).map(r=>[r.d,r.g||'',r.b,r.a,r.a-r.b].join(',')).join('\n'),'text/csv')};
 const s=el.querySelector('#swSt');s.innerHTML=('serviceWorker' in navigator&&navigator.serviceWorker.controller)?B('✓ מוכן לעבודה בלי אינטרנט במכשיר הזה.','✓ Ready to work offline on this device.'):''};

/* ===== 15 · service worker + manifest ===== */
const ml=document.createElement('link');ml.rel='manifest';ml.href='manifest.json';document.head.appendChild(ml);
const ic=document.createElement('link');ic.rel='apple-touch-icon';ic.href='icon-192.png';document.head.appendChild(ic);
const tc=document.createElement('meta');tc.name='theme-color';tc.content='#26305c';document.head.appendChild(tc);
if('serviceWorker' in navigator&&location.protocol==='https:')addEventListener('load',()=>navigator.serviceWorker.register('sw.js').catch(()=>{}));

/* ---------- start ---------- */
window.HMready=()=>{applyA11y();sessUI();
 const t=store('hm_tab');if(PANELS[t]){showTab(t);PANELS[t]()}
 const wait=setInterval(()=>{if(GAMES.length){clearInterval(wait);addMulti();const t2=store('hm_tab');if(t2==='session'&&PANELS.session)PANELS.session()}},200)};
/* re-add multi box when the list redraws */
const gl0=$('#glist');if(gl0)new MutationObserver(()=>addMulti()).observe(gl0,{childList:true});
})();
