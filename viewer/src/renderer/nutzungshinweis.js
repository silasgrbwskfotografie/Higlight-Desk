/* Highlight Desk Viewer · Nutzungshinweis
   silasgrbwsk. Fotografie

   Zeigt vor dem ersten Ansehen eines Viewer-Pakets die Nutzungsbedingungen.
   Der Empfänger muss ein Häkchen setzen und "Akzeptieren und Viewer öffnen"
   klicken. Die Zustimmung wird pro Paket auf diesem Gerät gespeichert.
   Unten links bleibt ein Knopf "§ Nutzungshinweis", über den der Text mit
   dem Zeitpunkt der Zustimmung jederzeit wieder aufgerufen werden kann.

   Nutzung:
     Nutzungshinweis.pruefen({ paketId, spiel, datum, empfaenger }) -> Promise<boolean>
       true  = Zustimmung liegt vor (oder wurde gerade gegeben)
       false = abgelehnt
     Nutzungshinweis.anzeigen()  zeigt den Text erneut (nur lesen)
     Nutzungshinweis.offen       true, solange auf eine Zustimmung gewartet wird

   Alternativ (wie in einer HTML-Seite): window.NUTZUNGSHINWEIS = {...} vor dem
   Einbinden setzen, dann wird beim Laden automatisch geprüft. */
(function () {
  'use strict';

  /* ---------- Feste Angaben ---------- */
  var ANBIETER = {
    firma: 'silasgrbwsk. Fotografie',
    name: 'Silas Grabowski',
    adresse: 'Althusiusstraße 2B, 26723 Emden',
    email: 'info@silasgrbwskfotografie.de',
    telefon: '+49 170 8180514',
    web: 'silasgrbwskfotografie.de'
  };
  var STAND = '21.10.2026';
  var SPEICHER_KEY = 'hdv-nutzungshinweis';

  /* ---------- Text der Bedingungen ---------- */
  function bedingungen(c) {
    var fuer = c.empfaenger ? 'Das Paket ist ausschließlich bestimmt für: ' + c.empfaenger + '.' : 'Das Paket ist ausschließlich für den Empfänger dieses Pakets bestimmt.';
    return [
      { t: 'Wem gehören die Aufnahmen?',
        p: 'Videoaufnahmen, Clips, Standbilder und Spieldaten in diesem Paket wurden von ' + ANBIETER.firma + ' (' + ANBIETER.name + ') erstellt. Alle Rechte daran liegen bei ' + ANBIETER.name + ', soweit nichts anderes schriftlich vereinbart ist.' },
      { t: 'Wofür darfst du sie nutzen?',
        p: fuer + ' Erlaubt ist die interne Nutzung zur Spielanalyse, Trainingsvorbereitung und Besprechung mit der eigenen Mannschaft. Eigene Zeichnungen, Szenen und Standbilder für diesen Zweck sind in Ordnung.' },
      { t: 'Was ist nicht erlaubt?',
        p: 'Ohne vorherige schriftliche Zustimmung von ' + ANBIETER.name + ' dürfen die Aufnahmen und Ausschnitte daraus nicht veröffentlicht werden. Das gilt für Instagram, Facebook, TikTok, YouTube, Webseiten, öffentliche Gruppen und Kanäle. Sie dürfen auch nicht an Dritte weitergegeben, verkauft oder für Werbung genutzt werden. Dritte sind zum Beispiel andere Vereine, Spielerberater oder die Presse.' },
      { t: 'Persönlichkeitsrechte und Datenschutz',
        p: 'Auf den Aufnahmen sind Spieler, Schiedsrichter, Betreuer und Zuschauer zu erkennen. Bitte geh sorgsam damit um. Bewahre das Paket so auf, dass Unbefugte keinen Zugriff haben, und lösche es, sobald du es für die Analyse nicht mehr brauchst. Möchte eine abgebildete Person nicht, dass eine Szene gezeigt wird, nimm Rücksicht darauf.' },
      { t: 'Veröffentlichung gewünscht?',
        p: 'Du möchtest einen Clip oder ein Bild posten, zum Beispiel für den Verein? Frag kurz nach. Fertige Highlight-Clips für Social Media gibt es auf Anfrage bei ' + ANBIETER.firma + '.' },
      { t: 'Bei Verstößen',
        p: 'Bei einer Nutzung entgegen diesem Hinweis kann ' + ANBIETER.name + ' verlangen, dass sie sofort beendet und veröffentlichte Inhalte entfernt werden. Weitere Rechte bleiben vorbehalten.' }
    ];
  }

  /* ---------- Speicher (Gerät) ---------- */
  var api = window.api && window.api.consentGet ? window.api : null;
  var cache = null;
  // Im Programm: Datei nutzungshinweis-zustimmungen.json im Benutzerordner.
  // Ohne Programm (reine HTML-Seite): Browser-Speicher.
  function ladeAlle() {
    if (api) return api.consentGet().then(function (d) { cache = d || {}; return cache; }).catch(function () { return cache || {}; });
    if (cache) return Promise.resolve(cache);
    try { cache = JSON.parse(localStorage.getItem(SPEICHER_KEY) || '{}') || {}; } catch (e) { cache = {}; }
    return Promise.resolve(cache);
  }
  function speichere(id, eintrag) {
    cache = cache || {};
    cache[id] = eintrag;
    if (api) return api.consentSet(id, eintrag).catch(function () {});
    try { localStorage.setItem(SPEICHER_KEY, JSON.stringify(cache)); } catch (e) {}
    return Promise.resolve();
  }

  /* ---------- Darstellung ---------- */
  var css = [
    '.nh-dlg{width:min(680px,calc(100% - 24px));max-height:calc(100% - 24px);padding:0;border:1px solid var(--nh-line);border-radius:18px;background:var(--nh-bg);color:var(--nh-text);box-shadow:0 30px 90px rgba(0,0,0,.6);overflow:hidden;font-family:"Inter","Segoe UI Variable Text","Segoe UI",system-ui,sans-serif;line-height:1.5}',
    '.nh-dlg::backdrop{background:rgba(5,8,6,.82);backdrop-filter:blur(4px)}',
    '.nh-dlg{--nh-bg:#131a16;--nh-bg2:#1a231e;--nh-line:#33423a;--nh-text:#eef4f0;--nh-muted:#8c9d94;--nh-goal:#19b45a;--nh-home:#c8202f;--nh-away:#1470b8}',
    '@media (prefers-color-scheme: light){.nh-dlg.nh-auto{--nh-bg:#ffffff;--nh-bg2:#f1f4f2;--nh-line:#c4cfc8;--nh-text:#101913;--nh-muted:#5b6b62}}',
    '.nh-in{display:flex;flex-direction:column;max-height:calc(100vh - 24px)}',
    '.nh-head{position:relative;padding:18px 22px 16px;background:linear-gradient(90deg,color-mix(in srgb,var(--nh-home) 22%,var(--nh-bg)),var(--nh-bg) 50%,color-mix(in srgb,var(--nh-away) 22%,var(--nh-bg)))}',
    '.nh-head:after{content:"";position:absolute;left:0;right:0;bottom:0;height:3px;background:linear-gradient(90deg,var(--nh-home) 50%,var(--nh-away) 50%)}',
    '.nh-kicker{font-size:.72rem;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:var(--nh-muted)}',
    '.nh-head h2{margin:2px 0 6px;font-size:1.35rem;font-weight:800}',
    '.nh-meta{display:grid;grid-template-columns:auto 1fr;gap:2px 12px;font-size:.88rem}',
    '.nh-meta dt{color:var(--nh-muted)}.nh-meta dd{margin:0;font-weight:700;min-width:0;overflow-wrap:anywhere}',
    '.nh-body{padding:14px 22px 6px;overflow-y:auto;user-select:text}',
    '.nh-body h3{margin:12px 0 2px;font-size:.95rem;font-weight:800}',
    '.nh-body p{margin:0;font-size:.9rem;color:var(--nh-text);opacity:.92}',
    '.nh-kontakt{margin:14px 0 6px;padding:10px 12px;border:1px solid var(--nh-line);border-radius:12px;background:var(--nh-bg2);font-size:.85rem}',
    '.nh-kontakt b{display:block}',
    '.nh-foot{padding:14px 22px 18px;border-top:1px solid var(--nh-line);display:flex;flex-direction:column;gap:12px;background:var(--nh-bg)}',
    '.nh-chk{display:flex;gap:10px;align-items:flex-start;font-size:.92rem;cursor:pointer}',
    '.nh-chk input{width:20px;height:20px;margin:1px 0 0;accent-color:var(--nh-goal);flex:none;cursor:pointer}',
    '.nh-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}',
    '.nh-row .nh-grow{flex:1}',
    '.nh-btn{font:inherit;font-weight:800;cursor:pointer;border:1px solid var(--nh-line);background:var(--nh-bg2);color:var(--nh-text);border-radius:10px;padding:10px 16px;min-height:44px}',
    '.nh-btn:hover{border-color:#41544a}',
    '.nh-btn.nh-pri{background:var(--nh-goal);border-color:var(--nh-goal);color:#04140a}',
    '.nh-btn.nh-pri:disabled{opacity:.4;cursor:not-allowed}',
    '.nh-btn:focus-visible,.nh-chk input:focus-visible{outline:2px solid var(--nh-text);outline-offset:2px}',
    '.nh-ok{font-size:.85rem;color:var(--nh-muted)}.nh-ok b{color:var(--nh-goal)}',
    '.nh-hint{font-size:.78rem;color:var(--nh-muted)}',
    '.nh-fab{font:700 .78rem/1 "Inter","Segoe UI",system-ui,sans-serif;cursor:pointer;border:1px solid #33423a;background:rgba(13,19,16,.92);color:#cfd9d3;border-radius:999px;padding:7px 12px;display:inline-flex;align-items:center;gap:6px}',
    '.nh-fab:hover{color:#fff;border-color:#41544a}',
    '.nh-fab.nh-float{position:fixed;left:12px;bottom:12px;z-index:70}',
    '@media (max-width:560px){.nh-head,.nh-body,.nh-foot{padding-left:16px;padding-right:16px}.nh-row .nh-btn{flex:1}}'
  ].join('\n');

  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function fmtZeit(iso) {
    try { var d = new Date(iso); return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' }) + ', ' + d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' }) + ' Uhr'; }
    catch (e) { return iso; }
  }

  var styleDa = false, dlg = null, aktuell = null, fab = null, fabZiel = null;
  function setupStyle() {
    if (styleDa) return; styleDa = true;
    var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  }

  function baueDialog(c, modus, eintrag) {
    setupStyle();
    if (dlg) { try { dlg.close(); } catch (e) {} dlg.remove(); }
    dlg = document.createElement('dialog');
    dlg.className = 'nh-dlg' + (c.hellDunkel ? ' nh-auto' : '');
    dlg.setAttribute('aria-labelledby', 'nhTitel');
    var meta = '';
    if (c.spiel) meta += '<dt>Spiel</dt><dd>' + esc(c.spiel) + '</dd>';
    if (c.datum) meta += '<dt>Datum</dt><dd>' + esc(c.datum) + '</dd>';
    meta += '<dt>Empfänger</dt><dd>' + esc(c.empfaenger || 'Empfänger dieses Pakets') + '</dd>';
    if (c.paketId) meta += '<dt>Paket</dt><dd>' + esc(c.paketId) + '</dd>';
    var abs = bedingungen(c).map(function (b) { return '<h3>' + esc(b.t) + '</h3><p>' + esc(b.p) + '</p>'; }).join('');
    var fuss;
    if (modus === 'zustimmen') {
      fuss = '<label class="nh-chk"><input type="checkbox" id="nhChk"><span>Ich habe den Nutzungshinweis gelesen und nutze die Aufnahmen nur wie beschrieben.</span></label>' +
        '<div class="nh-row"><button type="button" class="nh-btn" id="nhNein">Ablehnen</button><span class="nh-grow"></span><button type="button" class="nh-btn nh-pri" id="nhJa" disabled>Akzeptieren und Viewer öffnen</button></div>' +
        '<div class="nh-hint">Die Zustimmung wird mit Datum und Uhrzeit auf diesem Gerät gespeichert. Es werden keine Daten verschickt. Der Viewer fragt nur bei GitHub nach, ob es eine neue Programmversion gibt (abschaltbar in den Einstellungen).</div>';
    } else {
      fuss = '<div class="nh-row"><span class="nh-ok nh-grow">' + (eintrag ? 'Akzeptiert am <b>' + esc(fmtZeit(eintrag.zeit)) + '</b>' + (eintrag.benutzer ? ' von ' + esc(eintrag.benutzer) : '') : 'Für dieses Paket liegt noch keine Zustimmung vor.') + '</span>' +
        '<button type="button" class="nh-btn nh-pri" id="nhZu">Schließen</button></div>';
    }
    dlg.innerHTML = '<div class="nh-in"><div class="nh-head"><div class="nh-kicker">§ Nutzungshinweis · Stand ' + STAND + '</div>' +
      '<h2 id="nhTitel">' + (modus === 'zustimmen' ? 'Bitte vor dem Ansehen lesen' : 'Nutzungshinweis') + '</h2><dl class="nh-meta">' + meta + '</dl></div>' +
      '<div class="nh-body">' + abs +
      '<div class="nh-kontakt"><b>' + esc(ANBIETER.firma) + '</b>' + esc(ANBIETER.name) + ', ' + esc(ANBIETER.adresse) + '<br>' + esc(ANBIETER.email) + ' · ' + esc(ANBIETER.telefon) + ' · ' + esc(ANBIETER.web) + '</div></div>' +
      '<div class="nh-foot">' + fuss + '</div></div>';
    document.body.appendChild(dlg);
    return dlg;
  }

  function pausiereAlles() {
    Array.prototype.forEach.call(document.querySelectorAll('video:not([data-nh-ignore]),audio:not([data-nh-ignore])'), function (m) { try { m.pause(); } catch (e) {} });
  }

  function knopf(c) {
    setupStyle();
    if (!fab) {
      fab = document.createElement('button');
      fab.type = 'button';
      fab.className = 'nh-fab';
      fab.title = 'Nutzungshinweis anzeigen';
      fab.innerHTML = '<span aria-hidden="true">§</span> Nutzungshinweis';
      fab.addEventListener('click', function () { NH.anzeigen(); });
    }
    var ziel = (c && c.knopfIn) || NH.knopfIn || null;
    if (typeof ziel === 'string') ziel = document.querySelector(ziel);
    fab.classList.toggle('nh-float', !ziel);
    (ziel || document.body).appendChild(fab);
    fabZiel = ziel;
    fab.hidden = false;
  }

  function normal(c) {
    c = Object.assign({}, c || {});
    if (!c.paketId) {
      c.paketId = [c.datum, c.spiel].filter(Boolean).join(' ').toLowerCase()
        .replace(/[äöüß]/g, function (x) { return { 'ä': 'ae', 'ö': 'oe', 'ü': 'ue', 'ß': 'ss' }[x]; })
        .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'paket';
    }
    return c;
  }

  var NH = {
    offen: false,
    knopfIn: null,
    /** Prüft die Zustimmung für ein Paket und fragt sie bei Bedarf ab. */
    pruefen: function (cfg) {
      var c = normal(cfg);
      aktuell = c;
      return ladeAlle().then(function (alle) {
        var e = alle[c.paketId];
        if (e && e.zeit) { knopf(c); return true; }
        return new Promise(function (resolve) {
          NH.offen = true;
          pausiereAlles();
          var d = baueDialog(c, 'zustimmen');
          var chk = d.querySelector('#nhChk'), ja = d.querySelector('#nhJa'), nein = d.querySelector('#nhNein');
          chk.addEventListener('change', function () { ja.disabled = !chk.checked; });
          d.addEventListener('cancel', function (ev) { ev.preventDefault(); });
          var watch = setInterval(pausiereAlles, 400);
          function fertig(ok) {
            clearInterval(watch);
            NH.offen = false;
            try { d.close(); } catch (e) {}
            d.remove(); dlg = null;
            resolve(ok);
          }
          ja.addEventListener('click', function () {
            if (!chk.checked) return;
            var eintrag = { zeit: new Date().toISOString(), spiel: c.spiel || '', datum: c.datum || '', empfaenger: c.empfaenger || '', stand: STAND };
            Promise.resolve(api && api.consentUser ? api.consentUser() : null).then(function (u) {
              if (u) eintrag.benutzer = u;
              return speichere(c.paketId, eintrag);
            }).then(function () { knopf(c); fertig(true); });
          });
          nein.addEventListener('click', function () { fertig(false); });
          d.showModal();
          setTimeout(function () { chk.focus(); }, 30);
        });
      });
    },
    /** Zeigt den Hinweis nur zum Lesen, mit Zeitpunkt der Zustimmung. */
    anzeigen: function () {
      var c = aktuell || normal(window.NUTZUNGSHINWEIS || {});
      return ladeAlle().then(function (alle) {
        var d = baueDialog(c, 'lesen', alle[c.paketId]);
        d.querySelector('#nhZu').addEventListener('click', function () { d.close(); });
        d.addEventListener('close', function () { d.remove(); if (dlg === d) dlg = null; });
        d.showModal();
      });
    },
    /** Knopf ausblenden, z. B. wenn kein Spiel geöffnet ist. */
    knopfAus: function () { if (fab) fab.hidden = true; aktuell = null; },
    text: function (cfg) {
      var c = normal(cfg);
      return bedingungen(c);
    },
    anbieter: ANBIETER,
    stand: STAND
  };
  window.Nutzungshinweis = NH;

  if (window.NUTZUNGSHINWEIS) {
    var start = function () { NH.pruefen(window.NUTZUNGSHINWEIS); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  }
})();
