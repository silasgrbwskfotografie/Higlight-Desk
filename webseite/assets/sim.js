/* Highlight Desk Demo: simuliertes Testspiel auf einem Canvas.
   Alles ist eine Funktion der Videozeit t (Sekunden), damit Spulen, Zeitlupe und Einzelbild exakt funktionieren. */
(function(){
  var HOME='#c8202f', AWAY='#1470b8';
  // Szenen des Demo-Spiels (Videozeit in Sekunden, Spielminute, Team, Ereignis, Spieler)
  var EVENTS=[
    {t:14,  min:"6'",  team:'h', type:'Chance', label:'Chance',      player:'Nr. 11', goal:false},
    {t:31,  min:"12'", team:'h', type:'Tor',    label:'Tor 1 : 0',   player:'Nr. 9',  goal:true},
    {t:52,  min:"19'", team:'a', type:'Karte',  label:'Gelbe Karte', player:'Nr. 6',  goal:false, card:'y'},
    {t:73,  min:"27'", team:'a', type:'Chance', label:'Chance',      player:'Nr. 10', goal:false},
    {t:96,  min:"41'", team:'a', type:'Tor',    label:'Tor 1 : 1',   player:'Nr. 14', goal:true},
    {t:121, min:"55'", team:'h', type:'Chance', label:'Schuss aufs Tor', player:'Nr. 7', goal:false},
    {t:142, min:"64'", team:'h', type:'Tor',    label:'Tor 2 : 1',   player:'Nr. 9',  goal:true},
    {t:163, min:"78'", team:'h', type:'Karte',  label:'Gelbe Karte', player:'Nr. 4',  goal:false, card:'y'}
  ];
  var DURATION=180;

  function clamp(v,a,b){return v<a?a:v>b?b:v;}
  function lerp(a,b,k){return a+(b-a)*k;}
  function ease(k){return k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2;}

  function wander(t){
    return {x:.5+.24*Math.sin(.19*t)+.09*Math.sin(.61*t+1.3), y:.5+.26*Math.sin(.23*t+2)+.08*Math.sin(.77*t)};
  }
  // Ballposition: freies Spiel, vor Szenen ein gezielter Angriff
  function ball(t){
    for(var i=0;i<EVENTS.length;i++){
      var e=EVENTS[i], dir=e.team==='h'?1:-1;
      var gx=dir>0?1.0:0.0;
      if(e.goal){
        if(t>=e.t-7 && t<e.t){var s=wander(e.t-7),k=ease((t-(e.t-7))/7);return {x:lerp(s.x,gx-dir*.03,k),y:lerp(s.y,.5+.06*Math.sin(e.t),k)};}
        if(t>=e.t && t<e.t+2.5){return {x:gx-dir*.01,y:.5+.06*Math.sin(e.t)};}
        if(t>=e.t+2.5 && t<e.t+6){var k2=ease((t-e.t-2.5)/3.5),w=wander(e.t+6);return {x:lerp(.5,w.x,k2),y:lerp(.5,w.y,k2)};}
      } else if(e.type!=='Karte'){
        if(t>=e.t-5 && t<e.t+1.5){var s2=wander(e.t-5),k3=ease(clamp((t-(e.t-5))/5,0,1));var tx=dir>0?.9:.1;var p={x:lerp(s2.x,tx,k3),y:lerp(s2.y,.42,k3)};
          if(t>e.t){var k4=(t-e.t)/1.5;p.x=lerp(tx,dir>0?.99:.01,k4);p.y=lerp(.42,.25,k4);} return p;}
        if(t>=e.t+1.5 && t<e.t+5){var w2=wander(e.t+5),k5=ease((t-e.t-1.5)/3.5);return {x:lerp(dir>0?.99:.01,w2.x,k5),y:lerp(.25,w2.y,k5)};}
      }
    }
    return wander(t);
  }
  // Grundaufstellung (u: 0 = linkes Tor, 1 = rechtes Tor; v: 0 = hinten, 1 = vorne)
  var FORM=[[.06,.5],[.22,.2],[.2,.45],[.21,.7],[.38,.3],[.4,.62],[.55,.45],[.6,.2],[.62,.75]];
  var NUMS_H=[1,2,4,5,6,8,9,11,7], NUMS_A=[1,3,5,6,8,10,14,7,11];
  function players(t,b){
    var out=[];
    for(var i=0;i<FORM.length;i++){
      var f=FORM[i];
      // Heim spielt nach rechts, Gast nach links
      var hx=i===0?f[0]:lerp(f[0],b.x,.32)+.04*Math.sin(.9*t+i), hy=i===0?lerp(.5,b.y,.3):lerp(f[1],b.y,.22)+.035*Math.sin(.7*t+i*1.7);
      var ax=i===0?1-f[0]:lerp(1-f[0],b.x,.32)+.04*Math.sin(.8*t+i*2.1), ay=i===0?lerp(.5,b.y,.3):lerp(1-f[1],b.y,.22)+.035*Math.sin(.6*t+i);
      out.push({x:clamp(hx,.02,.98),y:clamp(hy,.04,.96),c:HOME,n:NUMS_H[i]});
      out.push({x:clamp(ax,.02,.98),y:clamp(ay,.04,.96),c:AWAY,n:NUMS_A[i]});
    }
    return out;
  }
  function score(t){var h=0,a=0;EVENTS.forEach(function(e){if(e.goal&&t>=e.t){if(e.team==='h')h++;else a++;}});return [h,a];}
  function minute(t){return Math.floor(1+t*0.5);} // 180 s Video = 90 Spielminuten

  // Perspektive: Feldkoordinaten -> Bildschirm
  function proj(W,H,u,v){
    var top=H*.2,bot=H*.95,y=lerp(top,bot,v);
    var wTop=W*.62,wBot=W*1.18,w=lerp(wTop,wBot,v);
    return {x:W/2-w/2+u*w,y:y,s:lerp(.62,1.18,v)};
  }

  function draw(ctx,W,H,t,opts){
    opts=opts||{};
    // Himmel/Tribüne
    var g=ctx.createLinearGradient(0,0,0,H*.22);g.addColorStop(0,'#0c1a14');g.addColorStop(1,'#16261d');
    ctx.fillStyle=g;ctx.fillRect(0,0,W,H);
    // Rasen mit Streifen
    for(var s=0;s<10;s++){
      var a=proj(W,H,s/10,0),b=proj(W,H,(s+1)/10,0),c=proj(W,H,(s+1)/10,1),d=proj(W,H,s/10,1);
      ctx.fillStyle=s%2?'#1f7a43':'#23864a';
      ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.lineTo(c.x,c.y);ctx.lineTo(d.x,d.y);ctx.closePath();ctx.fill();
    }
    ctx.strokeStyle='rgba(255,255,255,.75)';ctx.lineWidth=Math.max(1.2,W/420);
    function line(pts){ctx.beginPath();pts.forEach(function(p,i){var q=proj(W,H,p[0],p[1]);if(i)ctx.lineTo(q.x,q.y);else ctx.moveTo(q.x,q.y);});ctx.stroke();}
    line([[0,0],[1,0],[1,1],[0,1],[0,0]]);line([[.5,0],[.5,1]]);
    line([[0,.22],[.16,.22],[.16,.78],[0,.78]]);line([[1,.22],[.84,.22],[.84,.78],[1,.78]]);
    var circ=[];for(var k=0;k<=32;k++){var an=k/32*Math.PI*2;circ.push([.5+.085*Math.cos(an),.5+.17*Math.sin(an)]);}line(circ);
    // Tore
    [[0,-1],[1,1]].forEach(function(gd){var p1=proj(W,H,gd[0],.42),p2=proj(W,H,gd[0],.58);ctx.fillStyle='rgba(255,255,255,.85)';
      ctx.fillRect(Math.min(p1.x,p2.x)-2+gd[1]*3,p1.y-14*p1.s,4,(p2.y-p1.y)+14*p1.s);});
    var b=ball(t);
    var ps=players(t,b).map(function(p){var q=proj(W,H,p.x,p.y);q.c=p.c;q.n=p.n;return q;}).sort(function(a,b){return a.y-b.y;});
    var r0=Math.max(4,W/95);
    ps.forEach(function(p){
      var r=r0*p.s;
      ctx.fillStyle='rgba(0,0,0,.28)';ctx.beginPath();ctx.ellipse(p.x,p.y+r*.2,r*1.1,r*.45,0,0,Math.PI*2);ctx.fill();
      ctx.fillStyle=p.c;ctx.beginPath();ctx.arc(p.x,p.y-r*1.1,r,0,Math.PI*2);ctx.fill();
      ctx.fillStyle='#fff';ctx.font='700 '+Math.round(r*1.05)+'px Inter,system-ui,sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(p.n,p.x,p.y-r*1.08);
    });
    var bq=proj(W,H,b.x,b.y),br=Math.max(2.5,W/260)*bq.s;
    ctx.fillStyle='#fff';ctx.beginPath();ctx.arc(bq.x,bq.y-br,br,0,Math.PI*2);ctx.fill();
    // Torjubel-Blitz
    EVENTS.forEach(function(e){if(e.goal&&t>=e.t&&t<e.t+1.2){ctx.fillStyle='rgba(255,255,255,'+(0.18*(1-(t-e.t)/1.2))+')';ctx.fillRect(0,0,W,H);}});
    if(opts.overlay) overlay(ctx,W,H,t);
  }

  // Scoreboard und Tor-Einblendung wie im Stream
  function overlay(ctx,W,H,t){
    var sc=score(t),f=W/960,x=18*f,y=16*f,h=34*f;
    ctx.save();
    ctx.fillStyle='rgba(13,19,16,.92)';round(ctx,x,y,300*f,h,8*f);ctx.fill();
    ctx.fillStyle=HOME;ctx.fillRect(x,y+h-4*f,110*f,4*f);ctx.fillStyle=AWAY;ctx.fillRect(x+110*f,y+h-4*f,110*f,4*f);
    ctx.fillStyle='#fff';ctx.font='800 '+Math.round(16*f)+'px Inter,system-ui,sans-serif';ctx.textBaseline='middle';ctx.textAlign='left';
    ctx.fillText('HEI',x+12*f,y+h/2-1*f);ctx.textAlign='center';ctx.fillText(sc[0]+' : '+sc[1],x+110*f,y+h/2-1*f);ctx.textAlign='right';ctx.fillText('GAS',x+208*f,y+h/2-1*f);
    ctx.fillStyle='#f2c200';ctx.textAlign='center';ctx.fillText(pad(minute(t))+':'+pad(Math.floor((t*30)%60)),x+260*f,y+h/2-1*f);
    EVENTS.forEach(function(e){
      if(e.goal&&t>=e.t+.6&&t<e.t+5.5){
        var k=Math.min(1,(t-e.t-.6)/.35),yy=y+h+8*f;
        ctx.globalAlpha=k;ctx.fillStyle='rgba(13,19,16,.95)';round(ctx,x,yy,200*f,44*f,8*f);ctx.fill();
        ctx.fillStyle=e.team==='h'?HOME:AWAY;ctx.fillRect(x,yy,5*f,44*f);
        ctx.fillStyle='#fff';ctx.textAlign='left';ctx.font='900 '+Math.round(15*f)+'px Inter,system-ui,sans-serif';ctx.fillText('TOR '+score(e.t).join(' : '),x+16*f,yy+15*f);
        ctx.font='600 '+Math.round(11*f)+'px Inter,system-ui,sans-serif';ctx.fillStyle='rgba(255,255,255,.8)';ctx.fillText(e.player+' · '+e.min+' · '+(e.team==='h'?'Heim':'Gast'),x+16*f,yy+31*f);
        ctx.globalAlpha=1;
      }
    });
    ctx.restore();
  }
  function pad(n){return String(n).padStart(2,'0');}
  function round(ctx,x,y,w,h,r){ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();}
  function fmt(t){t=Math.max(0,t);var m=Math.floor(t/60),s=Math.floor(t%60);return m+':'+pad(s);}

  window.HDSim={EVENTS:EVENTS,DURATION:DURATION,draw:draw,score:score,minute:minute,fmt:fmt,pad:pad,HOME:HOME,AWAY:AWAY};
})();
