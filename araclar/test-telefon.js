/* Telefon arayüzü duman testi (Playwright, tarayıcıda): açılış hatasız, çekirdek üst çubuğu, ayarlarda iletişim EN SON,
   eşitleme kuralı (uzak silme → arşiv, çakışma → yedek, geri alma), klasik şema kayıtlı, Arapça RTL.
     node araclar/test-telefon.js     (PLAYWRIGHT_CORE / PLAYWRIGHT_BROWSERS_PATH isteğe bağlı) */
'use strict';
const path = require('path'), http = require('http'), fs = require('fs'), assert = require('assert');
const pw = require(process.env.PLAYWRIGHT_CORE || 'playwright-core');
const ROOT = path.join(__dirname, '..', 'telefon');
const MIME = { '.html': 'text/html', '.js': 'application/javascript', '.css': 'text/css', '.png': 'image/png', '.json': 'application/json', '.woff2': 'font/woff2' };

(async () => {
  const srv = await new Promise(res => { const s = http.createServer((q, r) => {
    const u = decodeURIComponent(q.url.split('?')[0]); const f = path.join(ROOT, u === '/' ? 'index.html' : u);
    if (!f.startsWith(ROOT) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
    r.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r);
  }).listen(0, '127.0.0.1', () => res(s)); });
  const browser = await pw.chromium.launch(process.env.CHROME ? {executablePath:process.env.CHROME} : {});
  const p = await browser.newPage({ viewport: { width: 412, height: 860 } });
  const errors = [];
  p.on('pageerror', e => errors.push(e.message));
  await p.route(/github\.com|githubusercontent|firestore|googleapis|formsubmit/, r => r.fulfill({ status: 404, body: '' }));
  await p.addInitScript(() => { localStorage.setItem('fc.onboarding.done', 'true'); });
  await p.goto('http://127.0.0.1:' + srv.address().port + '/');
  await p.waitForFunction(() => typeof App !== 'undefined' && document.querySelector('#tbHost .topbar-actions'), null, { timeout: 20000 });
  const r = await p.evaluate(async () => {
    const out = {};
    out.version = APP_VERSION;
    out.top = [...document.querySelectorAll('#tbHost .topbar-actions > *')].map(e => e.className);
    out.klasik = FC.look.schemes().includes('klasik');
    // eşitleme kuralı
    const loc = Store.treeRows('locations')[0];
    const uid = await Store.saveItem({ name: 'Matkap', quantity: 1, location: loc.uid, category: '', price: 10, currency: 'TRY', notes: '' }, []);
    const cur = Store.t.items.get(uid);
    await Store.applyRemote('items', [{ ...cur, deleted: true, photos: [], mtime: '2099-01-01T00:00:00.000Z' }]);
    out.afterDelete = Store.liveItems().filter(i => i.uid === uid).length;
    out.arsiv = Store.archiveList().map(a => a.kind + ':' + a.name);
    await Store.archiveRestore(Store.archiveList()[0].id);
    out.restored = Store.liveItems().filter(i => i.uid === uid).length;
    out.restoredDirty = Store.t.items.get(uid).dirty;
    const c2 = Store.t.items.get(uid);   // dirty (gönderilmemiş) → uzak değişiklik üstüne yazınca yedek
    await Store.applyRemote('items', [{ ...c2, name: 'Uzak', mtime: '2099-02-01T00:00:00.000Z' }]);
    out.conflict = Store.archiveList()[0].kind + ':' + Store.archiveList()[0].name;
    out.newName = Store.t.items.get(uid).name;
    // ---- 2.3.0: değişiklik geçmişi, garanti, filtre, panel, dışa aktarma, şifreli yedek, çeviri, Asistan
    const u2 = await Store.saveItem({ name: 'Kışlık mont', quantity: 2, location: loc.uid, category: '', price: 40, currency: 'USD', notes: '',
      warranty_until: todayStr(), expires_on: '' }, []);
    await Store.changeQuantity(u2, 1);
    out.log = Store.t.items.get(u2).changelog.map(e => (e.a || '') + ':' + (e.c || []).map(c => c.join('>')).join(','));
    ItemsPage.adv = { flags: ['warranty_soon'] };
    out.filtered = ItemsPage.items().map(d => d.name);
    ItemsPage.adv = {};
    App.tab = 3; App.render();
    out.panel = document.querySelectorAll('.tiles .tile').length;
    const [head, rows] = exportTable(Store.listItems({}));
    const x = xlsxBytes(head, rows, 'T');
    out.xlsx = x[0] === 0x50 && x[1] === 0x4b && rows.length;
    const enc = await ozbEncrypt(new TextEncoder().encode('merhaba'), 'pw');
    out.ozb = isOzb(enc) && new TextDecoder().decode(await ozbDecrypt(enc, 'pw'));
    try { await ozbDecrypt(enc, 'yanlis'); out.wrong = false; } catch (e) { out.wrong = e.kind; }
    const oldCfg = Zeka.cfg, oldTranslate = Zeka.translate;
    const localOnly = FC.storage.get("update.localOnly", false);
    const trace = [];
    let calls = 0;
    try {
      FC.storage.set("update.localOnly", false);
      Zeka.cfg = () => ({provider:"test", model:"office-model"});
      Zeka.translate = async () => {
        if (++calls === 2) throw Error("synthetic outage");
        return "screw";
      };
      out.routes = [];
      for (let i = 0; i < 4; i++) {
        if (i === 3) FC.storage.set("update.localOnly", true);
        out.routes.push(await Ceviri.translate("vida", "en", name => trace.push(name)));
      }
      out.translationCalls = calls;
    } finally {
      FC.storage.set("update.localOnly", localOnly);
      Zeka.cfg = oldCfg;
      Zeka.translate = oldTranslate;
    }
    out.tr = Ceviri.offline('Şarjlı matkap ve uç seti', 'tr', 'en');
    out.ask = Zeka.askOffline('Kışlık montlar nerede?', Store.listItems({})).join(' | ');
    // geri yükleme: hiçbir şey silinmez
    const backup = JSON.parse(await Store.exportAll());
    await Store.changeQuantity(u2, 5);
    const u3 = await Store.saveItem({ name: 'Sonra', quantity: 1, location: '', category: '', price: null, currency: 'USD', notes: '' }, []);
    window.ask = async () => true;
    await restoreBackup(new TextEncoder().encode(JSON.stringify(backup)));
    out.restoreQty = Store.t.items.get(u2).quantity;
    out.restoreKeeps = !!Store.t.items.get(u3) && !Store.t.items.get(u3).deleted;
    out.restoreLog = Store.t.items.get(u2).changelog.slice(-1)[0].a;
    App.tab = 2; App.render();
    const cards = [...document.querySelectorAll('.org-settings > *')];
    out.lastCard = cards[cards.length - 1].getAttribute('data-card') || cards[cards.length - 1].className + '|' + cards[cards.length - 1].textContent.slice(0, 40);
    out.firstCard = cards[0].textContent.slice(0, 30);
    FC.i18n.set('ar');
    await new Promise(r => setTimeout(r, 300));
    out.dir = document.documentElement.dir; out.lang = I18N.lang;
    return out;
  });
  console.log(JSON.stringify(r, null, 1));
  const want = fs.readFileSync(path.join(__dirname, '..', 'masaustu', 'organizer', '__init__.py'), 'utf8').match(/__version__ = "([^"]+)"/)[1];
  assert.strictEqual(r.version, want, 'telefon ve masaüstü aynı sürüm');
  assert.ok(r.top.some(c => /sync-act/.test(c)) && r.top.some(c => /lan-act/.test(c)) && r.top.some(c => /top-act-wrap/.test(c)), 'Eşitle · Wi-Fi · Güncelle');
  const iS = r.top.findIndex(c => /sync-act/.test(c)), iL = r.top.findIndex(c => /lan-act/.test(c)), iU = r.top.findIndex(c => /top-act-wrap/.test(c));
  assert.ok(iS < iL && iL < iU, 'sıra: Eşitle · Wi-Fi · Güncelle');
  assert.ok(r.klasik, 'klasik şema');
  assert.strictEqual(r.afterDelete, 0); assert.deepStrictEqual(r.arsiv, ['silindi:Matkap']);
  assert.strictEqual(r.restored, 1); assert.strictEqual(r.restoredDirty, true);
  assert.strictEqual(r.conflict, 'cakisma:Matkap'); assert.strictEqual(r.newName, 'Uzak');
  assert.ok(/Admin|contact|iletişim/i.test(r.lastCard), 'Admin ile iletişim EN SON: ' + r.lastCard);
  assert.ok(/Görünüm/.test(r.firstCard), 'Görünüm başta: ' + r.firstCard);
  assert.strictEqual(r.dir, 'rtl'); assert.strictEqual(r.lang, 'ar');
  assert.deepStrictEqual(r.log, ['eklendi:', ':quantity>2>3'], 'değişiklik geçmişi');
  assert.deepStrictEqual(r.filtered, ['Kışlık mont'], 'gelişmiş filtre');
  assert.strictEqual(r.panel, 5, 'Ana sayfa kutucukları');
  assert.ok(r.xlsx, 'xlsx');
  assert.strictEqual(r.ozb, 'merhaba'); assert.strictEqual(r.wrong, 'wrong');
  assert.strictEqual(r.translationCalls, 3);
  assert.deepStrictEqual(r.routes, [["screw","test · office-model · online"], ["screw","Organizer sözlüğü · offline"], ["screw","test · office-model · online"], ["screw","Organizer sözlüğü · offline"]]);
  assert.strictEqual(r.tr, 'cordless drill and bit set');
  assert.ok(/Kışlık mont/.test(r.ask), 'Asistan: ' + r.ask);
  assert.strictEqual(r.restoreQty, 3); assert.ok(r.restoreKeeps, 'geri yükleme silmez'); assert.strictEqual(r.restoreLog, 'yedekten');
  assert.deepStrictEqual(errors, [], 'sayfa hataları');
  await p.evaluate(async () => {
    FC.i18n.set('tr');
    const root = await Store.addNode('locations', 'Test Balkon', '');
    const box = await Store.addNode('locations', 'Mavi Kutu', root);
    const cat = await Store.addNode('categories', 'Hırdavat Test', '');
    window.testBox = box;
    await Store.saveItem({ name: 'Şarjlı matkap', notes: 'Yedek uç', quantity: 1, location: box, category: cat }, []);
    await Store.saveItem({ name: 'Tornavida', quantity: 1, location: box }, []);
    App.tab = 0;
    App.render();
  });
  await p.locator('#page input[type=search]').fill('s\u0327arjli, yedek hirdavat Balkon›Mavi');
  await p.locator('#page .item').filter({ hasText: 'Şarjlı matkap' }).waitFor();
  await p.waitForFunction(() => document.querySelectorAll('#page .item').length === 1);
  const place = p.locator('#page .item button.loc');
  assert.match(await place.textContent(), /Test Balkon › Mavi Kutu/);
  await place.click();
  assert.strictEqual(await p.locator('#page .item').count(), 2);
  await p.locator('#page .fab').click();
  await p.locator('input[aria-label="Adı:"]').fill('Hızlı kayıt');
  await p.getByRole('button', { name: 'Kaydet', exact: true }).click();
  await p.waitForFunction(() => Store.liveItems().some(d => d.name === 'Hızlı kayıt' && d.location === window.testBox));
  const android = await browser.newPage({ viewport: { width: 412, height: 860 } });
  await android.route(/github\.com|githubusercontent|firestore|googleapis|formsubmit/, route => route.fulfill({ status: 404 }));
  await android.addInitScript(() => {
    localStorage.setItem('fc.onboarding.done', 'true');
    window.updateCalls = [];
    window.AndroidBridge = {
      httpGet(id, url) {
        window.updateCalls.push(url);
        const body = JSON.stringify({ schema: 1, app: 'organizer', version: '99.0.0', assets: {
          android: { file: 'Organizer.apk', size: 10, sha256: 'a'.repeat(64) }
        } });
        setTimeout(() => window.__fcHttp(id, { status: 200, body }), 100);
      },
      apkUpdate(plan) {
        window.updateCalls.push(JSON.parse(plan).full.url);
        window.__fcApk({ type: 'done' });
      }
    };
  });
  await android.goto('http://127.0.0.1:' + srv.address().port + '/');
  await android.locator('#tbHost .update-act').click();
  await android.waitForFunction(() => FC.updater.state().status === 'done');
  assert.deepStrictEqual(await android.evaluate(() => window.updateCalls), [
    'https://github.com/departures-mil/organizer/releases/latest/download/latest.json',
    'https://github.com/departures-mil/organizer/releases/download/v99.0.0/Organizer.apk'
  ], 'Android ilk dokunuşta denetler ve indirmeyi başlatır');
  const appUrl = 'http://127.0.0.1:' + srv.address().port + '/';
  await android.reload();
  await android.evaluate(() => FC.updater.check());
  const prompt = android.getByRole('dialog').filter({ hasText: '99.0.0' });
  await prompt.getByRole('button', { name: 'Daha sonra' }).click();
  await android.evaluate(() => FC.updater.check());
  assert.strictEqual(await prompt.count(), 0, 'aynı oturumda bildirim tekrarlanmaz');
  assert.match(await android.locator('#tbHost .update-act').getAttribute('title'), /99\.0\.0/);
  await android.goto(appUrl);
  await android.evaluate(() => FC.updater.check());
  await prompt.getByRole('button', { name: 'Şimdi güncelle' }).click();
  await android.waitForFunction(() => FC.updater.state().status === 'done');
  assert.strictEqual(await prompt.count(), 0);
  const routing = await p.evaluate(async () => {
    const sent = [];
    window.Native = {
      modelKeyHas: () => true,
      modelRequest(id, account, body) {
        sent.push(JSON.parse(body));
        window.mobileModelResult(id, JSON.stringify({choices:[{message:{content:'synthetic reply'}}]}));
      }
    };
    localStorage.setItem('mobileModel.selection', 'Qwen-4-35B-A3B-Abliterated');
    const reply = await Zeka.call('synthetic question');
    localStorage.setItem('mobileModel.selection', 'DeepSeek-V4.1-Flash-1214-UNCENSORED');
    let rejected = false;
    try { await Zeka.call('synthetic photo', 'AA=='); } catch (_) { rejected = true; }
    localStorage.removeItem('mobileModel.selection');
    const offline = !Zeka.cfg();
    localStorage.setItem('mobileModel.allowOnline.mobileModel.selection', 'yes');
    await Zeka.call('Synthetic book');
    await Zeka.call('Synthetic cover', 'AA==');
    await Zeka.call('Synthetic book');
    return {reply, rejected, models:sent.map(call => call.model), offline};
  });
  assert.deepStrictEqual(routing, {reply:'synthetic reply',rejected:true,models:['Qwen-4-35B-A3B-Abliterated','DeepSeek-V4.1-Flash-1214-UNCENSORED','Qwen-4-35B-A3B-Abliterated','DeepSeek-V4.1-Flash-1214-UNCENSORED'],offline:true});
  const transitions = await p.evaluate(async () => {
    const attempts = [];
    window.Native.modelRequest = (id, account, body) => {
      attempts.push(JSON.parse(body).model);
      window.mobileModelResult(id, '');
    };
    Lan.peer = () => 'synthetic:123';
    Lan.available = () => true;
    Lan.keyFor = async () => 'synthetic';
    Lan.post = async () => {
      attempts.push('local');
      return {model:'qwen3.5-9b', translation:'screw'};
    };
    localStorage.setItem('mobileModel.translationPeer', Lan.peer());
    FC.storage.set('update.localOnly', false);
    const interrupted = await Ceviri.translate('vida', 'en');
    FC.storage.set('update.localOnly', true);
    const offline = await Ceviri.translate('vida', 'en');
    localStorage.removeItem('mobileModel.translationPeer');
    const dictionary = await Ceviri.translate('vida', 'en');
    return {attempts, interrupted, offline, dictionary};
  });
  assert.deepStrictEqual(transitions.attempts, ['DeepSeek-V4.1-Flash-1214-UNCENSORED', 'Qwen-4-35B-A3B-Abliterated', 'local', 'local']);
  assert.deepStrictEqual(transitions.interrupted, ['screw', 'VS Code · qwen3.5-9b · offline']);
  assert.deepStrictEqual(transitions.offline, transitions.interrupted);
  assert.deepStrictEqual(transitions.dictionary, ['screw', 'Organizer sözlüğü · offline']);
  const photoPage = await browser.newPage();
  await photoPage.route(/^https:/, r => r.abort());
  await photoPage.addInitScript(() => localStorage.setItem('fc.onboarding.done', 'true'));
  await photoPage.goto(appUrl);
  await photoPage.waitForFunction(() => document.querySelector('#tbHost .org-eye'));
  const label = await photoPage.evaluate(async () => {
    const uid = await Store.addNode('locations','Synthetic Shelf','');
    const qr = qrcode(0,'M'); qr.addData(boxQrPrefix + uid); qr.make();
    const div = document.createElement('div'); div.innerHTML = qr.createImgTag(6,20);
    const bytes = await (await fetch(div.querySelector('img').src)).blob();
    const file = new File([bytes],'synthetic.gif',{type:'image/gif'});
    if ((await readBoxPhoto(file)) !== boxQrPrefix + uid) throw Error('box reader failed');
    window.Native = {modelKeyHas:()=>false};
    PhotoInput.pick = cb => cb([file]);
    itemForm();
    return Store.treePaths('locations').get(uid);
  });
  await photoPage.getByRole('button',{name:/Galeriden seç/}).first().click();
  await photoPage.getByRole('button',{name:/Fotoğraftan doldur/}).click();
  await photoPage.waitForFunction(label => document.body.innerText.includes(label) && document.body.innerText.includes('Dolduruldu'), label);
  console.log('Offline QR photo fill passed');
  await browser.close(); srv.close();
  console.log('telefon testi: TAMAM');
})().catch(e => { console.error(e); process.exit(1); });
