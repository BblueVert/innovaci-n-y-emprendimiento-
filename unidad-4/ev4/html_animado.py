"""Genera una presentación HTML animada, autocontenida (un solo archivo < 50 MB),
con el video del pitch incrustado como primera diapositiva.

Uso: python3 html_animado.py <video_720p.mp4> <poster.jpg> [salida.html]
"""
import base64, io, os, re, sys
from PIL import Image

RAIZ = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.normpath(os.path.join(RAIZ, '../../unidad-3/ev3'))
SRC = os.path.join(RAIZ, 'entregables/EV4_Presentacion_Copiloto_Kine.html')
VIDEO, POSTER = sys.argv[1], sys.argv[2]
OUT = sys.argv[3] if len(sys.argv) > 3 else os.path.join(RAIZ, 'entregables/EV4_Copiloto_Kine_Animada.html')
MAXLADO = 1700


def b64(data):
    return base64.b64encode(data).decode()


def imagen(ruta):
    im = Image.open(ruta)
    alfa = im.mode in ('RGBA', 'LA', 'P') and 'transparency' in im.info or im.mode in ('RGBA', 'LA')
    im = im.convert('RGBA' if alfa else 'RGB')
    if max(im.size) > MAXLADO:
        im.thumbnail((MAXLADO, MAXLADO), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, 'WEBP', quality=80, method=6)
    return 'data:image/webp;base64,' + b64(buf.getvalue())


html = open(SRC, encoding='utf-8').read()
css = open(os.path.join(BASE, 'pres.css'), encoding='utf-8').read()

# fuentes
css = re.sub(r'url\((fonts/[^)]+)\)',
             lambda m: 'url(data:font/woff2;base64,%s)' % b64(open(os.path.join(BASE, m.group(1)), 'rb').read()), css)

# imágenes (cada archivo se codifica una vez)
cache = {}


def rep(m):
    src = m.group(1)
    if src not in cache:
        cache[src] = imagen(os.path.join(BASE, src))
    return 'src="%s"' % cache[src]


html = re.sub(r'src="((?:img|\.\.)/[^"]+)"', rep, html)
html = html.replace('href="http', 'target="_blank" rel="noopener" href="http')
cuerpo = html[html.index('<body>') + 6: html.rindex('</body>')]

poster = 'data:image/jpeg;base64,' + b64(open(POSTER, 'rb').read())
video64 = b64(open(VIDEO, 'rb').read())

slide_video = f'''<section class="s dark solid vid"><div class="vwrap">
<div class="vtx">
<div class="k">EV4 · Pitch del proyecto</div>
<div class="big">PITCH<br><em>COPILOTO</em><br>KINE</div>
<p class="lead">Mira primero el pitch de 3 minutos. Luego avanza para recorrer la presentación final EV1–EV4.</p>
<div class="vq"><b>Claudia Cifuentes</b> · quién somos<br><b>Néstor Rivera</b> · qué hacemos<br><b>Francisco Ahumada</b> · por qué es único<br><b>Benjamín Vera Yáñez</b> · objetivo</div>
<div class="hint">→ / ESPACIO PARA AVANZAR</div>
</div>
<div class="vbox"><video id="pitch" controls playsinline preload="metadata" poster="{poster}"></video>
<button class="play" type="button" aria-label="Reproducir pitch"><span></span></button></div>
</div><div class="ft"><span>Copiloto Kine · Pitch EV4 · INACAP Rancagua</span><span><b></b>00</span></div></section>'''

DECK_CSS = r'''
html,body{height:100%;background:#0d0b17;overflow:hidden}
body{margin:0;-webkit-font-smoothing:antialiased}
#stage{position:absolute;left:50%;top:50%;width:338.667mm;height:190.5mm;transform-origin:0 0}
#stage>.s{position:absolute;inset:0;break-after:auto;opacity:0;visibility:hidden;
  transition:opacity .55s ease,visibility 0s linear .55s,transform .7s cubic-bezier(.2,.7,.2,1);transform:translateX(3%) scale(.985);
  box-shadow:0 10mm 30mm rgba(0,0,0,.45)}
#stage>.s.prev{transform:translateX(-3%) scale(.985)}
#stage>.s.act{opacity:1;visibility:visible;transform:none;transition:opacity .55s ease,visibility 0s,transform .7s cubic-bezier(.2,.7,.2,1);z-index:2}
@keyframes up{from{opacity:0;translate:0 7mm}to{opacity:1;translate:0 0}}
@keyframes zoom{from{opacity:0;scale:1.08}to{opacity:1;scale:1}}
@keyframes bar{from{scale:1 0}to{scale:1 1}}
.s .an{opacity:0}
.s.act .an{animation:up .7s cubic-bezier(.2,.75,.2,1) both;animation-delay:calc(var(--i) * 75ms + 120ms)}
.s.act img.hero,.s.act>img:first-child{animation:zoom 1.4s cubic-bezier(.2,.7,.2,1) both}
.s.act::before{transform-origin:top;animation:bar .9s cubic-bezier(.2,.7,.2,1) both}
.s.act .ft{animation:up .6s .5s both}
.s.act .kpis .v{animation:up .7s cubic-bezier(.2,.75,.2,1) both;animation-delay:calc(var(--i) * 75ms + 350ms)}
.static .s .an{opacity:1}.static .s.act .an,.static .s.act img,.static .s.act::before{animation:none!important}
@media (prefers-reduced-motion:reduce){.s .an{opacity:1}.s.act .an,.s.act img,.s.act::before,.s.act .ft{animation:none!important}#stage>.s{transition:opacity .3s}}
/* slide del video */
.vid{background:radial-gradient(120% 90% at 85% 40%,#3a2350 0%,#1b1530 45%,#12101E 100%)}
.vwrap{display:flex;gap:12mm;align-items:center;height:100%;padding-bottom:4mm}
.vtx{flex:0 0 92mm;color:#fff}
.vtx .big{font-family:var(--fd);font-size:54pt;line-height:.9;margin:4mm 0 5mm;letter-spacing:.02em}
.vtx .big em{font-style:normal;color:#FF8A4C}
.vtx .lead{color:#C9C6E0;font-size:11pt}
.vq{margin-top:5mm;font-size:9pt;line-height:1.75;color:#B9B6D3;border-left:2px solid var(--acc);padding-left:4mm}
.vq b{color:#fff;font-weight:600}
.hint{margin-top:7mm;font-family:var(--fm);font-size:7pt;letter-spacing:.14em;color:#8F8BB0}
.vbox{flex:1;position:relative;aspect-ratio:16/9;border-radius:4mm;overflow:hidden;background:#000;
  box-shadow:0 0 0 1px rgba(255,255,255,.08),0 12mm 30mm rgba(0,0,0,.55),0 0 40mm rgba(255,107,53,.18)}
.vbox video{width:100%;height:100%;display:block;background:#000}
.play{position:absolute;inset:0;margin:auto;width:24mm;height:24mm;border-radius:50%;border:0;cursor:pointer;
  background:var(--acc);box-shadow:0 0 0 4mm rgba(255,107,53,.25);transition:transform .25s,box-shadow .25s}
.play:hover{transform:scale(1.07);box-shadow:0 0 0 6mm rgba(255,107,53,.22)}
.play span{display:block;margin-left:2mm;width:0;height:0;border-style:solid;border-width:5.5mm 0 5.5mm 9mm;border-color:transparent transparent transparent #fff;position:relative;left:50%;translate:-50% 0}
.vbox.playing .play{opacity:0;pointer-events:none}
/* UI */
#ui{position:fixed;left:0;right:0;bottom:0;z-index:10;display:flex;align-items:center;gap:10px;padding:10px 14px;
  font:500 12px/1 'DM Mono',monospace;letter-spacing:.08em;color:#cfcce6;opacity:.25;transition:opacity .3s}
#ui:hover,body.ui #ui{opacity:1}
#ui button{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.14);color:#fff;border-radius:6px;
  height:30px;min-width:34px;padding:0 9px;font:inherit;cursor:pointer}
#ui button:hover{background:#FF6B35;border-color:#FF6B35}
#prog{flex:1;height:4px;background:rgba(255,255,255,.12);border-radius:2px;overflow:hidden;cursor:pointer}
#prog i{display:block;height:100%;width:0;background:linear-gradient(90deg,#FF6B35,#E8637A,#7B3FA0);transition:width .45s ease}
#cnt{min-width:64px;text-align:center}
'''

DECK_JS = r'''
(function(){
const stage=document.getElementById('stage'),S=[...stage.children],N=S.length;
const prog=document.querySelector('#prog i'),cnt=document.getElementById('cnt');
let cur=-1;
function fit(){const k=Math.min(innerWidth/1280,innerHeight/720)*0.985;
  stage.style.transform=`scale(${k}) translate(-50%,-50%)`;}
addEventListener('resize',fit);fit();
// unidades animables: se expanden contenedores flex/grid con varios hijos
function marcar(sec){let i=0;
  const expandible=el=>{const d=getComputedStyle(el).display;const n=el.children.length;
    return (n>=2&&n<=14&&(d.includes('flex')||d.includes('grid')))||el.classList.contains('z')||el.classList.contains('vtx')||el.classList.contains('vwrap');};
  const rec=(el,depth)=>{for(const c of el.children){
    if(c.classList.contains('ft')||c.classList.contains('hero')||c.tagName==='VIDEO')continue;
    if(depth<3&&expandible(c))rec(c,depth+1);
    else{c.classList.add('an');c.style.setProperty('--i',Math.min(i++,16));}}};
  rec(sec,0);}
S.forEach(marcar);
function go(n,dir){n=Math.max(0,Math.min(N-1,n));if(n===cur)return;
  const old=S[cur];if(old){old.classList.remove('act');old.classList.toggle('prev',n>cur);}
  S.forEach((s,j)=>{if(j!==n&&j!==cur)s.classList.toggle('prev',j<n)});
  const s=S[n];s.classList.remove('prev');void s.offsetWidth;s.classList.add('act');
  cur=n;prog.style.width=((n)/(N-1)*100)+'%';cnt.textContent=String(n).padStart(2,'0')+' / '+String(N-1).padStart(2,'0');
  history.replaceState(null,'','#'+n);
  const v=document.getElementById('pitch');if(n!==0&&v&&!v.paused)v.pause();}
const next=()=>go(cur+1),prev=()=>go(cur-1);
addEventListener('keydown',e=>{if(e.target.tagName==='VIDEO'&&[' ','ArrowLeft','ArrowRight'].includes(e.key))return;
  if(['ArrowRight','PageDown',' ','Enter','ArrowDown'].includes(e.key)){e.preventDefault();next();}
  else if(['ArrowLeft','PageUp','Backspace','ArrowUp'].includes(e.key)){e.preventDefault();prev();}
  else if(e.key==='Home')go(0);else if(e.key==='End')go(N-1);
  else if(e.key==='f'||e.key==='F')full();});
stage.addEventListener('click',e=>{if(e.target.closest('a,video,button,.vbox'))return;
  (e.clientX>innerWidth*0.35?next:prev)();});
let tx=null;addEventListener('touchstart',e=>{tx=e.touches[0].clientX},{passive:true});
addEventListener('touchend',e=>{if(tx===null)return;const d=e.changedTouches[0].clientX-tx;if(Math.abs(d)>50)(d<0?next:prev)();tx=null;});
function full(){if(!document.fullscreenElement)document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen();else document.exitFullscreen();}
document.getElementById('bp').onclick=prev;document.getElementById('bn').onclick=next;document.getElementById('bf').onclick=full;
document.getElementById('prog').onclick=e=>{const r=e.currentTarget.getBoundingClientRect();go(Math.round((e.clientX-r.left)/r.width*(N-1)));};
let t;addEventListener('mousemove',()=>{document.body.classList.add('ui');clearTimeout(t);t=setTimeout(()=>document.body.classList.remove('ui'),1800)});
// video: base64 -> Blob (permite adelantar/retroceder)
const v=document.getElementById('pitch'),box=v.closest('.vbox');
try{const b=atob(document.getElementById('v64').textContent.trim());const u=new Uint8Array(b.length);
  for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);
  v.src=URL.createObjectURL(new Blob([u],{type:'video/mp4'}));document.getElementById('v64').textContent='';}catch(err){console.error(err)}
box.querySelector('.play').onclick=()=>v.play();
v.addEventListener('play',()=>box.classList.add('playing'));
v.addEventListener('pause',()=>{if(v.currentTime<.2)box.classList.remove('playing')});
const h=parseInt(location.hash.slice(1));go(isNaN(h)?0:h);
})();
'''

doc = f'''<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Copiloto Kine — Presentación final EV4 + Pitch</title>
<style>{css}{DECK_CSS}</style></head><body>
<div id="stage">{slide_video}{cuerpo}</div>
<div id="ui"><button id="bp" aria-label="Anterior">←</button><span id="cnt"></span><button id="bn" aria-label="Siguiente">→</button>
<div id="prog"><i></i></div><button id="bf" title="Pantalla completa (F)">⛶</button></div>
<script type="application/octet-stream" id="v64">{video64}</script>
<script>{DECK_JS}</script></body></html>'''

open(OUT, 'w', encoding='utf-8').write(doc)
print(OUT, round(os.path.getsize(OUT) / 1e6, 2), 'MB', '| imágenes:', len(cache),
      round(sum(len(x) for x in cache.values()) / 1e6, 2), 'MB b64 | video b64', round(len(video64) / 1e6, 2), 'MB')
