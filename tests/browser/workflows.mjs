import assert from 'node:assert/strict';
import {chromium} from 'playwright';

const {TEST_URL, TEST_PASSWORD, TEST_IMAGE} = process.env;
if (new URL(TEST_URL).hostname !== '127.0.0.1') throw Error('These checks require disposable loopback data.');
const browser = await chromium.launch();
const errors = [];

async function open(viewport) {
  const context = await browser.newContext({viewport, hasTouch:viewport.width === 820});
  const page = await context.newPage();
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(TEST_URL);
  return page;
}
async function ready(page) {
  await page.locator('#app:not([aria-busy])').waitFor({state:'attached'});
}
async function signIn(page, role) {
  const labels = {owner:'Gallery owner', friend:'Friends', visitor:'Visitor'};
  await page.getByRole('button', {name:labels[role]}).click();
  if (role === 'visitor') {
    await page.locator('#visitor-name').fill('Reviewer');
  } else {
    await page.locator('#auth-email').fill(role + '@example.test');
    await page.locator('#auth-password').fill(TEST_PASSWORD);
  }
  await page.getByRole('button', {name:'Enter gallery'}).click();
  await page.getByRole('button', {name:'Sign out'}).waitFor();
  await ready(page);
}
async function upload(page, input) {
  await input.setInputFiles(TEST_IMAGE);
  await ready(page);
}
async function fits(page) {
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'page width');
  const dialog = page.getByRole('dialog');
  if (await dialog.count()) assert(await dialog.evaluate(el => el.scrollWidth <= el.clientWidth + 1), 'dialog width');
}
async function checkScrollingArt(page, mobile) {
  const prior = page.viewportSize();
  const tile = mobile ? 876 : 941;
  await page.setViewportSize({width:mobile ? 449 : 1672, height:850});
  const style = await page.evaluate(() => {
    const css = getComputedStyle(document.body);
    return [css.backgroundImage, css.backgroundRepeat, css.backgroundSize, css.backgroundAttachment];
  });
  assert(style[0].includes(mobile ? 'crimson-scroll-mobile.webp' : 'crimson-scroll-desktop.webp'));
  assert.deepEqual(style.slice(1), ['repeat-y', '100% auto', 'scroll']);
  // Extend only the disposable page so both viewports span two complete tiles.
  await page.evaluate(tile => {
    document.body.style.minHeight = (innerHeight+2*tile)+'px';
    document.documentElement.style.scrollBehavior = 'auto';
  }, tile);
  const sample = async y => {
    await page.evaluate(y=>scrollTo(0,y), y);
    await page.waitForFunction(y=>scrollY===y,y);
    return page.screenshot({clip:{x:2,y:100,width:24,height:160},animations:'disabled'});
  };
  const top = await sample(0);
  assert(!top.equals(await sample(Math.floor(tile/3))), 'artwork moves with vertical scrolling');
  assert(top.equals(await sample(tile)), 'artwork repeats after one proportionally scaled tile');
  await page.evaluate(()=>{scrollTo(0,0); document.body.style.minHeight=''; document.documentElement.style.scrollBehavior='';});
  await page.setViewportSize(prior);
}
async function confirmAction(page, accept, action) {
  const dialog = page.waitForEvent('dialog').then(async d => {
    assert.match(d.message(), /tags/i);
    assert.match(d.message(), /comments/i);
    assert.match(d.message(), /attachments/i);
    await (accept ? d.accept() : d.dismiss());
  });
  await Promise.all([dialog, action()]);
  await ready(page);
}
try {
  const owner = await open({width:1440,height:900});
  await checkScrollingArt(owner,false);
  await signIn(owner, 'owner');
  await owner.getByRole('button', {name:'Content',exact:true}).click();
  await owner.locator('[name=category_friends]').fill('Portraits');
  await owner.locator('[name=entryVisitor]').fill('Visitor');
  await owner.getByRole('button', {name:'Save changes'}).click();
  await owner.getByRole('button', {name:'New edition'}).click();
  await owner.getByRole('button', {name:'Create draft'}).click();
  const slot = (category,index) => owner.locator(`[data-draft-cat="${category}"][data-draft-index="${index}"]`);
  await slot('friends',0).waitFor({state:'attached'});
  await upload(owner,slot('friends',0));
  await owner.reload();
  await owner.getByRole('button',{name:/Continue edition · 1\/20/}).click();
  for (const [cat,count] of Object.entries({friends:10,interactions:5,everything:5})) {
    for (let i=0; i<count; ++i) {
      if (cat==='friends' && !i) continue;
      if (cat==='everything' && i===4) assert(await owner.getByRole('button',{name:'Publish edition'}).isDisabled());
      await upload(owner,slot(cat,i));
    }
  }
  await owner.getByRole('button',{name:'Publish edition'}).click();
  await owner.getByRole('heading',{name:'Portraits'}).waitFor();
  const visitor = await open({width:820,height:1180});
  await checkScrollingArt(visitor,true);
  await signIn(visitor,'visitor');
  await visitor.getByRole('button',{name:'Open Portraits photograph 1',exact:true}).click();
  await visitor.getByRole('heading',{name:'Photograph 01'}).waitFor();
  await fits(visitor);
  assert(await visitor.locator('.editor-preview').evaluate(img=>img.complete && img.naturalWidth>0));
  await visitor.reload();
  await visitor.getByText('Reviewer',{exact:true}).waitFor();
  await fits(visitor);
  await owner.getByRole('button',{name:'Open Portraits photograph 1',exact:true}).click();
  await owner.getByRole('button',{name:'Edit photograph'}).click();
  await confirmAction(owner,false,()=>owner.locator('#replace-image').setInputFiles(TEST_IMAGE));
  await confirmAction(owner,true,()=>owner.locator('#replace-image').setInputFiles(TEST_IMAGE));
  await owner.getByRole('button',{name:'Done'}).click();
  await owner.getByRole('button',{name:'Close',exact:true}).click();
  await confirmAction(owner,false,()=>owner.getByRole('button',{name:'Delete edition'}).click());
  await confirmAction(owner,true,()=>owner.getByRole('button',{name:'Delete edition'}).click());
  await owner.getByRole('heading',{name:'No published editions yet.'}).waitFor();
  assert.deepEqual(errors,[]);
  console.log('Passed: content, draft resume, 10/5/5 uploads and publish, iPad-sized visitor detail, refresh, replace and delete confirmations.');
} finally {
  await browser.close();
}
