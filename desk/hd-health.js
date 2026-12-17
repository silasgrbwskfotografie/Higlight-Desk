if(window.top === window.self){
/* Fenster meldet sich an und ab: sind alle Fenster zu, beendet sich Highlight Desk */
(function(){
  var id = Math.random().toString(36).slice(2) + Date.now().toString(36);
  function ping(){ try{ fetch('/api/alive?id=' + id, {cache:'no-store', keepalive:true}).catch(function(){}); }catch(e){} }
  ping(); setInterval(ping, 5000);
  window.addEventListener('pagehide', function(){ var u = '/api/alive?bye=1&id=' + id; try{ if(!(navigator.sendBeacon && navigator.sendBeacon(u))) fetch(u, {cache:'no-store', keepalive:true}); }catch(e){} });
  window.addEventListener('pageshow', function(e){ if(e.persisted) ping(); });
})();
/* Highlight Desk Ausfallschutz: Warnleiste oben (Speicherplatz, OBS Aufnahme, Absturz Hinweis) */
(function(){
  var bar = null, hidden = {};
  function mk(){
    bar = document.createElement('div');
    bar.id = 'hd-health';
    bar.style.cssText = 'position:fixed;left:0;right:0;top:0;z-index:99999;display:none;flex-direction:column;font:600 14px/1.35 "Segoe UI",system-ui,sans-serif';
    if(location.pathname === '/handy'){ bar.style.position = 'static'; document.body.insertBefore(bar, document.body.firstChild); }
    else document.body.appendChild(bar);
  }
  function paint(h){
    if(!bar) mk();
    bar.innerHTML = '';
    var n = 0;
    (h.warnings || []).forEach(function(w){
      var id = w.key + w.level;
      if(w.level !== 'crit' && hidden[id]) return;
      n++;
      var row = document.createElement('div');
      var col = w.level === 'crit' ? ['#e5384a', '#fff'] : w.level === 'warn' ? ['#f2b705', '#1a1400'] : ['#1a6bd1', '#fff'];
      row.style.cssText = 'display:flex;gap:10px;align-items:center;justify-content:center;padding:7px 12px;background:' + col[0] + ';color:' + col[1] + ';box-shadow:0 2px 8px rgba(0,0,0,.4)';
      var t = document.createElement('span'); t.textContent = (w.level === 'crit' ? '⚠ ' : '') + w.text; row.appendChild(t);
      (w.actions || []).forEach(function(x){
        var e = document.createElement(x.href ? 'a' : 'button'); e.textContent = x.label;
        e.style.cssText = 'border:1px solid currentColor;background:rgba(0,0,0,.18);color:inherit;border-radius:8px;padding:2px 10px;font:inherit;font-weight:800;cursor:pointer;text-decoration:none;text-transform:none;letter-spacing:0';
        if(x.href){ e.href = x.href; if(x.blank){ e.target = '_blank'; e.rel = 'noopener'; } if(location.pathname + location.hash === x.href) e.onclick = function(){ var t = document.getElementById(x.href.split('#')[1]); if(t) t.scrollIntoView({behavior:'smooth'}); }; }
        else e.onclick = function(){ if(x.confirm && !confirm(x.confirm)) return; e.disabled = true; e.textContent = x.label + ' ...';
          fetch(x.post, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(x.body || {})}).then(function(r){ return r.json(); }).catch(function(){ return {}; }).then(function(j){
            if(j && j.error){ alert(j.error); e.disabled = false; e.textContent = x.label; return; }
            if(x.restart && j && j.ok){ t.textContent = 'Update installiert. Highlight Desk startet neu, die Seite lädt gleich von selbst ...'; e.remove(); waitBack(); return; }
            setTimeout(poll, 4000); }); };
        row.appendChild(e);
      });
      if(w.key === 'crash'){
        var a = document.createElement('a'); a.href = '/sicherung'; a.textContent = 'Sicherungen'; a.style.cssText = 'color:inherit;text-decoration:underline'; row.appendChild(a);
      }
      if(w.level !== 'crit'){
        var b = document.createElement('button'); b.textContent = 'OK';
        b.style.cssText = 'border:1px solid currentColor;background:transparent;color:inherit;border-radius:8px;padding:2px 10px;font:inherit;cursor:pointer';
        b.onclick = function(){ hidden[id] = true; if(w.ack){ try{ fetch('/api/health/ack', {method:'POST'}); }catch(e){} } paint(h); };
        row.appendChild(b);
      }
      bar.appendChild(row);
    });
    bar.style.display = n ? 'flex' : 'none';
    if(location.pathname !== '/handy') document.body.style.marginTop = n ? bar.offsetHeight + 'px' : '';
  }
  function waitBack(){ var gone = false, t0 = Date.now();
    (function tick(){ fetch('/api/auth', {cache:'no-store'}).then(function(r){ if(!r.ok) throw 0; if(gone) location.reload(); else setTimeout(tick, 1500); }).catch(function(){ gone = true; if(Date.now() - t0 < 180000) setTimeout(tick, 1500); }); })(); }
  function poll(){
    fetch('/api/health', {cache:'no-store'}).then(function(r){ return r.ok ? r.json() : null; }).then(function(h){ if(h) paint(h); }).catch(function(){});
  }
  window.hdHealthPoll = function(){ hidden = {}; poll(); };
  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', poll); else poll();
  setInterval(poll, 20000);
})();

/* Technik Statusleiste: Upload, Frames, CPU, GPU, freier Speicher; Warnton bei roter Warnung */
(function(){
  if(location.pathname === '/handy' || location.pathname === '/technik') return;
  var bar = null, seen = {}, ac = null;
  function beep(){
    try{
      ac = ac || new (window.AudioContext || window.webkitAudioContext)();
      [0, 0.28, 0.56].forEach(function(d){
        var o = ac.createOscillator(), g = ac.createGain(); o.type = 'square'; o.frequency.value = 880;
        g.gain.value = 0.08; o.connect(g); g.connect(ac.destination); o.start(ac.currentTime + d); o.stop(ac.currentTime + d + 0.18);
      });
    }catch(e){}
  }
  function col(l){ return l === 'crit' ? '#ff6b78' : l === 'warn' ? '#ffd24d' : '#7be0a3'; }
  function f1(v){ return (Math.round(v * 10) / 10).toString().replace('.', ','); }
  function seg(label, val, l){ return '<span style="white-space:nowrap">' + label + ' <b style="color:' + col(l) + '">' + val + '</b></span>'; }
  function paint(d){
    var c = d.cur || {}, lv = c.lv || {};
    if(!c.connected){ if(bar) bar.style.display = 'none'; return; }
    if(!bar){
      bar = document.createElement('a'); bar.href = '/technik'; bar.title = 'Technik Monitor öffnen';
      bar.style.cssText = 'position:fixed;left:8px;bottom:8px;z-index:99990;display:flex;gap:12px;flex-wrap:wrap;align-items:center;padding:5px 10px;border-radius:10px;background:rgba(13,19,16,.88);border:1px solid #33423a;color:#b6c4bc;font:600 12px/1.3 "Segoe UI",system-ui,sans-serif;text-decoration:none;max-width:calc(100vw - 16px);backdrop-filter:blur(4px)';
      var slot = document.getElementById('hdTech');
      if(slot){ bar.style.position = 'static'; bar.style.background = 'transparent'; bar.style.border = '0'; bar.style.padding = '4px 2px'; bar.style.maxWidth = '100%'; slot.appendChild(bar); }
      else document.body.appendChild(bar);
    }
    var h = [];
    h.push(c.streaming ? seg('Upload', c.kbpsAvg == null ? '–' : f1(c.kbpsAvg / 1000) + ' Mbit/s', lv.up) : '<span style="color:#8c9d94">Stream aus</span>');
    if(c.streaming) h.push(seg('Frames', c.drop == null ? '–' : f1(c.drop) + ' %', lv.drop));
    if(c.cpu != null) h.push(seg('CPU', Math.round(c.cpu) + ' %', lv.cpu));
    if(c.gpu != null) h.push(seg('GPU', Math.round(c.gpu) + ' %', lv.gpu));
    if(c.free != null) h.push(seg('Frei', Math.round(c.free) + ' GB', lv.disk));
    bar.innerHTML = h.join('');
    bar.style.display = 'flex';
    var s = d.settings || {}, now = {}, fire = false;
    (d.warns || []).forEach(function(w){ if(w.level === 'crit'){ now[w.key] = 1; if(!seen[w.key]) fire = true; } });
    seen = now;
    if(fire && s.sound && s.warn) beep();
  }
  function poll(){ fetch('/api/tech?short=1', {cache:'no-store'}).then(function(r){ return r.ok ? r.json() : null; }).then(function(d){ if(d) paint(d); }).catch(function(){}); }
  function go(){ poll(); setInterval(poll, 3000); }
  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', go); else go();
})();

/* Programm ordnungsgemaess beenden */
(function(){
  function el(t, css, txt){ var e = document.createElement(t); if(css) e.style.cssText = css; if(txt) e.textContent = txt; return e; }
  function close(m){ if(m && m.parentNode) m.parentNode.removeChild(m); }
  function quit(ev){
    ev.preventDefault();
    var m = el('div', 'position:fixed;inset:0;z-index:100000;background:rgba(0,0,0,.8);display:grid;place-items:center;padding:16px;font:500 15px/1.45 "Segoe UI",system-ui,sans-serif;color:#eef4f0');
    var box = el('div', 'background:#131a16;border:1px solid #33423a;border-radius:16px;padding:20px;max-width:440px;width:100%;box-shadow:0 20px 60px rgba(0,0,0,.6)');
    box.appendChild(el('div', 'font-size:1.2rem;font-weight:800;margin-bottom:8px', 'Highlight Desk beenden?'));
    var info = el('div', 'color:#b6c4bc;margin-bottom:12px', 'Der Spielstand wird gesichert, danach wird das Programm beendet. Replays und Markierungen bleiben erhalten.');
    box.appendChild(info);
    var warn = el('div', 'display:none;background:#3a2c08;border:1px solid #f2b705;color:#ffe08a;border-radius:10px;padding:8px 10px;margin-bottom:10px;font-weight:700');
    box.appendChild(warn);
    var lab = el('label', 'display:none;align-items:center;gap:8px;margin-bottom:12px;font-weight:600'), cb = el('input'); cb.type = 'checkbox'; cb.checked = true;
    lab.appendChild(cb); lab.appendChild(el('span', '', 'Aufnahme in OBS vorher beenden'));
    box.appendChild(lab);
    var row = el('div', 'display:flex;gap:8px;justify-content:flex-end');
    var no = el('button', 'padding:10px 16px;border-radius:10px;border:1px solid #33423a;background:#1a231e;color:inherit;font:inherit;font-weight:700;cursor:pointer', 'Abbrechen');
    var yes = el('button', 'padding:10px 16px;border-radius:10px;border:1px solid #e5384a;background:#e5384a;color:#fff;font:inherit;font-weight:800;cursor:pointer', 'Sichern und beenden');
    row.appendChild(no); row.appendChild(yes); box.appendChild(row); m.appendChild(box); document.body.appendChild(m);
    no.onclick = function(){ close(m); };
    fetch('/api/health', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(h){
      var w = [];
      if(h.live) w.push('Die Spieluhr läuft noch, das Spiel ist nicht beendet.');
      if(h.recording){ w.push('OBS nimmt gerade auf.'); lab.style.display = 'flex'; }
      if(w.length){ warn.textContent = w.join(' '); warn.style.display = 'block'; }
    }).catch(function(){});
    yes.onclick = function(){
      yes.disabled = true; yes.textContent = 'Beende …';
      fetch('/api/shutdown', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({stopRecording:cb.checked && lab.style.display !== 'none'})})
        .then(function(r){ return r.json(); }).then(function(j){
          if(!j.ok){ yes.disabled = false; yes.textContent = 'Sichern und beenden'; warn.textContent = j.error || 'Fehler'; warn.style.display = 'block'; return; }
          document.body.innerHTML = '<div style="min-height:100vh;display:grid;place-items:center;text-align:center;background:#0a0e0c;color:#eef4f0;font:500 16px/1.5 Segoe UI,system-ui,sans-serif;padding:20px"><div><div style="font-size:1.6rem;font-weight:800;margin-bottom:10px">Highlight Desk wurde beendet</div><div style="color:#8c9d94">' + (j.backup ? 'Der Spielstand wurde gesichert. ' : '') + (j.recordingStopped ? 'Die OBS Aufnahme wurde beendet. ' : '') + 'Du kannst dieses Fenster schließen.<br><br><b style="color:#1fc766">Neu starten:</b> Auf dem Desktop das Symbol <b style="color:#eef4f0">Highlight Desk</b> doppelt anklicken.<br>Alternativ im Startmenü nach Highlight Desk suchen.</div></div></div>';
        }).catch(function(){ yes.disabled = false; yes.textContent = 'Sichern und beenden'; warn.textContent = 'Keine Verbindung zum Server.'; warn.style.display = 'block'; });
    };
  }
  function bind(){ document.querySelectorAll('[data-quit]').forEach(function(a){ if(!a.__q){ a.__q = 1; a.addEventListener('click', quit); } }); }
  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bind); else bind();
  setTimeout(bind, 1500);
})();

}
