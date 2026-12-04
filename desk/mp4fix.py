"""Macht aus einem fragmentierten MP4 (Aufnahme im Browser) ein normales MP4 mit Laufzeit und Zeitleiste.
Ohne zusaetzliche Programme: das Video wird nicht neu berechnet, nur die Tabellen werden neu geschrieben."""
import struct


def _boxes(b, start, end):
    i = start
    while i + 8 <= end:
        sz, t = struct.unpack(">I4s", b[i:i + 8])
        h = 8
        if sz == 1:
            sz = struct.unpack(">Q", b[i + 8:i + 16])[0]
            h = 16
        elif sz == 0:
            sz = end - i
        if sz < h or i + sz > end:
            break
        yield t, i, h, sz
        i += sz


def _box(t, payload):
    return struct.pack(">I4s", 8 + len(payload), t) + payload


def _full(t, ver, flags, payload):
    return _box(t, struct.pack(">I", (ver << 24) | flags) + payload)


def _rle(vals):
    out = []
    for v in vals:
        if out and out[-1][1] == v:
            out[-1][0] += 1
        else:
            out.append([1, v])
    return out


def fix_fmp4(data):
    """Gibt die korrigierten Bytes zurueck, oder None wenn die Datei kein fragmentiertes MP4 ist."""
    top = list(_boxes(data, 0, len(data)))
    ftyp = None
    moov = None
    frags = []
    cur = None
    for t, i, h, sz in top:
        if t == b"ftyp":
            ftyp = data[i:i + sz]
        elif t == b"moov":
            moov = (i, h, sz)
        elif t == b"moof":
            cur = (i, h, sz)
        elif t == b"mdat":
            frags.append((cur, (i, h, sz)))
            cur = None
    if not moov or not ftyp or not any(f[0] for f in frags):
        return None

    # --- moov lesen: Spuren, trex Vorgaben
    mi, mh, msz = moov
    tracks = {}      # id -> dict
    order = []
    trex = {}
    movie_ts = 1000
    for t, i, h, sz in _boxes(data, mi + mh, mi + msz):
        if t == b"mvhd":
            ver = data[i + h]
            movie_ts = struct.unpack(">I", data[i + h + 4 + (16 if ver == 1 else 8):][:4])[0]
        elif t == b"mvex":
            for t2, i2, h2, sz2 in _boxes(data, i + h, i + sz):
                if t2 == b"trex":
                    tid, d_desc, d_dur, d_size, d_flags = struct.unpack(">5I", data[i2 + h2 + 4:i2 + h2 + 24])
                    trex[tid] = (d_dur, d_size, d_flags)
        elif t == b"trak":
            info = {"box": (i, h, sz), "samples": [], "chunks": []}
            for t2, i2, h2, sz2 in _boxes(data, i + h, i + sz):
                if t2 == b"tkhd":
                    ver = data[i2 + h2]
                    info["id"] = struct.unpack(">I", data[i2 + h2 + 4 + (16 if ver == 1 else 8):][:4])[0]
                elif t2 == b"mdia":
                    for t3, i3, h3, sz3 in _boxes(data, i2 + h2, i2 + sz2):
                        if t3 == b"mdhd":
                            ver = data[i3 + h3]
                            info["ts"] = struct.unpack(">I", data[i3 + h3 + 4 + (16 if ver == 1 else 8):][:4])[0]
                        elif t3 == b"hdlr":
                            info["hdlr"] = data[i3 + h3 + 8:i3 + h3 + 12]
            if "id" in info and "ts" in info:
                tracks[info["id"]] = info
                order.append(info["id"])
    if not tracks:
        return None

    # --- Fragmente lesen
    mdats = []
    for moof, mdat in frags:
        mdats.append((mdat[0] + mdat[1], mdat[0] + mdat[2]))
    for k, (moof, mdat) in enumerate(frags):
        if not moof:
            continue
        oi, oh, osz = moof
        for t, i, h, sz in _boxes(data, oi + oh, oi + osz):
            if t != b"traf":
                continue
            tid = None
            base = oi
            d_dur = d_size = d_flags = None
            truns = []
            for t2, i2, h2, sz2 in _boxes(data, i + h, i + sz):
                p = i2 + h2
                if t2 == b"tfhd":
                    fl = struct.unpack(">I", data[p:p + 4])[0] & 0xFFFFFF
                    tid = struct.unpack(">I", data[p + 4:p + 8])[0]
                    q = p + 8
                    if fl & 1:
                        base = struct.unpack(">Q", data[q:q + 8])[0]
                        q += 8
                    if fl & 2:
                        q += 4
                    if fl & 8:
                        d_dur = struct.unpack(">I", data[q:q + 4])[0]
                        q += 4
                    if fl & 0x10:
                        d_size = struct.unpack(">I", data[q:q + 4])[0]
                        q += 4
                    if fl & 0x20:
                        d_flags = struct.unpack(">I", data[q:q + 4])[0]
                        q += 4
                elif t2 == b"trun":
                    truns.append((p, p + sz2 - h2))
            if tid not in tracks:
                continue
            tx = trex.get(tid, (0, 0, 0))
            d_dur = tx[0] if d_dur is None else d_dur
            d_size = tx[1] if d_size is None else d_size
            d_flags = tx[2] if d_flags is None else d_flags
            tr = tracks[tid]
            pos = None
            for p, pend in truns:
                w = struct.unpack(">I", data[p:p + 4])[0]
                ver, fl = w >> 24, w & 0xFFFFFF
                cnt = struct.unpack(">I", data[p + 4:p + 8])[0]
                q = p + 8
                if fl & 1:
                    off = struct.unpack(">i", data[q:q + 4])[0]
                    q += 4
                    pos = base + off
                elif pos is None:
                    pos = base
                first_flags = None
                if fl & 4:
                    first_flags = struct.unpack(">I", data[q:q + 4])[0]
                    q += 4
                start = pos
                for n in range(cnt):
                    dur, size, flags, cts = d_dur, d_size, d_flags, 0
                    if fl & 0x100:
                        dur = struct.unpack(">I", data[q:q + 4])[0]
                        q += 4
                    if fl & 0x200:
                        size = struct.unpack(">I", data[q:q + 4])[0]
                        q += 4
                    if fl & 0x400:
                        flags = struct.unpack(">I", data[q:q + 4])[0]
                        q += 4
                    elif n == 0 and first_flags is not None:
                        flags = first_flags
                    if fl & 0x800:
                        cts = struct.unpack(">i" if ver else ">I", data[q:q + 4])[0]
                        q += 4
                    if n == 0 and first_flags is not None and (fl & 0x400):
                        flags = first_flags
                    tr["samples"].append((dur, size, flags, cts))
                    pos += size
                tr["chunks"].append((start, cnt, k))

    # --- neue Tabellen
    def build_stbl(tr, stsd, offmap):
        s = tr["samples"]
        stts = _rle([x[0] for x in s])
        body = stsd
        body += _full(b"stts", 0, 0, struct.pack(">I", len(stts)) + b"".join(struct.pack(">II", c, v) for c, v in stts))
        cts = [x[3] for x in s]
        if any(cts):
            c2 = _rle(cts)
            neg = any(v < 0 for v in cts)
            body += _full(b"ctts", 1 if neg else 0, 0, struct.pack(">I", len(c2)) + b"".join(struct.pack(">Ii" if neg else ">II", c, v) for c, v in c2))
        if tr.get("hdlr") == b"vide":
            sync = [n + 1 for n, x in enumerate(s) if not (x[2] & 0x10000)]
            if len(sync) != len(s):
                body += _full(b"stss", 0, 0, struct.pack(">I", len(sync)) + b"".join(struct.pack(">I", v) for v in sync))
        body += _full(b"stsz", 0, 0, struct.pack(">II", 0, len(s)) + b"".join(struct.pack(">I", x[1]) for x in s))
        stsc = _rle([c[1] for c in tr["chunks"]])
        ent = []
        first = 1
        for cnt, spc in stsc:
            ent.append(struct.pack(">III", first, spc, 1))
            first += cnt
        body += _full(b"stsc", 0, 0, struct.pack(">I", len(ent)) + b"".join(ent))
        offs = [offmap(c[0]) for c in tr["chunks"]]
        body += _full(b"stco", 0, 0, struct.pack(">I", len(offs)) + b"".join(struct.pack(">I", o & 0xFFFFFFFF) for o in offs))
        return _box(b"stbl", body)

    def patch_dur(box, ver_off, dur, kind):
        # box: Bytes der Box inkl. Kopf; schreibt Laufzeit
        b = bytearray(box)
        ver = b[8]
        if kind == "mvhd" or kind == "mdhd":
            o = 8 + 4 + (16 if ver == 1 else 8) + 4
        else:  # tkhd
            o = 8 + 4 + (16 if ver == 1 else 8) + 4 + 4
        if ver == 1:
            b[o:o + 8] = struct.pack(">Q", dur)
        else:
            b[o:o + 4] = struct.pack(">I", min(dur, 0xFFFFFFFF))
        return bytes(b)

    tdur = {tid: sum(x[0] for x in tr["samples"]) for tid, tr in tracks.items()}
    mdur = max([int(tdur[t] * movie_ts / tracks[t]["ts"]) for t in tracks] or [0])

    def build_moov(offmap):
        out = b""
        for t, i, h, sz in _boxes(data, mi + mh, mi + msz):
            raw = data[i:i + sz]
            if t == b"mvex":
                continue
            if t == b"mvhd":
                out += patch_dur(raw, 0, mdur, "mvhd")
            elif t == b"trak":
                tid = None
                for tt in tracks.values():
                    if tt["box"][0] == i:
                        tid = tt["id"]
                if tid is None:
                    out += raw
                    continue
                tr = tracks[tid]
                tb = b""
                for t2, i2, h2, sz2 in _boxes(data, i + h, i + sz):
                    r2 = data[i2:i2 + sz2]
                    if t2 == b"tkhd":
                        tb += patch_dur(r2, 0, int(tdur[tid] * movie_ts / tr["ts"]), "tkhd")
                    elif t2 == b"mdia":
                        mb = b""
                        for t3, i3, h3, sz3 in _boxes(data, i2 + h2, i2 + sz2):
                            r3 = data[i3:i3 + sz3]
                            if t3 == b"mdhd":
                                mb += patch_dur(r3, 0, tdur[tid], "mdhd")
                            elif t3 == b"minf":
                                nb = b""
                                for t4, i4, h4, sz4 in _boxes(data, i3 + h3, i3 + sz3):
                                    r4 = data[i4:i4 + sz4]
                                    if t4 == b"stbl":
                                        stsd = b""
                                        for t5, i5, h5, sz5 in _boxes(data, i4 + h4, i4 + sz4):
                                            if t5 == b"stsd":
                                                stsd = data[i5:i5 + sz5]
                                        nb += build_stbl(tr, stsd, offmap)
                                    else:
                                        nb += r4
                                mb += _box(b"minf", nb)
                            else:
                                mb += r3
                        tb += _box(b"mdia", mb)
                    else:
                        tb += r2
                out += _box(b"trak", tb)
            else:
                out += raw
        return _box(b"moov", out)

    size0 = len(build_moov(lambda a: 0))
    total = sum(e - s for s, e in mdats)
    base0 = len(ftyp) + size0 + 8
    starts = []
    acc = base0
    for s, e in mdats:
        starts.append(acc)
        acc += e - s

    def offmap(a):
        for k, (s, e) in enumerate(mdats):
            if s <= a < e or (a == s and e == s):
                return starts[k] + (a - s)
        return 0

    moov_new = build_moov(offmap)
    if len(moov_new) != size0 or total + base0 >= 0xFFFFFFFF:
        return None
    out = bytearray(ftyp)
    out += moov_new
    out += struct.pack(">I4s", 8 + total, b"mdat")
    for s, e in mdats:
        out += data[s:e]
    return bytes(out)
