import {request} from './api.js';

const LIMITS={friends:10,interactions:5,everything:5};
const LABELS={friends:'Friends',interactions:'Interactions',everything:'Everything else'};
const DEFAULT_CONTENT={title:"Parsa's Gallery",categories:{...LABELS},footer:'Parsa’s Gallery',entryOwner:'Gallery owner',entryFriend:'Friends',entryVisitor:'Visitor'};
const safe=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

let store = {content: DEFAULT_CONTENT, editions: [], draft: null, permissions: {}};
let session = null;
let selected = null;
let category = 'friends';
let modal = null;
let toastTimer;
let busy = false;

async function refreshGallery() {
  const [gallery, content] = await Promise.all([request('gallery'), request('content')]);
  store = {...gallery, content};
  if (!store.editions.some(e => e.id === selected)) selected = store.editions[0]?.id ?? null;
}

function notice(msg){let t=document.getElementById('toast');t.textContent=msg;t.classList.add('show');clearTimeout(toastTimer);toastTimer=setTimeout(()=>t.classList.remove('show'),3500)}
function label(cat){return store.content.categories[cat]||LABELS[cat]}
function edition(){return store.editions.find(x=>x.id===selected)||store.editions[0]}
function getPhoto(editionId,cat,idx){return store.editions.find(x=>x.id===editionId)?.photos?.[cat]?.[idx]}
function formatDate(d){let value=new Date(d+'T12:00:00');return Number.isFinite(value.getTime())?value.toLocaleDateString('en-GB',{day:'numeric',month:'long',year:'numeric'}):d}
function entry(){let words=store.content.title.split(/\s+/),last=words.pop()||'',first=words.join(' ');return `<main class="entry">
  <section class="entry-left"><div class="entry-brand">${safe(store.content.title)}</div>
    <div class="entry-intro animate-in"><div class="eyebrow"><span class="motif"></span></div>
    <h1>${safe(first)} <em>${safe(last)}</em></h1>
    <div class="entry-roles">
     <button class="role-card" data-action="auth" data-role="owner"><span class="role-name">${safe(store.content.entryOwner)}</span><span class="arrow">↗</span></button>
     <button class="role-card" data-action="auth" data-role="friend"><span class="role-name">${safe(store.content.entryFriend)}</span><span class="arrow">↗</span></button>
     <button class="role-card" data-action="auth" data-role="visitor"><span class="role-name">${safe(store.content.entryVisitor)}</span><span class="arrow">↗</span></button>
    </div></div><div class="entry-foot">✦ &nbsp; ${safe(store.content.title)}</div></section>
  <section class="entry-visual" aria-hidden="true"><div class="ornament"></div><div class="arch"></div><div class="visual-corner"><span class="motif"></span></div></section>
</main>`}
function gallery(){let e=edition();return `<div class="shell"><header class="nav"><div class="wordmark">${safe(store.content.title)}</div><div class="nav-right">
  <span class="role-pill">${session.role==='owner'?'Owner':session.role==='friend'?safe(session.name||'Friend'):safe(session.name)}</span>
  <button class="icon-button" data-action="logout" aria-label="Sign out" title="Sign out">↗</button>
 </div></header>
 <section class="masthead animate-in"><div><span class="eyebrow">✦ &nbsp; ${String(store.editions.length).padStart(2,'0')} editions</span><h1>${safe(store.content.title)}</h1></div><div class="description">${e?formatDate(e.date):''}</div></section>
 <div class="flourish" aria-hidden="true">✦ ⟡ ✦</div>
 <div class="timeline" role="tablist" aria-label="Gallery timeline">
  ${store.editions.map((ed,i)=>`<button class="date-tab ${e?.id===ed.id?'active':''}" role="tab" aria-selected="${e?.id===ed.id}" data-action="edition" data-id="${ed.id}">${formatDate(ed.date)}</button>`).join('')}
 </div>
 ${e?`<section class="section-top"><div><div class="eyebrow">${formatDate(e.date)}</div><h2>${safe(label(category))}</h2><span class="section-meta">${String(LIMITS[category]).padStart(2,'0')} photographs</span></div>
 <div class="category-menu" role="tablist" aria-label="Categories">${Object.keys(LIMITS).map(c=>`<button role="tab" aria-selected="${c===category}" class="${c===category?'active':''}" data-action="category" data-cat="${c}">${safe(label(c))} <span class="tiny">${LIMITS[c]}</span></button>`).join('')}</div></section>
 <section class="gallery-grid" aria-label="${safe(label(category))}">${e.photos[category].map((p,i)=>`<button class="photo-card" data-action="photo" data-cat="${category}" data-index="${i}" aria-label="Open ${safe(label(category))} photograph ${i+1}">
  <img class="photo-img" src="${safe(p.thumb)}" alt="${safe(label(category))} photograph ${i+1}" loading="lazy"/>
  <span class="photo-index">${String(i+1).padStart(2,'0')}</span><span class="photo-bottom"><span class="photo-names">${category==='friends'?safe(p.tags.map(t=>t.name).join(' · ')):''}</span><span class="photo-stats">${p.comments.length?'◌ '+p.comments.length:''}</span></span></button>`).join('')}</section>`:`<section class="section-top"><h2>No published editions yet.</h2></section>`}
 <footer class="footer"><span>${safe(store.content.footer)}</span><span class="diamond">✦</span><span>${new Date().getFullYear()}</span></footer></div>`}
function authModal(){let owner=modal.role==='owner',friend=modal.role==='friend';return `<div class="eyebrow">${owner?safe(store.content.entryOwner):friend?safe(store.content.entryFriend):safe(store.content.entryVisitor)}</div>
  <h2>${owner||friend?'Sign in':'Your name'}</h2><form id="auth-form" data-role="${modal.role}">
  ${owner||friend?`<div class="field"><label for="auth-email">Email</label><input id="auth-email" name="email" type="email" placeholder="name@example.com" autocomplete="username" required /></div><div class="field"><label for="auth-password">Password</label><input id="auth-password" name="password" type="password" autocomplete="current-password" required /></div>`:`<div class="field"><label for="visitor-name">Name</label><input id="visitor-name" name="name" placeholder="Your name" maxlength="70" required autofocus /></div>`}
  <div class="modal-actions"><button type="button" class="btn ghost" data-action="close">Back</button><button class="btn" type="submit">Enter gallery ↗</button></div></form>`}
function photoModal(){let {edId,cat,index}=modal,p=getPhoto(edId,cat,index);if(!p)return '';return `<div class="editor-head"><div><div class="eyebrow">${safe(label(cat))} · ${formatDate(store.editions.find(e=>e.id===edId).date)}</div><h2>Photograph ${String(index+1).padStart(2,'0')}</h2></div></div>
 <div class="editor-layout"><div><img class="editor-preview" src="${safe(p.src)}" alt="Selected gallery photograph" />
 ${p.tags.length?`<div class="section-label">In this frame</div><div class="tags">${p.tags.map(t=>`<span class="tag">${safe(t.name)}</span>`).join('')}</div>`:''}
 ${p.friendUploads.length?`<div class="section-label">Shared photographs</div><div class="tags">${p.friendUploads.map(x=>`<a href="${safe(x.src)}" target="_blank" rel="noopener"><img src="${safe(x.src)}" alt="Shared by ${safe(x.name)}" style="width:92px;height:92px;object-fit:cover" /></a>`).join('')}</div>`:''}
 </div><div class="editor-side">
  <div class="section-label">Comments · ${p.comments.length}</div>
  <div class="comments-panel">${p.comments.map(c=>`<div class="comment"><strong>${safe(c.name)}</strong><p>${safe(c.text)}</p></div>`).join('')||`<div class="inline-note">No comments yet.</div>`}</div>
 </div></div>`}

function render() {
  let dialog = '';
  if (modal) {
    const form = modal.type === 'auth' ? authModal() : photoModal();
    dialog = `<div class="modal-backdrop"><section class="modal ${modal.type === 'photo' ? 'wide' : ''}" role="dialog" aria-modal="true" aria-label="${safe(modal.type)}">
      <button class="icon-button modal-close" data-action="close" aria-label="Close">×</button>${form}</section></div>`;
  }
  document.title = store.content.title;
  document.querySelector('#app').innerHTML = (session ? gallery() : entry()) + dialog;
  document.body.style.overflow = modal ? 'hidden' : '';
  document.querySelector('.modal input:not([type=file]), .modal-close')?.focus({preventScroll: true});
}

async function bootstrap() {
  const [theme, identity, copy] = await Promise.all([
    fetch('/theme.json').then(r => r.json()), request('session'), request('entry'),
  ]);
  for (const [key, color] of Object.entries(theme.colors)) {
    if (/^#[0-9a-f]{6}$/i.test(color)) document.documentElement.style.setProperty('--' + key, color);
  }
  session = identity.session;
  store = {content: {...DEFAULT_CONTENT, ...copy}, editions: [], draft: null, permissions: {}};
  if (session) await refreshGallery();
  render();
}

async function perform(action) {
  if (busy) return;
  busy = true;
  document.querySelector('#app').setAttribute('aria-busy', 'true');
  try {
    await action();
  } catch (error) {
    // A second tab may have signed out or rotated the CSRF cookie.
    if (error.status === 401 || error.status === 403) {
      const fresh = await request('session').catch(() => null);
      if (fresh && !fresh.session && session) {
        modal = null;
        await bootstrap();
      }
    }
    notice(error.message || 'Unable to reach the gallery.');
  } finally {
    busy = false;
    document.querySelector('#app').removeAttribute('aria-busy');
  }
}

async function onAction(el) {
  switch (el.dataset.action) {
    case 'close': modal = null; break;
    case 'auth': modal = {type: 'auth', role: el.dataset.role}; break;
    case 'logout':
      await request('auth/logout', {method: 'POST'});
      modal = null;
      selected = null;
      category = 'friends';
      await bootstrap();
      return;
    case 'edition': selected = el.dataset.id; category = 'friends'; break;
    case 'category': category = el.dataset.cat; break;
    case 'photo': modal = {type: 'photo', edId: edition().id, cat: category, index: Number(el.dataset.index)}; break;
  }
  render();
}

document.addEventListener('click', event => {
  if (event.target.classList.contains('modal-backdrop') && !busy) { modal = null; render(); return; }
  const button = event.target.closest('[data-action]');
  if (button) perform(() => onAction(button));
});

document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && modal && !busy) { modal = null; render(); }
  if (event.key !== 'Tab' || !modal) return;
  const controls = [...document.querySelectorAll('.modal button:not(:disabled), .modal input:not(:disabled), .modal textarea, .modal a[href]')];
  const edge = event.shiftKey ? controls[0] : controls.at(-1);
  if (document.activeElement === edge) {
    event.preventDefault();
    (event.shiftKey ? controls.at(-1) : controls[0])?.focus();
  }
});

document.addEventListener('submit', event => {
  event.preventDefault();
  const form = event.target;
  perform(async () => {
    const data = Object.fromEntries(new FormData(form));
    if (form.id === 'auth-form') {
      const role = form.dataset.role;
      const visitor = role === 'visitor';
      const identity = await request(visitor ? 'auth/visitor' : 'auth/login', {
        method: 'POST', json: visitor ? {name: data.name} : {role, email: data.email, password: data.password},
      });
      session = identity.session;
      await refreshGallery();
      modal = null;
      render();
    }
  });
});

function start() {
  bootstrap().catch(() => {
    document.querySelector('#app').innerHTML = '<main class="shell"><h1>Gallery unavailable</h1><button class="btn" id="retry">Try again</button></main>';
    document.querySelector('#retry').addEventListener('click', start);
  });
}
start();
