"""Static website generator (BRD P11, W1-W7). Reads dataset/ideas.json, writes plain
HTML/CSS/JS into OUT. No server and no AI at runtime. Look follows the approved v2
prototype (Newsreader + IBM Plex Sans, warm off-white, orange "Ready now")."""

from __future__ import annotations

import json
import math
import re
import shutil
from html import escape
from pathlib import Path

from .config import CONFIG_DIR
from .curves import READINESS, load_registry, times

AREAS = [
    ("Health and fitness", "Wearables, monitors, sensors", '<path d="M3 12h4l2-5 4 10 2-5h6"/>'),
    ("Energy and home", "Batteries, solar, power", '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>'),
    ("Gadgets and computers", "Devices, storage, processing", '<rect x="4" y="4" width="16" height="12" rx="2"/><path d="M8 20h8M12 16v4"/>'),
    ("Location and wireless", "GPS, trackers, connected things", '<circle cx="12" cy="10" r="3"/><path d="M12 21s-7-6-7-11a7 7 0 0 1 14 0c0 5-7 11-7 11z"/>'),
]
AREA_SLUG = {a: a.split()[0].lower() for a, _, _ in AREAS}

CSS = """
:root{--bg:#FAF8F4;--bg2:#F2EEE6;--card:#FFFFFF;--card2:#F2EEE6;--line:#E7E2D8;--line2:#D6CEBF;
--ink:#141821;--ink2:#2B303B;--ink3:#4C5260;--mute:#676B74;
--accent:#1B2B4B;--accent-ink:#FFFFFF;--accent-soft:#ECEFF5;--accent-line:#C6CEDD;--accent-deep:#0F1A30;
--gold:#C9B98F;--gold-ink:#7A6638;
--then:#B9B2A3;--link:#1B2B4B;--link-h:#0F1A30;--glow:#1B2B4B;
--display:'Inter Tight',Inter,system-ui,sans-serif;--shadow:0 1px 2px rgba(14,17,22,.04),0 8px 24px rgba(14,17,22,.06)}
*{box-sizing:border-box}
[hidden]{display:none!important}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth;background:var(--bg)}
body{margin:0;background:var(--bg);color:var(--ink);font-family:Inter,system-ui,sans-serif;line-height:1.55;-webkit-font-smoothing:antialiased;overflow-x:hidden;font-feature-settings:"cv11","ss01"}
::selection{background:var(--accent-soft);color:var(--accent-deep)}
a{color:var(--link);text-underline-offset:3px;text-decoration-thickness:1px}a:hover{color:var(--link-h)}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:6px}
.wrap{max-width:880px;margin:0 auto;padding:0 32px}
.wide{max-width:1200px;margin:0 auto;padding:0 32px}
.serif{font-family:var(--display);font-weight:600;letter-spacing:-0.03em}
.num,.tnum{font-variant-numeric:tabular-nums}
.page{min-height:100vh;display:flex;flex-direction:column;position:relative}
main{flex:1}
.skip{position:absolute;left:-999px}.skip:focus{left:16px;top:8px;background:var(--accent);color:#fff;padding:8px 12px;z-index:99}
header.top{position:sticky;top:0;z-index:50;background:rgba(250,248,244,.88);backdrop-filter:saturate(1.4) blur(14px);-webkit-backdrop-filter:saturate(1.4) blur(14px);border-bottom:1px solid var(--line)}
header.top .wide{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 24px;padding-top:16px;padding-bottom:16px}
.brand{display:inline-flex;align-items:center;gap:10px;color:var(--ink);text-decoration:none;font-family:var(--display);font-size:20px;font-weight:600;letter-spacing:-0.02em}
.brand i{width:10px;height:10px;border-radius:2px;background:var(--gold);transform:rotate(45deg)}
.brand:hover{color:var(--ink)}
.mainnav{display:flex;flex-wrap:wrap;gap:4px}
.nav{color:var(--ink3);text-decoration:none;font-weight:500;font-size:15px;padding:8px 14px;border-radius:8px}
.nav:hover{color:var(--ink);background:var(--bg2)}
.nav[aria-current]{color:var(--accent);background:var(--accent-soft)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:48px;padding:0 22px;border-radius:10px;font-weight:600;text-decoration:none;font-size:15px;border:0;cursor:pointer;font-family:inherit;transition:background .2s,box-shadow .2s,transform .2s}
.btn-dark{background:var(--accent);color:#fff}.btn-dark:hover{background:var(--accent-deep);color:#fff;box-shadow:0 8px 20px rgba(27,43,75,.22)}
.btn-line{border:1px solid var(--line2);color:var(--ink);background:#fff}.btn-line:hover{border-color:var(--ink);color:var(--ink)}
.pill{display:inline-block;font-size:12px;font-weight:600;padding:5px 11px;border-radius:6px;line-height:1.3;letter-spacing:.03em;text-transform:uppercase}
.pill-ready{background:var(--accent);color:#fff}
.pill-closer{background:var(--accent-soft);color:var(--accent-deep);border:1px solid var(--accent-line);padding:4px 11px}
.pill-unknown{background:#fff;color:var(--mute);border:1px solid var(--line2);padding:4px 11px}
.card{position:relative;display:flex;flex-direction:column;gap:12px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:24px;text-decoration:none;color:var(--ink);box-shadow:var(--shadow);transition:transform .25s,border-color .25s,box-shadow .25s}
.card:hover{border-color:var(--accent-line);color:var(--ink);transform:translateY(-3px);box-shadow:0 2px 4px rgba(14,17,22,.04),0 18px 40px rgba(14,17,22,.10)}
.card h3{margin:0;font-family:var(--display);font-weight:600;font-size:22px;line-height:1.22;letter-spacing:-0.02em}
.card p{margin:0;font-size:15px;line-height:1.55;color:var(--ink3)}
.card strong{color:var(--ink);font-weight:600}
.card .meta{margin-top:auto;font-size:13px;color:var(--mute)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:18px}
.tile{position:relative;display:flex;flex-direction:column;gap:8px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:26px;text-decoration:none;color:var(--ink);min-height:180px;box-shadow:var(--shadow);transition:transform .25s,border-color .25s}
.tile:hover{border-color:var(--accent-line);color:var(--ink);transform:translateY(-3px)}
.tile svg{width:26px;height:26px;fill:none;stroke:var(--accent);stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
.tile .big{font-family:var(--display);font-size:42px;font-weight:600;letter-spacing:-0.04em;line-height:1;margin-top:auto;font-variant-numeric:tabular-nums}
h2.sec{margin:0;font-family:var(--display);font-weight:600;font-size:34px;line-height:1.12;letter-spacing:-0.03em}
.body{margin:0;font-size:18px;line-height:1.7;color:var(--ink2)}
.small{font-size:14px;line-height:1.55;color:var(--mute)}
.box{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:24px 28px}
.dark{background:var(--bg2);border:1px solid var(--line);color:var(--ink);border-radius:18px;padding:36px}
.search{width:100%;max-width:620px;display:flex;gap:8px;background:#fff;border:1px solid var(--line2);border-radius:12px;padding:6px 6px 6px 20px;box-shadow:var(--shadow);transition:border-color .2s,box-shadow .2s}
.search:focus-within{border-color:var(--accent);box-shadow:0 0 0 4px var(--accent-soft)}
.search input{flex:1;min-width:0;border:0;outline:none;font:inherit;font-size:17px;background:transparent;color:var(--ink);min-height:46px}
.search input::placeholder{color:var(--mute)}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.chips{display:flex;flex-wrap:wrap;gap:8px}
.chip{min-height:40px;padding:0 15px;border-radius:8px;border:1px solid var(--line2);background:#fff;font:inherit;font-size:14px;color:var(--ink2);cursor:pointer;transition:all .15s}
.chip:hover{border-color:var(--ink3);color:var(--ink)}
.chip[aria-pressed=true]{background:var(--ink);border-color:var(--ink);color:#fff;font-weight:600}
.steps{margin:0;padding:0;list-style:none;display:flex;flex-direction:column;gap:12px}
.steps li{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 24px;display:flex;gap:18px;align-items:flex-start;font-size:16px;line-height:1.6;color:var(--ink2)}
.steps li strong{color:var(--ink)}
.steps .n{font-family:var(--display);font-size:22px;font-weight:600;line-height:1.2;color:var(--accent)}
details summary{cursor:pointer;min-height:44px;display:flex;align-items:center;font-weight:600;font-size:16px}
dl.facts{margin:0;display:grid;grid-template-columns:auto 1fr;gap:6px 20px}dl.facts dt{color:var(--mute)}dl.facts dd{margin:0}
.bars{display:flex;flex-direction:column;gap:14px}
.bar{display:grid;grid-template-columns:56px 1fr auto;gap:14px;align-items:center}
.bar .y{font-size:15px;font-weight:600;font-variant-numeric:tabular-nums}.bar .v{font-size:17px;font-weight:600;font-variant-numeric:tabular-nums}
.bar .t{height:32px;background:var(--bg2);border-radius:6px}.bar .t div{height:100%;border-radius:6px;min-width:6px}
table.tech{width:100%;border-collapse:collapse;font-size:14px}
table.tech th,table.tech td{text-align:left;vertical-align:top;padding:8px 10px;border-bottom:1px solid var(--line)}
table.tech th{color:var(--mute);font-weight:500}
.scroll{overflow-x:auto}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px;background:var(--bg2);color:var(--ink2);padding:1px 6px;border-radius:5px;word-break:break-all}
footer.site{margin-top:120px;border-top:1px solid var(--line);background:var(--bg2)}
footer.site .wide{padding-top:36px;padding-bottom:44px;display:flex;flex-wrap:wrap;gap:16px 32px;justify-content:space-between;align-items:flex-start}
.label{font-size:12px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;color:var(--mute)}
.pick{gap:10px}.pick .yr{font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--gold-ink)}
.pick .today{margin-top:auto;padding-top:14px;border-top:1px solid var(--line)}
.story{display:grid;grid-template-columns:1fr 1fr;gap:0;background:var(--card);border:1px solid var(--line);border-radius:16px;overflow:hidden;box-shadow:var(--shadow)}
.story>div{padding:28px 30px;display:flex;flex-direction:column;gap:12px}
.story .then{border-right:1px solid var(--line)}.story .now{background:var(--accent-soft)}
.story .lab{font-size:12px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;color:var(--mute)}
.story .now .lab{color:var(--gold-ink)}
.story h2{margin:0;font-family:var(--display);font-weight:600;font-size:27px;line-height:1.18;letter-spacing:-0.025em}
.story blockquote{margin:0;padding-left:14px;border-left:2px solid var(--line2);font-size:16px;line-height:1.6;color:var(--ink2)}
.hbar{display:grid;grid-template-columns:minmax(120px,200px) 1fr 64px;gap:14px;align-items:center;font-size:16px}
.hbar .t{height:22px;background:var(--bg2);border-radius:5px;overflow:hidden}.hbar .t div{height:100%;background:var(--accent);border-radius:5px}
.hbar .v{font-weight:600;text-align:right;font-variant-numeric:tabular-nums}
table.co{width:100%;border-collapse:collapse;font-size:16px}
table.co th,table.co td{text-align:left;padding:12px;border-bottom:1px solid var(--line)}
table.co th{font-size:12px;color:var(--mute);font-weight:600;text-transform:uppercase;letter-spacing:.08em}table.co td.n,table.co th.n{text-align:right;font-variant-numeric:tabular-nums}
table.co tbody tr:hover{background:var(--bg2)}
/* home */
.hero{position:relative;padding:88px 0 64px;overflow:hidden}
.hero::before{content:"";position:absolute;inset:0;background-image:radial-gradient(#CFC6B4 1px,transparent 1px);background-size:22px 22px;-webkit-mask-image:radial-gradient(60% 70% at 78% 40%,#000 30%,transparent 75%);mask-image:radial-gradient(60% 70% at 78% 40%,#000 30%,transparent 75%);opacity:.7;pointer-events:none}
.hero-grid{position:relative;display:grid;grid-template-columns:minmax(0,1.05fr) minmax(0,.95fr);gap:48px;align-items:center}
.hero-copy{display:flex;flex-direction:column;gap:26px}
.eyebrow{display:inline-flex;align-items:center;gap:10px;font-size:13px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--gold-ink)}
.eyebrow b{width:24px;height:1px;background:var(--gold)}
.hero-h{margin:0;font-family:var(--display);font-weight:600;font-size:clamp(42px,6.2vw,82px);line-height:1.02;letter-spacing:-0.045em}
.ac{color:var(--accent);text-decoration:underline;text-decoration-color:var(--gold);text-decoration-thickness:.09em;text-underline-offset:.14em;text-decoration-skip-ink:none}
.lede{margin:0;font-size:clamp(17px,1.6vw,20px);line-height:1.6;color:var(--ink3);max-width:560px}
.float-stack{position:relative;height:700px}
.fwrap{position:absolute;width:min(300px,58%);will-change:transform}
.fcard{display:flex;flex-direction:column;gap:8px;background:#fff;border:1px solid var(--line);border-radius:14px;padding:20px 22px;text-decoration:none;color:var(--ink);box-shadow:0 2px 4px rgba(14,17,22,.04),0 20px 44px rgba(14,17,22,.10);animation:bob 9s ease-in-out infinite;transition:border-color .2s}
.fcard:hover{border-color:var(--accent-line);color:var(--ink)}
.fcard strong{font-family:var(--display);font-weight:600;font-size:19px;line-height:1.25;letter-spacing:-0.015em}
.fcard span{font-size:14px;line-height:1.5;color:var(--ink3)}
.fcard .yr{font-size:11px;font-weight:600;letter-spacing:.1em;text-transform:uppercase;color:var(--gold-ink)}
.fwrap:nth-child(1){top:0;left:0}
.fwrap:nth-child(2){top:165px;right:0}.fwrap:nth-child(2) .fcard{animation-duration:11s;animation-delay:-3s}
.fwrap:nth-child(3){top:350px;left:3%}.fwrap:nth-child(3) .fcard{animation-duration:10s;animation-delay:-6s}
.fwrap:nth-child(4){top:515px;right:2%}.fwrap:nth-child(4) .fcard{animation-duration:12s;animation-delay:-2s}
@keyframes bob{0%,100%{translate:0 0}50%{translate:0 -10px}}
.statrow{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:1px solid var(--line);margin-top:64px}
.statrow div{padding:26px 24px 0 0;display:flex;flex-direction:column;gap:6px}
.statrow div+div{padding-left:24px;border-left:1px solid var(--line)}
.statrow .num{font-family:var(--display);font-size:clamp(30px,3.6vw,44px);font-weight:600;letter-spacing:-0.035em;line-height:1;font-variant-numeric:tabular-nums}
.statrow .lab{font-size:14px;color:var(--mute)}
.sechead{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:16px 32px}
.kicker{font-size:12px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--gold-ink)}
.h-xl{margin:0;font-family:var(--display);font-weight:600;font-size:clamp(32px,4.4vw,56px);line-height:1.06;letter-spacing:-0.04em}
.pcols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;align-items:start}
.pcol{display:flex;flex-direction:column;gap:18px;will-change:transform}
.pcol:nth-child(2){margin-top:56px}
.bento{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-auto-rows:minmax(190px,auto);gap:16px}
.bento>*{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:28px;display:flex;flex-direction:column;gap:10px;text-decoration:none;color:var(--ink);box-shadow:var(--shadow);transition:border-color .2s,transform .25s}
.bento a:hover{border-color:var(--accent-line);color:var(--ink);transform:translateY(-3px)}
.bento .w2{grid-column:span 2}.bento .w4{grid-column:1/-1}
.bento .n{font-family:var(--display);font-weight:600;font-size:clamp(44px,5.4vw,76px);line-height:1;letter-spacing:-0.045em;margin-top:auto;font-variant-numeric:tabular-nums}
.bento p{margin:0;font-size:16px;line-height:1.55;color:var(--ink3)}
.bento .hl{background:var(--accent);border-color:var(--accent);color:#fff}.bento .hl .kicker{color:var(--gold)}.bento .hl p{color:rgba(255,255,255,.85)}.bento .hl:hover{color:#fff;border-color:var(--accent-deep)}
.bento .hl2{background:var(--bg2)}
.areas{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px}
.leader{display:flex;flex-direction:column;gap:14px}
.leader .row{display:grid;grid-template-columns:28px minmax(90px,150px) 1fr 70px;gap:12px;align-items:center;font-size:15px}
.leader .row .t{height:8px;background:#fff;border-radius:4px;overflow:hidden}.leader .row .t div{height:100%;background:var(--accent)}
.leader .row .r{color:var(--mute);font-variant-numeric:tabular-nums}.leader .row .v{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.step3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px}
.step3>div{border-top:2px solid var(--gold);padding-top:20px;display:flex;flex-direction:column;gap:10px}
.step3 .sn{font-size:13px;font-weight:600;letter-spacing:.1em;color:var(--gold-ink)}
.step3 h3{margin:0;font-family:var(--display);font-weight:600;font-size:23px;letter-spacing:-0.02em}
.step3 p{margin:0;font-size:16px;line-height:1.6;color:var(--ink3)}
.cta{border-radius:20px;padding:56px;background:var(--accent);color:#fff;display:flex;flex-wrap:wrap;gap:24px 40px;align-items:center;justify-content:space-between}
.cta h2{margin:0;font-family:var(--display);font-weight:600;font-size:clamp(28px,3.4vw,44px);line-height:1.08;letter-spacing:-0.035em;max-width:640px}
.cta p{margin:12px 0 0;font-size:17px;max-width:600px;color:#B8BDC8}
.cta .btn{background:#fff;color:var(--ink)}.cta .btn:hover{background:var(--accent-soft);color:var(--ink)}
.js .reveal{opacity:0;transform:translateY(20px);transition:opacity .6s cubic-bezier(.2,.7,.2,1),transform .6s cubic-bezier(.2,.7,.2,1)}
.js .reveal.in{opacity:1;transform:none}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}.js .reveal{opacity:1;transform:none}}
@media (max-width:980px){.hero-grid{grid-template-columns:1fr}.float-stack{height:auto;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.fwrap{position:static;width:auto}.fwrap .fcard{transform:none!important;animation:none}.fwrap:nth-child(n+3){display:none}}
@media (max-width:900px){.areas{grid-template-columns:repeat(2,minmax(0,1fr))}.bento{grid-template-columns:repeat(2,minmax(0,1fr))}.step3{grid-template-columns:1fr}.pcols{grid-template-columns:repeat(2,minmax(0,1fr))}.pcol:nth-child(3){display:none}}
@media (max-width:700px){.wrap,.wide{padding:0 16px}.title-h{font-size:36px!important}.dark{padding:24px}h2.sec{font-size:28px}
.story{grid-template-columns:1fr}.story .then{border-right:0;border-bottom:1px solid var(--line)}.story>div{padding:20px}
.hbar{grid-template-columns:1fr 56px}.hbar .t{grid-column:1/-1;grid-row:2}table.co{font-size:14px}table.co th,table.co td{padding:8px 6px}
.hero{padding:48px 0 40px}.float-stack{grid-template-columns:1fr}.fwrap:nth-child(n+2){display:none}.statrow{grid-template-columns:1fr}.statrow div,.statrow div+div{padding:18px 0;border-left:0;border-bottom:1px solid var(--line)}
.bento{grid-template-columns:1fr}.bento .w2{grid-column:auto}.cta{padding:32px 24px}.pcols{grid-template-columns:1fr}.pcol:nth-child(2){margin-top:0}.pcol:nth-child(n+2) .card:nth-child(n+3){display:none}
.leader .row{grid-template-columns:22px 1fr 56px}.leader .row .t{grid-column:2/-1;grid-row:2}.nav{padding:6px 12px;font-size:14px;white-space:nowrap}
header.top .wide{padding-top:12px;padding-bottom:10px;gap:8px}.mainnav{flex-wrap:nowrap;overflow-x:auto;width:calc(100% + 32px);margin:0 -16px;padding:0 16px 2px;scrollbar-width:none}.mainnav::-webkit-scrollbar{display:none}.brand{font-size:18px}}
"""

SITE_JS = r"""
(function(){
  var d = document.documentElement;
  if (!('IntersectionObserver' in window) || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  d.classList.add('js');
  var io = new IntersectionObserver(function(es){es.forEach(function(x){if(x.isIntersecting){x.target.classList.add('in');io.unobserve(x.target);}});}, {rootMargin:'0px 0px -8% 0px'});
  document.querySelectorAll('.reveal').forEach(function(el){io.observe(el);});
  var par = [].slice.call(document.querySelectorAll('[data-speed]')), ticking = false;
  function move(){
    ticking = false;
    var vh = innerHeight, on = innerWidth > 980;
    par.forEach(function(el){
      if (!on) { el.style.transform = ''; return; }
      var r = el.parentElement.getBoundingClientRect(), mid = r.top + r.height / 2 - vh / 2;
      el.style.transform = 'translate3d(0,' + (mid * parseFloat(el.dataset.speed)).toFixed(1) + 'px,0)';
    });
  }
  if (par.length) {
    addEventListener('scroll', function(){ if (!ticking) { ticking = true; requestAnimationFrame(move); } }, {passive:true});
    addEventListener('resize', move); move();
  }
})();
"""

EXPLORE_JS = r"""
(function(){
  var data = window.IDEAS || [], shown = 60;
  var q = document.getElementById('q'), list = document.getElementById('list'), count = document.getElementById('count'), more = document.getElementById('more');
  var params = new URLSearchParams(location.search);
  var state = {area: params.get('area') || '', ready: params.get('ready') || ''};
  q.value = params.get('q') || '';
  var LABEL = {ready: 'Ready now', closer: 'Getting closer', unknown: 'Too early to tell'};
  function esc(s){return String(s).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function setPressed(){
    document.querySelectorAll('[data-area]').forEach(function(b){b.setAttribute('aria-pressed', b.dataset.area === state.area);});
    document.querySelectorAll('[data-ready]').forEach(function(b){b.setAttribute('aria-pressed', b.dataset.ready === state.ready);});
  }
  function matches(d, words){
    if (state.area && d.s !== state.area) return false;
    if (state.ready && d.r !== state.ready) return false;
    for (var i = 0; i < words.length; i++) if (d.k.indexOf(words[i]) < 0) return false;
    return true;
  }
  function render(){
    var words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
    var hits = data.filter(function(d){return matches(d, words);});
    count.textContent = hits.length.toLocaleString() + (hits.length === 1 ? ' idea' : ' ideas');
    list.innerHTML = hits.slice(0, shown).map(function(d){
      return '<a class="card" href="idea/' + esc(d.p) + '.html"><span class="pill pill-' + d.r + '" style="align-self:flex-start">' + LABEL[d.r] + '</span>' +
        '<h3>' + esc(d.t) + '</h3><p><strong>Held back by:</strong> ' + esc(d.h) + '.</p>' +
        (d.r !== 'unknown' ? '<p><strong>Since then:</strong> ' + esc(d.c) + '.</p>' : '') +
        '<span class="meta">' + esc(d.a) + ' · First filed in ' + d.y + '</span></a>';
    }).join('') || '<p class="body">No ideas match. Try fewer words, or clear a filter.</p>';
    more.hidden = hits.length <= shown;
  }
  function sync(){
    var p = new URLSearchParams();
    if (q.value) p.set('q', q.value); if (state.area) p.set('area', state.area); if (state.ready) p.set('ready', state.ready);
    history.replaceState(null, '', p.toString() ? '?' + p : location.pathname);
  }
  document.querySelectorAll('[data-area]').forEach(function(b){b.addEventListener('click', function(){state.area = b.dataset.area; shown = 60; setPressed(); sync(); render();});});
  document.querySelectorAll('[data-ready]').forEach(function(b){b.addEventListener('click', function(){state.ready = b.dataset.ready; shown = 60; setPressed(); sync(); render();});});
  q.addEventListener('input', function(){shown = 60; sync(); render();});
  document.getElementById('f').addEventListener('submit', function(e){e.preventDefault();});
  more.addEventListener('click', function(){shown += 60; render();});
  setPressed(); render();
})();
"""


import hashlib as _hl
ASSET_V = _hl.sha256((CSS + SITE_JS + EXPLORE_JS).encode()).hexdigest()[:8]


def e(s) -> str:
    return escape(str(s), quote=True)


def _site_cfg() -> dict:
    p = CONFIG_DIR / "site.json"
    return json.loads(p.read_text()) if p.exists() else {"site_name": "Before Its Time", "base_url": "", "contact_url": ""}


def pill(level: str, extra: str = "") -> str:
    return f'<span class="pill pill-{level}" style="align-self:flex-start{extra}">{e(READINESS[level][0])}</span>'


def money(v: float, unit: str) -> str:
    if "US$" not in unit:
        if v >= 1e9:
            return f"{v / 1e9:.1f} billion".replace(".0 ", " ")
        if v >= 1e6:
            return f"{v / 1e6:.1f} million".replace(".0 ", " ")
        return f"{v:,.0f}" if v >= 100 else f"{v:,.2g}" if v < 1 else f"{v:,.1f}".rstrip("0").rstrip(".")
    if v >= 1e6:
        return f"${v / 1e6:,.1f} million".replace(".0 ", " ")
    if v >= 100:
        return f"${v:,.0f}"
    if v >= 1:
        return f"${v:,.2f}"
    return f"${v:.2g}" if v >= 0.01 else f"${v:.1g}"


def layout(title: str, body: str, depth: int, cfg: dict, current: str = "", desc: str = "") -> str:
    up = "../" * depth
    nav = [("too-early.html", "Called it too early", "early"), ("explore.html", "Explore ideas", "explore"), ("gave-up.html", "Companies that gave up", "gaveup"), ("how.html", "How it works", "how"), ("how.html#build", "Before you build", "build")]
    nav = [n for n in nav if n[2] != "gaveup" or cfg.get("has_companies")]
    cur = ' aria-current="page"'
    links = "".join(f'<a class="nav" href="{up}{h}"{cur if k == current else ""}>{t}</a>' for h, t, k in nav)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc or 'Great inventions that came too early. Some may be ready now.')}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc or 'Great inventions that came too early. Some may be ready now.')}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@500;600;700&amp;family=Inter:wght@400;500;600&amp;display=swap" rel="stylesheet">
<link rel="stylesheet" href="{up}assets/style.css?v={ASSET_V}">
<meta name="theme-color" content="#FAF8F4">
<script src="{up}assets/site.js?v={ASSET_V}" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="page">
<header class="top"><div class="wide">
<a class="brand" href="{up}index.html"><i aria-hidden="true"></i>{e(cfg['site_name'])}</a>
<nav aria-label="Main" class="mainnav">{links}</nav>
</div></header>
<main id="main">
{body}
</main>
<footer class="site"><div class="wide">
<p style="margin:0;font-size:14px;line-height:1.55;color:var(--ink3);max-width:560px"><span class="brand" style="font-size:18px;margin-bottom:10px"><i aria-hidden="true"></i>{e(cfg['site_name'])}</span><br><strong style="color:var(--ink)">Not legal advice.</strong> A patent that has ended may have related patents still in force. Check before you build.</p>
<nav aria-label="Footer" style="display:flex;flex-wrap:wrap;gap:20px;font-size:14px">
<a href="{up}how.html#suggest">Suggest an idea</a>
<a href="{up}how.html#suggest">Report a mistake</a>
<a href="{up}research.html">For researchers</a>
</nav>
</div></footer>
</div>
</body>
</html>
"""


def card(i: dict, up: str = "") -> str:
    since = f'<p><strong>Since then:</strong> {e(i["changed"])}.</p>' if i["readiness"] != "unknown" else ""
    return (f'<a class="card" href="{up}idea/{e(i["patent"])}.html">{pill(i["readiness"])}'
            f'<h3>{e(i["display_title"])}</h3><p><strong>Held back by:</strong> {e(i["held_back"])}.</p>{since}'
            f'<span class="meta">{e(i["area"])} · First filed in {i["filed_year"]}</span></a>')


def load_picks(ideas: list[dict]) -> list[tuple[dict, dict]]:
    """Editor's picks from config/picks.json, paired with their published ideas (missing ones skipped)."""
    path = CONFIG_DIR / "picks.json"
    if not path.exists():
        return []
    by_id = {i["patent"]: i for i in ideas}
    return [(by_id[p["patent"]], p) for p in json.loads(path.read_text())["picks"] if p["patent"] in by_id]


def clean_quote(q: str) -> str:
    """Drop drawing reference numbers that patent text glues onto words ("device108may" -> "device may")."""
    q = re.sub(r"(?<=[A-Za-z]{2})\d{2,4}[A-Z]?(?=[a-z])", " ", q)
    q = re.sub(r"\b([A-Z]\d{2,4})(?=[a-z])", r"\1 ", q)
    return re.sub(r"(?<=[A-Za-z]{2})\d{2,4}[A-Z]?\b", "", q)


PICK_NOTE = ("We picked these by hand and wrote the “today” notes ourselves. They point to similar things that exist now; "
             "they don’t mean those products use these patents.")


def pick_card(i: dict, p: dict, up: str = "") -> str:
    return (f'<a class="card pick" href="{up}idea/{e(i["patent"])}.html"><span class="yr">Patented idea from {i["filed_year"]}</span>'
            f'<h3>{e(p["headline"])}</h3><p><strong>Held back by:</strong> {e(i["held_back"])}.</p>'
            f'<p class="today"><strong>Today:</strong> {e(p["today"])}</p></a>')


def checklist() -> str:
    items = [
        ("Look for related patents.", "The same inventor or company may hold newer patents on similar ideas that are still active."),
        ("See who's already doing it.", "If the blocker cleared years ago, someone may already sell something similar."),
        ("Talk to a patent professional", "before you invest real money. A “freedom to operate” check is the standard step."),
    ]
    lis = "".join(f'<li><span class="n">{n}</span><span><strong>{e(a)}</strong> {e(b)}</span></li>' for n, (a, b) in enumerate(items, 1))
    return f'<ol class="steps">{lis}</ol>'


# --- pages -----------------------------------------------------------------------

def home(ideas: list[dict], meta: dict, cfg: dict, picks: list[tuple[dict, dict]], companies: dict | None = None) -> str:
    n_ideas, ready = meta["ideas"], meta["by_readiness"]["ready"]
    # hero stats
    if companies:
        stats = [(f"{n_ideas:,}", "ideas that came too early"),
                 (f"{companies['let_go'] / 1e6:.1f}M", f"US patents dropped early, {companies['window'][0]}–{companies['window'][1]}"),
                 (pct(companies["let_go"], companies["patents"]), "of all patents never reach full term")]
    else:
        stats = [(f"{n_ideas:,}", "ideas that came too early"), (f"{ready:,}", "may be ready now"),
                 (str(len(AREAS)), "areas, from health to wireless")]
    statrow = "".join(f'<div><span class="num">{e(a)}</span><span class="lab">{e(b)}</span></div>' for a, b in stats)
    # floating cards in the hero (first four picks), each drifting at its own speed on scroll
    def fcard(i: dict, p: dict) -> str:
        return (f'<a class="fcard" href="idea/{e(i["patent"])}.html"><span class="yr">Patented {i["filed_year"]}</span>'
                f'<strong>{e(p["headline"])}</strong><span><b style="color:var(--ink);font-weight:600">Today:</b> {e(p["today"])}</span></a>')
    speeds = ("-0.10", "0.06", "-0.04", "0.09")
    floats = "".join(f'<div class="fwrap" data-speed="{sp}">{fcard(i, p)}</div>' for (i, p), sp in zip(picks[:4], speeds))
    # picks rail
    shown = picks[4:16] if len(picks) > 8 else picks
    cols = "".join(f'<div class="pcol" data-speed="{sp}">{"".join(pick_card(i, p) for i, p in shown[c::3])}</div>'
                   for c, sp in enumerate(("0.05", "-0.05", "0.03")))
    picks_sec = f"""<section class="wide reveal" aria-labelledby="picks-h" style="padding-top:96px;display:flex;flex-direction:column;gap:28px">
<div class="sechead">
<div style="display:flex;flex-direction:column;gap:14px;max-width:720px">
<span class="kicker">01 — Called it too early</span>
<h2 id="picks-h" class="h-xl">They saw it coming.<br><span class="ac">The parts didn’t.</span></h2>
<p class="lede" style="font-size:18px">Ideas patented years before the technology caught up, next to what you can buy or use today.</p>
</div>
</div>
<div class="pcols">{cols}</div>
<div style="display:flex;flex-wrap:wrap;gap:12px 24px;align-items:center">
<a class="btn btn-dark" href="too-early.html">See all {len(picks)}, then and now →</a>
<span class="small" style="max-width:560px">{e(PICK_NOTE)}</span>
</div>
</section>""" if picks else ""
    # bento of numbers
    from collections import Counter
    blockers = Counter(i["held_back"] for i in ideas if i["readiness"] != "unknown").most_common(1)
    cells = []
    if companies and companies["top"]:
        t = companies["top"][0]
        cells.append(f'<a class="w2 hl" href="gave-up.html"><span class="kicker">The biggest dropper</span>'
                     f'<span class="n">{pct(t["let_go"], t["patents"])}</span><p>of {e(t["name"])}’s patents from {companies["window"][0]}–{companies["window"][1]} were dropped early: '
                     f'<strong style="color:#fff">{t["let_go"]:,}</strong> of {t["patents"]:,}.</p></a>')
        k = companies["by_owner_kind"]
        ppl = (k.get("inventors", {}).get("let_go", 0) + k.get("person", {}).get("let_go", 0),
               k.get("inventors", {}).get("patents", 0) + k.get("person", {}).get("patents", 0))
        if ppl[1] and k.get("company"):
            cells.append(f'<a href="gave-up.html"><span class="kicker">Lone inventors</span><span class="n">{pct(*ppl)}</span>'
                         f'<p>of patents owned by individuals were dropped, against {pct(k["company"]["let_go"], k["company"]["patents"])} for companies.</p></a>')
    cells.append(f'<a href="explore.html?ready=ready"><span class="kicker">Ready now</span><span class="n">{ready:,}</span>'
                 f'<p>ideas whose blocker has improved at least 10 times since.</p></a>')
    if blockers:
        b, c = blockers[0]
        cells.append(f'<div class="w4 hl2"><span class="kicker">The usual suspect</span><span class="n" style="font-size:clamp(28px,3.2vw,42px);line-height:1.12;letter-spacing:-0.03em">“{e(b[0].upper() + b[1:])}.”</span>'
                     f'<p>The most common reason, behind {c:,} of these ideas.</p></div>')
    bento = f"""<section class="wide reveal" style="padding-top:110px;display:flex;flex-direction:column;gap:28px">
<div style="display:flex;flex-direction:column;gap:14px"><span class="kicker">02 — By the numbers</span>
<h2 class="h-xl">Most inventions<br>don’t die. <span class="ac">They’re dropped.</span></h2></div>
<div class="bento">{''.join(cells)}</div>
</section>"""
    # areas
    tiles = "".join(
        f'<a class="tile" href="explore.html?area={AREA_SLUG[a]}"><svg viewBox="0 0 24 24" aria-hidden="true">{icon}</svg>'
        f'<span style="font-size:18px;font-weight:600">{e(a)}</span><span class="small">{e(sub)}</span>'
        f'<span class="big">{meta["by_area"].get(a, 0):,}</span></a>'
        for a, sub, icon in AREAS)
    areas = f"""<section class="wide reveal" aria-labelledby="browse-h" style="padding-top:110px;display:flex;flex-direction:column;gap:28px">
<div class="sechead"><div style="display:flex;flex-direction:column;gap:14px"><span class="kicker">03 — Explore</span>
<h2 id="browse-h" class="h-xl">Pick a world.</h2></div>
<a class="btn btn-line" href="explore.html">Browse all {n_ideas:,} ideas →</a></div>
<div class="areas">{tiles}</div>
</section>"""
    # leaderboard
    gave = ""
    if companies and companies["top"]:
        top = companies["top"][:6]
        mx = max(c["let_go"] for c in top)
        rows = "".join(f'<div class="row"><span class="r">{n:02d}</span><span>{e(c["name"])}</span>'
                       f'<div class="t"><div style="width:{100 * c["let_go"] / mx:.1f}%"></div></div><span class="v">{c["let_go"]:,}</span></div>'
                       for n, c in enumerate(top, 1))
        gave = f"""<section class="wide reveal" style="padding-top:110px">
<div class="dark" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:36px;align-items:center;padding:48px">
<div style="display:flex;flex-direction:column;gap:16px"><span class="kicker">04 — Who let go</span>
<h2 class="h-xl" style="font-size:clamp(34px,4.4vw,56px)">Even giants walk away.</h2>
<p class="lede" style="font-size:17px">Patents each company dropped early, {companies['window'][0]}–{companies['window'][1]}.</p>
<a class="btn btn-dark" href="gave-up.html" style="align-self:flex-start">See all the companies →</a></div>
<div class="leader" role="img" aria-label="Companies that dropped the most patents">{rows}</div>
</div></section>"""
    steps = [
        ("Find patents that ended early", "Owners pay renewal fees at 3½, 7½ and 11½ years. Stop paying, and the patent ends, often long before its 20 years."),
        ("Read what held them back", "Inventors often wrote down their limits, like “the battery costs too much”. We quote them word for word."),
        ("Check what’s changed", "We compare those limits with public price and performance data, from then and now."),
    ]
    sl = "".join(f'<div><span class="sn">STEP {n:02d}</span><h3>{e(a)}</h3><p>{e(b)}</p></div>' for n, (a, b) in enumerate(steps, 1))
    body = f"""
<section class="hero">
<div class="wide hero-grid">
<div class="hero-copy">
<span class="eyebrow"><b aria-hidden="true"></b>Inventions that arrived too early</span>
<h1 class="hero-h">Great ideas that came <span class="ac">too early.</span> Some are ready now.</h1>
<p class="lede">{n_ideas:,} patented inventions whose own inventors said the parts cost too much, or the technology wasn’t there yet. We check what has changed since.</p>
<form class="search" role="search" action="explore.html" method="get">
<label for="home-q" class="sr">What would you like to build?</label>
<input id="home-q" name="q" type="search" placeholder="Search ideas, e.g. “battery” or “GPS”">
<button class="btn btn-dark" type="submit">Search</button>
</form>
</div>
<div class="float-stack">{floats}</div>
</div>
<div class="wide"><div class="statrow">{statrow}</div></div>
</section>
{picks_sec}
{bento}
{areas}
{gave}
<section class="wide reveal" aria-labelledby="how-h" style="padding-top:110px;display:flex;flex-direction:column;gap:32px">
<div class="sechead"><div style="display:flex;flex-direction:column;gap:14px"><span class="kicker">05 — How it works</span>
<h2 id="how-h" class="h-xl">Three steps, all in the open.</h2></div>
<a href="how.html#accuracy" style="font-size:16px">What we check, and what we don’t →</a></div>
<div class="step3">{sl}</div>
</section>
<section class="wide reveal" style="padding-top:110px">
<div class="cta">
<div><h2>Thinking of building one of these?</h2>
<p>An ended patent doesn’t always mean the idea is free to use. Related patents may still be active. Read the short guide first.</p></div>
<a class="btn" href="how.html#build">Before you build →</a>
</div>
</section>"""
    return layout(f"{cfg['site_name']} — Ideas that were too early", body, 0, cfg)


def explore(ideas: list[dict], meta: dict, cfg: dict) -> str:
    areas = "".join(f'<button type="button" class="chip" data-area="{AREA_SLUG[a]}">{e(a)}</button>' for a, _, _ in AREAS)
    readys = "".join(f'<button type="button" class="chip" data-ready="{k}">{e(v[0])}</button>' for k, v in READINESS.items())
    expl = "".join(f'<li><strong>{e(v[0])}:</strong> {e(v[1])}</li>' for v in READINESS.values())
    body = f"""
<section class="wide" style="padding-top:40px;display:flex;flex-direction:column;gap:22px">
<h1 class="serif title-h" style="margin:0;font-size:52px;line-height:1.08">Explore ideas</h1>
<form id="f" class="search" role="search" style="max-width:none">
<label for="q" class="sr">Search ideas</label>
<input id="q" type="search" placeholder="What would you like to build? Try “wearable” or “storage”" autocomplete="off">
</form>
<div style="display:flex;flex-direction:column;gap:10px">
<span style="font-size:15px;font-weight:600">Area</span>
<div class="chips"><button type="button" class="chip" data-area="">All areas</button>{areas}</div>
</div>
<div style="display:flex;flex-direction:column;gap:10px">
<span style="font-size:15px;font-weight:600">How ready is it?</span>
<div class="chips"><button type="button" class="chip" data-ready="">Any</button>{readys}</div>
<ul class="small" style="margin:4px 0 0;padding-left:18px">{expl}</ul>
</div>
<p id="count" aria-live="polite" style="margin:8px 0 0;font-size:15px;color:var(--mute)"></p>
<div id="list" class="grid"></div>
<button id="more" type="button" class="btn btn-line" style="align-self:center" hidden>Show more</button>
<noscript><p class="body">Search needs JavaScript. You can <a href="data/ideas.csv">download the full list</a> instead.</p></noscript>
</section>
<script src="assets/ideas.js"></script>
<script src="assets/explore.js?v={ASSET_V}"></script>"""
    return layout(f"Explore ideas — {cfg['site_name']}", body, 0, cfg, "explore")


def compare_visual(c: dict, reg) -> str:
    m = reg.curves[c["curve_id"]].meta
    b, l = c["baseline_value"], c["latest_value"]
    big = max(b, l)
    wb, wl = 100 * b / big, 100 * l / big
    label = f"{m['name']} went from about {money(b, m['unit'])} in {c['baseline_year']} to about {money(l, m['unit'])} in {c['latest_year']}."
    approx = " These figures are approximate." if m.get("approximate") else ""
    return f"""<div class="box" style="display:flex;flex-direction:column;gap:20px">
<h3 style="margin:0;font-size:18px;font-weight:600">{e(m['chart_title'])}</h3>
<div class="bars" role="img" aria-label="{e(label)}">
<div class="bar"><span class="y">{c['baseline_year']}</span><div class="t"><div style="width:{wb:.1f}%;background:var(--then)"></div></div><span class="v" style="color:var(--ink3)">{e(money(b, m['unit']))}</span></div>
<div class="bar"><span class="y">{c['latest_year']}</span><div class="t"><div style="width:{wl:.1f}%;background:var(--accent)"></div></div><span class="v" style="color:var(--accent)">{e(money(l, m['unit']))}</span></div>
</div>
<p class="small" style="margin:0">{e(m['unit'][0].upper() + m['unit'][1:])}, {e(m['basis'])}. {c['baseline_year']} is the year the patent was filed.{approx} Source: <a href="{e(m['url'])}">{e(m['source'].split(',')[0].split('(')[0].strip())}</a>.</p>
</div>"""


def idea_page(i: dict, related: list[dict], reg, meta: dict, cfg: dict, pick: dict | None = None) -> str:
    head = i["constraints"][0]
    others = i["constraints"][1:]
    if i["plain_title"]:
        intro = f"In {i['filed_year']} the inventors described {e(i['plain_title'][0].lower() + i['plain_title'][1:])}."
    else:
        intro = f"In {i['filed_year']} the inventors filed a patent called “{e(i['title'])}”."
    story = f"{intro} One thing stood in the way: {e(i['held_back'])}, and the patent itself says so:"
    changed_panel = (f'about <strong style="color:var(--glow)">{e(i["changed"].split("about ", 1)[1])}</strong>'
                     if "about " in i["changed"] else e(i["changed"]))
    changed_panel = (e(i["changed"].split("about ", 1)[0]) + changed_panel) if "about " in i["changed"] else changed_panel
    if head["checkable"]:
        visual = compare_visual(head, reg)
    else:
        visual = f'<div class="box"><p class="body" style="margin:0">We can’t measure this one yet: {e(head["why_not"])}.</p></div>'
    other_li = []
    for c in others[:4]:
        if c["checkable"]:
            m = reg.curves[c["curve_id"]].meta
            note = f"Since then, {m['change_phrase'].format(n=times(c['factor']))}." if c["factor"] >= 1.05 else "This has barely changed."
        else:
            note = "We can’t measure this one yet."
        other_li.append(f'<li>“{e(c["quote"])}” <span style="color:var(--mute)">{e(note)}</span></li>')
    other_html = (f'<div class="box" style="display:flex;flex-direction:column;gap:8px"><h3 style="margin:0;font-size:18px;font-weight:600">Other things the inventors mentioned</h3>'
                  f'<ul style="margin:0;padding-left:20px;display:flex;flex-direction:column;gap:10px;font-size:16px;line-height:1.55;color:var(--ink2)">{"".join(other_li)}</ul></div>') if other_li else ""
    base = cfg.get("base_url", "").rstrip("/")
    cite = f"{base}/idea/{i['patent']}.html" if base else f"idea/{i['patent']}.html"
    rel = "".join(card(r, "../") for r in related)
    rel_title = (f"More ideas held back by {reg.curves[head['curve_id']].meta['plain_thing']}" if head["checkable"]
                 else f"More ideas in {i['area'].lower()}")
    lede = (f'<p style="margin:0;font-size:21px;line-height:1.55;color:var(--ink3)">{e(i["one_line"])}</p>'
            if i.get("one_line_is_plain") or not i.get("abstract") else "")
    summary = (f'<section class="box" aria-labelledby="sum-h" style="display:flex;flex-direction:column;gap:10px">'
               f'<h2 id="sum-h" style="margin:0;font-size:16px;font-weight:600">What the patent describes</h2>'
               f'<p style="margin:0;font-size:17px;line-height:1.65;color:var(--ink2)">{e(i["abstract"])}</p>'
               f'<p class="small" style="margin:0">The patent’s own summary (its abstract), word for word.</p></section>'
               if i.get("abstract") else "")
    owned = f" · Owned by {e(i['owner'])}" if i.get("owner") else ""
    owner_dt = (f"<dt>Owner on record</dt><dd>{e(i.get('owner_full') or i['owner'])} (when the patent was granted)</dd>"
                if i.get("owner") else "")
    today = (f'<section class="box" style="background:var(--accent-soft);border-color:var(--accent-line);display:flex;flex-direction:column;gap:6px">'
             f'<h2 style="margin:0;font-size:16px;font-weight:600">They called it too early. Today:</h2>'
             f'<p style="margin:0;font-size:18px;line-height:1.55">{e(pick["today"])}</p>'
             f'<p class="small" style="margin:0">{e(PICK_NOTE)} <a href="../too-early.html">See all the picks</a></p></section>'
             if pick else "")
    desc = f"{i['readiness_label']}. Held back by: {i['held_back']}. Since then: {i['changed']}."
    body = f"""
<article>
<div class="wrap" style="padding-top:32px;display:flex;flex-direction:column;gap:20px">
<a href="../explore.html" style="font-size:15px">← All ideas</a>
<div style="display:flex;flex-wrap:wrap;gap:10px;align-items:center">
{pill(i['readiness'], ';font-size:14px;padding:6px 14px')}
<span style="font-size:15px;color:var(--mute)">{e(i['area'])} · First filed in {i['filed_year']}{owned} · <a href="https://patents.google.com/patent/US{e(i['patent'])}">Patent US {int(i['patent']):,}</a></span>
</div>
<h1 class="title-h serif" style="margin:0;font-size:54px;line-height:1.08">{e(i['display_title'])}</h1>
{lede}
{today}
{summary}
</div>
<div class="wrap" style="padding-top:36px">
<div class="dark" style="display:flex;flex-direction:column;gap:24px">
<p style="margin:0;font-size:15px;color:var(--mute)">The short version</p>
<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:24px">
<div style="display:flex;flex-direction:column;gap:8px"><span style="font-size:15px;color:var(--mute)">What held it back</span><span style="font-size:20px;line-height:1.4">{e(i['held_back'][0].upper() + i['held_back'][1:])}.</span></div>
<div style="display:flex;flex-direction:column;gap:8px"><span style="font-size:15px;color:var(--mute)">What’s changed</span><span style="font-size:20px;line-height:1.4">{changed_panel[0].upper() + changed_panel[1:]}.</span></div>
<div style="display:flex;flex-direction:column;gap:8px"><span style="font-size:15px;color:var(--mute)">Patent status</span><span style="font-size:20px;line-height:1.4">{e(i['patent_status'])}</span></div>
</div>
</div>
</div>
<div class="wrap" style="padding-top:56px;display:flex;flex-direction:column;gap:56px">
<section style="display:flex;flex-direction:column;gap:16px">
<h2 class="sec">Why it stalled</h2>
<p class="body">{story}</p>
<blockquote class="box" style="margin:0;border-left:3px solid var(--accent);display:flex;flex-direction:column;gap:10px">
<p class="serif" style="margin:0;font-size:24px;line-height:1.4;font-weight:600;letter-spacing:-0.015em">“{e(head['quote'])}”</p>
<footer class="small">From the original patent, word for word</footer>
</blockquote>
<p class="small" style="margin:0;font-size:15px">This is what the inventors wrote, not proof of why the patent ended. Most patents end for business reasons. A computer picked this sentence and no person has checked it, so read it with that in mind.</p>
</section>
<section style="display:flex;flex-direction:column;gap:18px">
<h2 class="sec">What’s changed since</h2>
{visual}
{other_html}
</section>
<section id="build" style="display:flex;flex-direction:column;gap:18px">
<h2 class="sec">Thinking of building it?</h2>
<p class="body">The original patent has ended. That’s a good start, but it doesn’t automatically mean you’re free to build it. Three things to check first:</p>
{checklist()}
<div style="display:flex;flex-wrap:wrap;gap:12px">
<a class="btn btn-dark" href="../how.html#build">Read the full guide</a>
<a class="btn btn-line" href="https://patents.google.com/patent/US{e(i['patent'])}">Read the original patent</a>
</div>
</section>
<section style="display:flex;flex-direction:column;gap:4px;border-top:1px solid var(--line);padding-top:16px">
<details>
<summary>The fine print: patent details and how we checked</summary>
<div style="display:flex;flex-direction:column;gap:14px;padding:8px 0 16px;font-size:15px;line-height:1.6;color:var(--ink2)">
<dl class="facts">
<dt>Patent</dt><dd><a href="https://patents.google.com/patent/US{e(i['patent'])}">US {int(i['patent']):,}</a> (opens Google Patents)</dd>
<dt>Official title</dt><dd>{e(i['title'])}</dd>
{owner_dt}<dt>Filed / granted</dt><dd>{e(i['filed'])} / {e(i['granted'])}</dd>
<dt>Ended</dt><dd>{e(i['lapsed'])}, renewal fee not paid. Status as of the {e(meta['built'])} data build.</dd>
</dl>
<p style="margin:0">The quote is copied word for word from the patent text. A small AI model running on our own computer picked it as a limit; no person reviewed it. The then-and-now numbers come from public data. <a href="../how.html#accuracy">What we check</a></p>
<p style="margin:0">Link to cite: <code>{e(cite)}</code> (data version {e(meta['dataset_version'])})</p>
<p style="margin:0"><a href="../record/{e(i['patent'])}.html">See the full technical record</a></p>
</div>
</details>
<p style="margin:0;font-size:15px">Spotted a mistake? <a href="../how.html#suggest">Tell us</a></p>
</section>
</div>
<section class="wide" style="padding-top:72px;display:flex;flex-direction:column;gap:18px">
<h2 class="sec">{e(rel_title)}</h2>
<div class="grid">{rel}<a class="card" href="../explore.html" style="justify-content:center;border-style:dashed;align-items:center"><span style="font-size:16px;font-weight:600">Browse all ideas →</span></a></div>
</section>
</article>"""
    return layout(f"{i['display_title']} — {cfg['site_name']}", body, 1, cfg, desc=desc)


def record_page(i: dict, reg, meta: dict, cfg: dict) -> str:
    rows = []
    for n, c in enumerate(i["constraints"], 1):
        if c["checkable"]:
            m = reg.curves[c["curve_id"]].meta
            vals = (f"{e(money(c['baseline_value'], m['unit']))} ({c['baseline_year']}) → {e(money(c['latest_value'], m['unit']))} ({c['latest_year']}); "
                    f"{c['factor']:.2f}× in the good direction; cleared: {'yes' if c['cleared'] else 'no'}")
            cid = f"<code>{e(c['curve_id'])}</code>"
        else:
            vals, cid = e(c["why_not"]), "not checkable"
        rows.append(f"<tr><td>{n}</td><td>{e(c['type'])}</td><td>“{e(c['quote'])}”</td><td>{cid}</td><td>{vals}</td></tr>")
    body = f"""
<div class="wide" style="padding-top:32px;display:flex;flex-direction:column;gap:24px">
<a href="../idea/{e(i['patent'])}.html" style="font-size:15px">← Back to the idea page</a>
<h1 class="serif" style="margin:0;font-size:40px;line-height:1.1">Technical record: US {int(i['patent']):,}</h1>
<dl class="facts box">
<dt>Official title</dt><dd>{e(i['title'])}</dd>
<dt>Primary CPC class</dt><dd>{e(i['cpc_primary'])} ({e(i['area'])})</dd>
<dt>Filed</dt><dd>{e(i['filed'])}</dd><dt>Granted</dt><dd>{e(i['granted'])}</dd>
<dt>Lapsed</dt><dd>{e(i['lapsed'])} (maintenance fee not paid; USPTO event EXP.)</dd>
<dt>Entry status</dt><dd>{e(i['status'])}</dd>
<dt>Readiness</dt><dd>{e(i['readiness_label'])} (headline factor {f"{i['factor']:.2f}×" if i['factor'] else 'n/a'}; ready at ≥ {reg.ready_now:g}×, getting closer at ≥ {reg.getting_closer:g}×)</dd>
<dt>Plain title</dt><dd>{e(i['plain_title'] or '(none; official title shown)')}</dd>
</dl>
<h2 class="sec" style="font-size:28px">Stated limits</h2>
<div class="scroll box" style="padding:8px"><table class="tech"><thead><tr><th>#</th><th>Type</th><th>Quote</th><th>Curve</th><th>Comparison</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<h2 class="sec" style="font-size:28px">Provenance</h2>
<dl class="facts box">
<dt>Dataset version</dt><dd>{e(meta['dataset_version'])}, built {e(meta['built'])}</dd>
<dt>Sentence filter</dt><dd>{e(meta['model'])} via Ollama, digest <code>{e(meta['model_digest'][:12])}</code>, prompt {e(meta['prompt_versions']['judge'])}</dd>
<dt>Plain title</dt><dd>same model, prompt {e(meta['prompt_versions']['plain'])}</dd>
<dt>Curve registry</dt><dd>version {e(meta['registry_version'])}</dd>
<dt>Baseline year</dt><dd>filing year ({i['filed_year']})</dd>
</dl>
<p class="small">Download everything: <a href="../data/ideas.json">ideas.json</a> · <a href="../data/constraints.csv">constraints.csv</a> · <a href="../research.html">methodology</a></p>
</div>"""
    return layout(f"Technical record US {i['patent']} — {cfg['site_name']}", body, 1, cfg)


def how(meta: dict, cfg: dict) -> str:
    contact = cfg.get("contact_url", "")
    suggest = (f'<p class="body">Know an invention that came too early, or found a mistake? <a href="{e(contact)}">Tell us here</a>. '
               'For a mistake, include the patent number from the page.</p>' if contact else
               '<p class="body">Know an invention that came too early, or found a mistake on a page? We’re setting up a way to send these. '
               'Until then, every page lists its patent number and sources so you can check it yourself.</p>')
    body = f"""
<div class="wrap" style="padding-top:40px;display:flex;flex-direction:column;gap:56px">
<section style="display:flex;flex-direction:column;gap:16px">
<h1 class="serif title-h" style="margin:0;font-size:52px;line-height:1.08">How it works</h1>
<h2 class="sec">How a patent ends</h2>
<p class="body">A US patent lasts about 20 years, but only if the owner keeps paying renewal fees, due about 3½, 7½ and 11½ years after it’s granted. If the owner stops paying, the patent ends early and anyone can use what it describes. Every idea on this site ended that way.</p>
</section>
<section style="display:flex;flex-direction:column;gap:16px">
<h2 class="sec">What we do</h2>
<ol class="steps">
<li><span class="n">1</span><span><strong>Find patents that ended early.</strong> We start from the US Patent Office’s list of renewal fees, and keep patents in batteries and solar, health devices, computers, and wireless and location tech, granted 1990 or later.</span></li>
<li><span class="n">2</span><span><strong>Find what held them back.</strong> We search each patent’s text for sentences where the inventors say something cost too much, used too much power, or needed more computing, memory, speed or space than existed. A small AI model running on our own computer decides which of those sentences describe a real limit.</span></li>
<li><span class="n">3</span><span><strong>Check what’s changed.</strong> We match each limit to a public price or performance trend, such as battery cost or computer memory cost, and compare the year the patent was filed with the latest figure.</span></li>
</ol>
</section>
<section id="accuracy" style="display:flex;flex-direction:column;gap:16px">
<h2 class="sec">What we check, and what we don’t</h2>
<ul class="body" style="padding-left:22px;display:flex;flex-direction:column;gap:8px">
<li><strong>Every quote is real.</strong> Quotes are copied word for word from the patent text.</li>
<li><strong>Numbers come from public data,</strong> with the source named under each chart.</li>
<li><strong>No person reviewed each idea.</strong> The sentence was picked by a computer. Some picks will be weak or wrong, so read the quote and judge for yourself.</li>
<li><strong>“Ready now” means one trend moved a lot</strong> (10 times or more), not that the product would work or sell.</li>
</ul>
<h3 style="margin:0;font-size:20px">What we don’t tell you</h3>
<ul class="body" style="padding-left:22px;display:flex;flex-direction:column;gap:8px">
<li>Whether the idea would succeed as a business.</li>
<li>The real reason the patent ended. Most end for business reasons, not technical ones.</li>
<li>Whether you’re legally free to build it.</li>
</ul>
</section>
<section id="build" style="display:flex;flex-direction:column;gap:16px">
<h2 class="sec">Before you build</h2>
<p class="body">An ended patent is a good start, but it doesn’t automatically mean you’re free to build the idea.</p>
{checklist()}
<p class="body">You can search for related patents for free on <a href="https://patents.google.com/">Google Patents</a> and the <a href="https://ppubs.uspto.gov/pubwebapp/">USPTO patent search</a>. This site is not legal advice.</p>
</section>
<section id="suggest" style="display:flex;flex-direction:column;gap:16px">
<h2 class="sec">Suggest an idea or report a mistake</h2>
{suggest}
</section>
<section id="research" style="display:flex;flex-direction:column;gap:16px">
<h2 class="sec">For researchers</h2>
<p class="body">The full method, the data sources, the trend data and the complete dataset are on the <a href="research.html">methodology and data page</a>. Every idea also has a technical record linked from its fine print.</p>
</section>
</div>"""
    return layout(f"How it works — {cfg['site_name']}", body, 0, cfg, "how")


def curve_chart(c, used: int) -> str:
    """Small log-scale line chart of one curve, as inline SVG."""
    w, h, pl, pr, pt, pb = 640, 260, 70, 16, 16, 34
    ys = sorted(c.points)
    vals = [c.points[y] for y in ys]
    lo, hi = math.floor(math.log10(min(vals))), math.ceil(math.log10(max(vals)))
    hi = max(hi, lo + 1)
    x0, x1 = ys[0], ys[-1]
    X = lambda y: pl + (w - pl - pr) * (y - x0) / max(1, x1 - x0)  # noqa: E731
    Y = lambda v: pt + (h - pt - pb) * (hi - math.log10(v)) / (hi - lo)  # noqa: E731
    path = " ".join(f"{'M' if k == 0 else 'L'}{X(y):.1f},{Y(v):.1f}" for k, (y, v) in enumerate(zip(ys, vals)))
    step = max(1, (hi - lo) // 5 or 1)
    grid = "".join(
        f'<line x1="{pl}" x2="{w - pr}" y1="{Y(10 ** p):.1f}" y2="{Y(10 ** p):.1f}" stroke="#E7E2D8"/>'
        f'<text x="{pl - 8}" y="{Y(10 ** p) + 4:.1f}" text-anchor="end" font-size="12" fill="#676B74">{e(money(10 ** p, c.meta["unit"]))}</text>'
        for p in range(lo, hi + 1, step))
    ticks = "".join(f'<text x="{X(y):.1f}" y="{h - 10}" text-anchor="middle" font-size="12" fill="#676B74">{y}</text>'
                    for y in range(x0 - x0 % 5 + 5 if x0 % 5 else x0, x1 + 1, 5) if x0 <= y <= x1)
    dots = "".join(f'<circle cx="{X(y):.1f}" cy="{Y(v):.1f}" r="2.5" fill="#C9B98F"/>' for y, v in zip(ys, vals))
    m = c.meta
    first, last = c.points[x0], c.points[x1]
    label = f"{m['name']}: {money(first, m['unit'])} in {x0}, {money(last, m['unit'])} in {x1}, log scale."
    return f"""<figure class="box" style="margin:0;display:flex;flex-direction:column;gap:12px">
<figcaption style="display:flex;flex-direction:column;gap:4px"><strong style="font-size:18px">{e(m['name'])}</strong>
<span class="small">{e(m['unit'])}, {e(m['basis'])}. Log scale. Used by {used:,} ideas. Curve <code>{e(c.id)}</code>.{' Approximate.' if m.get('approximate') else ''}</span></figcaption>
<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{e(label)}" style="max-width:{w}px">{grid}{ticks}<path d="{path}" fill="none" stroke="#1B2B4B" stroke-width="2"/>{dots}</svg>
<p class="small" style="margin:0">Source: {e(m['source'])} <a href="{e(m['url'])}">Link</a>. Read {e(m['retrieved'])}.</p>
</figure>"""


def research(ideas: list[dict], meta: dict, reg, cfg: dict) -> str:
    used: dict[str, int] = {}
    for i in ideas:
        for c in i["constraints"]:
            if c["curve_id"]:
                used[c["curve_id"]] = used.get(c["curve_id"], 0) + 1
    charts = "".join(curve_chart(c, used.get(cid, 0)) for cid, c in reg.curves.items())
    by_r = meta["by_readiness"]
    srcs = "".join(f"<li><code>{e(s.get('source'))}</code>: sha256 <code>{e(str(s.get('sha256'))[:16])}…</code>, {int(s.get('lines', 0)):,} lines</li>"
                   for s in meta.get("sources", []))
    years = ", ".join(str(y) for y in meta["grant_years_read"])
    body = f"""
<div class="wrap" style="padding-top:40px;display:flex;flex-direction:column;gap:48px">
<section style="display:flex;flex-direction:column;gap:16px">
<h1 class="serif title-h" style="margin:0;font-size:48px;line-height:1.08">Methodology and data</h1>
<p class="body">Dataset version {e(meta['dataset_version'])}, built {e(meta['built'])}. {meta['ideas']:,} ideas: {by_r['ready']:,} ready now, {by_r['closer']:,} getting closer, {by_r['unknown']:,} too early to tell.</p>
<p class="body">Download: <a href="data/ideas.json">ideas.json</a> (canonical, full records) · <a href="data/ideas.csv">ideas.csv</a> (one row per idea) · <a href="data/constraints.csv">constraints.csv</a> (one row per stated limit) · <a href="data/curves.json">curves.json</a> (trend data) · <a href="data/meta.json">meta.json</a></p>
</section>
<section style="display:flex;flex-direction:column;gap:14px">
<h2 class="sec">Pipeline</h2>
<ol class="body" style="padding-left:22px;display:flex;flex-direction:column;gap:10px">
<li><strong>Lapsed patents.</strong> USPTO maintenance fee events; a patent counts as lapsed when its latest status event is an expiry for non-payment (<code>EXP.</code>) and it was not reinstated (<code>EXPX</code>, <code>PMFG</code>). Utility patents granted 1990 or later.</li>
<li><strong>Scope.</strong> PatentsView CPC table; in scope if any CPC code is in H01M, H02S, H02J, A61B, G06F, H04W or G01S. Primary class is the first inventive code.</li>
<li><strong>Keyword pre-screen.</strong> PatentsView full description text, grant years read so far: {e(years)}. Regex patterns flag sentences about cost, energy, compute, storage, size and connectivity limits.</li>
<li><strong>Sentence filter.</strong> Each flagged sentence (up to 8 per patent) is judged by {e(meta['model'])} running locally via Ollama (digest <code>{e(meta['model_digest'][:12])}</code>, prompt <code>{e(meta['prompt_versions']['judge'])}</code>, temperature 0). A patent is published if any sentence is judged a real limit. There is no human review and no second pass; in a 40-patent pilot about a third of this filter’s “yes” answers met our strict definition of a limit that held a product back.</li>
<li><strong>Curve matching.</strong> Keyword rules match each limit to one curve below, or mark it not checkable.</li>
<li><strong>Comparison.</strong> Value in the filing year (log-scale interpolation between data years, never extrapolated) against the latest value. Factor = improvement in the curve’s good direction.</li>
<li><strong>Readiness.</strong> Headline factor ≥ {reg.ready_now:g}×: Ready now. ≥ {reg.getting_closer:g}×: Getting closer. Otherwise, or not checkable: Too early to tell.</li>
<li><strong>Plain titles.</strong> Written by the same local model from the official title and abstract (prompt <code>{e(meta['prompt_versions']['plain'])}</code>); the official title is always in the fine print.</li>
</ol>
</section>
<section style="display:flex;flex-direction:column;gap:14px">
<h2 class="sec">Known limits</h2>
<ul class="body" style="padding-left:22px;display:flex;flex-direction:column;gap:8px">
<li>Only patents granted in {e(years)} have been read so far.</li>
<li>The sentence filter is generous: many entries quote a real complaint that is weaker than a true barrier.</li>
<li>Curves marked approximate were entered by hand from the cited publications.</li>
<li>Patent status reflects the source snapshot; a patent may have been reinstated since.</li>
</ul>
</section>
<section style="display:flex;flex-direction:column;gap:14px">
<h2 class="sec">Source snapshot</h2>
<ul class="body" style="padding-left:22px">{srcs or '<li>Recorded in the build manifest.</li>'}</ul>
<p class="small" style="margin:0">Sources: USPTO maintenance fee events (public domain, US government work); PatentsView data (CC BY 4.0); Our World in Data charts (CC BY 4.0).</p>
</section>
<section style="display:flex;flex-direction:column;gap:18px">
<h2 class="sec">Trend curves</h2>
{charts}
</section>
</div>"""
    return layout(f"Methodology and data — {cfg['site_name']}", body, 0, cfg)


def too_early(picks: list[tuple[dict, dict]], meta: dict, cfg: dict) -> str:
    rows = []
    for i, p in picks:
        h = i["constraints"][0]
        rows.append(f"""<article class="story">
<div class="then"><span class="lab">Then · {i['filed_year']}</span>
<h2><a href="idea/{e(i['patent'])}.html" style="color:inherit">{e(p['headline'])}</a></h2>
<p class="small" style="margin:0">{e(i['display_title'])}. <a href="https://patents.google.com/patent/US{e(i['patent'])}">Patent US {int(i['patent']):,}</a></p>
<span style="font-size:15px;font-weight:600">What the inventors wrote</span>
<blockquote>“{e(clean_quote(h['quote']))}”</blockquote>
</div>
<div class="now"><span class="lab">Now</span>
<p style="margin:0;font-size:20px;line-height:1.45">{e(p['today'])}</p>
<p style="margin:0;font-size:16px;line-height:1.55;color:var(--ink3)"><strong>What held it back:</strong> {e(i['held_back'])}. <strong>Since then:</strong> {e(i['changed'])}.</p>
<a href="idea/{e(i['patent'])}.html" style="margin-top:auto;font-size:15px">Read the full story →</a>
</div>
</article>""")
    body = f"""
<section class="wrap" style="padding-top:48px;display:flex;flex-direction:column;gap:18px">
<h1 class="serif title-h" style="margin:0;font-size:58px;line-height:1.05">They called it too early</h1>
<p style="margin:0;font-size:20px;line-height:1.55;color:var(--ink3)">These inventors had the right idea. Their own patents say what stopped them: chips were too slow, memory too dear, networks too thin. Years later, the same kind of thing is in your pocket.</p>
<p class="small" style="margin:0">{e(PICK_NOTE)} Quotes are word for word from each patent; we only removed drawing reference numbers.</p>
</section>
<section class="wide" style="padding-top:36px;display:flex;flex-direction:column;gap:20px">{''.join(rows)}</section>
<section class="wrap" style="padding-top:48px;display:flex;flex-wrap:wrap;gap:12px 24px;align-items:center">
<a class="btn btn-dark" href="explore.html?ready=ready">Find ideas that may be ready now</a>
<a href="explore.html">Or browse all {meta['ideas']:,} ideas</a>
</section>"""
    return layout(f"They called it too early — {cfg['site_name']}", body, 0, cfg, "early",
                  f"{len(picks)} patented ideas that came years too early, and what exists today.")


def pct(a: int, b: int) -> str:
    return f"{100 * a / b:.0f}%" if b else "–"


def gave_up(co: dict, ideas: list[dict], meta: dict, cfg: dict) -> str:
    y0, y1 = co["window"]
    kinds = co["by_owner_kind"]
    people = {"patents": kinds.get("inventors", {}).get("patents", 0) + kinds.get("person", {}).get("patents", 0),
              "let_go": kinds.get("inventors", {}).get("let_go", 0) + kinds.get("person", {}).get("let_go", 0)}
    groups = [("Companies", kinds.get("company")), ("Individual inventors", people), ("Governments", kinds.get("government"))]
    groups = [(n, g) for n, g in groups if g and g["patents"]]
    hbars = "".join(f'<div class="hbar"><span>{e(n)}</span><div class="t"><div style="width:{100 * g["let_go"] / g["patents"]:.1f}%"></div></div>'
                    f'<span class="v">{pct(g["let_go"], g["patents"])}</span></div>' for n, g in groups)
    st = co["stages"]
    st_total = sum(st.values()) or 1
    stage_bars = "".join(f'<div class="hbar"><span>At the {e(k)} fee</span><div class="t"><div style="width:{100 * v / st_total:.1f}%"></div></div>'
                         f'<span class="v">{pct(v, st_total)}</span></div>' for k, v in st.items())
    top = co["top"]
    by_owner: dict[str, list] = {}
    for i in ideas:
        if i.get("owner_kind") == "company":
            by_owner.setdefault(i["owner"], []).append(i)
    def co_name(c: dict) -> str:
        n = len(by_owner.get(c["name"], []))
        return (f'<a href="explore.html?q={e(c["name"].lower())}">{e(c["name"])}</a> <span class="small">({n} on this site)</span>'
                if n else e(c["name"]))
    rows = "".join(f'<tr><td>{n}</td><td>{co_name(c)}</td>'
                   f'<td class="n">{c["patents"]:,}</td><td class="n">{c["let_go"]:,}</td><td class="n">{pct(c["let_go"], c["patents"])}</td></tr>'
                   for n, c in enumerate(top[:25], 1))
    big = sorted([c for c in top if c["patents"] >= 5000], key=lambda c: -c["share"])[:10]
    big_bars = "".join(f'<div class="hbar"><span>{e(c["name"])}</span><div class="t"><div style="width:{100 * c["share"]:.1f}%"></div></div>'
                       f'<span class="v">{pct(c["let_go"], c["patents"])}</span></div>' for c in big)
    owners = sorted(by_owner.items(), key=lambda kv: (-len(kv[1]), kv[0]))[:12]
    blocks = "".join(
        f'<div style="display:flex;flex-direction:column;gap:14px"><div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:8px">'
        f'<h3 class="serif" style="margin:0;font-size:28px;font-weight:400">{e(name)}</h3>'
        f'<a href="explore.html?q={e(name.lower())}" style="font-size:15px">{len(items)} idea{"s" if len(items) != 1 else ""} on this site</a></div>'
        f'<div class="grid">{"".join(card(x) for x in sorted(items, key=lambda x: (["ready", "closer", "unknown"].index(x["readiness"]), not x["plain_title"]))[:3])}</div></div>'
        for name, items in owners)
    co_ideas = sum(len(v) for v in by_owner.values())
    big_sec = f"""<section class="wrap" style="padding-top:40px;display:flex;flex-direction:column;gap:16px">
<h2 class="sec">Big companies most likely to let go</h2>
<p class="body">Among companies with at least 5,000 patents in those years.</p>
<div class="box" style="display:flex;flex-direction:column;gap:14px">{big_bars}</div>
</section>""" if big else ""
    body = f"""
<section class="wrap" style="padding-top:48px;display:flex;flex-direction:column;gap:18px">
<h1 class="serif title-h" style="margin:0;font-size:58px;line-height:1.05">Patents big companies gave up</h1>
<p style="margin:0;font-size:20px;line-height:1.55;color:var(--ink3)">Between {y0} and {y1} the US granted about {co['patents']:,} patents. {co['let_go']:,} of them ({pct(co['let_go'], co['patents'])}) ended early, because the owner stopped paying the renewal fees. Even the biggest companies let thousands go.</p>
</section>
<section class="wrap" style="padding-top:40px;display:flex;flex-direction:column;gap:16px">
<h2 class="sec">Who gives up more often?</h2>
<p class="body">Share of each group’s patents that ended early.</p>
<div class="box" style="display:flex;flex-direction:column;gap:14px">{hbars}</div>
</section>
<section class="wrap" style="padding-top:40px;display:flex;flex-direction:column;gap:16px">
<h2 class="sec">When do they give up?</h2>
<p class="body">Owners pay to keep a patent at 3½, 7½ and 11½ years. Here’s where the {co['let_go']:,} patents were dropped.</p>
<div class="box" style="display:flex;flex-direction:column;gap:14px">{stage_bars}</div>
</section>
<section class="wrap" style="padding-top:40px;display:flex;flex-direction:column;gap:16px">
<h2 class="sec">The companies that let the most go</h2>
<p class="body">Patents granted {y0}–{y1}, by the company named on the patent when it was granted.</p>
<div class="box scroll" style="padding:8px 12px"><table class="co">
<thead><tr><th>#</th><th>Company</th><th class="n">Patents</th><th class="n">Let go</th><th class="n">Share</th></tr></thead>
<tbody>{rows}</tbody></table></div>
</section>
{big_sec}
<section class="wide" style="padding-top:56px;display:flex;flex-direction:column;gap:28px">
<div style="display:flex;flex-direction:column;gap:8px;max-width:760px">
<h2 class="sec">Ideas on this site that companies let go</h2>
<p class="body">{co_ideas:,} of our {len(ideas):,} ideas were owned by a company. These are the companies with the most.</p>
</div>
{blocks}
</section>
<section class="wrap" style="padding-top:48px">
<p class="small" style="margin:0">Owners come from PatentsView’s cleaned-up assignee table (first-listed owner at grant). A patent with no owner listed belongs to its inventors. PatentsView groups each company’s spellings and labels the group with the company’s current name; we then shorten names (“Corporation”, “Inc.” removed) and use the everyday name for a few big brands, merging their divisions (for example, all Samsung groups show as Samsung). Ownership can change after grant; this shows who owned each patent when it was granted.</p>
</section>"""
    return layout(f"Patents big companies gave up — {cfg['site_name']}", body, 0, cfg, "gaveup",
                  f"{co['let_go']:,} US patents granted {y0}–{y1} ended early. See which companies let the most go.")


def related_for(i: dict, by_curve: dict, by_area: dict, n: int = 2) -> list[dict]:
    cid = i["constraints"][0]["curve_id"]
    pool = by_curve.get(cid) if cid else None
    pool = [x for x in (pool or by_area[i["area"]]) if x["patent"] != i["patent"]]
    pool.sort(key=lambda x: (["ready", "closer", "unknown"].index(x["readiness"]), not x["plain_title"],
                             abs(x["filed_year"] - i["filed_year"]), x["patent"]))
    return pool[:n]


def build_site(dataset: Path, out: Path) -> int:
    cfg = _site_cfg()
    data = json.loads((dataset / "ideas.json").read_text())
    meta, ideas = data["meta"], [i for i in data["ideas"] if i["status"] == "published"]
    reg = load_registry(dataset / "curves.json")
    if out.exists():
        shutil.rmtree(out)
    (out / "idea").mkdir(parents=True)
    (out / "record").mkdir()
    (out / "assets").mkdir()
    (out / "data").mkdir()
    for f in ("ideas.json", "ideas.csv", "constraints.csv", "curves.json", "meta.json", "companies.json"):
        if (dataset / f).exists():
            shutil.copy(dataset / f, out / "data" / f)
    companies = json.loads((dataset / "companies.json").read_text()) if (dataset / "companies.json").exists() else None
    cfg = {**cfg, "has_companies": bool(companies)}
    (out / "assets" / "style.css").write_text(CSS.strip() + "\n")
    (out / "assets" / "explore.js").write_text(EXPLORE_JS.strip() + "\n")
    (out / "assets" / "site.js").write_text(SITE_JS.strip() + "\n")
    index = [{"p": i["patent"], "t": i["display_title"], "a": i["area"], "s": AREA_SLUG[i["area"]], "r": i["readiness"],
              "h": i["held_back"], "c": i["changed"], "y": i["filed_year"],
              "k": " ".join([i["display_title"], i["title"], i["one_line"], i["held_back"], i["area"], i["patent"],
                            i.get("abstract", ""), i.get("owner", "")]).lower()}
             for i in ideas]
    (out / "assets" / "ideas.js").write_text("window.IDEAS=" + json.dumps(index, separators=(",", ":")).replace("<", "\\u003c") + ";\n")

    by_curve: dict[str, list] = {}
    by_area: dict[str, list] = {}
    for i in ideas:
        by_area.setdefault(i["area"], []).append(i)
        if i["constraints"][0]["curve_id"]:
            by_curve.setdefault(i["constraints"][0]["curve_id"], []).append(i)

    picks = load_picks(ideas)
    picked = {i["patent"]: p for i, p in picks}
    pages = {"index.html": home(ideas, meta, cfg, picks, companies), "too-early.html": too_early(picks, meta, cfg),
             "explore.html": explore(ideas, meta, cfg),
             **({"gave-up.html": gave_up(companies, ideas, meta, cfg)} if companies else {}),
             "how.html": how(meta, cfg), "research.html": research(ideas, meta, reg, cfg)}
    for i in ideas:
        pages[f"idea/{i['patent']}.html"] = idea_page(i, related_for(i, by_curve, by_area), reg, meta, cfg, picked.get(i["patent"]))
        pages[f"record/{i['patent']}.html"] = record_page(i, reg, meta, cfg)
    for p, html in pages.items():
        (out / p).write_text(html)
    return len(pages)
