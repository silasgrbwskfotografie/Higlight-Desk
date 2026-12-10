/* Highlight Desk Viewer · silasgrbwsk. Fotografie */
'use strict';

(() => {
const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));
const api = window.api || null;

/* ============ Grunddaten ============ */
const TYPES = {
  fussball: ['Tor', 'Schuss aufs Tor', 'Eigentor', 'Großchance', 'Parade', 'Pfosten/Latte', 'Gelbe Karte', 'Gelb-Rot', 'Rote Karte', 'Elfmeter', 'Foul', 'Abseits', 'Eckball', 'Freistoß', 'Auswechslung', 'Spielzug', 'Analyse', 'Notiz'],
  football: ['Touchdown', 'Field Goal', 'Extrapunkt', '2-Punkte', 'Safety', 'Big Play', 'Run', 'Pass', 'Interception', 'Fumble', 'Sack', 'Penalty Flag', 'Kickoff', 'Punt', 'Spielzug', 'Analyse', 'Notiz'],
  handball: ['Tor', '7m-Tor', 'Wurf', 'Parade', '7m verworfen', 'Tempogegenstoß', '2 Minuten', 'Gelbe Karte', 'Rote Karte', 'Blaue Karte', 'Auszeit', 'Spielzug', 'Analyse', 'Notiz'],
  andere: ['Highlight', 'Punkt', 'Chance', 'Fehler', 'Spielzug', 'Analyse', 'Notiz']
};
/* Ereignisse aus dem Highlight Desk (Tagger) */
const HD_LABELS = {"tor":"Tor","schuss":"Schuss aufs Tor","eigentor":"Eigentor","chance":"Großchance","parade":"Parade","pfosten":"Pfosten/Latte","kopfball":"Kopfball","abstauber":"Abstauber","gelb":"Gelbe Karte","gelbrot":"Gelb-Rot","rot":"Rote Karte","elfer":"Elfmeter","foul":"Foul","abseits":"Abseits","toraberk":"Tor aberkannt","diskussion":"Diskussion","wechsel":"Auswechslung","ecke":"Eckball","freistoss":"Freistoß","einwurf":"Einwurf","abstoss":"Abstoß","tor7":"7m-Tor","wurf":"Wurf","fehl7":"7m verworfen","konter":"Tempogegenstoß","zeit2":"2 Minuten","blau":"Blaue Karte","siebenmeter":"Siebenmeter","passiv":"Passives Spiel","timeout":"Auszeit","freiwurf":"Freiwurf","anwurf":"Anwurf","verletzung":"Verletzung","td":"Touchdown","fg":"Field Goal","pat":"Extrapunkt","twopt":"2-Punkte","safety":"Safety","bigplay":"Big Play","int":"Interception","fumble":"Fumble","sack":"Sack","turnover":"Turnover on Downs","flag":"Penalty Flag","dq":"Disqualifikation","review":"Challenge","kickoff":"Kickoff","punt":"Punt","ret":"Return","run":"Run","pass":"Pass","defense":"Defensiv","incomplete":"Incomplete","deep":"Deep Pass","scramble":"Scramble","tfl":"Tackle for Loss","play":"Spielzug"};
function hdLabel(v) { const k = String(v || '').trim(); return HD_LABELS[k.toLowerCase()] || k; }

const TYPE_COLORS = {
  'tor': '#19b45a', 'eigentor': '#19b45a', '7m-tor': '#19b45a', 'großchance': '#f2b705', 'schuss aufs tor': '#f2b705', 'pfosten/latte': '#f2b705', 'kopfball': '#f2b705', 'abstauber': '#f2b705', 'eckball': '#38a8ff', 'auswechslung': '#b98cff', 'tor aberkannt': '#9aa3b2', 'extrapunkt': '#7be495', '2-punkte': '#7be495', 'replay': '#d0d4db', 'touchdown': '#2ee06f', 'field goal': '#7be495', 'extra point': '#a8efbb', 'safety': '#7be495', 'punkt': '#2ee06f', 'highlight': '#f5b301',
  'chance': '#f5b301', 'torschuss': '#f5b301', 'big play': '#f5b301', 'konter': '#ff9f1c', 'fehlwurf': '#ff9f1c',
  'parade': '#2ec4d6', 'ecke': '#38a8ff', 'freistoß': '#38a8ff', 'freistoss': '#38a8ff', 'elfmeter': '#a66bff', 'siebenmeter': '#a66bff', '7m': '#a66bff',
  'foul': '#ff8a3d', 'strafe': '#ff8a3d', 'penalty': '#ff8a3d', 'zeitstrafe': '#ff8a3d', 'fehler': '#ff8a3d',
  'gelbe karte': '#ffd400', 'gelb': '#ffd400', 'rote karte': '#ff3b3b', 'rot': '#ff3b3b', 'gelb-rot': '#ff6a3b', 'gelb-rote karte': '#ff6a3b',
  'interception': '#ff4d6d', 'fumble': '#ff4d6d', 'sack': '#ff4d6d', 'turnover': '#ff4d6d', 'ballverlust': '#ff4d6d',
  'abseits': '#9aa3b2', 'wechsel': '#b98cff', 'timeout': '#b98cff', 'spielzug': '#4fc3f7', 'pass': '#4fc3f7', 'lauf': '#4dd0a8',
  'punt': '#9aa3b2', 'kickoff': '#9aa3b2', 'anpfiff': '#d0d4db', 'halbzeit': '#d0d4db', 'abpfiff': '#d0d4db',
  'analyse': '#ffffff', 'notiz': '#c8ccd4'
};
const DEFAULT_SETTINGS = { pre: 3, dur: 10, autoplay: true, autostop: true, lowerThird: true, keepDrawing: false, width: 5, color: '#ff3b3b', sidebar: true, volume: 1, updateCheck: true };

const S = {
  game: emptyGame(),
  tags: [],
  file: null,
  dirty: false,
  settings: { ...DEFAULT_SETTINGS },
  filter: { q: '', team: '', types: new Set(), drawOnly: false },
  activeId: null,
  selectedId: null,
  loop: false,
  overlay: { shapes: [], tagId: null },
  history: [],
  tool: 'pointer',
  zoom: { s: 1, x: 0, y: 0 },
  fit: { w: 0, h: 0, left: 0, top: 0 },
  frameDur: 1 / 30,
  frozen: false,
  lastMedia: 0,
  version: '1.0.0'
};
let uid = 1;
const newId = () => 't' + Date.now().toString(36) + (uid++).toString(36);

function emptyGame() {
  return { nutzungshinweis: null, heim: { name: 'Heim', farbe: '#c8202f' }, gast: { name: 'Gast', farbe: '#1470b8' }, datum: '', wettbewerb: '', ergebnis: '', sportart: 'fussball', fps: null, abschnitte: [], titel: '' };
}

/* ============ Hilfsfunktionen ============ */
function fmt(t, withFrac) {
  if (!isFinite(t) || t < 0) t = 0;
  const h = Math.floor(t / 3600), m = Math.floor((t % 3600) / 60), s = Math.floor(t % 60);
  let out = (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(s).padStart(2, '0');
  if (withFrac) out += ',' + String(Math.floor((t % 1) * 10));
  return out;
}
function parseTime(v) {
  if (v == null || v === '') return NaN;
  if (typeof v === 'number') return v;
  let s = String(v).trim().replace(',', '.').replace(/[^\d:.]/g, '');
  if (!s) return NaN;
  if (s.includes(':')) {
    const parts = s.split(':').map(Number);
    if (parts.some(isNaN)) return NaN;
    return parts.reduce((acc, p) => acc * 60 + p, 0);
  }
  return parseFloat(s);
}
const num = (v) => { const n = parseFloat(String(v ?? '').replace(',', '.')); return isFinite(n) ? n : null; };
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
function typeColor(typ) {
  const k = String(typ || '').toLowerCase().trim();
  if (TYPE_COLORS[k]) return TYPE_COLORS[k];
  for (const key of Object.keys(TYPE_COLORS)) if (k.startsWith(key)) return TYPE_COLORS[key];
  let h = 0; for (const ch of k) h = (h * 31 + ch.charCodeAt(0)) % 360;
  return `hsl(${h}, 72%, 62%)`;
}
function teamShort(team) { const o = team === 'heim' ? S.game.heim : team === 'gast' ? S.game.gast : null; return o ? (o.short || o.name) : ''; }
function teamName(team) { return team === 'heim' ? S.game.heim.name : team === 'gast' ? S.game.gast.name : ''; }
function teamColor(team) { return team === 'heim' ? S.game.heim.farbe : team === 'gast' ? S.game.gast.farbe : '#8d95a3'; }
function tagEnd(tag) { return tag.zeit + (tag.dauer || S.settings.dur); }
function sortTags() { S.tags.sort((a, b) => a.zeit - b.zeit); }
function sectionFor(t) {
  const ab = S.game.abschnitte;
  let cur = null;
  for (const a of ab) if (a.start <= t + 0.001) cur = a;
  return cur;
}
function minuteAt(t, explicit) {
  if (explicit != null && explicit !== '' && explicit !== '-') {
    const s = String(explicit).trim();
    return /'$/.test(s) ? s : s + "'";
  }
  const a = sectionFor(t);
  if (!a || a.minuteStart == null) return '';
  const m = a.minuteStart + Math.floor((t - a.start) / 60) + 1;
  if (a.laenge) {
    const regEnd = a.minuteStart + a.laenge;
    if (m > regEnd) return `${regEnd}+${m - regEnd}'`;
  }
  return m + "'";
}

/* ============ Einlesen ============ */
function normTeam(v) {
  if (v == null) return '';
  const s = String(v).toLowerCase().trim();
  if (['heim', 'home', 'h', 'heimteam', 'heimmannschaft', '1'].includes(s)) return 'heim';
  if (['gast', 'away', 'g', 'a', 'gastteam', 'gastmannschaft', 'auswärts', 'auswaerts', '2'].includes(s)) return 'gast';
  for (const [key, tm] of [['heim', S.game.heim], ['gast', S.game.gast]]) {
    for (const n of [tm.name, tm.short]) { const nn = String(n || '').toLowerCase(); if (nn && nn !== key && (nn.includes(s) || s.includes(nn))) return key; }
  }
  if (s && S.game.heim.name && s === S.game.heim.name.toLowerCase()) return 'heim';
  if (s && S.game.gast.name && s === S.game.gast.name.toLowerCase()) return 'gast';
  return '';
}
function normTeamObj(v, fallbackName, fallbackColor, colorAlt) {
  if (!v) return { name: fallbackName, farbe: colorAlt || fallbackColor };
  if (typeof v === 'string') return { name: v, farbe: colorAlt || fallbackColor };
  return { name: v.name || v.titel || v.short || fallbackName, short: v.short || '', farbe: v.farbe || v.color || v.colour || colorAlt || fallbackColor };
}
function normShape(f) {
  if (!f || !Array.isArray(f.pts) || !f.pts.length) return null;
  const pts = f.pts.filter((p) => Array.isArray(p) && isFinite(p[0]) && isFinite(p[1])).map((p) => [+p[0], +p[1]]);
  if (!pts.length) return null;
  return { t: String(f.t || 'pen'), c: f.c || '#ff3b3b', w: +f.w || 5, pts, s: f.s ? String(f.s) : undefined };
}
function normTag(t) {
  if (!t || typeof t !== 'object') return null;
  const zeit = parseTime(t.zeit ?? t.videozeit ?? t.time ?? t.t ?? t.start ?? t.sekunden ?? t.seconds ?? t.timestamp ?? t.videoZeit ?? t.videozeit ?? t.position);
  if (!isFinite(zeit)) return null;
  let dauer = num(t.dauer ?? t.duration ?? t.laenge);
  const ende = parseTime(t.ende ?? t.end ?? t.bis);
  if (!dauer && isFinite(ende) && ende > zeit) dauer = ende - zeit;
  const tag = {
    id: t.id ? String(t.id) : newId(),
    zeit,
    typ: hdLabel(String(t.typ ?? t.ereignis ?? t.type ?? t.kategorie ?? t.category ?? t.label ?? t.art ?? 'Szene')),
    team: normTeam(t.team ?? t.mannschaft ?? t.seite ?? t.side),
    titel: String(t.titel ?? t.title ?? t.name ?? t.ueberschrift ?? ''),
    stand: String(t.stand ?? t.st ?? t.spielstand ?? t.score ?? ''),
    text: String(t.text ?? t.beschreibung ?? t.description ?? t.notiz ?? t.note ?? t.kommentar ?? ''),
    spieler: String(t.spieler ?? t.player ?? t.spielerin ?? t.p1 ?? ''),
    dauer: dauer || null,
    minute: (t.minute ?? t.spielminute ?? null) === '-' ? null : (t.minute ?? t.spielminute ?? null),
    zeichnung: null
  };
  const z = t.zeichnung || t.drawing;
  if (z && Array.isArray(z.formen || z.shapes)) {
    const formen = (z.formen || z.shapes).map(normShape).filter(Boolean);
    const zz = parseTime(z.zeit ?? z.time);
    if (formen.length) tag.zeichnung = { zeit: isFinite(zz) ? zz : zeit, formen };
  }
  return tag;
}
function parseCSV(text) {
  const lines = text.replace(/^﻿/, '').split(/\r?\n/).filter((l) => l.trim());
  if (!lines.length) return [];
  const head = lines[0];
  const delim = [';', '\t', ','].sort((a, b) => head.split(b).length - head.split(a).length)[0];
  const split = (line) => {
    const out = []; let cur = ''; let q = false;
    for (let i = 0; i < line.length; i++) {
      const c = line[i];
      if (q) { if (c === '"' && line[i + 1] === '"') { cur += '"'; i++; } else if (c === '"') q = false; else cur += c; }
      else if (c === '"') q = true; else if (c === delim) { out.push(cur); cur = ''; } else cur += c;
    }
    out.push(cur);
    return out.map((s) => s.trim());
  };
  let cols = split(head).map((h) => h.toLowerCase());
  let rows = lines.slice(1);
  const known = ['zeit', 'time', 't', 'start', 'typ', 'type', 'team', 'titel', 'title', 'text', 'sekunden', 'seconds', 'timestamp', 'kategorie', 'label', 'spieler', 'beschreibung', 'minute', 'dauer', 'ende'];
  if (!cols.some((c) => known.includes(c))) { cols = ['zeit', 'typ', 'team', 'titel', 'text']; rows = lines; }
  return rows.map((l) => { const v = split(l); const o = {}; cols.forEach((c, i) => { o[c] = v[i]; }); return o; });
}
function parseSpiel(raw, rawType) {
  const game = emptyGame();
  let list = [];
  if (raw) {
    if (rawType === 'csv') list = parseCSV(raw);
    else {
      const d = JSON.parse(raw.replace(/^﻿/, ''));
      if (Array.isArray(d)) list = d;
      else if (Array.isArray(d.events) && d.teams && !d.tags) {
        /* Spielstand-Datei aus dem Highlight Desk (daten/state.json) */
        const T = d.teams || {};
        game.heim = normTeamObj(T.h, 'Heim', '#c8202f');
        game.gast = normTeamObj(T.a, 'Gast', '#1470b8');
        game.sportart = TYPES[d.sport] ? d.sport : 'fussball';
        game.wettbewerb = d.info || '';
        game.ergebnis = d.score || '';
        const len = d.len && num(d.len[game.sportart]) ? num(d.len[game.sportart]) : ({ fussball: 45, handball: 30, football: 12 })[game.sportart];
        const ab = [];
        if (game.sportart === 'football') {
          if (d.h1 != null) ab.push({ name: '1. Viertel', start: +d.h1, minuteStart: null });
          if (d.q2 != null) ab.push({ name: '2. Viertel', start: +d.q2, minuteStart: null });
          if (d.h1End != null) ab.push({ name: 'Halbzeitpause', start: +d.h1End, minuteStart: null });
          if (d.h2 != null) ab.push({ name: '3. Viertel', start: +d.h2, minuteStart: null });
          if (d.q4 != null) ab.push({ name: '4. Viertel', start: +d.q4, minuteStart: null });
        } else {
          if (d.h1 != null) ab.push({ name: '1. Halbzeit', start: +d.h1, minuteStart: 0, laenge: len });
          if (d.h1End != null) ab.push({ name: 'Halbzeitpause', start: +d.h1End, minuteStart: null });
          if (d.h2 != null) ab.push({ name: '2. Halbzeit', start: +d.h2, minuteStart: len, laenge: len });
        }
        if (d.h2End != null) ab.push({ name: 'Nach Abpfiff', start: +d.h2End, minuteStart: null });
        game.abschnitte = ab.filter((a) => isFinite(a.start)).sort((a, b) => a.start - b.start);
        list = d.events.map((e) => ({
          id: 'hd' + e.id, zeit: e.t, typ: e.type, team: e.side, stand: e.sc ? e.st : '',
          spieler: [e.p1, e.p2].filter(Boolean).join(' / '), text: e.note || ''
        }));
      }
      else {
        game.heim = normTeamObj(d.heim ?? d.home ?? d.heimteam ?? d.heimmannschaft, 'Heim', '#d62828', d.heimFarbe);
        game.gast = normTeamObj(d.gast ?? d.away ?? d.gastteam ?? d.gastmannschaft, 'Gast', '#2b6cb0', d.gastFarbe);
        game.datum = d.datum ?? d.date ?? '';
        game.wettbewerb = d.wettbewerb ?? d.liga ?? d.league ?? d.competition ?? '';
        game.ergebnis = d.ergebnis ?? d.score ?? d.endstand ?? '';
        game.sportart = d.sportart ?? d.sport ?? (/(football|touchdown)/i.test(raw) ? 'football' : 'fussball');
        if (!TYPES[game.sportart]) game.sportart = /football/i.test(game.sportart) ? 'football' : /hand/i.test(game.sportart) ? 'handball' : /fu(ß|ss)ball|soccer/i.test(game.sportart) ? 'fussball' : 'andere';
        game.titel = d.titel ?? d.title ?? '';
        if (d.nutzungshinweis && typeof d.nutzungshinweis === 'object') game.nutzungshinweis = { ...d.nutzungshinweis };
        game.istPaket = d.format === 'highlight-desk-spiel' || !!d.nutzungshinweis;
        game.fps = num(d.fps);
        const ab = d.abschnitte ?? d.perioden ?? d.halbzeiten ?? d.sections ?? [];
        if (Array.isArray(ab)) {
          game.abschnitte = ab.map((a, i) => ({
            name: String(a.name ?? a.titel ?? (i + 1) + '. Abschnitt'),
            start: parseTime(a.start ?? a.zeit ?? a.time),
            minuteStart: a.minuteStart ?? a.startMinute ?? a.minute ?? null,
            laenge: num(a.laenge ?? a.dauerMinuten ?? a.length) || null
          })).filter((a) => isFinite(a.start)).sort((a, b) => a.start - b.start);
        }
        if (!game.abschnitte.length && d.anpfiff != null) {
          const len = game.sportart === 'fussball' ? 45 : null;
          game.abschnitte.push({ name: '1. Halbzeit', start: parseTime(d.anpfiff), minuteStart: 0, laenge: len });
          if (d.anpfiff2 != null) game.abschnitte.push({ name: '2. Halbzeit', start: parseTime(d.anpfiff2), minuteStart: len || null, laenge: len });
        }
        list = d.tags ?? d.szenen ?? d.markierungen ?? d.events ?? d.markers ?? d.highlights ?? [];
      }
    }
  }
  S.game = game;
  if (game.heim.name === 'Heim' && game.gast.name === 'Gast') {
    const names = [...new Set((Array.isArray(list) ? list : []).map((t) => t && (t.team ?? t.mannschaft)).filter((n) => n && !/^(heim|gast|home|away|h|a|g)$/i.test(String(n).trim())))];
    if (names[0]) game.heim.name = String(names[0]);
    if (names[1]) game.gast.name = String(names[1]);
  }
  const tags = (Array.isArray(list) ? list : []).map(normTag).filter(Boolean);
  return tags;
}
function guessTeamsFromName(name) {
  if (!name) return;
  const stem = name.replace(/\.[^.]+$/, '').replace(/[_]+/g, ' ').replace(/\s+\d{4}[-.]\d{2}[-.]\d{2}.*$/, '');
  const m = stem.match(/^(.+?)\s+(?:vs\.?|gegen|-|–)\s+(.+)$/i);
  if (m) { S.game.heim.name = m[1].trim(); S.game.gast.name = m[2].trim(); }
}

/* ============ Elemente ============ */
const video = $('#video');
const canvas = $('#draw');
const ctx = canvas.getContext('2d');
const viewport = $('#viewport');
const frame = $('#frame');
const stage = $('#stage');
const timeline = $('#timeline');

/* ============ Laden & Speichern ============ */
async function openDialog() {
  if (api) {
    const p = await api.openDialog();
    if (p) await openPath(p);
  } else $('#fallbackFile').click();
}
async function openPath(p) {
  if (S.dirty && !confirm('Ungespeicherte Änderungen verwerfen und anderes Spiel öffnen?')) return;
  const isZip = /\.zip$/i.test(p);
  if (isZip) { S.unpacking = true; showBusy('Paket wird entpackt', p.split(/[\\/]/).pop(), 0, 1); }
  let r;
  try { r = await api.loadPath(p); } finally { S.unpacking = false; hideBusy(); }
  if (!r.ok) return toast(r.error || 'Datei konnte nicht geöffnet werden', true);
  if (isZip) toast('Paket entpackt nach: ' + (r.data.folder || ''), false, api ? 'Ordner zeigen' : '', () => api.showInFolder(r.data.spielPath || r.data.videoPath));
  applyLoad(r.data);
}
function applyLoad(data) {
  let tags = [];
  try { tags = parseSpiel(data.raw, data.rawType); }
  catch (e) { toast('Die Spieldatei ist beschädigt: ' + e.message, true); return; }
  if (!data.raw) guessTeamsFromName(data.videoName);
  S.tags = tags; sortTags();
  S.file = data;
  S.activeId = S.selectedId = null;
  S.filter = { q: '', team: '', types: new Set(), drawOnly: false };
  $('#search').value = '';
  S.overlay = { shapes: [], tagId: null }; S.history = [];
  S.frameDur = S.game.fps ? 1 / S.game.fps : 1 / 30;
  deltas.length = 0; S.curFrame = null; S.fpsProbed = false;
  setDirty(false);
  resetZoom();
  $('#welcome').hidden = true;
  $('#videoMsg').hidden = true;
  if (data.videoUrl) setVideo(data.videoUrl);
  else {
    video.removeAttribute('src'); video.load();
    showVideoMsg('Video nicht gefunden',
      'Zur Spieldatei wurde kein passendes Video gefunden. Video und .hdspiel-Datei sollten im selben Ordner liegen.',
      'Video auswählen', pickVideo);
  }
  renderAll();
  document.title = `${S.game.heim.name} gegen ${S.game.gast.name} · Highlight Desk Viewer`;
  pruefeNutzungshinweis(data);
}
function nhConfig() {
  const g = S.game, n = g.nutzungshinweis || {};
  let datum = n.datum || '';
  if (!datum && g.datum) { const d = new Date(g.datum); datum = isNaN(d) ? g.datum : d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' }); }
  const spiel = n.spiel || `${g.heim.name} gegen ${g.gast.name}`;
  let paketId = n.paketId;
  if (!paketId) paketId = [g.datum || '', spiel].join(' ').toLowerCase().replace(/[äöüß]/g, (x) => ({ 'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss' }[x])).replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  return { paketId, spiel, datum, empfaenger: n.empfaenger || '', knopfIn: '#nhSlot' };
}
async function pruefeNutzungshinweis(data) {
  const NH = window.Nutzungshinweis;
  if (!NH) return;
  const istPaket = S.game.istPaket || (data && data.spielPath && /\.hdspiel$/i.test(data.spielPath));
  if (!istPaket) { NH.knopfAus(); return; }
  video.pause();
  const ok = await NH.pruefen(nhConfig());
  if (!ok) {
    video.pause();
    video.removeAttribute('src'); video.load();
    S.file = null; S.tags = []; S.game = emptyGame();
    NH.knopfAus();
    setDirty(false);
    renderAll();
    $('#welcome').hidden = false;
    document.title = 'Highlight Desk Viewer';
    toast('Ohne Zustimmung zum Nutzungshinweis kann das Spiel nicht angesehen werden.');
  }
}
async function pickVideo() {
  if (!api) return $('#fallbackFile').click();
  const r = await api.pickVideo(S.file && S.file.folder);
  if (!r) return;
  Object.assign(S.file, r);
  $('#videoMsg').hidden = true;
  setVideo(r.videoUrl);
  setDirty(true);
  renderHeader();
}
function setVideo(url) {
  video.src = url;
  video.load();
  setTimeout(() => measureFps(video.currentSrc || url), 300);
  video.playbackRate = 1;
  setSpeed(1, true);
}
function showVideoMsg(title, text, btn, fn) {
  const box = $('#videoMsg');
  box.innerHTML = `<div class="box"><h3>${esc(title)}</h3><p>${esc(text)}</p>${btn ? `<button class="btn primary" id="vmBtn">${esc(btn)}</button>` : ''}</div>`;
  box.hidden = false;
  if (btn) $('#vmBtn').onclick = fn;
}
function buildData() {
  return {
    format: 'highlight-desk-spiel',
    version: 1,
    erstelltMit: 'Highlight Desk Viewer ' + S.version,
    titel: S.game.titel || undefined,
    sportart: S.game.sportart,
    heim: { name: S.game.heim.name, farbe: S.game.heim.farbe },
    gast: { name: S.game.gast.name, farbe: S.game.gast.farbe },
    datum: S.game.datum || undefined,
    wettbewerb: S.game.wettbewerb || undefined,
    ergebnis: S.game.ergebnis || undefined,
    fps: S.game.fps || undefined,
    video: S.file && S.file.videoName,
    nutzungshinweis: S.game.nutzungshinweis || undefined,
    abschnitte: S.game.abschnitte.length ? S.game.abschnitte : undefined,
    tags: S.tags.map((t) => ({
      id: t.id,
      zeit: Math.round(t.zeit * 1000) / 1000,
      typ: t.typ,
      team: t.team || undefined,
      titel: t.titel || undefined,
      stand: t.stand || undefined,
      text: t.text || undefined,
      spieler: t.spieler || undefined,
      dauer: t.dauer || undefined,
      minute: t.minute ?? undefined,
      zeichnung: t.zeichnung && t.zeichnung.formen.length ? {
        zeit: Math.round(t.zeichnung.zeit * 1000) / 1000,
        formen: t.zeichnung.formen.map((f) => ({ ...f, pts: f.pts.map((p) => [Math.round(p[0] * 10000) / 10000, Math.round(p[1] * 10000) / 10000]) }))
      } : undefined
    }))
  };
}
async function save(saveAs) {
  if (!S.file) return;
  const data = buildData();
  if (!api) {
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = (S.file.videoName || 'spiel').replace(/\.[^.]+$/, '') + '.hdspiel';
    a.click();
    setDirty(false);
    return true;
  }
  const r = await api.saveSpiel({ savePath: S.file.savePath, suggestedSavePath: S.file.suggestedSavePath, videoPath: S.file.videoPath, data, saveAs });
  if (r.ok) {
    S.file.savePath = r.savePath;
    setDirty(false);
    toast('Gespeichert. Zum Weitergeben Video und .hdspiel-Datei zusammen verschicken.', false, 'Ordner zeigen', () => api.showInFolder(r.savePath));
    return true;
  }
  if (!r.canceled) toast('Speichern fehlgeschlagen: ' + (r.error || ''), true);
  return false;
}
function setDirty(v) {
  S.dirty = v;
  document.body.classList.toggle('dirty', v);
  if (api) api.setDirty(v);
}

/* ============ Darstellung: Kopf ============ */
function scoreText() {
  const g = S.game;
  let score = g.ergebnis;
  if (!score) {
    const withSt = S.tags.filter((t) => t.stand);
    if (withSt.length) score = withSt[withSt.length - 1].stand;
  }
  if (!score) {
    const goals = S.tags.filter((t) => /^(tor|eigentor|7m-tor)$/i.test(t.typ));
    if (goals.length && g.sportart !== 'football') score = goals.filter((t) => t.team === 'heim').length + ':' + goals.filter((t) => t.team === 'gast').length;
  }
  return score ? score.replace(/\s*:\s*/, ' : ') : '- : -';
}
function renderHeader() {
  const g = S.game;
  $('#homeName').textContent = g.heim.name;
  $('#awayName').textContent = g.gast.name;
  document.documentElement.style.setProperty('--home', g.heim.farbe);
  document.documentElement.style.setProperty('--away', g.gast.farbe);
  $('#scoreBox').textContent = scoreText();
  const meta = [];
  if (g.wettbewerb) meta.push(g.wettbewerb);
  if (g.datum) {
    const d = new Date(g.datum);
    meta.push(isNaN(d) ? g.datum : d.toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric' }));
  }
  if (S.file && S.file.videoName) meta.push(S.file.videoName);
  $('#matchMeta').textContent = meta.join('  |  ');
  $('#tfHome').title = g.heim.name;
  $('#tfAway').title = g.gast.name;
}

/* ============ Darstellung: Liste ============ */
function tagVisible(t) {
  const f = S.filter;
  if (f.team && t.team !== f.team) return false;
  if (f.types.size && !f.types.has(t.typ)) return false;
  if (f.drawOnly && !t.zeichnung) return false;
  if (f.player && t.spieler !== f.player) return false;
  if (f.q) {
    const hay = [t.typ, t.titel, t.text, t.spieler, teamName(t.team), fmt(t.zeit), minuteAt(t.zeit, t.minute)].join(' ').toLowerCase();
    if (!f.q.split(/\s+/).every((w) => hay.includes(w))) return false;
  }
  return true;
}
function renderChips() {
  const counts = new Map();
  for (const t of S.tags) counts.set(t.typ, (counts.get(t.typ) || 0) + 1);
  const box = $('#typeChips');
  const types = [...counts.entries()].sort((a, b) => b[1] - a[1]);
  for (const typ of [...S.filter.types]) if (!counts.has(typ)) S.filter.types.delete(typ);
  box.innerHTML = types.map(([typ, n]) =>
    `<button class="chip${S.filter.types.has(typ) ? ' on' : ''}" data-type="${esc(typ)}" style="--c:${typeColor(typ)}"><i></i>${esc(typ)} <b>${n}</b></button>`).join('');
  const players = [...new Set(S.tags.map((t) => t.spieler).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'de', { numeric: true }));
  if (S.filter.player && !players.includes(S.filter.player)) S.filter.player = '';
  const sel = $('#playerFilter');
  sel.innerHTML = '<option value="">Alle Spieler</option>' + players.map((p) => `<option${p === S.filter.player ? ' selected' : ''}>${esc(p)}</option>`).join('');
  sel.hidden = !players.length;
  $('#drawOnly').checked = S.filter.drawOnly;
  $('#drawOnly').parentElement.hidden = !S.tags.some((t) => t.zeichnung) && !S.filter.drawOnly;
  $$('#teamFilter button').forEach((b) => b.classList.toggle('on', b.dataset.team === S.filter.team));
}
const tagEls = new Map();
function tagTitle(t) {
  if (t.titel) return t.titel;
  return t.typ + (t.stand ? ' ' + t.stand.replace(/\s*:\s*/, ' : ') : '');
}
function tagSub(t) {
  return [t.spieler, teamShort(t.team)].filter(Boolean).join(' | ');
}
function renderList() {
  const list = $('#tagList');
  tagEls.clear();
  const vis = S.tags.filter(tagVisible);
  $('#tagCount').textContent = S.tags.length ? `${vis.length} von ${S.tags.length}` : '';
  if (!S.tags.length) {
    list.innerHTML = `<div class="empty">Noch keine Szenen. Mit <kbd>M</kbd> oder „+ Szene“ markierst du die aktuelle Stelle im Video.</div>`;
    updateTitle();
    return;
  }
  if (!vis.length) {
    list.innerHTML = `<div class="empty">Keine Treffer. Filter oder Suche anpassen.</div>`;
    return;
  }
  const frag = document.createDocumentFragment();
  let lastSec;
  for (const t of vis) {
    if (S.game.abschnitte.length) {
      const sec = sectionFor(t.zeit);
      const name = sec ? sec.name : 'Vor Spielbeginn';
      if (name !== lastSec) {
        const h = document.createElement('div');
        h.className = 'sec-head'; h.textContent = name;
        frag.appendChild(h); lastSec = name;
      }
    }
    const el = document.createElement('div');
    el.className = 'clip' + (t.team === 'heim' ? ' s-h' : t.team === 'gast' ? ' s-a' : '');
    el.dataset.id = t.id;
    const min = minuteAt(t.zeit, t.minute) || fmt(t.zeit);
    el.innerHTML = `
      <span class="m">${esc(min)}</span>
      <span class="e">${esc(tagTitle(t))}${t.zeichnung ? '<span class="pen">&#9998; Zeichnung</span>' : ''}</span>
      <span class="st${t.stand && t.titel ? '' : ' tm'}">${t.stand && t.titel ? esc(t.stand.replace(/\s*:\s*/, ' : ')) : fmt(t.zeit)}</span>
      <span class="s">${esc(tagSub(t))}</span>
      ${t.text ? `<span class="tx">${esc(t.text)}</span>` : ''}
      <button class="ed" title="Bearbeiten">Bearbeiten</button>
      <span class="pr"><i></i></span>`;
    frag.appendChild(el);
    tagEls.set(t.id, el);
  }
  list.innerHTML = '';
  list.appendChild(frag);
  updateActive(true);
}
function renderMarkers() {
  const box = $('#tlMarkers');
  const dur = video.duration;
  box.innerHTML = '';
  const secBox = $('#tlSections');
  secBox.innerHTML = '';
  const hasTeams = S.tags.some((t) => t.team);
  if (!isFinite(dur) || dur <= 0) return;
  S.game.abschnitte.forEach((a, i) => {
    const next = S.game.abschnitte[i + 1];
    const room = ((next ? next.start : dur) - a.start) / dur;
    const d = document.createElement('div');
    d.className = 'tl-section';
    d.style.left = (a.start / dur * 100) + '%';
    d.innerHTML = room > 0.07 ? `<span>${esc(a.name)}</span>` : '';
    secBox.appendChild(d);
  });
  for (const t of S.tags) {
    const m = document.createElement('div');
    m.className = 'mk ' + (hasTeams ? (t.team || 'neutral') : 'neutral') + (t.zeichnung ? ' has-draw' : '') + (tagVisible(t) ? '' : ' dim');
    m.style.left = (t.zeit / dur * 100) + '%';
    m.style.setProperty('--c', t.team === 'heim' ? 'var(--home)' : t.team === 'gast' ? 'var(--away)' : typeColor(t.typ));
    m.dataset.id = t.id;
    box.appendChild(m);
  }
}
function renderAll() {
  renderHeader();
  renderChips();
  renderList();
  renderMarkers();
  updateLoopRegion();
  redraw();
}

/* ============ Aktive Szene ============ */
function currentTag(t) {
  let found = null;
  for (const tag of S.tags) {
    if (tag.zeit - 0.25 <= t && t < tagEnd(tag)) found = tag;
    if (tag.zeit > t + 1) break;
  }
  return found;
}
function updateActive(force) {
  const t = video.currentTime || 0;
  const tag = currentTag(t);
  const id = tag ? tag.id : null;
  if (id !== S.activeId || force) {
    S.activeId = id;
    for (const [tid, el] of tagEls) el.classList.toggle('sel', tid === id);
    $$('#tlMarkers .mk').forEach((m) => m.classList.toggle('active', m.dataset.id === id));
    if (id && $('#followToggle').checked && tagEls.get(id) && !force) {
      tagEls.get(id).scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    }
    renderLowerThird(tag);
    updateTitle();
  }
  for (const tg of S.tags) {
    const el = tagEls.get(tg.id);
    if (!el) continue;
    el.classList.toggle('played', tg.zeit < t - 0.3 && tg.id !== id);
  }
  if (tag) {
    const el = tagEls.get(tag.id);
    if (el) {
      const p = clamp((t - tag.zeit) / (tagEnd(tag) - tag.zeit), 0, 1);
      el.querySelector('.pr i').style.width = (p * 100) + '%';
    }
  }
  const mn = minuteAt(t);
  $('#timeMinute').textContent = mn;
}
function renderLowerThird(tag) {
  const lt = $('#lowerThird');
  if (!tag || !S.settings.lowerThird) { lt.hidden = true; return; }
  const min = minuteAt(tag.zeit, tag.minute);
  $('#ltBar').style.background = tag.team === 'heim' ? 'var(--home)' : tag.team === 'gast' ? 'var(--away)' : typeColor(tag.typ);
  $('#ltType').textContent = [tag.typ, teamShort(tag.team), min, tag.spieler].filter(Boolean).join('  |  ');
  $('#ltTitle').textContent = tagTitle(tag);
  lt.hidden = false;
  lt.style.animation = 'none'; void lt.offsetWidth; lt.style.animation = '';
}

function updateTitle() {
  if (!S.file) return;
  const tag = S.tags.find((x) => x.id === S.activeId) || S.tags.find((x) => x.id === S.selectedId);
  if (tag) {
    const min = minuteAt(tag.zeit, tag.minute);
    $('#ttlMain').textContent = [min, tagTitle(tag)].filter(Boolean).join(' ');
    $('#ttlSub').textContent = tagSub(tag);
  } else {
    $('#ttlMain').textContent = `${S.game.heim.name} gegen ${S.game.gast.name}`;
    $('#ttlSub').textContent = S.tags.length ? `${S.tags.length} Szenen | Szene in der Liste anklicken` : 'Ganzes Spiel';
  }
}

/* ============ Wiedergabe ============ */
function play() { if (window.Nutzungshinweis && window.Nutzungshinweis.offen) return; const p = video.play(); if (p && p.catch) p.catch(() => {}); }
function togglePlay() { if (!video.src) return; video.paused || video.ended ? play() : video.pause(); }
function seek(t, opts = {}) {
  if (!isFinite(video.duration)) { video.currentTime = Math.max(0, t); return; }
  video.currentTime = clamp(t, 0, video.duration - 0.01);
  if (opts.osd) showOsd(opts.osd);
}
function skip(sec) { seek(video.currentTime + sec, { osd: (sec > 0 ? '+' : '−') + Math.abs(sec) + ' s' }); }
/* Einzelbild: springt immer genau ein sichtbares Bild weiter.
   Ziel ist die Mitte des Nachbarbildes; zeigt das Video danach noch dasselbe
   Bild, wird automatisch nachgeschoben. Schnelle Klicks werden gesammelt. */
const step = { pending: 0, busy: false, from: null, tries: 0 };
function stepFrame(dir) {
  if (!video.src || !isFinite(video.duration)) return;
  video.pause();
  step.pending += dir;
  showOsd(dir > 0 ? 'Bild ▸' : '◂ Bild');
  if (!step.busy) nextStep();
}
function nextStep() {
  if (!step.pending) { step.busy = false; return; }
  step.busy = true;
  const dir = step.pending > 0 ? 1 : -1;
  const fd = S.frameDur;
  const base = S.curFrame != null && Math.abs(S.curFrame - video.currentTime) < fd * 1.5 ? S.curFrame : video.currentTime;
  step.from = base;
  step.tries = 0;
  // Bildrate noch unbekannt: in kleinen Schritten vortasten und dabei messen
  step.probe = !fpsKnown();
  stepSeek(dir, step.probe ? base + dir * (1 / 240) + (dir > 0 ? 0 : -1 / 480) : base + dir * fd + fd * 0.5);
}
function fpsKnown() { return !!S.game.fps || deltas.length >= 8 || S.fpsProbed; }
function stepSeek(dir, target) {
  const t = clamp(target, 0, video.duration - 0.001);
  if ((dir < 0 && step.from <= 0.001) || (dir > 0 && step.from >= video.duration - S.frameDur)) { step.pending = 0; step.busy = false; return; }
  S.keepOnSeek = false;
  video.currentTime = t;
  waitFrame((shown) => {
    if (step.probe) {
      const moved = shown == null || (dir > 0 ? shown > step.from + 0.002 : shown < step.from - 0.002);
      if (!moved && step.tries < 40) { step.tries++; stepSeek(dir, t + dir / 240); return; }
      if (moved && shown != null && dir > 0) {
        const m = shown - step.from;
        const fps = FPS_LIST.reduce((b, f) => Math.abs(1 / f - m) < Math.abs(1 / b - m) ? f : b, 30);
        if (Math.abs(1 / fps - m) < 0.004) { S.frameDur = 1 / fps; S.fpsProbed = true; }
      }
      step.pending -= dir;
      nextStep();
      return;
    }
    const moved = shown == null ? true : (dir > 0 ? shown > step.from + S.frameDur * 0.25 : shown < step.from - S.frameDur * 0.25);
    if (!moved && step.tries < 4) { step.tries++; stepSeek(dir, t + dir * S.frameDur * 0.5); return; }
    step.pending -= dir;
    nextStep();
  });
}
function waitFrame(cb) {
  // Nach dem Sprung: kommt ein neues Bild, liefert der Bild-Callback dessen Zeit.
  // Bleibt es dasselbe Bild, kommt kein Callback, dann zählt das alte Bild.
  let done = false, tm = null;
  const finish = (v) => { if (done) return; done = true; clearTimeout(tm); cb(v); };
  const hasRvfc = 'requestVideoFrameCallback' in HTMLVideoElement.prototype;
  if (hasRvfc) video.requestVideoFrameCallback((_n, meta) => { S.curFrame = meta.mediaTime; finish(meta.mediaTime); });
  video.addEventListener('seeked', () => {
    if (!hasRvfc) return finish(null);
    clearTimeout(tm);
    tm = setTimeout(() => finish(S.curFrame), 120);
  }, { once: true });
  tm = setTimeout(() => finish(S.curFrame), 1500);
}

/* Bildrate beim Öffnen unsichtbar messen: zweites, stummes Video kurz abspielen */
function measureFps(url) {
  if (!('requestVideoFrameCallback' in HTMLVideoElement.prototype) || S.game.fps) return;
  const pv = document.createElement('video');
  pv.muted = true; pv.playsInline = true; pv.preload = 'auto'; pv.dataset.nhIgnore = '1';
  pv.style.cssText = 'position:fixed;left:-9999px;top:0;width:64px;height:36px;opacity:0;pointer-events:none';
  document.body.appendChild(pv);
  const ds = []; let last = null, lastN = 0, cleaned = false;
  const clean = () => { if (cleaned) return; cleaned = true; try { pv.pause(); pv.removeAttribute('src'); pv.load(); pv.remove(); } catch {} };
  const onF = (_n, m) => {
    if (cleaned) return;
    if (last != null && m.presentedFrames - lastN === 1) { const d = m.mediaTime - last; if (d > 0.004 && d < 0.1) ds.push(d); }
    last = m.mediaTime; lastN = m.presentedFrames;
    if (ds.length >= 12) {
      const md = ds.sort((a, b) => a - b)[ds.length >> 1];
      if (!S.game.fps && video.currentSrc === url) {
        S.frameDur = 1 / FPS_LIST.reduce((b, f) => Math.abs(1 / f - md) < Math.abs(1 / b - md) ? f : b, 30);
        S.fpsProbed = true;
      }
      return clean();
    }
    pv.requestVideoFrameCallback(onF);
  };
  pv.addEventListener('loadeddata', () => {
    pv.currentTime = Math.min(5, (pv.duration || 10) / 3);
    pv.addEventListener('seeked', () => { pv.requestVideoFrameCallback(onF); pv.play().catch(clean); }, { once: true });
  }, { once: true });
  pv.addEventListener('error', clean);
  setTimeout(clean, 6000);
  pv.src = url;
}
const SPEEDS = [0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 4];
function setSpeed(r, silent) {
  video.playbackRate = r;
  $$('#speeds button').forEach((b) => b.classList.toggle('on', +b.dataset.speed === r));
  const badge = $('#speedBadge');
  badge.hidden = r === 1;
  badge.textContent = String(r).replace('.', ',') + 'x';
  if (!silent) showOsd('Tempo ' + String(r).replace('.', ',') + 'x');
}
function changeSpeed(dir) {
  let i = SPEEDS.indexOf(video.playbackRate);
  if (i < 0) i = SPEEDS.indexOf(1);
  setSpeed(SPEEDS[clamp(i + dir, 0, SPEEDS.length - 1)]);
}
function gotoTag(tag, opts = {}) {
  if (!tag) return;
  S.selectedId = tag.id;
  updateLoopRegion();
  if (opts.drawing && tag.zeichnung) {
    video.pause();
    seek(tag.zeichnung.zeit);
    return;
  }
  seek(Math.max(0, tag.zeit - S.settings.pre));
  if (opts.play ?? S.settings.autoplay) play();
}
function visibleTags() { return S.tags.filter(tagVisible); }
function nextTag(dir) {
  const list = visibleTags();
  if (!list.length) return;
  const t = video.currentTime;
  const act = S.tags.find((x) => x.id === S.activeId);
  const ref = act ? act.zeit : t + S.settings.pre + 0.05;
  let target;
  if (dir > 0) target = list.find((x) => x.zeit > ref + 0.05);
  else {
    if (act && tagVisible(act) && t - (act.zeit - S.settings.pre) > 2.5) target = act;
    else target = [...list].reverse().find((x) => x.zeit < ref - 0.05);
  }
  if (target) {
    gotoTag(target, { play: !video.paused || S.settings.autoplay });
    showOsd((target.titel || target.typ));
  }
}
function loopRange() {
  const tag = S.tags.find((x) => x.id === S.selectedId) || S.tags.find((x) => x.id === S.activeId);
  if (!tag) return null;
  return { start: Math.max(0, tag.zeit - S.settings.pre), end: tagEnd(tag) };
}
function updateLoopRegion() {
  const el = $('#tlLoop');
  const r = S.loop && loopRange();
  $('#loopInfo').textContent = r ? `Schleife ${fmt(r.start)} bis ${fmt(r.end)}` : '';
  if (!r || !isFinite(video.duration)) { el.hidden = true; return; }
  el.hidden = false;
  el.style.left = (r.start / video.duration * 100) + '%';
  el.style.width = ((r.end - r.start) / video.duration * 100) + '%';
}
function toggleLoop() {
  S.loop = !S.loop;
  if (S.loop && !S.selectedId) S.selectedId = S.activeId;
  if (S.loop && !loopRange()) { S.loop = false; toast('Erst eine Szene auswählen, dann lässt sie sich wiederholen.'); }
  $('#btnLoop').classList.toggle('on', S.loop);
  $('#btnLoop').textContent = S.loop ? 'Schleife an' : 'Schleife aus';
  updateLoopRegion();
  showOsd(S.loop ? 'Szene in Schleife' : 'Schleife aus');
}
function checkLoop(t) {
  if (!S.loop || video.paused) return;
  const r = loopRange();
  if (r && (t >= r.end || t < r.start - 1)) seek(r.start);
}

let osdTimer;
function showOsd(text) {
  const o = $('#osd');
  o.textContent = text;
  o.classList.add('show');
  clearTimeout(osdTimer);
  osdTimer = setTimeout(() => o.classList.remove('show'), 650);
}

function updateTimeUI() {
  const t = video.currentTime || 0, d = video.duration;
  $('#timeCur').textContent = fmt(t, video.paused);
  if (isFinite(d)) {
    const p = (t / d * 100) + '%';
    $('#tlProgress').style.width = p;
    $('#tlHead').style.left = p;
  }
}

/* Präzise Bildabfrage: Szenen-Zeichnungen anhalten, Bildrate ermitteln */
/* Bildrate: Median der gemessenen Bildabstände, auf übliche Werte gerundet */
let lastPresented = 0; const deltas = [];
const FPS_LIST = [23.976, 24, 25, 29.97, 30, 48, 50, 59.94, 60, 100, 119.88, 120];
function updateFrameDur(dlt) {
  deltas.push(dlt);
  if (deltas.length > 90) deltas.shift();
  if (deltas.length < 8 || S.game.fps) return;
  const m = [...deltas].sort((a, b) => a - b)[deltas.length >> 1];
  const fps = FPS_LIST.reduce((b, f) => Math.abs(1 / f - m) < Math.abs(1 / b - m) ? f : b, 30);
  S.frameDur = 1 / fps;
}
function onVideoFrame(_now, meta) {
  const t = meta.mediaTime;
  S.curFrame = t;
  if (!video.paused && meta.presentedFrames - lastPresented === 1) {
    const dlt = (t - S.lastMedia) / (video.playbackRate || 1);
    if (dlt > 0.004 && dlt < 0.1) updateFrameDur(dlt * (video.playbackRate || 1));
  }
  lastPresented = meta.presentedFrames;
  if (!video.paused && S.settings.autostop && t - S.lastMedia < 1.2) {
    const hit = S.tags.find((tg) => tg.zeichnung && tg.zeichnung.zeit > S.lastMedia + 0.0005 && tg.zeichnung.zeit <= t + 0.0005);
    if (hit) {
      video.pause();
      video.currentTime = hit.zeichnung.zeit;
      S.frozen = true;
      S.lastMedia = hit.zeichnung.zeit;
      video.requestVideoFrameCallback(onVideoFrame);
      return;
    }
  }
  S.lastMedia = t;
  checkLoop(t);
  updateTimeUI();
  updateActive();
  video.requestVideoFrameCallback(onVideoFrame);
}
if ('requestVideoFrameCallback' in HTMLVideoElement.prototype) video.requestVideoFrameCallback(onVideoFrame);
else video.addEventListener('timeupdate', () => { checkLoop(video.currentTime); updateActive(); });

video.addEventListener('timeupdate', updateTimeUI);
video.addEventListener('loadedmetadata', () => {
  $('#timeDur').textContent = fmt(video.duration);
  layoutFrame();
  renderMarkers();
  updateTimeUI();
  updateActive(true);
  updateLoopRegion();
});
video.addEventListener('play', () => {
  $('#btnPlay').innerHTML = '&#10074;&#10074; Pause';
  document.body.classList.add('playing');
  $('#freezeBadge').hidden = true;
  if (S.frozen || !S.settings.keepDrawing) clearOverlay(true);
  S.frozen = false;
  $('#timeCur').textContent = fmt(video.currentTime);
});
video.addEventListener('pause', () => {
  $('#btnPlay').innerHTML = '&#x25B6; Abspielen';
  document.body.classList.remove('playing');
  updateTimeUI();
  loadSavedDrawing();
});
video.addEventListener('seeked', () => {
  S.lastMedia = video.currentTime;
  updateTimeUI();
  updateActive();
  if (video.paused) loadSavedDrawing();
});
video.addEventListener('seeking', () => {
  if (S.keepOnSeek) { S.keepOnSeek = false; return; }
  $('#freezeBadge').hidden = true;
  if (S.overlay.tagId || (!S.settings.keepDrawing && S.overlay.shapes.length)) clearOverlay(true);
});
video.addEventListener('volumechange', () => {
  $('#btnMute').textContent = video.muted || video.volume === 0 ? 'Ton aus' : 'Ton an';
  $('#btnMute').classList.toggle('on', !(video.muted || video.volume === 0));
  $('#volume').value = video.muted ? 0 : video.volume;
});
video.addEventListener('error', () => {
  const code = video.error && video.error.code;
  if (!video.getAttribute('src')) return;
  showVideoMsg('Video lässt sich nicht abspielen',
    code === 4
      ? 'Das Videoformat wird nicht unterstützt (z. B. HEVC/H.265 oder ein beschädigtes MKV). Bitte als MP4 mit H.264 exportieren. In OBS: Einstellungen › Ausgabe › Encoder x264 bzw. H.264, danach Datei › Aufnahmen remuxen.'
      : 'Die Videodatei konnte nicht gelesen werden. Liegt sie noch am selben Ort?',
    'Anderes Video wählen', pickVideo);
});

/* ============ Zeitleiste ============ */
let scrub = null;
function tlTime(clientX) {
  const r = timeline.getBoundingClientRect();
  return clamp((clientX - r.left) / r.width, 0, 1) * (video.duration || 0);
}
function markerNear(clientX, clientY) {
  const r = timeline.getBoundingClientRect();
  let best = null, bd = 7;
  for (const m of $$('#tlMarkers .mk')) {
    const mr = m.getBoundingClientRect();
    const cx = mr.left + mr.width / 2;
    const dx = Math.abs(cx - clientX);
    const inY = clientY >= mr.top - 6 && clientY <= mr.bottom + 6;
    if (dx < bd && inY) { bd = dx; best = m; }
  }
  return best && clientY >= r.top && clientY <= r.bottom ? best : null;
}
timeline.addEventListener('pointerdown', (e) => {
  if (!isFinite(video.duration) || e.button !== 0) return;
  const mk = markerNear(e.clientX, e.clientY);
  scrub = { x: e.clientX, moved: false, mk, wasPlaying: !video.paused };
  timeline.setPointerCapture(e.pointerId);
  if (!mk) { timeline.classList.add('scrubbing'); if (scrub.wasPlaying) video.pause(); seek(tlTime(e.clientX)); }
});
timeline.addEventListener('pointermove', (e) => {
  if (!isFinite(video.duration)) return;
  const t = tlTime(e.clientX);
  const r = timeline.getBoundingClientRect();
  const x = clamp(e.clientX - r.left, 0, r.width);
  const hover = $('#tlHover');
  hover.hidden = false;
  hover.style.left = x + 'px';
  const tip = $('#tlTip');
  const mk = scrub ? null : markerNear(e.clientX, e.clientY);
  $$('#tlMarkers .mk.hot').forEach((m) => m !== mk && m.classList.remove('hot'));
  if (mk) {
    mk.classList.add('hot');
    const tag = S.tags.find((x) => x.id === mk.dataset.id);
    const min = minuteAt(tag.zeit, tag.minute);
    tip.innerHTML = `<span class="tip-type" style="--c:${typeColor(tag.typ)}"><i></i><b>${fmt(tag.zeit)}</b>${min ? ' · ' + esc(min) : ''} · ${esc(tag.typ)}${tag.team ? ' · ' + esc(teamName(tag.team)) : ''}</span><span class="tip-title">${esc(tag.titel || tag.typ)}</span>`;
    timeline.style.cursor = 'pointer';
  } else {
    const min = minuteAt(t);
    tip.innerHTML = `<b>${fmt(t)}</b>${min ? ' · ' + esc(min) : ''}`;
    timeline.style.cursor = '';
  }
  tip.hidden = false;
  const tw = tip.offsetWidth;
  tip.style.left = clamp(x, tw / 2, r.width - tw / 2) + 'px';
  if (scrub) {
    if (Math.abs(e.clientX - scrub.x) > 3) scrub.moved = true;
    if (!scrub.mk || scrub.moved) {
      if (scrub.mk && !timeline.classList.contains('scrubbing')) {
        timeline.classList.add('scrubbing');
        if (scrub.wasPlaying) video.pause();
      }
      seek(t);
    }
  }
});
timeline.addEventListener('pointerup', (e) => {
  if (!scrub) return;
  const s = scrub; scrub = null;
  timeline.classList.remove('scrubbing');
  if (s.mk && !s.moved) {
    const tag = S.tags.find((x) => x.id === s.mk.dataset.id);
    gotoTag(tag);
    return;
  }
  if (s.wasPlaying) play();
});
timeline.addEventListener('pointerleave', () => {
  if (scrub) return;
  $('#tlHover').hidden = true; $('#tlTip').hidden = true;
  $$('#tlMarkers .mk.hot').forEach((m) => m.classList.remove('hot'));
});

/* ============ Zoom & Bildlage ============ */
function layoutFrame() {
  const vw = viewport.clientWidth, vh = viewport.clientHeight;
  const ar = video.videoWidth && video.videoHeight ? video.videoWidth / video.videoHeight : 16 / 9;
  let w = vw, h = vw / ar;
  if (h > vh) { h = vh; w = vh * ar; }
  S.fit = { w, h, left: (vw - w) / 2, top: (vh - h) / 2 };
  frame.style.width = w + 'px';
  frame.style.height = h + 'px';
  clampPan();
  applyTransform();
  sizeCanvas();
}
function clampPan() {
  const z = S.zoom, { w, h } = S.fit;
  if (z.s <= 1) { z.s = 1; z.x = 0; z.y = 0; return; }
  z.x = clamp(z.x, w - w * z.s, 0);
  z.y = clamp(z.y, h - h * z.s, 0);
}
function applyTransform() {
  const z = S.zoom;
  frame.style.transform = `translate(${S.fit.left + z.x}px, ${S.fit.top + z.y}px) scale(${z.s})`;
  const b = $('#zoomBadge');
  b.hidden = z.s === 1;
  b.textContent = Math.round(z.s * 100) + ' %';
  viewport.classList.toggle('can-pan', z.s > 1 && S.tool === 'pointer');
  $$('#zoomSeg button').forEach((x) => x.classList.toggle('on', Math.abs(+x.dataset.z - z.s) < 0.05));
}
let lastCanvasScale = 0;
function sizeCanvas() {
  const dpr = window.devicePixelRatio || 1;
  const sc = Math.min(S.zoom.s, 2.5);
  const W = Math.round(S.fit.w * dpr * sc), H = Math.round(S.fit.h * dpr * sc);
  if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; lastCanvasScale = sc; redraw(); }
}
function zoomAt(factor, cx, cy) {
  const z = S.zoom;
  const vr = viewport.getBoundingClientRect();
  const px = (cx ?? vr.left + vr.width / 2) - vr.left - S.fit.left;
  const py = (cy ?? vr.top + vr.height / 2) - vr.top - S.fit.top;
  const ns = clamp(z.s * factor, 1, 6);
  const wx = (px - z.x) / z.s, wy = (py - z.y) / z.s;
  z.x = px - wx * ns; z.y = py - wy * ns; z.s = ns;
  clampPan(); applyTransform();
  clearTimeout(zoomAt.t);
  zoomAt.t = setTimeout(sizeCanvas, 120);
}
function resetZoom() { S.zoom = { s: 1, x: 0, y: 0 }; applyTransform(); sizeCanvas(); }
viewport.addEventListener('wheel', (e) => {
  if (!video.src) return;
  e.preventDefault();
  zoomAt(Math.exp(-e.deltaY * 0.0016), e.clientX, e.clientY);
}, { passive: false });
new ResizeObserver(() => layoutFrame()).observe(viewport);

/* ============ Zeichnen ============ */
function setTool(t) {
  S.tool = t;
  if (t !== 'pointer' && t !== 'hand') S.lastDrawTool = t;
  const drawingMode = t !== 'pointer' && t !== 'hand';
  $$('#toolGroup .tool').forEach((b) => b.classList.toggle('on', b.dataset.tool === t));
  $('#tools').hidden = !drawingMode;
  $('#btnDraw').classList.toggle('on', drawingMode);
  $('#btnDraw').textContent = drawingMode ? 'Zeichnen beenden' : 'Zeichnen';
  viewport.dataset.tool = t;
  viewport.classList.toggle('drawing-mode', drawingMode);
  applyTransform();
  hideTextInput(true);
}
function toggleDraw() {
  if (!S.file) return;
  setTool(S.tool === 'pointer' || S.tool === 'hand' ? (S.lastDrawTool || 'pen') : 'pointer');
}
function setZoomLevel(z) {
  S.zoom.s = 1; S.zoom.x = 0; S.zoom.y = 0;
  if (z > 1) zoomAt(z); else { applyTransform(); sizeCanvas(); }
}
function setColor(c) {
  S.settings.color = c;
  $$('#colors .color').forEach((b) => b.classList.toggle('on', b.dataset.color === c));
  saveSettings();
}
const WIDTHS = [3, 5, 8];
function setWidth(w) {
  S.settings.width = w;
  $$('#widths button').forEach((b) => b.classList.toggle('on', +b.dataset.w === w));
  saveSettings();
}
function normPoint(e) {
  const r = frame.getBoundingClientRect();
  return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height];
}
let drawing = null, pan = null;
viewport.addEventListener('pointerdown', (e) => {
  if (!video.src) return;
  if (e.target.closest('.text-input')) return;
  const isPan = e.button === 1 || S.tool === 'hand' || (S.tool === 'pointer' && S.zoom.s > 1);
  if (e.button === 1) e.preventDefault();
  if (S.tool === 'pointer' && e.button === 0 && !(S.zoom.s > 1)) {
    pan = { click: true, x: e.clientX, y: e.clientY };
    return;
  }
  if (isPan) {
    pan = { x: e.clientX, y: e.clientY, zx: S.zoom.x, zy: S.zoom.y, moved: false, click: S.tool === 'pointer' };
    viewport.classList.add('panning');
    viewport.setPointerCapture(e.pointerId);
    return;
  }
  if (e.button !== 0) return;
  if (!video.paused) video.pause();
  const p = normPoint(e);
  if (S.tool === 'text') { showTextInput(e, p); return; }
  drawing = { t: S.tool, c: S.settings.color, w: S.settings.width, pts: [p, p] };
  if (S.tool === 'pen' || S.tool === 'route') drawing.pts = [p];
  viewport.setPointerCapture(e.pointerId);
});
viewport.addEventListener('pointermove', (e) => {
  if (pan && pan.zx != null) {
    const dx = e.clientX - pan.x, dy = e.clientY - pan.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) pan.moved = true;
    S.zoom.x = pan.zx + dx; S.zoom.y = pan.zy + dy;
    clampPan(); applyTransform();
    return;
  }
  if (!drawing) return;
  const p = normPoint(e);
  if (drawing.t === 'pen' || drawing.t === 'route') {
    const last = drawing.pts[drawing.pts.length - 1];
    const r = frame.getBoundingClientRect();
    if (Math.hypot((p[0] - last[0]) * r.width, (p[1] - last[1]) * r.height) > 2.5) drawing.pts.push(p);
  } else {
    let q = p;
    if (e.shiftKey && (drawing.t === 'line' || drawing.t === 'arrow')) {
      const o = drawing.pts[0];
      q = Math.abs(p[0] - o[0]) > Math.abs(p[1] - o[1]) * (S.fit.h / S.fit.w) ? [p[0], o[1]] : [o[0], p[1]];
    }
    drawing.pts[1] = q;
  }
  redraw(drawing);
});
viewport.addEventListener('pointerup', (e) => {
  if (pan) {
    const p = pan; pan = null;
    viewport.classList.remove('panning');
    const moved = p.moved || Math.abs(e.clientX - p.x) + Math.abs(e.clientY - p.y) > 4;
    if (p.click && !moved && e.button === 0) togglePlay();
    return;
  }
  if (!drawing) return;
  const d = drawing; drawing = null;
  const r = frame.getBoundingClientRect();
  const size = (a, b) => Math.hypot((a[0] - b[0]) * r.width, (a[1] - b[1]) * r.height);
  const ok = (d.t === 'pen' || d.t === 'route') ? d.pts.length > 2 : size(d.pts[0], d.pts[1]) > 8;
  if (ok) commitShape(d);
  else redraw();
});
viewport.addEventListener('auxclick', (e) => e.preventDefault());

function showTextInput(e, p) {
  const wrap = $('#textInputWrap');
  const vr = viewport.getBoundingClientRect();
  wrap.style.left = (e.clientX - vr.left) + 'px';
  wrap.style.top = (e.clientY - vr.top) + 'px';
  wrap.hidden = false;
  wrap.dataset.p = JSON.stringify(p);
  const inp = $('#textInput');
  inp.value = '';
  inp.style.color = S.settings.color;
  setTimeout(() => inp.focus(), 0);
}
function hideTextInput(commit) {
  const wrap = $('#textInputWrap');
  if (wrap.hidden) return;
  const val = $('#textInput').value.trim();
  wrap.hidden = true;
  if (commit && val) commitShape({ t: 'text', c: S.settings.color, w: S.settings.width, pts: [JSON.parse(wrap.dataset.p)], s: val });
}
$('#textInput').addEventListener('keydown', (e) => {
  e.stopPropagation();
  if (e.key === 'Enter') hideTextInput(true);
  if (e.key === 'Escape') { $('#textInput').value = ''; hideTextInput(false); }
});
$('#textInput').addEventListener('blur', () => hideTextInput(true));

function pushHistory() {
  S.history.push({ shapes: JSON.stringify(S.overlay.shapes), tagId: S.overlay.tagId, time: video.currentTime });
  if (S.history.length > 60) S.history.shift();
}
function syncLinkedTag() {
  if (!S.overlay.tagId) return;
  const tag = S.tags.find((t) => t.id === S.overlay.tagId);
  if (!tag) { S.overlay.tagId = null; return; }
  if (S.overlay.shapes.length) {
    tag.zeichnung = { zeit: tag.zeichnung ? tag.zeichnung.zeit : video.currentTime, formen: S.overlay.shapes };
  } else tag.zeichnung = null;
  setDirty(true);
  renderChips(); renderList(); renderMarkers();
}
function commitShape(shape) {
  pushHistory();
  S.overlay.shapes.push(shape);
  syncLinkedTag();
  redraw();
  updateDrawButtons();
}
function undo() {
  hideTextInput(false);
  const h = S.history.pop();
  if (!h) return;
  if (Math.abs(h.time - video.currentTime) > 0.05) { video.pause(); S.keepOnSeek = true; seek(h.time); }
  S.overlay.shapes = JSON.parse(h.shapes);
  if (h.tagId) {
    S.overlay.tagId = h.tagId;
    const tag = S.tags.find((t) => t.id === h.tagId);
    if (tag) {
      if (S.overlay.shapes.length) tag.zeichnung = { zeit: (tag.zeichnung && tag.zeichnung.zeit) ?? h.time, formen: S.overlay.shapes };
      else tag.zeichnung = null;
      setDirty(true); renderChips(); renderList(); renderMarkers();
    }
  }
  redraw(); updateDrawButtons();
}
function clearDrawing() {
  if (!S.overlay.shapes.length) return;
  pushHistory();
  const linked = S.overlay.tagId;
  S.overlay.shapes = [];
  syncLinkedTag();
  redraw(); updateDrawButtons();
  toast(linked ? 'Gespeicherte Zeichnung entfernt.' : 'Zeichnung gelöscht.', false, 'Rückgängig', undo);
}
function clearOverlay(keepHistory) {
  if (keepHistory && S.overlay.shapes.length && !S.overlay.tagId) pushHistory();
  S.overlay = { shapes: [], tagId: null };
  redraw(); updateDrawButtons();
}
function loadSavedDrawing() {
  const t = video.currentTime;
  const tol = Math.max(S.frameDur * 0.6, 0.02);
  const tag = S.tags.find((tg) => tg.zeichnung && Math.abs(tg.zeichnung.zeit - t) <= tol);
  if (tag) {
    if (S.overlay.tagId === tag.id) return;
    S.overlay = { shapes: tag.zeichnung.formen, tagId: tag.id };
    $('#freezeBadge').hidden = false;
    S.frozen = true;
    redraw(); updateDrawButtons();
  } else {
    $('#freezeBadge').hidden = true;
  }
}
function pinDrawing() {
  if (!S.overlay.shapes.length) return toast('Erst etwas zeichnen, dann an die Szene heften.');
  if (S.overlay.tagId) return toast('Diese Zeichnung ist bereits an der Szene gespeichert.');
  const t = video.currentTime;
  let tag = S.tags.find((x) => x.id === S.activeId && !x.zeichnung);
  let created = false;
  if (!tag) {
    tag = { id: newId(), zeit: t, typ: 'Analyse', team: '', titel: 'Analyse ' + fmt(t), text: '', spieler: '', dauer: null, minute: null, zeichnung: null };
    S.tags.push(tag); sortTags(); created = true;
  }
  tag.zeichnung = { zeit: t, formen: S.overlay.shapes };
  S.overlay.tagId = tag.id;
  S.frozen = true;
  $('#freezeBadge').hidden = false;
  setDirty(true);
  renderAll();
  updateDrawButtons();
  toast(created ? 'Zeichnung als neue Szene „Analyse“ gespeichert.' : `Zeichnung an „${tag.titel || tag.typ}“ gespeichert.`, false, 'Benennen', () => openTagDialog(tag));
}
function updateDrawButtons() {
  const has = S.overlay.shapes.length > 0;
  $('#btnUndo').disabled = !S.history.length;
  $('#btnClear').disabled = !has;
  $('#btnPinDrawing').disabled = !has;
  $('#btnPinDrawing').classList.toggle('ready', has && !S.overlay.tagId);
}

/* ---- Formen malen ---- */
function redraw(live) {
  const W = canvas.width, H = canvas.height;
  ctx.clearRect(0, 0, W, H);
  const shapes = live ? S.overlay.shapes.concat([live]) : S.overlay.shapes;
  if (!shapes.length) return;
  drawShapes(ctx, shapes, W, H);
}
function drawShapes(c, shapes, W, H) {
  const u = H / 1080;
  const P = (p) => [p[0] * W, p[1] * H];
  const spots = shapes.filter((s) => s.t === 'spot');
  if (spots.length) {
    c.save();
    c.beginPath();
    c.rect(0, 0, W, H);
    for (const s of spots) {
      const [a, b] = [P(s.pts[0]), P(s.pts[1] || s.pts[0])];
      const cx = (a[0] + b[0]) / 2, cy = (a[1] + b[1]) / 2;
      const rx = Math.max(Math.abs(b[0] - a[0]) / 2, 4), ry = Math.max(Math.abs(b[1] - a[1]) / 2, 4);
      c.moveTo(cx + rx, cy);
      c.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
    }
    c.fillStyle = 'rgba(0,0,0,0.58)';
    c.fill('evenodd');
    c.restore();
  }
  for (const s of shapes) {
    const lw = Math.max(1.5, s.w * u * 1.15);
    c.save();
    c.strokeStyle = s.c; c.fillStyle = s.c;
    c.lineWidth = lw; c.lineCap = 'round'; c.lineJoin = 'round';
    c.shadowColor = 'rgba(0,0,0,0.55)'; c.shadowBlur = 6 * u; c.shadowOffsetY = 1.5 * u;
    const pts = s.pts.map(P);
    switch (s.t) {
      case 'pen': strokeSmooth(c, pts); break;
      case 'route': {
        c.setLineDash([lw * 2.2, lw * 1.9]);
        strokeSmooth(c, pts);
        c.setLineDash([]);
        if (pts.length > 1) {
          const end = pts[pts.length - 1];
          let k = pts.length - 2;
          while (k > 0 && Math.hypot(end[0] - pts[k][0], end[1] - pts[k][1]) < lw * 4) k--;
          arrowHead(c, pts[k], end, lw);
        }
        break;
      }
      case 'line': {
        c.beginPath(); c.moveTo(...pts[0]); c.lineTo(...pts[1]); c.stroke();
        for (const p of [pts[0], pts[1]]) { c.beginPath(); c.arc(p[0], p[1], lw * 1.1, 0, Math.PI * 2); c.fill(); }
        break;
      }
      case 'arrow': {
        const [a, b] = pts;
        const ang = Math.atan2(b[1] - a[1], b[0] - a[0]);
        const hl = Math.max(lw * 3.4, 16 * u);
        c.beginPath(); c.moveTo(...a); c.lineTo(b[0] - Math.cos(ang) * hl * 0.6, b[1] - Math.sin(ang) * hl * 0.6); c.stroke();
        arrowHead(c, a, b, lw);
        break;
      }
      case 'ellipse': {
        const [a, b] = pts;
        const cx = (a[0] + b[0]) / 2, cy = (a[1] + b[1]) / 2;
        const rx = Math.max(Math.abs(b[0] - a[0]) / 2, 2), ry = Math.max(Math.abs(b[1] - a[1]) / 2, 2);
        c.beginPath(); c.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
        c.globalAlpha = 0.22; c.fill(); c.globalAlpha = 1; c.stroke();
        break;
      }
      case 'zone': {
        const [a, b] = pts;
        const x = Math.min(a[0], b[0]), y = Math.min(a[1], b[1]), w = Math.abs(b[0] - a[0]), h = Math.abs(b[1] - a[1]);
        c.shadowBlur = 0;
        c.globalAlpha = 0.2; c.fillRect(x, y, w, h); c.globalAlpha = 1;
        c.setLineDash([lw * 2.5, lw * 1.6]);
        roundRect(c, x, y, w, h, 4 * u); c.stroke();
        break;
      }
      case 'spot': {
        const [a, b] = pts;
        const cx = (a[0] + b[0]) / 2, cy = (a[1] + b[1]) / 2;
        const rx = Math.max(Math.abs(b[0] - a[0]) / 2, 4), ry = Math.max(Math.abs(b[1] - a[1]) / 2, 4);
        c.beginPath(); c.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2); c.stroke();
        break;
      }
      case 'text': {
        const fs = (20 + s.w * 3.2) * u * 1.25;
        c.font = `700 ${fs}px "Segoe UI", system-ui, sans-serif`;
        c.textBaseline = 'middle';
        const tw = c.measureText(s.s || '').width;
        const [x, y] = pts[0];
        c.shadowBlur = 0;
        c.fillStyle = 'rgba(8,10,13,0.78)';
        roundRect(c, x - fs * 0.35, y - fs * 0.72, tw + fs * 0.7, fs * 1.44, fs * 0.28); c.fill();
        c.fillStyle = s.c;
        c.fillRect(x - fs * 0.35, y - fs * 0.72, Math.max(3 * u, fs * 0.09), fs * 1.44);
        c.fillText(s.s || '', x + fs * 0.05, y + fs * 0.04);
        break;
      }
    }
    c.restore();
  }
}
function strokeSmooth(c, pts) {
  if (!pts.length) return;
  c.beginPath();
  c.moveTo(...pts[0]);
  if (pts.length < 3) { pts.forEach((p) => c.lineTo(...p)); c.stroke(); return; }
  for (let i = 1; i < pts.length - 1; i++) {
    const mx = (pts[i][0] + pts[i + 1][0]) / 2, my = (pts[i][1] + pts[i + 1][1]) / 2;
    c.quadraticCurveTo(pts[i][0], pts[i][1], mx, my);
  }
  c.lineTo(...pts[pts.length - 1]);
  c.stroke();
}
function arrowHead(c, from, to, lw) {
  const ang = Math.atan2(to[1] - from[1], to[0] - from[0]);
  const hl = Math.max(lw * 3.4, 14), hw = hl * 0.62;
  c.beginPath();
  c.moveTo(to[0], to[1]);
  c.lineTo(to[0] - Math.cos(ang) * hl + Math.sin(ang) * hw, to[1] - Math.sin(ang) * hl - Math.cos(ang) * hw);
  c.lineTo(to[0] - Math.cos(ang) * hl * 0.72, to[1] - Math.sin(ang) * hl * 0.72);
  c.lineTo(to[0] - Math.cos(ang) * hl - Math.sin(ang) * hw, to[1] - Math.sin(ang) * hl + Math.cos(ang) * hw);
  c.closePath();
  c.setLineDash([]);
  c.fill();
}
function roundRect(c, x, y, w, h, r) {
  c.beginPath();
  c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r);
  c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
}

/* ---- Standbild ---- */
async function screenshot() {
  if (!video.videoWidth) return;
  const W = video.videoWidth, H = video.videoHeight;
  const off = document.createElement('canvas');
  off.width = W; off.height = H;
  const c = off.getContext('2d');
  c.drawImage(video, 0, 0, W, H);
  drawShapes(c, S.overlay.shapes, W, H);
  const u = H / 1080;
  const label = `${S.game.heim.name} gegen ${S.game.gast.name}  |  ${fmt(video.currentTime)}${minuteAt(video.currentTime) ? '  ·  ' + minuteAt(video.currentTime) : ''}`;
  c.font = `600 ${18 * u}px "Segoe UI", system-ui, sans-serif`;
  const tw = c.measureText(label).width;
  c.fillStyle = 'rgba(8,10,13,0.7)';
  roundRect(c, W - tw - 34 * u, H - 44 * u, tw + 22 * u, 30 * u, 6 * u); c.fill();
  c.fillStyle = '#fff'; c.textBaseline = 'middle';
  c.fillText(label, W - tw - 23 * u, H - 29 * u);
  const dataUrl = off.toDataURL('image/png');
  const base = (S.file && S.file.videoName ? S.file.videoName.replace(/\.[^.]+$/, '') : 'standbild') + '_' + fmt(video.currentTime).replace(/:/g, '-') + '.png';
  if (!api) { const a = document.createElement('a'); a.href = dataUrl; a.download = base; a.click(); return; }
  const r = await api.savePng({ dataUrl, name: base, folder: S.file && S.file.folder });
  if (r.ok) toast('Standbild gespeichert.', false, 'Zeigen', () => api.showInFolder(r.path));
}

/* ============ Dialoge ============ */
let editing = null;
function openTagDialog(tag) {
  editing = tag || null;
  const d = $('#tagDialog');
  const t = tag ? tag.zeit : video.currentTime;
  $('#tagDialogTitle').textContent = tag ? 'Szene bearbeiten' : 'Szene markieren';
  $('#fTime').value = fmt(t) + (t % 1 >= 0.05 ? ',' + Math.floor((t % 1) * 10) : '');
  $('#fMinute').value = tag && tag.minute != null ? tag.minute : '';
  $('#fMinute').placeholder = minuteAt(t) || 'optional';
  $('#fType').value = tag ? tag.typ : '';
  $('#fTitle').value = tag ? tag.titel : '';
  $('#fScore').value = tag && tag.stand ? tag.stand : '';
  $('#fPlayer').value = tag ? tag.spieler : '';
  $('#fDur').value = tag && tag.dauer ? Math.round(tag.dauer) : '';
  $('#fDur').placeholder = S.settings.dur + ' (Standard)';
  $('#fText').value = tag ? tag.text : '';
  setSeg(tag ? tag.team : '');
  const typeList = TYPES[S.game.sportart] || TYPES.fussball;
  const used = [...new Set(S.tags.map((x) => x.typ))];
  $('#typeList').innerHTML = [...new Set([...typeList, ...used])].map((x) => `<option value="${esc(x)}">`).join('');
  $('#typeQuick').innerHTML = typeList.slice(0, 10).map((x) => `<button type="button" class="chip" data-type="${esc(x)}" style="--c:${typeColor(x)}"><i></i>${esc(x)}</button>`).join('');
  markQuick();
  const del = $('#fDelete');
  del.hidden = !tag; del.textContent = 'Löschen'; delete del.dataset.confirm;
  if (!video.paused) video.pause();
  d.showModal();
  setTimeout(() => (tag ? $('#fTitle') : $('#fType')).focus(), 30);
}
function setSeg(team) { $$('#fTeam button').forEach((b) => b.classList.toggle('on', b.dataset.team === (team || ''))); }
function markQuick() { const v = $('#fType').value.toLowerCase(); $$('#typeQuick .chip').forEach((c) => c.classList.toggle('on', c.dataset.type.toLowerCase() === v)); }
$('#fTeam').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setSeg(b.dataset.team); });
$('#typeQuick').addEventListener('click', (e) => {
  const b = e.target.closest('.chip'); if (!b) return;
  $('#fType').value = b.dataset.type; markQuick();
  if (!$('#fTitle').value) $('#fTitle').focus();
});
$('#fType').addEventListener('input', markQuick);
$('#fCancel').onclick = () => $('#tagDialog').close();
$('#fDelete').onclick = () => {
  const del = $('#fDelete');
  if (!del.dataset.confirm) { del.dataset.confirm = '1'; del.textContent = 'Wirklich löschen?'; return; }
  S.tags = S.tags.filter((x) => x !== editing);
  if (S.overlay.tagId === editing.id) S.overlay.tagId = null;
  setDirty(true);
  $('#tagDialog').close();
  renderAll();
};
$('#tagForm').addEventListener('submit', (e) => {
  e.preventDefault();
  const zeit = parseTime($('#fTime').value);
  if (!isFinite(zeit)) { $('#fTime').focus(); return toast('Zeit bitte als mm:ss angeben, z. B. 12:34', true); }
  const typ = $('#fType').value.trim() || 'Szene';
  const team = ($$('#fTeam button.on')[0] || {}).dataset?.team || '';
  const data = {
    zeit, typ, team,
    titel: $('#fTitle').value.trim(),
    stand: $('#fScore').value.trim(),
    spieler: $('#fPlayer').value.trim(),
    dauer: num($('#fDur').value),
    minute: $('#fMinute').value.trim() || null,
    text: $('#fText').value.trim()
  };
  if (editing) Object.assign(editing, data);
  else { const tag = { id: newId(), zeichnung: null, ...data }; S.tags.push(tag); S.selectedId = tag.id; }
  sortTags();
  setDirty(true);
  $('#tagDialog').close();
  renderAll();
  if (!editing) toast('Szene markiert.');
});

function openMatchDialog() {
  const g = S.game;
  $('#mHome').value = g.heim.name; $('#mAway').value = g.gast.name;
  $('#mHomeColor').value = toHex(g.heim.farbe, '#d62828'); $('#mAwayColor').value = toHex(g.gast.farbe, '#2b6cb0');
  $('#mScore').value = g.ergebnis || '';
  $('#mDate').value = /^\d{4}-\d{2}-\d{2}/.test(g.datum) ? g.datum.slice(0, 10) : '';
  $('#mComp').value = g.wettbewerb || '';
  $('#mSport').value = TYPES[g.sportart] ? g.sportart : 'andere';
  $('#mShift').value = '';
  $('#matchDialog').showModal();
}
function toHex(c, fb) {
  if (/^#[0-9a-f]{6}$/i.test(c)) return c;
  const x = document.createElement('canvas').getContext('2d'); x.fillStyle = c || fb;
  return /^#[0-9a-f]{6}$/i.test(x.fillStyle) ? x.fillStyle : fb;
}
$('#mCancel').onclick = () => $('#matchDialog').close();
$('#matchForm').addEventListener('submit', (e) => {
  e.preventDefault();
  const g = S.game;
  g.heim.name = $('#mHome').value.trim() || 'Heim'; g.gast.name = $('#mAway').value.trim() || 'Gast';
  g.heim.farbe = $('#mHomeColor').value; g.gast.farbe = $('#mAwayColor').value;
  g.ergebnis = $('#mScore').value.trim(); g.datum = $('#mDate').value; g.wettbewerb = $('#mComp').value.trim();
  g.sportart = $('#mSport').value;
  const shift = num($('#mShift').value);
  if (shift) {
    for (const t of S.tags) { t.zeit = Math.max(0, t.zeit + shift); if (t.zeichnung) t.zeichnung.zeit = Math.max(0, t.zeichnung.zeit + shift); }
    for (const a of g.abschnitte) a.start = Math.max(0, a.start + shift);
    toast(`Alle Szenen um ${String(shift).replace('.', ',')} s verschoben.`);
  }
  setDirty(true);
  $('#matchDialog').close();
  renderAll();
  document.title = `${g.heim.name} gegen ${g.gast.name} · Highlight Desk Viewer`;
});

function openSettings() {
  const s = S.settings;
  $('#sPre').value = String(s.pre); $('#sDur').value = String(s.dur);
  $('#sAutoplay').checked = s.autoplay; $('#sAutostop').checked = s.autostop;
  $('#sLowerThird').checked = s.lowerThird; $('#sKeepDrawing').checked = s.keepDrawing;
  $('#sUpdate').checked = s.updateCheck;
  $('#settingsDialog').showModal();
}
$('#settingsDialog').addEventListener('change', () => {
  const s = S.settings;
  s.pre = +$('#sPre').value; s.dur = +$('#sDur').value;
  s.autoplay = $('#sAutoplay').checked; s.autostop = $('#sAutostop').checked;
  s.lowerThird = $('#sLowerThird').checked; s.keepDrawing = $('#sKeepDrawing').checked;
  const updChanged = s.updateCheck !== $('#sUpdate').checked;
  s.updateCheck = $('#sUpdate').checked;
  saveSettings().then(() => { if (updChanged && api) api.updateCheck(); });
  updateActive(true); updateLoopRegion();
  if (!s.lowerThird) $('#lowerThird').hidden = true;
});
async function saveSettings() {
  const s = { ...S.settings };
  if (api) await api.saveSettings(s); else try { localStorage.setItem('hdv-settings', JSON.stringify(s)); } catch {}
}

/* ============ Toast ============ */
let toastTimer;
function toast(msg, err, actionLabel, action) {
  const t = $('#toast');
  t.className = 'toast' + (err ? ' err' : '');
  t.innerHTML = `<span>${esc(msg)}</span>${actionLabel ? `<button>${esc(actionLabel)}</button>` : ''}`;
  t.hidden = false;
  if (actionLabel) t.querySelector('button').onclick = () => { t.hidden = true; action(); };
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, err ? 6000 : 4200);
}

/* ============ Update-Hinweis ============ */
function renderUpdate(u) {
  const bar = $('#updBar');
  const i = u && u.info;
  if (!i || !S.settings.updateCheck) { bar.hidden = true; return; }
  const link = /^https:\/\//.test(i.url) ? i.url : '';
  if (u.busy) bar.innerHTML = `<span>Update auf ${esc(i.version)} wird geladen ...</span>`;
  else if (u.portable) bar.innerHTML = `<span>Neue Version ${esc(i.version)} verfügbar</span>${link ? `<a href="${esc(link)}" target="_blank">Herunterladen</a>` : ''}<button data-x title="Ausblenden">✕</button>`;
  else bar.innerHTML = `<span>Highlight Desk Viewer ${esc(i.version)} ist verfügbar (installiert: ${esc(S.version || '')})</span><button data-go>Jetzt aktualisieren</button>${link ? `<a href="${esc(link)}" target="_blank">Was ist neu</a>` : ''}<button data-x title="Ausblenden">✕</button>`;
  bar.hidden = !!S.updHidden && !u.busy;
}
$('#updBar').addEventListener('click', async (e) => {
  if (e.target.closest('[data-x]')) { S.updHidden = true; $('#updBar').hidden = true; return; }
  if (!e.target.closest('[data-go]')) return;
  const u = await api.updateState();
  if (!confirm(`Viewer auf Version ${u.info.version} aktualisieren?\n\nWindows fragt einmal nach der Admin-Freigabe. Danach startet der Viewer neu. Einstellungen und Spiele bleiben erhalten.`)) return;
  const r = await api.updateInstall(!!video.src && !video.paused);
  if (!r.ok) toast(r.error, true);
});

/* ============ Seitenleiste & Vollbild ============ */
function toggleSidebar(v) {
  S.settings.sidebar = v ?? !S.settings.sidebar;
  document.body.classList.toggle('no-sidebar', !S.settings.sidebar);
  $('#btnSidebar').classList.toggle('on', S.settings.sidebar);
  saveSettings();
}
async function toggleFullscreen() {
  if (api) await api.toggleFullscreen();
  else if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen();
}
function setFsClass(v) {
  document.body.classList.toggle('fullscreen', v);
  document.body.classList.toggle('cinema', v);
  $('#btnFull').textContent = v ? 'Vollbild beenden' : 'Vollbild';
  setTimeout(layoutFrame, 60);
}
if (api) api.onFullscreen(setFsClass);
document.addEventListener('fullscreenchange', () => setFsClass(!!document.fullscreenElement));

/* ============ Ereignisse: Knöpfe ============ */
$('#btnOpen').onclick = openDialog;
$('#welcomeOpen').onclick = openDialog;
$('#btnSave').onclick = () => save(false);
$('#btnHelp').onclick = () => $('#helpDialog').showModal();
$('#helpNh').onclick = () => { $('#helpDialog').close(); if (window.Nutzungshinweis) window.Nutzungshinweis.anzeigen(); };
$('#btnSettings').onclick = openSettings;
$('#btnSidebar').onclick = () => toggleSidebar();
$('#btnFull').onclick = toggleFullscreen;
$('#matchBtn').onclick = () => { if (S.file) openMatchDialog(); };
$('#btnPlay').onclick = togglePlay;
$('#btnBack5').onclick = () => skip(-5);
$('#btnBack10').onclick = () => skip(-10);
$('#btnFwd5').onclick = () => skip(5);
$('#btnFwd10').onclick = () => skip(10);
$('#btnFrameBack').onclick = () => stepFrame(-1);
$('#btnFrameFwd').onclick = () => stepFrame(1);
$('#btnPrevTag').onclick = () => nextTag(-1);
$('#btnNextTag').onclick = () => nextTag(1);
$('#btnLoop').onclick = toggleLoop;
$('#btnShot').onclick = screenshot;
$('#btnAddTag').onclick = () => { if (S.file) openTagDialog(null); };
$('#btnMute').onclick = () => { video.muted = !video.muted; };
$('#volume').addEventListener('input', (e) => { video.volume = +e.target.value; video.muted = video.volume === 0; S.settings.volume = video.volume; saveSettings(); });
$('#speeds').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setSpeed(+b.dataset.speed); });
$('#toolGroup').addEventListener('click', (e) => { const b = e.target.closest('.tool'); if (b) setTool(b.dataset.tool); });
$('#colors').addEventListener('click', (e) => { const b = e.target.closest('.color'); if (b) setColor(b.dataset.color); });
$('#widths').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) setWidth(+b.dataset.w); });
$('#zoomSeg').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b && video.src) setZoomLevel(+b.dataset.z); });
$('#btnDraw').onclick = toggleDraw;
$('#btnToEvent').onclick = () => {
  const tag = S.tags.find((x) => x.id === S.selectedId) || S.tags.find((x) => x.id === S.activeId);
  if (!tag) return toast('Erst eine Szene auswählen.');
  video.pause(); seek(tag.zeit);
};
$('#playerFilter').addEventListener('change', (e) => { S.filter.player = e.target.value; renderList(); renderMarkers(); });
$('#drawOnly').addEventListener('change', (e) => { S.filter.drawOnly = e.target.checked; renderList(); renderMarkers(); });
$('#btnUndo').onclick = undo;
$('#btnClear').onclick = clearDrawing;
$('#btnPinDrawing').onclick = pinDrawing;
document.addEventListener('mouseup', (e) => { const b = e.target.closest('button'); if (b && !b.closest('dialog')) b.blur(); });

$('#tagList').addEventListener('click', (e) => {
  const el = e.target.closest('.clip'); if (!el) return;
  const tag = S.tags.find((t) => t.id === el.dataset.id);
  if (e.target.closest('.ed')) return openTagDialog(tag);
  if (e.target.closest('.pen')) return gotoTag(tag, { drawing: true });
  gotoTag(tag);
});
$('#tagList').addEventListener('dblclick', (e) => {
  const el = e.target.closest('.clip'); if (!el || e.target.closest('.ed')) return;
  openTagDialog(S.tags.find((t) => t.id === el.dataset.id));
});
$('#search').addEventListener('input', (e) => { S.filter.q = e.target.value.toLowerCase().trim(); renderList(); renderMarkers(); });
$('#search').addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.target.value = ''; S.filter.q = ''; renderList(); renderMarkers(); e.target.blur(); } e.stopPropagation(); });
$('#teamFilter').addEventListener('click', (e) => {
  const b = e.target.closest('button'); if (!b) return;
  S.filter.team = b.dataset.team;
  $$('#teamFilter button').forEach((x) => x.classList.toggle('on', x === b));
  renderList(); renderMarkers();
});
$('#typeChips').addEventListener('click', (e) => {
  const b = e.target.closest('.chip'); if (!b) return;
  const t = b.dataset.type; S.filter.types.has(t) ? S.filter.types.delete(t) : S.filter.types.add(t);
  renderChips(); renderList(); renderMarkers();
});

/* ============ Tastatur ============ */
document.addEventListener('keydown', (e) => {
  if (e.target.matches('input, textarea, select') || document.querySelector('dialog[open]')) return;
  const k = e.key, ctrl = e.ctrlKey || e.metaKey;
  if (ctrl && k.toLowerCase() === 'o') { e.preventDefault(); return openDialog(); }
  if (!S.file) return;
  if (ctrl) {
    const kk = k.toLowerCase();
    if (kk === 's') { e.preventDefault(); return save(e.shiftKey); }
    if (kk === 'z') { e.preventDefault(); return undo(); }
    if (kk === 'd') { e.preventDefault(); return pinDrawing(); }
    if (kk === 'p') { e.preventDefault(); return screenshot(); }
    if (kk === 'f') { e.preventDefault(); return $('#search').focus(); }
    return;
  }
  const map = {
    ' ': togglePlay, 'k': togglePlay, 'K': togglePlay,
    'ArrowLeft': () => skip(e.shiftKey ? -10 : -5), 'ArrowRight': () => skip(e.shiftKey ? 10 : 5),
    'ArrowUp': () => nextTag(-1), 'ArrowDown': () => nextTag(1),
    ',': () => stepFrame(-1), '.': () => stepFrame(1),
    'j': () => changeSpeed(-1), 'J': () => changeSpeed(-1), 'l': () => changeSpeed(1), 'L': () => changeSpeed(1),
    'q': toggleLoop, 'Q': toggleLoop,
    'f': toggleFullscreen, 'F': toggleFullscreen,
    'b': () => toggleSidebar(), 'B': () => toggleSidebar(),
    'm': () => openTagDialog(null), 'M': () => openTagDialog(null),
    'v': () => setTool('pointer'), 'V': () => setTool('pointer'),
    'h': () => setTool('hand'), 'H': () => setTool('hand'),
    'p': () => setTool('pen'), 'P': () => setTool('pen'),
    'a': () => setTool('arrow'), 'A': () => setTool('arrow'),
    'w': () => setTool('route'), 'W': () => setTool('route'),
    'e': () => setTool('ellipse'), 'E': () => setTool('ellipse'),
    'r': () => setTool('zone'), 'R': () => setTool('zone'),
    's': () => setTool('spot'), 'S': () => setTool('spot'),
    't': () => setTool('text'), 'T': () => setTool('text'),
    'c': clearDrawing, 'C': clearDrawing,
    'd': toggleDraw, 'D': toggleDraw,
    '+': () => zoomAt(1.25), '=': () => zoomAt(1.25), '-': () => zoomAt(0.8), '0': resetZoom,
    '?': () => $('#helpDialog').showModal(),
    'Escape': () => { if (S.tool !== 'pointer') setTool('pointer'); else if (S.zoom.s > 1) resetZoom(); else if (document.body.classList.contains('fullscreen')) toggleFullscreen(); },
    'Home': () => seek(0), 'End': () => seek(video.duration - 0.1)
  };
  if (/^[1-5]$/.test(k)) { e.preventDefault(); return setColor($$('#colors .color')[+k - 1].dataset.color); }
  const fn = map[k];
  if (fn) { e.preventDefault(); fn(); }
});

/* ============ Maus-Ruhe ============ */
let idleTimer;
document.addEventListener('mousemove', () => {
  document.body.classList.remove('idle');
  clearTimeout(idleTimer);
  idleTimer = setTimeout(() => document.body.classList.add('idle'), 2600);
});

/* ============ Drag & Drop ============ */
let dragDepth = 0;
window.addEventListener('dragenter', (e) => { e.preventDefault(); dragDepth++; document.body.classList.add('dragging'); });
window.addEventListener('dragleave', () => { if (--dragDepth <= 0) { dragDepth = 0; document.body.classList.remove('dragging'); } });
window.addEventListener('dragover', (e) => e.preventDefault());
window.addEventListener('drop', async (e) => {
  e.preventDefault(); dragDepth = 0; document.body.classList.remove('dragging');
  const files = Array.from(e.dataTransfer.files || []);
  if (!files.length) return;
  if (!api) return loadBrowserFiles(files);
  const pick = files.find((f) => /\.(hdspiel|json|csv)$/i.test(f.name)) || files.find((f) => /\.zip$/i.test(f.name)) || files[0];
  await openPath(api.pathForFile(pick));
});

/* ============ Browser-Ersatz (ohne Installation) ============ */
$('#fallbackFile').addEventListener('change', (e) => { loadBrowserFiles(Array.from(e.target.files)); e.target.value = ''; });
function showBusy(title, name, done, total) {
  $('#busy').hidden = false;
  $('#busyTitle').textContent = title;
  if (name) $('#busyName').textContent = name;
  const p = total ? Math.min(100, Math.floor(done / total * 100)) : 0;
  $('#busyBar').style.width = p + '%';
  const gb = (v) => (v / 1e9).toFixed(1).replace('.', ',') + ' GB';
  $('#busyPct').textContent = total > 2e8 ? `${p} %  (${gb(done)} von ${gb(total)})` : p + ' %';
}
function hideBusy() { $('#busy').hidden = true; }
if (api && api.onUnpackProgress) api.onUnpackProgress((v) => { if (S.unpacking) showBusy('Paket wird entpackt', v.name, v.done, v.total); });
async function loadBrowserFiles(files) {
  if (files.some((f) => /\.zip$/i.test(f.name)) && !files.some((f) => /\.(hdspiel|json|csv)$/i.test(f.name))) {
    return toast('ZIP-Pakete bitte im installierten Viewer öffnen oder vorher entpacken.', true);
  }
  const vid = files.find((f) => /^video\//.test(f.type) || /\.(mp4|m4v|mov|mkv|webm|ogv)$/i.test(f.name));
  const sp = files.find((f) => /\.(hdspiel|json|csv)$/i.test(f.name));
  const raw = sp ? await sp.text() : null;
  applyLoad({
    raw, rawType: sp && /\.csv$/i.test(sp.name) ? 'csv' : 'json',
    videoUrl: vid ? URL.createObjectURL(vid) : null,
    videoName: vid ? vid.name : null,
    folder: null
  });
}

/* ============ Start ============ */
async function init() {
  let st = {};
  if (api) st = await api.loadSettings();
  else try { st = JSON.parse(localStorage.getItem('hdv-settings') || '{}'); } catch {}
  S.settings = { ...DEFAULT_SETTINGS, ...st };
  setColor(S.settings.color); setWidth(S.settings.width);
  toggleSidebar(S.settings.sidebar);
  video.volume = S.settings.volume ?? 1;
  setTool('pointer');
  updateDrawButtons();
  renderHeader();
  if (api) {
    S.version = await api.version();
    $('#versionLabel').textContent = 'Version ' + S.version;
    api.onOpenPath((p) => openPath(p));
    api.onUpdate(renderUpdate);
    renderUpdate(await api.updateState());
    api.onSaveAndClose(async () => { if (await save(false)) api.closeNow(); });
    const recent = await api.recent();
    if (recent.length) {
      $('#recent').hidden = false;
      $('#recentList').innerHTML = recent.map((r) => {
        const d = r.geoeffnet ? new Date(r.geoeffnet).toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: '2-digit' }) : '';
        return `<li><button data-path="${esc(r.path)}"><span style="min-width:0"><span class="r-name">${esc(r.name)}</span><span class="r-path">${esc(r.path)}</span></span><span class="r-date">${d}</span></button></li>`;
      }).join('');
      $('#recentList').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) openPath(b.dataset.path); });
    }
    const first = await api.initialFile();
    if (first) openPath(first);
  } else {
    $('#versionLabel').textContent = 'Browser-Vorschau';
  }
}
window.__hdv = { S, applyLoad, parseSpiel, gotoTag, commitShape, pinDrawing, redraw, setTool };
init();
})();
