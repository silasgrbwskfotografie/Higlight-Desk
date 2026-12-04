/* Demo: Highlight-Desk Cam Sender und Empfänger */
(function(){
  var root=document.getElementById('cd'); if(!root||!window.HDSim) return;
  var S=window.HDSim;
  function $(s){return root.querySelector(s);}
  var prev=$('.cd-prev'), view=$('.cd-view'), pan=document.querySelector('.cd-panelcam');
  var src=$('#cd-src'), res=$('#cd-res'), fps=$('#cd-fps'), enc=$('#cd-enc'), startBtn=$('#cd-start');
  var sState=$('.cd-sstate'), rState=$('.cd-rstate'), rate=$('.cd-rate'), rlist=$('.cd-rlist'), camState=$('.cd-camstate'), net=$('.cd-net'), resLbl=$('.cd-reslbl'), picker=document.getElementById('cd-pick');
  var st={running:false,recv:'search',netDown:false,t0:performance.now()};
  var timers=[];
  function later(fn,ms){timers.push(setTimeout(fn,ms));}
  function clearLater(){timers.forEach(clearTimeout);timers=[];}

  var RATES={'720-25':3,'720-30':3.5,'720-50':5.5,'720-60':6.5,'1080-25':6,'1080-30':7,'1080-50':10.5,'1080-60':12};
  function rateNow(){var r=RATES[res.value+'-'+fps.value]||4;return r;}

  function setRecv(s){
    st.recv=s;
    var txt={search:'Suche Sender im Netzwerk …',connected:'Verbunden mit highlight-desk (192.168.178.199)',lost:'Verbindung unterbrochen. Verbinde automatisch neu …'}[s];
    rState.textContent=txt; rState.className='cd-rstate '+s;
    camState.innerHTML=s==='connected'?'Kamera <b>„Highlight-Desk Cam“</b>: liefert Bild':'Kamera <b>„Highlight-Desk Cam“</b>: zeigt „Kein Signal“';
    rlist.textContent=(st.running&&s==='connected')?'Kommentator-Notebook (192.168.178.42)':'Keine';
    net.classList.toggle('flow',st.running&&s==='connected');
    update();
  }
  function update(){
    sState.textContent=st.running?'Läuft':'Gestoppt'; sState.className='cd-sstate '+(st.running?'on':'');
    startBtn.textContent=st.running?'Stopp':'Start'; startBtn.classList.toggle('primary',!st.running);
    rate.textContent=st.running?('ca. '+String(rateNow()).replace('.',',')+' Mbit/s'):'0 Mbit/s';
    resLbl.textContent=(res.value==='720'?'1280 × 720':'1920 × 1080')+' · '+fps.value+' fps · '+(enc.value==='auto'?'Encoder automatisch (Grafikkarte)':enc.options[enc.selectedIndex].text);
    $('.cd-netbtn').disabled=!st.running;
  }
  startBtn.addEventListener('click',function(){
    clearLater(); st.running=!st.running;
    if(st.running){setRecv('search');later(function(){if(!st.netDown)setRecv('connected');},900);}
    else{setRecv('search');}
  });
  [src,res,fps,enc].forEach(function(el){el.addEventListener('change',update);});
  $('.cd-netbtn').addEventListener('click',function(){
    if(!st.running)return; clearLater(); st.netDown=true; setRecv('lost'); net.classList.add('down');
    later(function(){st.netDown=false;net.classList.remove('down');setRecv('search');later(function(){if(st.running)setRecv('connected');},800);},2600);
  });
  $('#cd-connect').addEventListener('click',function(){
    if(!st.running){rState.textContent='Kein Sender unter dieser Adresse. Läuft der Sender?';rState.className='cd-rstate lost';return;}
    if(!st.netDown){setRecv('search');later(function(){setRecv('connected');},500);}
  });
  $('#cd-full').addEventListener('click',function(){var w=$('.cd-viewwrap');if(document.fullscreenElement)document.exitFullscreen();else if(w.requestFullscreen)w.requestFullscreen().catch(function(){});});
  view.addEventListener('dblclick',function(){$('#cd-full').click();});

  function size(c){var r=c.getBoundingClientRect(),d=Math.min(2,window.devicePixelRatio||1);var w=Math.round(r.width*d),h=Math.round(r.height*d);if(c.width!==w||c.height!==h){c.width=w;c.height=h;}return {w:r.width,h:r.height,d:d};}
  function bars(ctx,w,h,t){
    var cols=['#c0c0c0','#c0c000','#00c0c0','#00c000','#c000c0','#c00000','#0000c0'];
    cols.forEach(function(c,i){ctx.fillStyle=c;ctx.fillRect(i*w/7,0,w/7+1,h*.75);});
    ctx.fillStyle='#111';ctx.fillRect(0,h*.75,w,h*.25);
    ctx.fillStyle='#fff';ctx.font='700 '+Math.round(h*.08)+'px Inter,system-ui,sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';
    ctx.fillText('TESTBILD  '+S.fmt(t%3600),w/2,h*.875);
  }
  function nosignal(ctx,w,h,msg){
    ctx.fillStyle='#0a0e0c';ctx.fillRect(0,0,w,h);
    var s=Math.min(w,h)*.22,x=w/2-s/2,y=h/2-s*.75;
    ctx.fillStyle='#0d1310';ctx.strokeStyle='#33423a';ctx.lineWidth=2;rr(ctx,x,y,s,s,s*.22);ctx.fill();ctx.stroke();
    ctx.fillStyle='#c8202f';rr(ctx,x+s*.23,y+s*.22,s*.17,s*.56,s*.04);ctx.fill();
    ctx.fillStyle='#1470b8';rr(ctx,x+s*.6,y+s*.22,s*.17,s*.56,s*.04);ctx.fill();
    ctx.fillStyle='#19b45a';rr(ctx,x+s*.29,y+s*.43,s*.42,s*.15,s*.075);ctx.fill();
    ctx.fillStyle='#8c9d94';ctx.font='700 '+Math.round(Math.max(11,h*.055))+'px Inter,system-ui,sans-serif';ctx.textAlign='center';ctx.textBaseline='top';
    ctx.fillText(msg,w/2,y+s+h*.05);
  }
  function rr(ctx,x,y,w,h,r){ctx.beginPath();ctx.moveTo(x+r,y);ctx.arcTo(x+w,y,x+w,y+h,r);ctx.arcTo(x+w,y+h,x,y+h,r);ctx.arcTo(x,y+h,x,y,r);ctx.arcTo(x,y,x+w,y,r);ctx.closePath();}
  function frame(ctx,c,t,live,msg){
    var z=size(c);ctx.setTransform(z.d,0,0,z.d,0,0);
    if(!live){nosignal(ctx,z.w,z.h,msg);return;}
    if(src.value==='test')bars(ctx,z.w,z.h,t);else S.draw(ctx,z.w,z.h,t%S.DURATION,{overlay:true});
  }
  var pc=prev.getContext('2d'),vc=view.getContext('2d'),kc=pan.getContext('2d');
  var visible=true;
  if(window.IntersectionObserver)new IntersectionObserver(function(es){visible=es[0].isIntersecting;}).observe(root);
  function tick(now){
    if(visible){
      var t=(now-st.t0)/1000;
      frame(pc,prev,t,st.running,'Gestoppt');
      var live=st.running&&st.recv==='connected';
      frame(vc,view,t-.12,live,st.recv==='lost'?'Verbinde neu …':'Warte auf Sender …');
      var camOn=picker.value==='hd';
      if(camOn)frame(kc,pan,t-.12,live,'Kein Signal');else{var z=size(pan);kc.setTransform(z.d,0,0,z.d,0,0);kc.fillStyle='#2a2f2c';kc.fillRect(0,0,z.w,z.h);kc.fillStyle='#8c9d94';kc.font='600 13px Inter,system-ui,sans-serif';kc.textAlign='center';kc.textBaseline='middle';kc.fillText('Integrierte Webcam (Demo)',z.w/2,z.h/2);}
    }
    requestAnimationFrame(tick);
  }
  update();setRecv('search');requestAnimationFrame(tick);
})();
