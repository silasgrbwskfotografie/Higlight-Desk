'use strict';
// Update über GitHub Releases (Tags viewer-vX.Y.Z), nach dem Muster von Highlight Desk 2.54.0.
// Nur Node (fetch, fs), damit es ohne Electron getestet werden kann: node update.test.js
const fs = require('fs');
const path = require('path');

const REPO = 'silasgrbwskfotografie/Higlight-Desk';
const PREFIX = 'viewer-v';

function ver(v) {
  const p = String(v || '').trim().replace(/^v/, '').split('.');
  return p.every((x) => /^\d+$/.test(x)) ? p.map(Number) : [];
}
function newer(a, b) { // a > b, als Zahlen (2.10.0 > 2.9.0)
  const x = ver(a), y = ver(b);
  if (!x.length) return false;
  for (let i = 0; i < Math.max(x.length, y.length); i++) {
    if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  }
  return false;
}

function setupName(v) { return `Highlight-Desk-Viewer-Setup-${v}.exe`; }

// Neuestes Release mit eigenem Präfix, kein Entwurf, keine Vorabversion. null = nichts Neueres.
function pick(releases, current) {
  let best = null;
  for (const r of Array.isArray(releases) ? releases : []) {
    const tag = String((r && r.tag_name) || '');
    if (!tag.startsWith(PREFIX) || r.draft || r.prerelease) continue;
    const v = tag.slice(PREFIX.length);
    if (!ver(v).length) continue;
    if (!best || newer(v, best.version)) best = { version: v, tag, url: r.html_url || '', assets: r.assets || [] };
  }
  if (!best || !newer(best.version, current)) return null;
  const a = best.assets.find((x) => x && x.name === setupName(best.version));
  best.setup = a ? { name: a.name, size: a.size, url: a.browser_download_url } : null;
  delete best.assets;
  return best;
}

async function check(api, current) {
  const r = await fetch(`${api}/repos/${REPO}/releases?per_page=30`, {
    headers: { 'User-Agent': 'HighlightDeskViewer/' + current, Accept: 'application/vnd.github+json' },
    signal: AbortSignal.timeout(15000)
  });
  if (!r.ok) throw new Error('GitHub antwortet mit ' + r.status);
  return pick(await r.json(), current);
}

// Lädt das Setup nach dir und prüft Name, Größe und Exe-Kopf. Gibt den Pfad zurück.
async function download(info, dir) {
  const a = info.setup;
  if (!a || a.name !== setupName(info.version) || !a.url) throw new Error('Im Release fehlt die Datei ' + setupName(info.version) + '.');
  fs.mkdirSync(dir, { recursive: true });
  for (const n of fs.readdirSync(dir)) if (n !== a.name) try { fs.unlinkSync(path.join(dir, n)); } catch {}
  const r = await fetch(a.url, { headers: { 'User-Agent': 'HighlightDeskViewer' }, signal: AbortSignal.timeout(15 * 60000) });
  if (!r.ok) throw new Error('Download fehlgeschlagen (' + r.status + ').');
  const buf = Buffer.from(await r.arrayBuffer());
  if (buf.length !== a.size) throw new Error(`Die Datei ist unvollständig (${buf.length} statt ${a.size} Bytes).`);
  if (buf.length < 1024 || buf[0] !== 0x4d || buf[1] !== 0x5a) throw new Error('Die heruntergeladene Datei ist kein gültiges Setup.');
  const out = path.join(dir, a.name);
  fs.writeFileSync(out + '.part', buf);
  fs.renameSync(out + '.part', out);
  return out;
}

module.exports = { REPO, PREFIX, newer, pick, check, download, setupName };
