'use strict';
const { app, BrowserWindow, ipcMain, dialog, shell, Menu } = require('electron');
const path = require('path');
const fs = require('fs');
const { pathToFileURL } = require('url');
const { listZip, extractZip } = require('./zip');
const upd = require('./update');

const VIDEO_EXT = ['mp4', 'm4v', 'mov', 'mkv', 'webm', 'ogv'];
const SPIEL_EXT = ['hdspiel', 'json', 'csv'];

let win = null;
let pendingOpen = null;
let dirty = false;
let forceClose = false;

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
}

function fileFromArgv(argv) {
  const args = argv.slice(app.isPackaged ? 1 : 2);
  for (const a of args) {
    if (!a || a.startsWith('-')) continue;
    const ext = path.extname(a).slice(1).toLowerCase();
    if ((VIDEO_EXT.includes(ext) || SPIEL_EXT.includes(ext) || ext === 'zip') && fs.existsSync(a)) return path.resolve(a);
  }
  return null;
}

function recentFile() { return path.join(app.getPath('userData'), 'zuletzt.json'); }
function readRecent() {
  try { return JSON.parse(fs.readFileSync(recentFile(), 'utf8')).filter(r => r && r.path && fs.existsSync(r.path)); }
  catch { return []; }
}
function addRecent(entry) {
  const list = readRecent().filter(r => r.path !== entry.path);
  list.unshift({ ...entry, geoeffnet: new Date().toISOString() });
  try { fs.writeFileSync(recentFile(), JSON.stringify(list.slice(0, 8), null, 2)); } catch {}
}

function settingsFile() { return path.join(app.getPath('userData'), 'einstellungen.json'); }

function createWindow() {
  win = new BrowserWindow({
    width: 1500,
    height: 920,
    minWidth: 980,
    minHeight: 640,
    backgroundColor: '#0a0e0c',
    title: 'Highlight Desk Viewer',
    icon: path.join(__dirname, 'build', 'icon.png'),
    show: false,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
      backgroundThrottling: false
    }
  });
  Menu.setApplicationMenu(null);
  win.loadFile(path.join(__dirname, 'renderer', 'index.html'));
  win.once('ready-to-show', () => { win.maximize(); win.show(); });
  win.webContents.setWindowOpenHandler(({ url }) => { shell.openExternal(url); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e) => e.preventDefault());

  win.on('close', (e) => {
    if (!dirty || forceClose) return;
    const r = dialog.showMessageBoxSync(win, {
      type: 'question',
      buttons: ['Speichern', 'Nicht speichern', 'Abbrechen'],
      defaultId: 0,
      cancelId: 2,
      title: 'Highlight Desk Viewer',
      message: 'Es gibt ungespeicherte Änderungen an Tags oder Zeichnungen.',
      detail: 'Sollen die Änderungen vor dem Beenden gespeichert werden?'
    });
    if (r === 2) { e.preventDefault(); return; }
    if (r === 0) {
      e.preventDefault();
      win.webContents.send('save-and-close');
      return;
    }
    forceClose = true;
  });
  win.on('enter-full-screen', () => win.webContents.send('fullscreen', true));
  win.on('leave-full-screen', () => win.webContents.send('fullscreen', false));
}

app.on('second-instance', (_e, argv) => {
  const f = fileFromArgv(argv);
  if (win) {
    if (win.isMinimized()) win.restore();
    win.focus();
    if (f) win.webContents.send('open-path', f);
  }
});

app.whenReady().then(() => {
  pendingOpen = fileFromArgv(process.argv);
  createWindow();
  setTimeout(updateLoop, 15000);
});
app.on('window-all-closed', () => app.quit());

/* ---------- Laden ---------- */

function findVideoNextTo(file) {
  const dir = path.dirname(file);
  const base = path.basename(file).replace(/\.(hdspiel|json|csv)$/i, '').replace(/\.tags$/i, '');
  for (const ext of VIDEO_EXT) {
    for (const e of [ext, ext.toUpperCase()]) {
      const p = path.join(dir, base + '.' + e);
      if (fs.existsSync(p)) return p;
    }
  }
  const vids = fs.readdirSync(dir).filter(n => VIDEO_EXT.includes(path.extname(n).slice(1).toLowerCase()));
  if (vids.length === 1) return path.join(dir, vids[0]);
  return null;
}

function findSpielNextTo(video) {
  const dir = path.dirname(video);
  const base = path.basename(video, path.extname(video));
  const cands = [base + '.hdspiel', base + '.tags.json', base + '.json', base + '.csv'];
  for (const c of cands) {
    const p = path.join(dir, c);
    if (fs.existsSync(p)) return p;
  }
  const spiele = fs.readdirSync(dir).filter(n => /\.hdspiel$/i.test(n));
  for (const s of spiele) {
    try {
      const d = JSON.parse(fs.readFileSync(path.join(dir, s), 'utf8'));
      if (d && d.video && path.basename(d.video).toLowerCase() === path.basename(video).toLowerCase()) return path.join(dir, s);
    } catch {}
  }
  return null;
}

function loadPath(p) {
  p = path.resolve(p);
  const ext = path.extname(p).slice(1).toLowerCase();
  let spielPath = null, videoPath = null, raw = null, rawType = null;

  if (VIDEO_EXT.includes(ext)) {
    videoPath = p;
    spielPath = findSpielNextTo(p);
  } else if (SPIEL_EXT.includes(ext)) {
    spielPath = p;
  } else {
    throw new Error('Dieser Dateityp wird nicht unterstützt: .' + ext);
  }

  if (spielPath) {
    raw = fs.readFileSync(spielPath, 'utf8');
    rawType = path.extname(spielPath).slice(1).toLowerCase() === 'csv' ? 'csv' : 'json';
    if (!videoPath && rawType === 'json') {
      try {
        const d = JSON.parse(raw.replace(/^﻿/, ''));
        const v = d && (d.video || d.videoDatei || d.datei || d.file);
        if (v) {
          const cand = path.isAbsolute(v) ? v : path.join(path.dirname(spielPath), v);
          if (fs.existsSync(cand)) videoPath = cand;
          else {
            const alt = path.join(path.dirname(spielPath), path.basename(v));
            if (fs.existsSync(alt)) videoPath = alt;
          }
        }
      } catch {}
    }
    if (!videoPath) videoPath = findVideoNextTo(spielPath);
  }

  const result = {
    spielPath,
    savePath: spielPath && /\.hdspiel$/i.test(spielPath) ? spielPath : null,
    videoPath,
    videoUrl: videoPath ? pathToFileURL(videoPath).href : null,
    videoName: videoPath ? path.basename(videoPath) : null,
    raw,
    rawType,
    folder: path.dirname(spielPath || videoPath)
  };
  if (!result.savePath) {
    const base = videoPath || spielPath;
    const stem = path.basename(base).replace(/\.(tags\.json|json|csv|[a-z0-9]+)$/i, '');
    result.suggestedSavePath = path.join(path.dirname(base), stem + '.hdspiel');
  }
  addRecent({ path: p, name: path.basename(p) });
  return result;
}

ipcMain.handle('initial-file', () => { const f = pendingOpen; pendingOpen = null; return f; });

ipcMain.handle('open-dialog', async () => {
  const r = await dialog.showOpenDialog(win, {
    title: 'Spiel öffnen',
    properties: ['openFile'],
    filters: [
      { name: 'Spiel, Viewer-Paket oder Video', extensions: ['zip', ...SPIEL_EXT, ...VIDEO_EXT] },
      { name: 'Viewer-Paket (ZIP)', extensions: ['zip'] },
      { name: 'Highlight Desk Spiel', extensions: ['hdspiel'] },
      { name: 'Video', extensions: VIDEO_EXT },
      { name: 'Alle Dateien', extensions: ['*'] }
    ]
  });
  if (r.canceled || !r.filePaths.length) return null;
  return r.filePaths[0];
});

ipcMain.handle('pick-video', async (_e, folder) => {
  const r = await dialog.showOpenDialog(win, {
    title: 'Spielvideo auswählen',
    defaultPath: folder || undefined,
    properties: ['openFile'],
    filters: [{ name: 'Video', extensions: VIDEO_EXT }]
  });
  if (r.canceled || !r.filePaths.length) return null;
  const v = r.filePaths[0];
  return { videoPath: v, videoUrl: pathToFileURL(v).href, videoName: path.basename(v) };
});

/* ---------- Viewer-Paket (ZIP) ---------- */

function canWrite(dir) {
  try {
    fs.mkdirSync(dir, { recursive: true });
    const t = path.join(dir, '.hdv-test-' + process.pid);
    fs.writeFileSync(t, 'x');
    fs.unlinkSync(t);
    return true;
  } catch { return false; }
}
function freeBytes(dir) {
  try { const s = fs.statfsSync(dir); return s.bavail * s.bsize; } catch { return Infinity; }
}

async function unpackZip(zipPath) {
  const entries = listZip(zipPath).filter((e) => !e.dir);
  if (!entries.length) throw new Error('Die ZIP-Datei ist leer.');
  const total = entries.reduce((a, e) => a + e.usize, 0);
  const tops = new Set(entries.map((e) => e.name.replace(/\\/g, '/').split('/').filter(Boolean)[0]));
  const hasFolder = tops.size === 1 && entries.every((e) => e.name.replace(/\\/g, '/').split('/').filter(Boolean).length > 1);
  const stem = path.basename(zipPath).replace(/\.zip$/i, '').replace(/ Viewer-Paket$/i, '').trim() || 'Spiel';

  // 1. Wahl: neben der ZIP-Datei, sonst im Benutzerordner
  const bases = [path.dirname(zipPath), path.join(app.getPath('userData'), 'Pakete')];
  let dest = null;
  for (const base of bases) {
    const d = hasFolder ? base : path.join(base, stem);
    if (!canWrite(hasFolder ? base : d)) continue;
    if (freeBytes(base) < total + 50 * 1024 * 1024) continue;
    dest = d; break;
  }
  if (!dest) {
    throw new Error('Zum Entpacken ist nicht genug freier Speicher vorhanden (benötigt etwa ' + Math.ceil(total / 1e9 * 10) / 10 + ' GB).');
  }
  const send = (done, all) => { if (win) win.webContents.send('unpack-progress', { done, total: all, name: path.basename(zipPath) }); };
  send(0, total);
  const written = await extractZip(zipPath, dest, send);
  send(total, total);
  const pick = (re) => written.find((f) => re.test(f));
  const target = pick(/\.hdspiel$/i) || pick(/\.(json|csv)$/i) || written.find((f) => VIDEO_EXT.includes(path.extname(f).slice(1).toLowerCase()));
  if (!target) throw new Error('Im Paket wurde weder eine .hdspiel-Datei noch ein Video gefunden.');
  return target;
}

ipcMain.handle('load-path', async (_e, p) => {
  try {
    if (/\.zip$/i.test(p)) p = await unpackZip(p);
    return { ok: true, data: loadPath(p) };
  }
  catch (err) { return { ok: false, error: err.message }; }
});

ipcMain.handle('recent', () => readRecent());

ipcMain.handle('save-spiel', async (_e, { savePath, suggestedSavePath, videoPath, data, saveAs }) => {
  let target = savePath;
  if (!target || saveAs) {
    const r = await dialog.showSaveDialog(win, {
      title: 'Spiel speichern',
      defaultPath: target || suggestedSavePath,
      filters: [{ name: 'Highlight Desk Spiel', extensions: ['hdspiel'] }]
    });
    if (r.canceled || !r.filePath) return { ok: false, canceled: true };
    target = r.filePath;
  }
  try {
    const out = { ...data };
    if (videoPath) {
      const rel = path.relative(path.dirname(target), videoPath);
      out.video = rel.startsWith('..') || path.isAbsolute(rel) ? videoPath : rel.split(path.sep).join('/');
    }
    fs.writeFileSync(target, JSON.stringify(out, null, 2), 'utf8');
    addRecent({ path: target, name: path.basename(target) });
    return { ok: true, savePath: target };
  } catch (err) {
    return { ok: false, error: err.message };
  }
});

ipcMain.handle('save-png', async (_e, { dataUrl, name, folder }) => {
  const r = await dialog.showSaveDialog(win, {
    title: 'Standbild speichern',
    defaultPath: path.join(folder || app.getPath('pictures'), name),
    filters: [{ name: 'PNG-Bild', extensions: ['png'] }]
  });
  if (r.canceled || !r.filePath) return { ok: false };
  fs.writeFileSync(r.filePath, Buffer.from(dataUrl.split(',')[1], 'base64'));
  return { ok: true, path: r.filePath };
});

ipcMain.handle('show-in-folder', (_e, p) => { if (p) shell.showItemInFolder(p); });
ipcMain.handle('set-dirty', (_e, v) => { dirty = !!v; });
ipcMain.handle('close-now', () => { forceClose = true; if (win) win.close(); });
ipcMain.handle('toggle-fullscreen', () => { if (win) win.setFullScreen(!win.isFullScreen()); return win && win.isFullScreen(); });
ipcMain.handle('set-fullscreen', (_e, v) => { if (win) win.setFullScreen(!!v); });
ipcMain.handle('app-version', () => app.getVersion());

/* ---------- Nutzungshinweis: Zustimmungen pro Paket auf diesem Gerät ---------- */
function consentFile() { return path.join(app.getPath('userData'), 'nutzungshinweis-zustimmungen.json'); }
function readConsent() { try { return JSON.parse(fs.readFileSync(consentFile(), 'utf8')) || {}; } catch { return {}; } }
ipcMain.handle('consent-get', () => readConsent());
ipcMain.handle('consent-set', (_e, id, eintrag) => {
  const all = readConsent();
  all[String(id)] = { ...eintrag, viewer: app.getVersion() };
  try { fs.writeFileSync(consentFile(), JSON.stringify(all, null, 2)); return true; } catch { return false; }
});
ipcMain.handle('consent-user', () => { try { return require('os').userInfo().username; } catch { return ''; } });
ipcMain.handle('load-settings', () => { try { return JSON.parse(fs.readFileSync(settingsFile(), 'utf8')); } catch { return {}; } });
ipcMain.handle('save-settings', (_e, s) => { try { fs.writeFileSync(settingsFile(), JSON.stringify(s, null, 2)); } catch {} });

/* ---------- Updates über GitHub Releases (Tags viewer-vX.Y.Z) ---------- */
const UPD_API = (process.env.HD_UPDATE_API || 'https://api.github.com').replace(/\/+$/, '');
// Portable läuft aus %LOCALAPPDATA%\Highlight Desk Viewer\Programm\<Version> und zeigt nur einen Link
const PORTABLE = !app.isPackaged || process.env.HD_UPDATE_PORTABLE === '1' ||
  path.resolve(process.execPath).toLowerCase().startsWith(path.join(process.env.LOCALAPPDATA || '-', 'Highlight Desk Viewer', 'Programm').toLowerCase());
const UPD = { info: null, busy: false, portable: PORTABLE };

function updateEnabled() {
  try { return JSON.parse(fs.readFileSync(settingsFile(), 'utf8')).updateCheck !== false; } catch { return true; }
}
function updateSend() { if (win) win.webContents.send('update-info', UPD); }
async function updateCheck() {
  if (!updateEnabled()) { UPD.info = null; updateSend(); return; }
  try { UPD.info = await upd.check(UPD_API, app.getVersion()); updateSend(); }
  catch (e) { console.log('Update-Prüfung:', e.message); } // kein Netz: still weiter
}
function updateLoop() { updateCheck(); setTimeout(updateLoop, 6 * 3600 * 1000); }

ipcMain.handle('update-state', () => UPD);
ipcMain.handle('update-check', () => updateCheck());
ipcMain.handle('update-install', async (_e, playing) => {
  const info = UPD.info;
  if (!info) return { ok: false, error: 'Kein neues Update gefunden.' };
  if (UPD.portable) return { ok: false, error: 'Die portable Version aktualisiert sich nicht selbst. Bitte die neue Version herunterladen.' };
  if (playing) return { ok: false, error: 'Bitte zuerst das Video anhalten.' };
  if (dirty) return { ok: false, error: 'Es gibt ungespeicherte Änderungen. Bitte zuerst speichern.' };
  if (UPD.busy) return { ok: false, error: 'Das Update läuft schon.' };
  UPD.busy = true; updateSend();
  try {
    const exe = await upd.download(info, path.join(app.getPath('userData'), 'Update'));
    // Setup still (/S) mit Admin-Freigabe starten; es beendet den Viewer und startet ihn danach neu
    const q = (s) => "'" + s.replace(/'/g, "''") + "'";
    const code = await new Promise((res) => {
      const p = require('child_process').spawn('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command',
        `try { Start-Process -FilePath ${q(exe)} -ArgumentList '/S' -Verb RunAs -ErrorAction Stop; exit 0 } catch { exit 1 }`], { windowsHide: true });
      p.on('error', () => res(1));
      p.on('exit', (c) => res(c));
    });
    if (code !== 0) throw new Error('Das Setup wurde nicht gestartet. Ohne Admin-Freigabe kann der Viewer nicht aktualisiert werden.');
    forceClose = true;
    setTimeout(() => app.quit(), 1500);
    return { ok: true };
  } catch (e) {
    UPD.busy = false; updateSend();
    return { ok: false, error: 'Update fehlgeschlagen: ' + e.message + ' Der Viewer bleibt auf Version ' + app.getVersion() + '.' };
  }
});
