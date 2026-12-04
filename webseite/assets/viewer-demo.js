/* Demo des Highlight Desk Viewers mit dem simulierten Testspiel */
(function(){
  var root=document.getElementById('dv'); if(!root||!window.HDSim) return;
  var S=window.HDSim, EV=S.EVENTS, DUR=S.DURATION, FPS=25;
  function $(s){return root.querySelector(s);}
  function $$(s){return Array.prototype.slice.call(root.querySelectorAll(s));}
  var video=$('.dv-video'), ink=$('.dv-ink'), vctx=video.getContext('2d'), ictx=ink.getContext('2d');
  var zoomBox=$('.dv-zoom'), stage=$('.dv-stage');
  var st={t:0,playing:false,speed:1,loop:null,tool:null,color:'#f2c200',strokes:[],cur:null,zoom:1,zx:.5,zy:.5,filter:'all',accepted:false};
  try{st.accepted=sessionStorage.getItem('hd-demo-ok')==='1';}catch(e){}

  // Größe
  var W=0,H=0,dpr=1;
  function resize(){
    var r=zoomBox.getBoundingClientRect(); dpr=Math.min(2,window.devicePixelRatio||1);
    W=r.width;H=r.height; [video,ink].forEach(function(c){c.width=Math.round(W*dpr);c.height=Math.round(H*dpr);});
    render();
  }
  if(window.ResizeObserver) new ResizeObserver(resize).observe(zoomBox); else window.addEventListener('resize',resize);

  // Szenenliste und Zeitleiste
  var list=$('.dv-list'), track=$('.dv-track');
  EV.forEach(function(e,i){
    var b=document.createElement('button');b.type='button';b.className='dv-scene '+e.team;b.dataset.i=i;
    b.innerHTML='<b>'+e.min+'</b><span>'+e.label+'<small>'+(e.team==='h'?'Heim':'Gast')+' · '+e.player+'</small></span>'+(e.card?'<i class="yc"></i>':'');
    b.addEventListener('click',function(){jump(i);});list.appendChild(b);
    var m=document.createElement('button');m.type='button';m.className='dv-mark '+e.team+(e.goal?' goal':'');m.style.left=(e.t/DUR*100)+'%';m.title=e.min+' '+e.label+' ('+e.player+')';m.setAttribute('aria-label',m.title);
    m.addEventListener('click',function(ev){ev.stopPropagation();jump(i);});track.appendChild(m);
  });
  $$('.dv-filter button').forEach(function(b){b.addEventListener('click',function(){st.filter=b.dataset.f;$$('.dv-filter button').forEach(function(x){x.classList.toggle('on',x===b);});applyFilter();});});
  function applyFilter(){
    $$('.dv-scene').forEach(function(b){var e=EV[b.dataset.i],f=st.filter;
      b.hidden=!(f==='all'||(f==='h'&&e.team==='h')||(f==='a'&&e.team==='a')||(f==='goal'&&e.goal)||(f==='card'&&e.card));});
  }
  function jump(i){var e=EV[i];st.t=Math.max(0,e.t-4);clearInk();if(st.loop)st.loop=[st.t,e.t+5];play(true);root.focus({preventScroll:true});}
  function curScene(){for(var i=EV.length-1;i>=0;i--){if(st.t>=EV[i].t-4.5)return i;}return -1;}

  // Zeitleiste bedienen
  function seekFromEvent(ev){var r=track.getBoundingClientRect();st.t=Math.max(0,Math.min(DUR,(ev.clientX-r.left)/r.width*DUR));clearInk();render();}
  var dragging=false;
  track.addEventListener('pointerdown',function(ev){dragging=true;track.setPointerCapture(ev.pointerId);seekFromEvent(ev);});
  track.addEventListener('pointermove',function(ev){if(dragging)seekFromEvent(ev);});
  track.addEventListener('pointerup',function(){dragging=false;});

  // Abspielen
  var last=0;
  function loop(ts){
    if(st.playing){
      var dt=Math.min(.1,(ts-last)/1000)*st.speed; st.t+=dt;
      if(st.loop&&st.t>=st.loop[1]) st.t=st.loop[0];
      if(st.t>=DUR){st.t=DUR;st.playing=false;}
    }
    last=ts; render(); requestAnimationFrame(loop);
  }
  function play(force){
    if(!st.accepted){showConsent();return;}
    st.playing=force===true?true:!st.playing;
    if(st.playing){clearInk();if(st.t>=DUR)st.t=0;}
    updateButtons();
  }
  function pause(){st.playing=false;updateButtons();}
  function step(n){pause();st.t=Math.max(0,Math.min(DUR,st.t+n/FPS));}
  function skip(s){st.t=Math.max(0,Math.min(DUR,st.t+s));clearInk();}
  function scene(dir){var c=curScene(),n=dir>0?c+1:(st.t-(c>=0?EV[c].t-4:0)>1.5?c:c-1);n=Math.max(0,Math.min(EV.length-1,n));jump(n);}
  function setSpeed(v){st.speed=v;$$('.dv-speed button').forEach(function(b){b.classList.toggle('on',+b.dataset.s===v);});}
  function toggleLoop(){var c=curScene();if(st.loop||c<0){st.loop=null;}else{st.loop=[Math.max(0,EV[c].t-4),EV[c].t+5];}updateButtons();}
  function toEvent(){var c=curScene();if(c>=0){pause();st.t=EV[c].t;clearInk();}}

  $('.dv-play').addEventListener('click',function(){play();});
  $('[data-a="back"]').addEventListener('click',function(){skip(-5);});
  $('[data-a="fwd"]').addEventListener('click',function(){skip(5);});
  $('[data-a="fprev"]').addEventListener('click',function(){step(-1);});
  $('[data-a="fnext"]').addEventListener('click',function(){step(1);});
  $('[data-a="sprev"]').addEventListener('click',function(){scene(-1);});
  $('[data-a="snext"]').addEventListener('click',function(){scene(1);});
  $('[data-a="loop"]').addEventListener('click',toggleLoop);
  $('[data-a="event"]').addEventListener('click',toEvent);
  $('[data-a="zoomreset"]').addEventListener('click',function(){st.zoom=1;applyZoom();});
  $('[data-a="full"]').addEventListener('click',function(){
    var d=document; if(d.fullscreenElement){d.exitFullscreen&&d.exitFullscreen();} else if(root.requestFullscreen){root.requestFullscreen().catch(function(){});}
  });
  $$('.dv-speed button').forEach(function(b){b.addEventListener('click',function(){setSpeed(+b.dataset.s);});});

  function updateButtons(){
    var p=$('.dv-play');p.innerHTML=st.playing?'❚❚ Pause':'▶ Abspielen';p.classList.toggle('on',st.playing);
    $('[data-a="loop"]').classList.toggle('on',!!st.loop);
  }

  // Zoom mit Mausrad
  function applyZoom(){zoomBox.style.transformOrigin=(st.zx*100)+'% '+(st.zy*100)+'%';zoomBox.style.transform='scale('+st.zoom+')';$('[data-a="zoomreset"]').hidden=st.zoom===1;}
  stage.addEventListener('wheel',function(ev){
    if(!ev.ctrlKey&&!root.contains(document.activeElement)&&document.activeElement!==root)return; // Seite scrollt normal, bis der Viewer angeklickt wurde
    ev.preventDefault();var r=stage.getBoundingClientRect();
    if(st.zoom===1){st.zx=(ev.clientX-r.left)/r.width;st.zy=(ev.clientY-r.top)/r.height;}
    st.zoom=Math.max(1,Math.min(3,st.zoom*(ev.deltaY<0?1.15:1/1.15)));if(st.zoom<1.02)st.zoom=1;applyZoom();
  },{passive:false});

  // Zeichnen
  $$('.dv-tool').forEach(function(b){b.addEventListener('click',function(){
    st.tool=st.tool===b.dataset.t?null:b.dataset.t;
    $$('.dv-tool').forEach(function(x){x.classList.toggle('on',x.dataset.t===st.tool);});
    ink.classList.toggle('active',!!st.tool); if(st.tool)pause();
  });});
  $$('.dv-color').forEach(function(b){b.style.background=b.dataset.c;b.addEventListener('click',function(){st.color=b.dataset.c;$$('.dv-color').forEach(function(x){x.classList.toggle('on',x===b);});});});
  $('[data-a="undo"]').addEventListener('click',function(){st.strokes.pop();});
  $('[data-a="clear"]').addEventListener('click',clearInk);
  $('[data-a="save"]').addEventListener('click',saveImage);
  function clearInk(){st.strokes=[];st.cur=null;}
  function pos(ev){var r=ink.getBoundingClientRect();return [(ev.clientX-r.left)/r.width,(ev.clientY-r.top)/r.height];}
  ink.addEventListener('pointerdown',function(ev){
    if(!st.tool)return; ev.preventDefault(); pause(); ink.setPointerCapture(ev.pointerId);
    var p=pos(ev); st.cur={tool:st.tool,color:st.color,pts:[p,p]}; st.strokes.push(st.cur);
  });
  ink.addEventListener('pointermove',function(ev){if(!st.cur)return;var p=pos(ev);if(st.cur.tool==='free')st.cur.pts.push(p);else st.cur.pts[1]=p;});
  ink.addEventListener('pointerup',function(){st.cur=null;});

  function drawStrokes(ctx,w,h){
    var lw=Math.max(3,w/240);
    // Spotlight zuerst: dunkelt alles außer dem Kreis ab
    var spots=st.strokes.filter(function(s){return s.tool==='spot';});
    if(spots.length){
      ctx.save();ctx.fillStyle='rgba(0,0,0,.55)';ctx.fillRect(0,0,w,h);ctx.globalCompositeOperation='destination-out';
      spots.forEach(function(s){var a=s.pts[0],b=s.pts[1],r=Math.max(18,Math.hypot((b[0]-a[0])*w,(b[1]-a[1])*h));ctx.beginPath();ctx.arc(a[0]*w,a[1]*h,r,0,Math.PI*2);ctx.fill();});
      ctx.restore();
      spots.forEach(function(s){var a=s.pts[0],b=s.pts[1],r=Math.max(18,Math.hypot((b[0]-a[0])*w,(b[1]-a[1])*h));ctx.strokeStyle=s.color;ctx.lineWidth=lw*.7;ctx.beginPath();ctx.arc(a[0]*w,a[1]*h,r,0,Math.PI*2);ctx.stroke();});
    }
    st.strokes.forEach(function(s){
      if(s.tool==='spot')return;
      var a=[s.pts[0][0]*w,s.pts[0][1]*h],b=[s.pts[s.pts.length-1][0]*w,s.pts[s.pts.length-1][1]*h];
      ctx.save();ctx.strokeStyle=s.color;ctx.fillStyle=s.color;ctx.lineWidth=lw;ctx.lineCap='round';ctx.lineJoin='round';
      if(s.tool==='free'){ctx.beginPath();s.pts.forEach(function(p,i){i?ctx.lineTo(p[0]*w,p[1]*h):ctx.moveTo(p[0]*w,p[1]*h);});ctx.stroke();}
      else if(s.tool==='line'||s.tool==='arrow'||s.tool==='run'){
        if(s.tool==='run')ctx.setLineDash([lw*.4,lw*2.6]);
        ctx.beginPath();ctx.moveTo(a[0],a[1]);ctx.lineTo(b[0],b[1]);ctx.stroke();ctx.setLineDash([]);
        if(s.tool!=='line'){var an=Math.atan2(b[1]-a[1],b[0]-a[0]),L=lw*4.5;ctx.beginPath();ctx.moveTo(b[0],b[1]);ctx.lineTo(b[0]-L*Math.cos(an-.45),b[1]-L*Math.sin(an-.45));ctx.lineTo(b[0]-L*Math.cos(an+.45),b[1]-L*Math.sin(an+.45));ctx.closePath();ctx.fill();}
      }
      else if(s.tool==='ring'){var rx=Math.max(14,Math.abs(b[0]-a[0])),ry=rx*.4;ctx.beginPath();ctx.ellipse(a[0],a[1],rx,ry,0,0,Math.PI*2);ctx.stroke();ctx.globalAlpha=.18;ctx.fill();}
      else if(s.tool==='zone'){var x=Math.min(a[0],b[0]),y=Math.min(a[1],b[1]),zw=Math.abs(b[0]-a[0]),zh=Math.abs(b[1]-a[1]);ctx.globalAlpha=.22;ctx.fillRect(x,y,zw,zh);ctx.globalAlpha=1;ctx.setLineDash([lw*1.5,lw]);ctx.strokeRect(x,y,zw,zh);}
      ctx.restore();
    });
  }
  function saveImage(){
    var c=document.createElement('canvas');c.width=video.width;c.height=video.height;var x=c.getContext('2d');
    x.drawImage(video,0,0);x.drawImage(ink,0,0);
    var a=document.createElement('a');a.download='Highlight-Desk-Demo-'+S.fmt(st.t).replace(':','-')+'.png';a.href=c.toDataURL('image/png');document.body.appendChild(a);a.click();a.remove();
    flash('Standbild gespeichert');
  }
  var flashT;function flash(msg){var f=$('.dv-flash');f.textContent=msg;f.classList.add('show');clearTimeout(flashT);flashT=setTimeout(function(){f.classList.remove('show');},1600);}

  // Nutzungshinweis
  var consent=$('.dv-consent'), chk=$('#dv-agree'), ok=$('[data-a="accept"]');
  function showConsent(){consent.hidden=false;}
  chk.addEventListener('change',function(){ok.disabled=!chk.checked;});
  ok.addEventListener('click',function(){st.accepted=true;try{sessionStorage.setItem('hd-demo-ok','1');}catch(e){}consent.hidden=true;play(true);root.focus({preventScroll:true});});
  $('[data-a="notice"]').addEventListener('click',function(){pause();chk.checked=st.accepted;ok.disabled=!st.accepted;showConsent();});
  consent.hidden=st.accepted;

  // Tastenkürzel wie im echten Viewer
  root.addEventListener('keydown',function(ev){
    if(ev.target.tagName==='INPUT')return;
    var k=ev.key,used=true;
    if(k===' '){play();}
    else if(k==='ArrowLeft'){skip(ev.shiftKey?-10:-5);}
    else if(k==='ArrowRight'){skip(ev.shiftKey?10:5);}
    else if(k===','){step(-1);}
    else if(k==='.'){step(1);}
    else if(k==='ArrowUp'){scene(-1);}
    else if(k==='ArrowDown'){scene(1);}
    else if(k==='j'||k==='J'){var sp=[.25,.5,1,2],i=sp.indexOf(st.speed);setSpeed(sp[Math.max(0,i-1)]);}
    else if(k==='l'||k==='L'){var sp2=[.25,.5,1,2],i2=sp2.indexOf(st.speed);setSpeed(sp2[Math.min(3,i2+1)]);}
    else if(k==='q'||k==='Q'){toggleLoop();}
    else if(k==='f'||k==='F'){$('[data-a="full"]').click();}
    else if(k==='Escape'){st.tool=null;$$('.dv-tool').forEach(function(x){x.classList.remove('on');});ink.classList.remove('active');}
    else used=false;
    if(used)ev.preventDefault();
  });

  // Anzeige
  var timeEl=$('.dv-time'), head=$('.dv-head'), scoreEl=$('.dv-score'), banner=$('.dv-banner'), lastScene=-2;
  function render(){
    if(!W)return;
    vctx.setTransform(dpr,0,0,dpr,0,0); S.draw(vctx,W,H,st.t,{});
    ictx.setTransform(1,0,0,1,0,0); ictx.clearRect(0,0,ink.width,ink.height); ictx.setTransform(dpr,0,0,dpr,0,0); drawStrokes(ictx,W,H);
    head.style.left=(st.t/DUR*100)+'%';
    timeEl.textContent=S.fmt(st.t)+' / '+S.fmt(DUR)+'  ·  '+S.minute(st.t)+'. Min';
    var sc=S.score(st.t);scoreEl.textContent='Heim '+sc[0]+' : '+sc[1]+' Gast';
    var c=curScene(), active=c>=0&&st.t<=EV[c].t+5?c:-1;
    if(active!==lastScene){$$('.dv-scene').forEach(function(b){b.classList.toggle('on',+b.dataset.i===active);});$$('.dv-mark').forEach(function(m,i){m.classList.toggle('on',i===active);});lastScene=active;}
    var show=-1;EV.forEach(function(e,i){if(st.t>=e.t-.3&&st.t<e.t+3)show=i;});
    if(show>=0){banner.innerHTML='<b>'+EV[show].label+'</b><span>'+EV[show].min+' · '+EV[show].player+'</span>';banner.className='dv-banner show '+EV[show].team;}else banner.className='dv-banner';
  }
  setSpeed(1);updateButtons();applyFilter();resize();requestAnimationFrame(function(ts){last=ts;loop(ts);});
})();
