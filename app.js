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
let returnFocus = null;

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
</main>`}
function gallery(){let e=edition();return `<div class="shell"><header class="nav"><div class="wordmark">${safe(store.content.title)}</div><div class="nav-right">
  <span class="role-pill">${session.role==='owner'?'Owner':session.role==='friend'?safe(session.name||'Friend'):safe(session.name)}</span>
  ${store.permissions.canEditContent ? '<button class="btn ghost small" data-action="settings">Content</button>' : ''}
  <button class="icon-button" data-action="logout" aria-label="Sign out" title="Sign out">↗</button>
 </div></header>
 <section class="masthead animate-in"><div><span class="eyebrow">✦ &nbsp; ${String(store.editions.length).padStart(2,'0')} editions</span><h1>${safe(store.content.title)}</h1></div><div class="description">${e?formatDate(e.date):''}</div></section>
 <div class="flourish" aria-hidden="true">✦ ⟡ ✦</div>
 <div class="timeline" role="tablist" aria-label="Gallery timeline">
  ${store.editions.map((ed,i)=>`<button class="date-tab ${e?.id===ed.id?'active':''}" role="tab" aria-selected="${e?.id===ed.id}" data-action="edition" data-id="${ed.id}">${formatDate(ed.date)}</button>`).join('')}
  ${store.permissions.canManageEditions ? `<button class="btn small" data-action="create">${store.draft ? 'Continue edition · '+draftCount()+'/20' : '+ New edition'}</button>` : ''}
 </div>
 ${store.permissions.canManageEditions && e ? '<div class="owner-toolbar"><button class="btn danger small" data-action="delete-edition">Delete edition</button></div>' : ''}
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
 ${p.friendUploads.length?`<div class="section-label">Shared photographs</div><div class="tags">${p.friendUploads.map(x=>`<a href="${safe(x.src)}" target="_blank" rel="noopener"><img src="${safe(x.thumb)}" alt="Shared by ${safe(x.name)}" style="width:92px;height:92px;object-fit:cover" /></a>`).join('')}</div>`:''}
 </div><div class="editor-side">
  ${p.permissions.canReplaceImage ? '<button class="btn ghost small" data-action="edit-photo">Edit photograph</button>' : ''}
  ${p.permissions.canToggleComments ? commentToggle(p) : ''}
  <div class="section-label">Comments · ${p.comments.length}</div>
  <div class="comments-panel">${p.comments.map(c=>`<div class="comment"><strong>${safe(c.name)}</strong><p>${safe(c.text)}</p></div>`).join('')||`<div class="inline-note">No comments yet.</div>`}</div>
 ${p.permissions.canComment ? `<form id="comment-form"><div class="field"><label for="comment-text">Add a comment</label><textarea id="comment-text" name="text" maxlength="1000" required></textarea></div><button class="btn small" type="submit">Post comment</button></form>` : '<div class="locked">Comments are unavailable</div>'}
 ${p.permissions.canAttach ? '<label class="image-uploader">Share one photograph<input id="friend-image" type="file" accept="image/jpeg,image/png,image/webp,image/avif"></label>' : ''}
 </div></div>`}

function commentToggle(photo) {
  return `<label class="toggle"><input id="comments-toggle" type="checkbox" ${photo.commentsEnabled ? 'checked' : ''}> Enable comments</label>`;
}

function tagEditor(photo) {
  const editing = photo.tags.find(t => t.id === modal.tagId);
  return `<div class="section-label">Tagged friends</div><div class="tags">${photo.tags.map(t => `
    <span class="tag"><span class="tag-name">${safe(t.name)}</span><span class="tag-email">${safe(t.email)}</span>
    <span class="tag-actions"><button data-action="edit-tag" data-tag-id="${t.id}">Edit tag</button>
    <button data-action="remove-tag" data-tag-id="${t.id}">Remove tag</button></span></span>`).join('')}</div>
    <form id="tag-form"><div class="field"><label for="tag-name">Friend name</label>
    <input id="tag-name" name="name" maxlength="75" value="${safe(editing?.name)}" required></div>
    <div class="field"><label for="tag-email">Private email</label><input id="tag-email" name="email" type="email" maxlength="254" value="${safe(editing?.email)}" required></div>
    <button class="btn small" type="submit">${editing ? 'Save tag' : 'Add friend'}</button>
    ${editing ? '<button class="btn small ghost" type="button" data-action="cancel-tag">Cancel</button>' : ''}</form>`;
}

function editModal(){let isDraft=modal.draft,p=isDraft?store.draft.photos[modal.cat][modal.index]:getPhoto(modal.edId,modal.cat,modal.index);if(!p)return '';return `<div class="eyebrow">${safe(label(modal.cat))}</div><h2>Edit photograph ${String(modal.index+1).padStart(2,'0')}</h2><div class="editor-layout">
 <div><img src="${safe(p.src)}" class="editor-preview" alt="Photograph to edit" />
  <label class="image-uploader" style="display:block;margin-top:12px">Replace photograph<input type="file" id="replace-image" accept="image/jpeg,image/png,image/webp,image/avif" /></label>
  ${!isDraft?`<p class="inline-note">Replacing this photograph clears its comments, friend photographs and associated tags.</p>`:''}
 </div><div>${p.permissions.canManageTags ? tagEditor(p) : ''}${p.permissions.canToggleComments ? commentToggle(p) : ''}</div></div><div class="modal-actions"><button class="btn" data-action="back-photo">Done ↗</button></div>`}
function draftCount(){return store.draft?Object.keys(LIMITS).reduce((n,cat)=>n+store.draft.photos[cat].filter(Boolean).length,0):0}
function newEditionModal(){let d=store.draft,done=draftCount(),dt=d.date;return `<div class="editor-head"><div><div class="eyebrow">Gallery owner</div><h2>New edition</h2></div><button class="btn ghost small" data-action="close">Return to gallery</button></div>
 <div class="field" style="max-width:240px"><label>Edition date</label><input id="edition-date" aria-label="Edition date" type="date" value="${safe(dt)}" /></div>
 <div class="queue-head"><div class="eyebrow">${String(done).padStart(2,'0')} / 20 photographs</div><span class="muted tiny">${20-done} remaining</span></div><div class="progress"><div style="width:${done*5}%"></div></div>
 ${Object.keys(LIMITS).map(cat=>`<section><div class="queue-categories"><h3>${safe(label(cat))}</h3><span class="section-meta">${d.photos[cat].filter(Boolean).length} / ${LIMITS[cat]}</span></div>
 <div class="queue-grid">${d.photos[cat].map((p,i)=>`<div class="queue-slot">
  <label title="Upload photograph"><input type="file" accept="image/jpeg,image/png,image/webp,image/avif" aria-label="Upload ${safe(label(cat))} slot ${i+1}" data-draft-cat="${cat}" data-draft-index="${i}" />${p?`<img src="${safe(p.thumb)}" alt="Uploaded photograph ${i+1}"/>`:`<div class="blank-slot"><span class="plus">+</span><small>${String(i+1).padStart(2,'0')}</small></div>`}</label>
  ${p?`<button style="position:absolute;bottom:6px;right:6px;padding:6px 7px;font-size:10px" class="btn small" data-action="draft-edit" data-cat="${cat}" data-index="${i}">Edit</button>`:''}
 </div>`).join('')}</div></section>`).join('')}
 <div class="queue-footer"><span class="inline-note">Every slot must contain one photograph before the edition can be published.</span><button class="btn" ${done!==20?'disabled':''} data-action="publish">Publish edition ↗</button></div>`}
function settingsModal(){return `<div class="eyebrow">Gallery owner</div><h2>Content</h2><form id="settings-form">
 <div class="field"><label for="site-title">Site title</label><input id="site-title" name="title" required maxlength="80" value="${safe(store.content.title)}" /></div>
 ${Object.keys(LIMITS).map(c=>`<div class="field"><label for="label_${c}">Category · ${safe(LABELS[c])}</label><input id="label_${c}" name="category_${c}" required maxlength="50" value="${safe(label(c))}" /></div>`).join('')}
 <div class="field"><label for="footer">Footer</label><input id="footer" name="footer" maxlength="90" value="${safe(store.content.footer)}" /></div>
 <div class="soft-rule"></div><div class="eyebrow">Entrance labels</div>
 ${['entryOwner','entryFriend','entryVisitor'].map(c=>`<div class="field"><label for="${c}">${safe(c.replace('entry',''))}</label><input id="${c}" name="${c}" maxlength="50" required value="${safe(store.content[c])}" /></div>`).join('')}
 <div class="modal-actions"><button type="button" class="btn ghost" data-action="close">Cancel</button><button class="btn" type="submit">Save changes ↗</button></div></form>`}

function dateModal() {
  const today = new Date();
  const day = [today.getFullYear(), String(today.getMonth()+1).padStart(2,'0'), String(today.getDate()).padStart(2,'0')].join('-');
  return `<h2>New edition</h2><form id="create-form"><div class="field"><label for="new-date">Edition date</label>
    <input type="date" name="date" id="new-date" value="${day}" required></div>
    <button class="btn" type="submit">Create draft</button></form>`;
}

function currentPhoto() {
  return modal?.draft ? store.draft?.photos[modal.cat]?.[modal.index] : getPhoto(modal?.edId, modal?.cat, modal?.index);
}

function restoreLocation() {
  const [, id, cat, photoId] = location.hash.split('/');
  const ed = store.editions.find(item => item.id === id);
  if (!ed || !Object.hasOwn(LIMITS, cat)) return;
  selected = ed.id;
  category = cat;
  const index = ed.photos[cat].findIndex(photo => photo?.id === photoId);
  if (index >= 0) modal = {type:'photo', edId:id, cat, index};
}

function render() {
  const previous = document.querySelector('.modal');
  const same = previous && previous.dataset.view === modal?.type;
  const scroll = same ? previous.scrollTop : 0;
  let dialog = '';
  if (modal) {
    const views = {auth: authModal, photo: photoModal, edit: editModal, create: newEditionModal, settings: settingsModal, date: dateModal};
    const form = views[modal.type]();
    dialog = `<div class="modal-backdrop"><section class="modal ${['create', 'photo', 'edit'].includes(modal.type) ? 'wide' : ''}" data-view="${modal.type}" role="dialog" aria-modal="true" aria-label="${safe(modal.type)}">
      <button class="icon-button modal-close" data-action="close" aria-label="Close">×</button>${form}</section></div>`;
  }
  document.title = store.content.title;
  const screen = session ? gallery() : entry();
  document.querySelector('#app').innerHTML = modal ? `<div inert>${screen}</div>${dialog}` : screen;
  const ed = session && edition();
  let hash = ed ? '#edition/'+ed.id+'/'+category : '';
  if (ed && !modal?.draft && ['photo','edit'].includes(modal?.type)) hash += '/' + currentPhoto().id;
  history.replaceState(null, '', location.pathname + location.search + hash);
  document.body.style.overflow = modal ? 'hidden' : '';
  const view = document.querySelector('.modal');
  if (view) {
    view.scrollTop = scroll;
    const field = view.querySelector('input:not([type=file]):not([type=checkbox])');
    (field || view.querySelector('.modal-close')).focus({preventScroll:true});
  } else if (returnFocus) {
    document.querySelector(returnFocus)?.focus({preventScroll:true});
    returnFocus = null;
  }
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
  if (session) {
    await refreshGallery();
    restoreLocation();
  }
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

function confirmChange(title, message, accept) {
  const dialog = document.createElement('dialog');
  dialog.className = 'confirm-dialog';
  dialog.setAttribute('aria-labelledby','confirm-title');
  dialog.setAttribute('aria-describedby','confirm-message');
  dialog.innerHTML = `<h2 id="confirm-title">${safe(title)}</h2><p id="confirm-message">${safe(message)}</p>
    <div class="modal-actions"><button class="btn ghost" autofocus>Cancel</button><button class="btn" value="confirm">${safe(accept)}</button></div>`;
  document.body.append(dialog);
  return new Promise(resolve => {
    dialog.addEventListener('click', event => {
      const button = event.target.closest('button');
      if (button) dialog.close(button.value);
    });
    dialog.addEventListener('close', () => {
      dialog.remove();
      resolve(dialog.returnValue === 'confirm');
    }, {once:true});
    dialog.showModal();
  });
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
    case 'settings': if (store.permissions.canEditContent) modal = {type:'settings'}; break;
    case 'create':
      if (store.permissions.canManageEditions) modal = {type: store.draft ? 'create' : 'date'};
      break;
    case 'edit-photo':
      if (currentPhoto()?.permissions.canReplaceImage) modal = {...modal, type:'edit'};
      break;
    case 'draft-edit':
      if (store.permissions.canManageEditions) modal = {type:'edit', draft:true, cat:el.dataset.cat, index:Number(el.dataset.index)};
      break;
    case 'edit-tag':
      if (currentPhoto()?.permissions.canManageTags) modal.tagId = Number(el.dataset.tagId);
      break;
    case 'cancel-tag': delete modal.tagId; break;
    case 'remove-tag': {
      const photo = currentPhoto();
      if (!photo?.permissions.canManageTags) return;
      const tag = photo.tags.find(t => t.id === Number(el.dataset.tagId));
      if (!tag || !await confirmChange('Remove tag?', `Remove ${tag.name} from this photograph? Existing comments and attachments will remain.`, 'Remove tag')) return;
      await request(`photos/${photo.id}/tags/${tag.id}`, {method:'DELETE'});
      delete modal.tagId;
      await refreshGallery();
      break;
    }
    case 'back-photo': modal = modal.draft ? {type:'create'} : {...modal, type:'photo'}; break;
    case 'publish': {
      if (!store.permissions.canManageEditions || draftCount() !== 20) return;
      const id = store.draft.id;
      await request(`editions/${id}/publish`, {method:'POST'});
      modal = null;
      selected = id;
      category = 'friends';
      await refreshGallery();
      notice('Edition published');
      break;
    }
    case 'delete-edition': {
      if (!store.permissions.canManageEditions) return;
      const ed = edition();
      if (!await confirmChange('Delete edition?', `All 20 photographs in the ${formatDate(ed.date)} edition, their tags, comments and friend attachments will be removed.`, 'Delete edition')) return;
      await request(`editions/${ed.id}`, {method:'DELETE'});
      await refreshGallery();
      notice('Edition deleted');
      break;
    }
    case 'edition': selected = el.dataset.id; category = 'friends'; break;
    case 'category': category = el.dataset.cat; break;
    case 'photo': modal = {type: 'photo', edId: edition().id, cat: category, index: Number(el.dataset.index)}; break;
  }
  render();
}

document.addEventListener('click', event => {
  if (event.target.classList.contains('modal-backdrop') && !busy) { modal = null; render(); return; }
  const button = event.target.closest('[data-action]');
  if (button) {
    if (!modal) returnFocus = Object.entries(button.dataset).map(([k,v]) =>
      `[data-${k.replace(/[A-Z]/g, c => '-'+c.toLowerCase())}="${CSS.escape(v)}"]`).join('');
    perform(() => onAction(button));
  }
});

document.addEventListener('keydown', event => {
  if (document.querySelector('.confirm-dialog[open]')) return;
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
    if (form.id === 'create-form' && store.permissions.canManageEditions) {
      await request('editions/draft', {method:'POST', json:{date:data.date}});
      await refreshGallery();
      modal = {type:'create'};
      render();
      return;
    }
    if (form.id === 'comment-form' || form.id === 'tag-form') {
      const photo = currentPhoto();
      const comment = form.id === 'comment-form';
      if (!(comment ? photo?.permissions.canComment : photo?.permissions.canManageTags)) return;
      const tagId = modal.tagId;
      const path = comment ? 'comments' : (tagId ? 'tags/'+tagId : 'tags');
      await request(`photos/${photo.id}/${path}`, {method:!comment && tagId ? 'PUT' : 'POST', json:data});
      delete modal.tagId;
      await refreshGallery();
      render();
      notice(comment ? 'Comment posted' : 'Tag saved');
      return;
    }
    if (form.id === 'settings-form' && store.permissions.canEditContent) {
      const categories = {};
      for (const cat of Object.keys(LIMITS)) {
        categories[cat] = data['category_' + cat];
        delete data['category_' + cat];
      }
      await request('content', {method:'PATCH', json:{...data, categories}});
      await refreshGallery();
      modal = null;
      render();
      notice('Content saved');
      return;
    }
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

document.addEventListener('change', event => {
  const input = event.target;
  perform(async () => {
    if (input.id === 'edition-date' && store.permissions.canManageEditions) {
      try {
        await request(`editions/${store.draft.id}`, {method:'PATCH', json:{date:input.value}});
      } catch (error) {
        input.value = store.draft.date;
        throw error;
      }
    } else if (input.id === 'comments-toggle' && currentPhoto()?.permissions.canToggleComments) {
      try {
        await request(`photos/${currentPhoto().id}/comments-enabled`, {method:'PATCH', json:{enabled:input.checked}});
      } catch (error) {
        input.checked = currentPhoto().commentsEnabled;
        throw error;
      }
    } else if (input.type === 'file' && input.files[0]) {
      const file = input.files[0];
      input.value = '';
      if (input.dataset.draftCat && store.permissions.canManageEditions) {
        const slot = Number(input.dataset.draftIndex) + 1;
        await request(`editions/${store.draft.id}/slots/${input.dataset.draftCat}/${slot}`, {method:'PUT', file});
      } else if (input.id === 'friend-image' && currentPhoto()?.permissions.canAttach) {
        await request(`photos/${currentPhoto().id}/friend-upload`, {method:'POST', file});
      } else if (input.id === 'replace-image' && currentPhoto()?.permissions.canReplaceImage) {
        if (!modal.draft && !await confirmChange('Replace photograph?', 'Its tags, comments and friend attachments will be removed. The slot will stay in place.', 'Replace photograph')) return;
        await request(`photos/${currentPhoto().id}/image`, {method:'PUT', file});
      } else return;
    } else return;
    await refreshGallery();
    render();
    notice('Saved');
  });
});

function start() {
  bootstrap().catch(() => {
    document.querySelector('#app').innerHTML = '<main class="shell"><h1>Gallery unavailable</h1><button class="btn" id="retry">Try again</button></main>';
    document.querySelector('#retry').addEventListener('click', start);
  });
}
start();
