'use strict';
// Entpacken von ZIP-Dateien ohne Zusatzpakete.
// Unterstützt "Stored" und "Deflate", ZIP64 (Videos über 4 GB),
// Datenbeschreiber (gestreamte ZIPs wie aus dem Highlight Desk) und UTF-8-Namen.
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');

const CP437 = 'ÇüéâäàåçêëèïîìÄÅÉæÆôöòûùÿÖÜ¢£¥₧ƒáíóúñÑªº¿⌐¬½¼¡«»░▒▓│┤╡╢╖╕╣║╗╝╜╛┐└┴┬├─┼╞╟╚╔╩╦╠═╬╧╨╤╥╙╘╒╓╫╪┘┌█▄▌▐▀αßΓπΣσµτΦΘΩδ∞φε∩≡±≥≤⌠⌡÷≈°∙·√ⁿ²■ ';

function decodeName(buf, utf8) {
  if (utf8) return buf.toString('utf8');
  const s = buf.toString('utf8');
  if (!s.includes('�')) return s;
  let out = '';
  for (const b of buf) out += b < 128 ? String.fromCharCode(b) : CP437[b - 128];
  return out;
}

function readAt(fd, pos, len) {
  const b = Buffer.alloc(len);
  let off = 0;
  while (off < len) {
    const n = fs.readSync(fd, b, off, len - off, pos + off);
    if (!n) break;
    off += n;
  }
  return b.subarray(0, off);
}

function readU64(b, o) { return Number(b.readBigUInt64LE(o)); }

/** Liest das Inhaltsverzeichnis einer ZIP-Datei. */
function listZip(file) {
  const fd = fs.openSync(file, 'r');
  try {
    const size = fs.fstatSync(fd).size;
    const tailLen = Math.min(size, 65557);
    const tail = readAt(fd, size - tailLen, tailLen);
    let eocd = -1;
    for (let i = tail.length - 22; i >= 0; i--) {
      if (tail.readUInt32LE(i) === 0x06054b50) { eocd = i; break; }
    }
    if (eocd < 0) throw new Error('Das ist keine gültige ZIP-Datei (Inhaltsverzeichnis fehlt). Ist der Download vollständig?');
    let count = tail.readUInt16LE(eocd + 10);
    let cdSize = tail.readUInt32LE(eocd + 12);
    let cdOff = tail.readUInt32LE(eocd + 16);
    const eocdAbs = size - tailLen + eocd;
    if (count === 0xffff || cdSize === 0xffffffff || cdOff === 0xffffffff) {
      const loc = readAt(fd, eocdAbs - 20, 20);
      if (loc.readUInt32LE(0) !== 0x07064b50) throw new Error('ZIP64-Verzeichnis nicht gefunden.');
      const z64 = readAt(fd, readU64(loc, 8), 56);
      if (z64.readUInt32LE(0) !== 0x06064b50) throw new Error('ZIP64-Verzeichnis beschädigt.');
      count = readU64(z64, 32);
      cdSize = readU64(z64, 40);
      cdOff = readU64(z64, 48);
    }
    const cd = readAt(fd, cdOff, cdSize);
    const entries = [];
    let p = 0;
    for (let i = 0; i < count; i++) {
      if (cd.readUInt32LE(p) !== 0x02014b50) throw new Error('ZIP-Inhaltsverzeichnis beschädigt.');
      const flags = cd.readUInt16LE(p + 8);
      const method = cd.readUInt16LE(p + 10);
      let csize = cd.readUInt32LE(p + 20);
      let usize = cd.readUInt32LE(p + 24);
      const nlen = cd.readUInt16LE(p + 28);
      const xlen = cd.readUInt16LE(p + 30);
      const clen = cd.readUInt16LE(p + 32);
      let lho = cd.readUInt32LE(p + 42);
      const name = decodeName(cd.subarray(p + 46, p + 46 + nlen), !!(flags & 0x800));
      let x = p + 46 + nlen;
      const xEnd = x + xlen;
      while (x + 4 <= xEnd) {
        const id = cd.readUInt16LE(x), len = cd.readUInt16LE(x + 2);
        if (id === 0x0001) {
          let q = x + 4;
          if (usize === 0xffffffff) { usize = readU64(cd, q); q += 8; }
          if (csize === 0xffffffff) { csize = readU64(cd, q); q += 8; }
          if (lho === 0xffffffff) { lho = readU64(cd, q); q += 8; }
        }
        x += 4 + len;
      }
      entries.push({ name, method, csize, usize, lho, dir: name.endsWith('/'), encrypted: !!(flags & 1) });
      p = xEnd + clen;
    }
    return entries;
  } finally {
    fs.closeSync(fd);
  }
}

function safeJoin(dest, name) {
  const parts = name.replace(/\\/g, '/').split('/').filter((s) => s && s !== '.' && s !== '..');
  if (!parts.length) return null;
  const clean = parts.map((s) => s.replace(/[<>:"|?*\x00-\x1f]/g, '_').replace(/[. ]+$/, '') || '_');
  const out = path.join(dest, ...clean);
  if (!path.resolve(out).startsWith(path.resolve(dest) + path.sep)) return null;
  return out;
}

/**
 * Entpackt die ZIP-Datei nach dest. Bereits vorhandene Dateien mit gleicher Größe
 * werden übersprungen (schnelles erneutes Öffnen, eigene Änderungen bleiben erhalten).
 * onProgress(done, total) meldet den Fortschritt in Bytes.
 */
async function extractZip(file, dest, onProgress) {
  const entries = listZip(file);
  const files = entries.filter((e) => !e.dir);
  if (files.some((e) => e.encrypted)) throw new Error('Die ZIP-Datei ist mit einem Passwort geschützt.');
  const bad = files.find((e) => e.method !== 0 && e.method !== 8);
  if (bad) throw new Error('Nicht unterstütztes Packverfahren in der ZIP-Datei (' + bad.name + ').');
  const total = files.reduce((a, e) => a + e.usize, 0) || 1;
  let done = 0;
  const report = () => onProgress && onProgress(done, total);
  const written = [];
  fs.mkdirSync(dest, { recursive: true });
  const fd = fs.openSync(file, 'r');
  try {
    for (const e of files) {
      const out = safeJoin(dest, e.name);
      if (!out) continue;
      written.push(out);
      try {
        const st = fs.statSync(out);
        if (st.isFile() && st.size === e.usize && !/\.hdspiel$/i.test(out)) { done += e.usize; report(); continue; }
        if (st.isFile() && /\.hdspiel$/i.test(out)) { done += e.usize; report(); continue; }
      } catch {}
      const lh = readAt(fd, e.lho, 30);
      if (lh.readUInt32LE(0) !== 0x04034b50) throw new Error('ZIP-Datei beschädigt bei ' + e.name);
      const start = e.lho + 30 + lh.readUInt16LE(26) + lh.readUInt16LE(28);
      fs.mkdirSync(path.dirname(out), { recursive: true });
      const tmp = out + '.teil';
      await new Promise((resolve, reject) => {
        const src = e.csize > 0
          ? fs.createReadStream(null, { fd, autoClose: false, start, end: start + e.csize - 1, highWaterMark: 1 << 20 })
          : require('stream').Readable.from([]);
        const sink = fs.createWriteStream(tmp);
        let stream = src;
        if (e.method === 8) stream = src.pipe(zlib.createInflateRaw());
        let last = 0;
        stream.on('data', (chunk) => {
          done += chunk.length;
          const now = Date.now();
          if (now - last > 120) { last = now; report(); }
        });
        src.on('error', reject);
        stream.on('error', reject);
        sink.on('error', reject);
        sink.on('finish', resolve);
        stream.pipe(sink);
      });
      fs.renameSync(tmp, out);
      report();
    }
  } finally {
    fs.closeSync(fd);
  }
  return written;
}

module.exports = { listZip, extractZip };
