const {chromium}=require('playwright');const assert=require('node:assert/strict');const fs=require('node:fs');
const base=process.argv[2];
(async()=>{
 const browser=await chromium.launch({headless:true,...(process.env.FBT_BROWSER_EXECUTABLE?{executablePath:process.env.FBT_BROWSER_EXECUTABLE}:{})});
 const context=await browser.newContext({viewport:{width:390,height:844}}),page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const snapshot=async()=> (await page.request.get(base+'/api/snapshot/')).json();
 const post=async(path,data)=>{const token=(await context.cookies()).find(c=>c.name==='csrftoken').value;return page.request.post(base+path,{data,headers:{'X-CSRFToken':token}});};
 try{
  await page.goto(base+'/login/');await page.locator('[name=username]').fill('qa-admin');await page.locator('[name=password]').fill('Fictional-QA-passphrase-123!');await page.locator('form button').click();await page.locator('#overview').waitFor({state:'visible'});
  await page.locator('#upcoming-list .bill-detail').first().click();await page.locator('#detail-dialog').waitFor({state:'visible'});assert.match(await page.locator('#detail-summary').innerText(),/Primary payer/);await page.locator('#detail-dialog .close-dialog').click();
  await page.locator('[data-breakdown=personal]').click();await page.locator('#breakdown-dialog').waitFor({state:'visible'});assert.equal(await page.locator('#breakdown-rows tr').count(),3);
  await page.locator('#breakdown-rows .bill-detail').first().click();await page.locator('#detail-dialog .close-dialog').click();assert(await page.locator('#breakdown-dialog').isVisible());await page.locator('#breakdown-dialog .close-dialog').click();
  await page.locator('[data-breakdown=week]').click();assert.equal(await page.locator('#breakdown-rows tr').count(),2);await page.locator('#breakdown-dialog .close-dialog').click();
  await page.goto(base+'/app/#history');await page.locator('#history-rows .bill-detail').first().click();assert.equal(await page.locator('#detail-dialog .pay-qr').count(),0);
  const archived=(await snapshot()).bills.find(b=>b.title==='Overview paid');
  let removed=await post(`/api/manage/bill/${archived.id}/`,{action:'delete',confirmed:true,reason:'Fictional remote removal',request_key:require('node:crypto').randomUUID(),expected_version:archived.version});assert.equal(removed.status(),200);
  await page.evaluate(()=>window.dispatchEvent(new Event('focus')));await page.locator('#detail-dialog').waitFor({state:'hidden'});assert.match(await page.locator('#connection-badge').innerText(),/Home server connected/);
  const bill=(await snapshot()).bills.find(b=>b.title==='Overview water');
  await page.goto(base+`/admin/tracker/bill/${bill.id}/change/`);await page.locator('#correction-dialog').waitFor({state:'visible'});
  for(const field of ['title','amount','due_date','category','responsible','notes'])assert.equal(await page.locator(`#correction-form [name=${field}]`).count(),1);
  await page.locator('#correction-dialog .close-dialog').click();
  await page.goto(base+'/app/#overview');await page.locator('#overview .add-bill').click();await page.locator('[data-bill-type=utilities]').click();
  await page.locator('#bill-form [name=title]').fill('Keep my unfinished draft');await page.locator('#bill-form [name=amount]').fill('15');
  let response=await post('/api/bills/',{title:'Arrived from another session',amount:'5',due_date:bill.due_date,request_key:require('node:crypto').randomUUID(),visibility:'family',sharing_confirmed:true});assert.equal(response.status(),201);
  await page.evaluate(()=>window.dispatchEvent(new Event('focus')));await page.waitForTimeout(1200);
  assert.equal(await page.locator('#bill-form [name=title]').inputValue(),'Keep my unfinished draft');assert.equal(await page.locator('#bill-form [name=amount]').inputValue(),'15');assert(await page.locator('#bill-dialog').isVisible());
  assert.equal(await page.locator('#version-notice').isVisible(),false,'Bill data updates do not create application-version prompts');
  await page.locator('#bill-dialog .close-dialog').click();await page.waitForFunction(()=>document.querySelector('#upcoming-list').textContent.includes('Arrived from another session'));
  // A background snapshot must not silently advance the version of an open payment draft.
  await page.goto(base+'/app/#bills');await page.locator(`#bill-rows .pay-bill[data-id="${bill.id}"]`).click();
  const version=await page.locator('#payment-form').getAttribute('data-record-version');
  response=await post(`/api/manage/bill/${bill.id}/`,{title:bill.title,amount:'110',due_date:bill.due_date,category:bill.category,responsible:bill.responsible_id,notes:bill.notes,expected_version:bill.version,confirmed:true,reason:'Fictional concurrent correction',request_key:require('node:crypto').randomUUID(),action:'edit'});assert.equal(response.status(),200);
  await page.evaluate(()=>window.dispatchEvent(new Event('focus')));await page.waitForTimeout(1200);assert.equal(await page.locator('#payment-form').getAttribute('data-record-version'),version);assert.equal(await page.locator('#payment-form [name=amount]').inputValue(),'100.00');await page.locator('#payment-dialog .close-dialog').click();
  // Newer snapshot wins even if a previous request completes later.
  await page.goto(base+'/app/#overview');await page.locator('#overview').waitFor({state:'visible'});
  const older=await snapshot();response=await post('/api/bills/',{title:'Newest committed result',amount:'3',due_date:bill.due_date,request_key:require('node:crypto').randomUUID(),visibility:'family',sharing_confirmed:true});assert.equal(response.status(),201);const newer=await snapshot();
  let calls=0,releaseFirst,firstStarted;const firstReady=new Promise(resolve=>firstStarted=resolve),release=new Promise(resolve=>releaseFirst=resolve);
  await page.route('**/api/snapshot/',async route=>{const count=++calls;if(count===1){firstStarted();await release;await route.fulfill({json:older});}else await route.fulfill({json:newer});});
  await page.evaluate(()=>document.querySelector('#refresh-online').click());await firstReady;await page.evaluate(()=>document.querySelector('#refresh-online').click());
  await page.waitForFunction(()=>document.querySelector('#upcoming-list').textContent.includes('Newest committed result'));releaseFirst();await page.waitForTimeout(250);assert.match(await page.locator('#upcoming-list').innerText(),/Newest committed result/);await page.unroute('**/api/snapshot/');
  // No saved data: the installed public shell still launches, without a browser error.
  await page.evaluate(async()=>{await navigator.serviceWorker.ready;});await page.waitForFunction(()=>!!navigator.serviceWorker.controller);await context.setOffline(true);await page.goto(base+'/app/');await page.getByRole('heading',{name:'Not connected to your home server'}).waitFor({timeout:15000});assert.equal(await page.locator('.page:visible').count(),0);
  await page.locator('.retry-home').click();await page.waitForTimeout(250);assert(await page.locator('#loading').isVisible());
  await context.setOffline(false);await page.locator('#overview').waitFor({state:'visible'});
  // Opt-in saved data remains readable, with all financial/image actions disabled.
  await page.goto(base+'/app/#setup');await page.locator('#enable-offline').click();await page.waitForFunction(()=>localStorage.getItem('fbt-offline-enabled')==='yes');await context.setOffline(true);await page.goto(base+'/app/');await page.locator('#overview').waitFor({state:'visible',timeout:15000});assert.match(await page.locator('#connection-badge').innerText(),/Not connected/);
  await page.locator('[data-breakdown=personal]').click();await page.locator('#breakdown-rows .bill-detail').first().click();assert.equal(await page.locator('#detail-actions [data-online]:enabled').count(),0);
  fs.mkdirSync('tmp/browser-qa',{recursive:true});await page.screenshot({path:'tmp/browser-qa/overview-offline-details.png',fullPage:true});
  assert.deepEqual(errors,[]);console.log('Overview details/breakdowns, shared admin editor, cross-session draft-safe sync, and cold offline launches passed.');
 }catch(error){console.error(await page.locator('body').innerText().catch(()=>''));console.error(errors);throw error;}finally{await context.close();await browser.close();}
})().catch(e=>{console.error(e);process.exit(1);});
