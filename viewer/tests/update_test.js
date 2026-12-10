// Test der Update-Logik gegen das nachgebaute GitHub (tests/fake_github.py).
// Aufruf aus viewer/: python tests/fake_github.py 8799 &  dann  node tests/update_test.js src 8799
const assert = require('assert');
const path = require('path'), fs = require('fs'), os = require('os');
const upd = require(path.resolve(process.argv[2], 'update.js'));
const API = 'http://127.0.0.1:' + process.argv[3];
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'hdv-upd-'));
const sz = (s) => fetch(API + '/szenario/' + s);
const fails = async (p, re) => { try { await p; } catch (e) { assert.match(e.message, re); console.log('  ok Fehler:', e.message); return; } throw new Error('kein Fehler'); };
(async () => {
  assert(upd.newer('2.10.0', '2.9.0') && !upd.newer('2.9.0', '2.10.0') && !upd.newer('3.0.0', '3.0.0') && !upd.newer('x', '1.0.0'));
  console.log('ok Versionsvergleich als Zahlen');
  await sz('good');
  const i = await upd.check(API, '3.0.0');
  assert.strictEqual(i.version, '3.9.0'); assert.strictEqual(i.setup.name, 'Highlight-Desk-Viewer-Setup-3.9.0.exe');
  console.log('ok neuestes Release 3.9.0 (Entwurf, Vorabversion, desk-v, kaputter Tag ignoriert)');
  assert.strictEqual(await upd.check(API, '3.9.0'), null); assert.strictEqual(await upd.check(API, '3.10.0'), null);
  console.log('ok keine Meldung, wenn aktuell oder neuer');
  const f = await upd.download(i, dir);
  assert.strictEqual(fs.statSync(f).size, i.setup.size); console.log('ok Download über Weiterleitung, Größe stimmt');
  await sz('falscher-name'); await fails(upd.download(await upd.check(API, '3.0.0'), dir), /fehlt die Datei/);
  await sz('kurz'); await fails(upd.download(await upd.check(API, '3.0.0'), dir), /unvollständig/);
  await sz('kaputt'); await fails(upd.download(await upd.check(API, '3.0.0'), dir), /kein gültiges Setup/);
  assert(!fs.readdirSync(dir).some((n) => n.endsWith('.part'))); console.log('ok keine halben Dateien liegen geblieben');
  await fails(upd.check('http://127.0.0.1:9', '3.0.0'), /fetch failed|ECONNREFUSED/);
  console.log('ALLE TESTS OK');
})().catch((e) => { console.error('FEHLER', e); process.exit(1); });
