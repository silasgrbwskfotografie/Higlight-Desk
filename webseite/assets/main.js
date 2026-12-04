(function(){
  var y=document.getElementById('year'); if(y) y.textContent=new Date().getFullYear();

  // Menü mobil
  var mb=document.querySelector('.menu-btn'), mn=document.getElementById('mnav');
  if(mb&&mn){mb.addEventListener('click',function(){var o=mn.hidden;mn.hidden=!o;mb.setAttribute('aria-expanded',String(o));mb.textContent=o?'Schließen':'Menü';});}
  // Funktionen-Menü per Klick (Touch)
  document.querySelectorAll('.dd>button').forEach(function(b){
    b.addEventListener('click',function(e){e.stopPropagation();var d=b.parentNode,o=!d.classList.contains('open');d.classList.toggle('open',o);b.setAttribute('aria-expanded',String(o));});
  });
  document.addEventListener('click',function(){document.querySelectorAll('.dd.open').forEach(function(d){d.classList.remove('open');d.firstElementChild.setAttribute('aria-expanded','false');});});

  // Live-Bild aus der Simulation (Stream-Ansicht mit Scoreboard)
  var sims=document.querySelectorAll('canvas[data-sim]');
  if(sims.length&&window.HDSim){
    var t0=performance.now()-20000;
    (function tick(now){
      sims.forEach(function(c){
        var r=c.getBoundingClientRect(); if(r.bottom<0||r.top>innerHeight) return;
        var d=Math.min(2,devicePixelRatio||1),w=Math.round(r.width*d),h=Math.round(r.height*d);
        if(c.width!==w||c.height!==h){c.width=w;c.height=h;}
        var x=c.getContext('2d');x.setTransform(d,0,0,d,0,0);
        window.HDSim.draw(x,r.width,r.height,((now-t0)/1000)%window.HDSim.DURATION,{overlay:c.dataset.sim==='stream'});
      });
      requestAnimationFrame(tick);
    })(performance.now());
  }

  // Spielstand-Karte auf der Startseite: Uhr läuft, ab und zu fällt ein Tor
  if(matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  var vt=document.getElementById('vt'), gm=document.getElementById('gm'), sc=document.getElementById('score');
  if(!vt) return;
  var low=document.getElementById('lower'), lt=document.getElementById('lowt'), ls=document.getElementById('lows'), lc=document.getElementById('lowcol'), tb=document.getElementById('torbtn');
  var sec=72*60+40, h=2, a=1;
  var players=['Nr. 9','Nr. 11','Nr. 7','Nr. 10','Nr. 23','Nr. 14'];
  function pad(n){return String(n).padStart(2,'0');}
  function minute(){return Math.min(90,Math.floor((sec-400)/60)+1);}
  function draw(){vt.textContent=pad(Math.floor(sec/3600))+':'+pad(Math.floor(sec/60)%60)+':'+pad(sec%60);gm.textContent=minute()+'.';}
  setTimeout(function(){low.classList.remove('show');},3500);
  setInterval(function(){sec++;draw();},1000);
  setInterval(function(){
    var home=Math.random()<.55; if(home)h++; else a++;
    if(h+a>9){h=1;a=0;}
    sc.textContent=h+' : '+a;
    tb.classList.remove('hit'); void tb.offsetWidth; tb.classList.add('hit');
    lc.style.background=home?'var(--home)':'var(--away)';
    lt.textContent='TOR '+h+' : '+a;
    ls.textContent=players[Math.floor(Math.random()*players.length)]+' · '+minute()+'. Minute · '+(home?'Heim':'Gast');
    low.classList.add('show');
    setTimeout(function(){low.classList.remove('show');},4200);
  },9000);
})();
