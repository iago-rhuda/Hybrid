"""Export an ultra-lightweight, zero-dependency standalone HTML file for email sharing.

Output: docs/exports/edgewatch_instances_lite.html (~45-70 KB, 100% offline, no CDN scripts).
Includes interactive pan/zoom, hover highlight, clickable inspector, Schema & Real Instances
(All Linked 3 Projects, ToICar, PRETIV, TAURUS) in EdgeWatch style.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

import kuzu

from src.config import DB_DIR, ROOT_DIR
from src.graph.official_exporter import (
    OFFICIAL_SCHEMA,
    build_all_projects_instances,
    build_project_instances_layout,
)

DEFAULT_LITE_HTML_PATH = ROOT_DIR / "docs" / "exports" / "edgewatch_instances_lite.html"
DEFAULT_TOICAR_LITE_HTML_PATH = ROOT_DIR / "docs" / "exports" / "edgewatch_toicar_lite.html"

CLASS_DESC_EN: dict[str, str] = {
    "ResearchProduct": "Abstract superclass of scientific outputs (HAL Open Science base model).",
    "Data": "Scientific datasets (HAL docType_s = DATA).",
    "Software": "Research software and source code (HAL docType_s = SOFTWARE + SWHID).",
    "Publication": "Base class for scientific publications (authoritative base: HAL Open Science).",
    "Patent": "Subclass of Publication representing patents (HAL docType_s = PATENT + scanR).",
    "Journal": "Scientific journal (container of JournalArticle).",
    "JournalArticle": "Subclass of Publication (HAL docType_s = ART), linked to Journal via publishedIn.",
    "Conference": "Scientific conference event (container of ConferencePaper).",
    "ConferencePaper": "Subclass of Publication (HAL docType_s = COMM), linked to Conference via presentedAt.",
    "Book": "Book or edited collection (container of BookChapter).",
    "BookChapter": "Subclass of Publication (HAL docType_s = COUV), linked to Book via partOf.",
    "Company": "Subclass of Organization representing private companies (ROR types contains 'company').",
    "University": "Subclass of Organization representing higher education institutions (ROR types contains 'education').",
    "Laboratory": "Subclass of Organization representing research laboratories (ROR types contains 'facility'), linked to University via associatedWith.",
    "FundingAgency": "Subclass of Organization representing research funding agencies (ROR types contains 'funder').",
    "CallForProject": "Funding call / award record (OpenAlex Award + HAL ANR reference).",
    "Organization": "Superclass of institutions (sole authoritative source: ROR API v2).",
    "Project": "Funded research project (OpenAIRE search/projects + HAL anrProjectReference_s).",
    "Domain": "Official HAL Open Science scientific domain hierarchy (domain_s: level 0 <- level 1 <- level 2).",
    "PersonAffiliation": "Temporal contextual node connecting Person, Publication, and Organization with project role (leader | member).",
    "Person": "Researcher / author identified in HAL Open Science and verified via ORCID Public API v3.0.",
}

_PT_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("Todos Linkados (3 Proj.)", "All Linked (3 Proj.)"),
    ("Todas as Instâncias Reais", "All Real Instances"),
    ("afiliações (pub × org)", "affiliations (pub x org)"),
    ("registros", "records"),
    ("Nível HAL (0 / 1)", "HAL Level (0 / 1)"),
    ("Referencial HAL (fr / en)", "HAL Domain Taxonomy (fr / en)"),
    ("Referencial HAL", "HAL Domain Taxonomy"),
    ("Taxonomia HAL Open Science", "HAL Open Science Taxonomy"),
    ("Prefixo de domain_s (0.*, 1.*)", "Prefix of domain_s (0.*, 1.*)"),
    ("Índice em authFullName_s[]", "Index in authFullName_s[]"),
)


def _en_str(text: Any) -> str:
    s = str(text or "")
    for pt, en in _PT_REPLACEMENTS:
        s = s.replace(pt, en)
    m = re.match(r"^Instância real de (.+?) no KuzuDB\.$", s)
    if m:
        return f"Real {m.group(1)} instance from KuzuDB."
    m2 = re.match(r"^Agrupamento visual das (\d+) instâncias de Person-Affiliation de (.+?) no projeto (.+?)\.$", s)
    if m2:
        return f"Grouped view of {m2.group(1)} Person-Affiliation records for {m2.group(2)} in project {m2.group(3)}."
    return s


def _translate_diagram_to_en(diagram: dict[str, Any]) -> dict[str, Any]:
    d = copy.deepcopy(diagram)
    if "acronym" in d:
        d["acronym"] = _en_str(d["acronym"])
    if "title" in d:
        d["title"] = _en_str(d["title"])
    for n in d.get("nodes") or []:
        nid = str(n.get("id") or "")
        if nid in CLASS_DESC_EN:
            n["desc"] = CLASS_DESC_EN[nid]
        elif "desc" in n:
            n["desc"] = _en_str(n["desc"])
        if "label" in n:
            n["label"] = _en_str(n["label"])
        for a in n.get("attrs") or []:
            a["v"] = _en_str(a.get("v"))
            a["api"] = _en_str(a.get("api"))
    return d

_LITE_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>EdgeWatch — Real Instances (Interactive)</title>
<style>
:root{
  --bg:#08090a;--panel:#0f1012;--elev:#16171a;--hover:#1d1e22;
  --border:rgba(255,255,255,0.09);--border-s:rgba(255,255,255,0.16);
  --text:#f7f8f8;--muted:#8a8f98;--dim:#5c6068;
  --accent:#e07a7a;--accent-soft:rgba(224,122,122,0.16);--tint:#f5b8b8;
  --sans:Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  --mono:"JetBrains Mono",ui-monospace,SFMono-Regular,Consolas,monospace;
}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:var(--sans);background:var(--bg);color:var(--text);height:100vh;display:flex;flex-direction:column;overflow:hidden;font-size:13px}
header{height:48px;background:var(--panel);border-bottom:1px solid var(--border);padding:0 14px;display:flex;align-items:center;gap:10px;flex-shrink:0}
.brand{display:flex;align-items:center;gap:8px;font-weight:700;font-size:13.5px}
.logo{width:22px;height:22px;border-radius:6px;background:var(--accent);color:#16090a;display:grid;place-items:center;font-size:12px;font-weight:800}
.tabs{display:flex;background:var(--elev);border:1px solid var(--border);border-radius:7px;padding:2px;gap:2px}
.tab{background:transparent;border:none;color:var(--muted);padding:4px 10px;border-radius:5px;font-size:12px;font-weight:500;cursor:pointer}
.tab:hover{color:var(--text)}
.tab.active{background:var(--accent);color:#16090a;font-weight:700}
.subbar{min-height:38px;background:var(--panel);border-bottom:1px solid var(--border);padding:4px 14px;display:flex;align-items:center;gap:7px;flex-wrap:wrap;flex-shrink:0}
.chip{display:inline-flex;align-items:center;gap:5px;padding:3px 9px;border-radius:999px;border:1px solid var(--border);background:var(--elev);color:var(--muted);font-size:11.5px;cursor:pointer}
.chip:hover{color:var(--text);border-color:var(--border-s)}
.chip.active{color:var(--text);border-color:var(--accent);background:var(--accent-soft)}
.badge{display:inline-block;padding:1px 6px;border-radius:4px;font-size:9.5px;font-weight:700;color:#fff;font-family:var(--mono)}
.b-HAL{background:#ca8a04}.b-ORCID{background:#65a30d}.b-OALEX{background:#7c3aed}.b-OAIRE{background:#2563eb}.b-ROR{background:#ea580c}.b-SCANR{background:#16a34a}
.spacer{flex:1}
.main{flex:1;display:flex;overflow:hidden;position:relative}
.stage{flex:1;position:relative;overflow:hidden;background:radial-gradient(circle at 1px 1px,rgba(255,255,255,0.06) 1px,transparent 0) 0 0/24px 24px,var(--bg);cursor:grab}
.stage:active{cursor:grabbing}
svg{width:100%;height:100%;display:block;overflow:visible}
.d-node{cursor:pointer;transition:opacity .14s}
.d-node.dimmed{opacity:.14}
.d-node.selected .box-rect{stroke-width:2.6px!important}
.d-edge{transition:opacity .14s}
.d-edge.dimmed{opacity:.08}
.d-edge path{fill:none}
.zoom-bar{position:absolute;bottom:12px;left:12px;display:flex;gap:4px;background:var(--panel);border:1px solid var(--border);padding:3px;border-radius:7px}
.zbtn{background:transparent;border:none;color:var(--muted);padding:3px 8px;border-radius:5px;font-size:11.5px;cursor:pointer}
.zbtn:hover{background:var(--hover);color:var(--text)}
.insp{width:330px;min-width:330px;background:var(--panel);border-left:1px solid var(--border);display:flex;flex-direction:column;overflow:hidden;transition:width .16s,min-width .16s}
.insp.collapsed{width:0!important;min-width:0!important;border-left:none!important}
.insp-top{height:40px;padding:0 14px;border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;font-size:12px;font-weight:600;flex-shrink:0}
.insp-hero{padding:12px 14px;border-bottom:1px solid var(--border)}
.insp-id{font-family:var(--mono);font-size:10.5px;color:var(--dim);word-break:break-all}
.insp-title{font-size:14.5px;font-weight:700;margin-top:3px}
.insp-desc{font-size:11.5px;color:var(--muted);margin-top:5px;line-height:1.45}
.insp-scroll{flex:1;overflow-y:auto;padding:10px 14px}
.sec{font-size:10px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:var(--muted);margin:10px 0 6px}
.kv{background:var(--elev);border:1px solid var(--border);border-radius:6px;padding:7px 9px;margin-bottom:6px}
.kv-h{display:flex;justify-content:space-between;align-items:center;font-size:11.5px;font-weight:600}
.kv-v{font-size:11.5px;color:var(--text);margin-top:3px;word-break:break-word}
.kv-api{font-family:var(--mono);font-size:10px;color:var(--tint);margin-top:2px}
.rel-item{background:var(--elev);border:1px solid var(--border);border-radius:6px;padding:6px 9px;margin-bottom:5px;font-family:var(--mono);font-size:10.8px;color:var(--tint);cursor:pointer}
.rel-item:hover{border-color:var(--accent);background:var(--hover)}
.edge-tab{position:fixed;right:330px;top:50%;transform:translateY(-50%);width:22px;height:54px;background:var(--panel);border:1px solid var(--border-s);border-right:none;border-radius:8px 0 0 8px;color:var(--muted);cursor:pointer;display:flex;align-items:center;justify-content:center;font-weight:700;z-index:30;transition:right .16s}
.edge-tab:hover{color:var(--tint);border-color:var(--accent)}
.edge-tab.is-collapsed{right:0}
</style>
</head>
<body>
<header>
  <div class="brand"><div class="logo">E</div><span>EdgeWatch</span></div>
  <div class="tabs">
    <button class="tab active" id="tabInstances">Real Instances</button>
    <button class="tab" id="tabOfficial">Schema</button>
  </div>
  <div class="spacer"></div>
  <span id="summaryPill" style="font-size:11.5px;color:var(--muted)"></span>
</header>

<div class="subbar">
  <div id="projBar" style="display:flex;gap:6px;flex-wrap:wrap"></div>
  <div class="spacer"></div>
  <span class="chip" style="cursor:default"><span class="badge b-HAL">HAL</span> Base + Domains</span>
  <span class="chip" style="cursor:default"><span class="badge b-ORCID">ORCID</span> Person / ID</span>
  <span class="chip" style="cursor:default"><span class="badge b-OALEX">OALEX</span> Call for Project</span>
  <span class="chip" style="cursor:default"><span class="badge b-OAIRE">OAIRE</span> Project</span>
  <span class="chip" style="cursor:default"><span class="badge b-ROR">ROR</span> Organizations</span>
  <span class="chip" style="cursor:default"><span class="badge b-SCANR">SCANR</span> Patents</span>
</div>

<div class="main">
  <div class="stage" id="wrap">
    <svg id="svg">
      <defs>
        <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1.5 L 10 5 L 0 8.5 z" fill="#94a3b8"/></marker>
        <marker id="sub" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#08090a" stroke="#cbd5e1" stroke-width="1.3"/></marker>
      </defs>
      <g id="vp"><g id="edges"></g><g id="nodes"></g></g>
    </svg>
    <div class="zoom-bar">
      <button class="zbtn" id="zOut">−</button>
      <span id="zPct" style="font-size:11px;color:var(--muted);min-width:38px;text-align:center;line-height:22px">100%</span>
      <button class="zbtn" id="zIn">+</button>
      <button class="zbtn" id="zFit">Fit</button>
    </div>
  </div>
  <aside class="insp" id="insp"></aside>
  <button class="edge-tab" id="inspToggle" title="Collapse / expand inspector">›</button>
</div>

<script>
const DATA = __DIAGRAMS_JSON__;
const SRC_COL = {HAL:"#ca8a04",ORCID:"#65a30d",OALEX:"#7c3aed",OAIRE:"#2563eb",ROR:"#ea580c",SCANR:"#16a34a"};
const svg = document.getElementById("svg"), vp = document.getElementById("vp"), wrap = document.getElementById("wrap");
const eLayer = document.getElementById("edges"), nLayer = document.getElementById("nodes"), insp = document.getElementById("insp");
let mode = "instances", projIdx = 0, selId = null, hovId = null;
let panX = 0, panY = 0, scale = 1, maxX = 1660, maxY = 960, panning = false, sx = 0, sy = 0;
const nEls = new Map(), eEls = new Map();

function curData(){ return mode==="official" ? DATA.official : (DATA.projects[projIdx] || DATA.official); }
function applyT(){ vp.setAttribute("transform",`translate(${panX},${panY}) scale(${scale})`); document.getElementById("zPct").textContent=Math.round(scale*100)+"%"; }
function fit(){
  const cw = wrap.clientWidth||1000, ch = wrap.clientHeight||680, pad = 28;
  scale = Math.min((cw-pad*2)/maxX, (ch-pad*2)/maxY, 1.0);
  panX = (cw - maxX*scale)/2; panY = Math.max(16, (ch - maxY*scale)/2); applyT();
}
function pt(cx,cy){ const r=svg.getBoundingClientRect(); return {x:cx-r.left, y:cy-r.top}; }
function zoomAt(f,cx,cy){
  const ns = Math.min(3.5, Math.max(0.2, scale*f)); if(ns===scale) return;
  const p = pt(cx,cy), ratio = ns/scale;
  panX = p.x - (p.x-panX)*ratio; panY = p.y - (p.y-panY)*ratio; scale = ns; applyT();
}

function updateHL(){
  const d = curData(), f = hovId;
  d.edges.forEach((e,i)=>{ const g=eEls.get(i); if(g) g.classList.toggle("dimmed", Boolean(f && e.from!==f && e.to!==f)); });
  d.nodes.forEach(n=>{
    const g=nEls.get(n.id); if(!g) return;
    const conn = !f || n.id===f || d.edges.some(e=>(e.from===f&&e.to===n.id)||(e.to===f&&e.from===n.id));
    g.classList.toggle("dimmed", !conn);
    g.classList.toggle("selected", n.id===selId);
  });
}

function renderInsp(){
  const d = curData(), n = d.nodes.find(x=>x.id===selId) || d.nodes[0];
  if(!n){ insp.innerHTML=""; return; }
  const rels = d.edges.filter(e=>e.from===n.id||e.to===n.id);
  insp.innerHTML = `
    <div class="insp-top"><span>${n.classLabel||"Class"}</span><span style="font-size:10px;color:var(--muted)">${mode==="official"?"SCHEMA":"INSTANCE"}</span></div>
    <div class="insp-hero"><div class="insp-id">${n.id}</div><div class="insp-title">${n.label}</div><div class="insp-desc">${n.desc||""}</div></div>
    <div class="insp-scroll">
      <div class="sec">Attributes &amp; Provenance (${n.attrs.length})</div>
      ${n.attrs.map(a=>`<div class="kv"><div class="kv-h"><span>${a.k}</span><span class="badge b-${a.src}">${a.src}</span></div><div class="kv-v">${a.v}</div><div class="kv-api">${a.api}</div></div>`).join("")}
      <div class="sec">Relations (${rels.length})</div>
      ${rels.map(r=>`<div class="rel-item" onclick="pick('${r.from===n.id?r.to:r.from}')">${r.from===n.id?"→":"←"} [:${r.label}] ${r.from===n.id?r.to:r.from}</div>`).join("")}
    </div>`;
}
window.pick = id => { selId = id; updateHL(); renderInsp(); };

function renderProjBar(){
  const bar = document.getElementById("projBar");
  bar.style.display = mode==="instances" ? "flex" : "none";
  if(mode!=="instances") return;
  bar.innerHTML = DATA.projects.map((p,i)=>`<button class="chip ${i===projIdx?"active":""}" data-i="${i}"><strong>${p.acronym}</strong> <span style="opacity:.7">(${p.summary.publications_total} pubs)</span></button>`).join("");
  bar.querySelectorAll("[data-i]").forEach(b=>b.onclick=()=>{ projIdx=Number(b.dataset.i); selId=null; hovId=null; renderProjBar(); render(true); });
}

function render(doFit=false){
  const d = curData();
  eLayer.innerHTML=""; nLayer.innerHTML=""; nEls.clear(); eEls.clear();
  maxX = mode==="official" ? 1960 : 1660;
  maxY = mode==="official" ? 940 : 960;
  d.nodes.forEach(n=>{ if(n.x+n.w+40>maxX) maxX=n.x+n.w+40; if(n.y+n.h+50>maxY) maxY=n.y+n.h+50; });
  const sp = document.getElementById("summaryPill");
  sp.textContent = mode==="official"
    ? `${d.nodes.length} classes · ${d.edges.length} relations`
    : `${d.acronym}: ${d.summary.authors} persons · ${d.summary.publications} pubs · ${d.summary.domains} domains · ${d.summary.organizations} orgs`;

  d.edges.forEach((e,i)=>{
    const g = document.createElementNS("http://www.w3.org/2000/svg","g"); g.setAttribute("class","d-edge");
    const p = document.createElementNS("http://www.w3.org/2000/svg","path");
    p.setAttribute("d",e.path); p.setAttribute("stroke",e.sub?"#94a3b8":"#64748b"); p.setAttribute("stroke-width","1.35");
    if(e.sub) p.setAttribute("stroke-dasharray","5,4");
    p.setAttribute("marker-end", e.sub?"url(#sub)":"url(#arr)"); g.appendChild(p);
    const w = e.label.length*5.6+10;
    const r = document.createElementNS("http://www.w3.org/2000/svg","rect");
    r.setAttribute("x",e.lx-w/2); r.setAttribute("y",e.ly-8); r.setAttribute("width",w); r.setAttribute("height",16); r.setAttribute("rx",4);
    r.setAttribute("fill","#0b0c0e"); r.setAttribute("stroke","rgba(255,255,255,0.14)"); g.appendChild(r);
    const t = document.createElementNS("http://www.w3.org/2000/svg","text");
    t.setAttribute("x",e.lx); t.setAttribute("y",e.ly+0.5); t.setAttribute("text-anchor","middle"); t.setAttribute("dominant-baseline","middle");
    t.setAttribute("fill","#e2e8f0"); t.setAttribute("font-size","9"); t.setAttribute("font-weight","600"); t.textContent=e.label; g.appendChild(t);
    eLayer.appendChild(g); eEls.set(i,g);
  });

  d.nodes.forEach(n=>{
    const g = document.createElementNS("http://www.w3.org/2000/svg","g"); g.setAttribute("class","d-node");
    g.onclick = ev => { ev.stopPropagation(); selId=n.id; updateHL(); renderInsp(); };
    g.onmouseenter = () => { hovId=n.id; updateHL(); };
    g.onmouseleave = () => { hovId=null; updateHL(); };
    const r = document.createElementNS("http://www.w3.org/2000/svg","rect");
    r.setAttribute("x",n.x); r.setAttribute("y",n.y); r.setAttribute("width",n.w); r.setAttribute("height",n.h);
    r.setAttribute("rx",8); r.setAttribute("fill","#111215"); r.setAttribute("stroke",n.stroke||"#e07a7a"); r.setAttribute("stroke-width","1.5");
    r.setAttribute("class","box-rect"); g.appendChild(r);
    const h = document.createElementNS("http://www.w3.org/2000/svg","rect");
    h.setAttribute("x",n.x); h.setAttribute("y",n.y); h.setAttribute("width",n.w); h.setAttribute("height",26); h.setAttribute("rx",8);
    h.setAttribute("fill","rgba(255,255,255,0.04)"); g.appendChild(h);
    const ttl = document.createElementNS("http://www.w3.org/2000/svg","text");
    ttl.setAttribute("x",n.x+10); ttl.setAttribute("y",n.y+17); ttl.setAttribute("fill","#f7f8f8"); ttl.setAttribute("font-size","11"); ttl.setAttribute("font-weight","700");
    ttl.textContent=n.label; g.appendChild(ttl);
    n.attrs.forEach((a,idx)=>{
      const ay=n.y+42+idx*17;
      const bg=document.createElementNS("http://www.w3.org/2000/svg","rect");
      bg.setAttribute("x",n.x+8); bg.setAttribute("y",ay-9.5); bg.setAttribute("width",34); bg.setAttribute("height",12); bg.setAttribute("rx",3);
      bg.setAttribute("fill",SRC_COL[a.src]||"#475569"); g.appendChild(bg);
      const st=document.createElementNS("http://www.w3.org/2000/svg","text");
      st.setAttribute("x",n.x+25); st.setAttribute("y",ay-3); st.setAttribute("text-anchor","middle"); st.setAttribute("dominant-baseline","middle");
      st.setAttribute("fill","#fff"); st.setAttribute("font-size","7.5"); st.setAttribute("font-weight","700"); st.textContent=a.src; g.appendChild(st);
      const kv=document.createElementNS("http://www.w3.org/2000/svg","text");
      kv.setAttribute("x",n.x+48); kv.setAttribute("y",ay); kv.setAttribute("fill","#cbd5e1"); kv.setAttribute("font-size","9.6");
      const ln=`${a.k}: ${a.v}`; kv.textContent=ln.length>34?ln.slice(0,33)+"…":ln; g.appendChild(kv);
    });
    nLayer.appendChild(g); nEls.set(n.id,g);
  });
  if(!selId && d.nodes.length) selId = d.nodes[0].id;
  if(doFit) fit();
  updateHL(); renderInsp();
}

wrap.onmousedown = e => { if(e.target.closest(".d-node")) return; panning=true; const p=pt(e.clientX,e.clientY); sx=p.x-panX; sy=p.y-panY; };
wrap.onmouseleave = () => { if(hovId!==null){ hovId=null; updateHL(); } };
window.addEventListener("mousemove", e => { if(!panning) return; const p=pt(e.clientX,e.clientY); panX=p.x-sx; panY=p.y-sy; applyT(); });
window.addEventListener("mouseup", () => { panning=false; });
wrap.addEventListener("wheel", e => { e.preventDefault(); zoomAt(e.deltaY<0?1.12:0.89, e.clientX, e.clientY); }, {passive:false});
document.getElementById("zIn").onclick = () => { const r=wrap.getBoundingClientRect(); zoomAt(1.2, r.left+r.width/2, r.top+r.height/2); };
document.getElementById("zOut").onclick = () => { const r=wrap.getBoundingClientRect(); zoomAt(0.83, r.left+r.width/2, r.top+r.height/2); };
document.getElementById("zFit").onclick = fit;
document.getElementById("tabInstances").onclick = () => { mode="instances"; selId=null; document.getElementById("tabInstances").classList.add("active"); document.getElementById("tabOfficial").classList.remove("active"); renderProjBar(); render(true); };
document.getElementById("tabOfficial").onclick = () => { mode="official"; selId=null; document.getElementById("tabOfficial").classList.add("active"); document.getElementById("tabInstances").classList.remove("active"); renderProjBar(); render(true); };
document.getElementById("inspToggle").onclick = () => {
  const c = insp.classList.toggle("collapsed");
  const b = document.getElementById("inspToggle");
  b.classList.toggle("is-collapsed", c); b.textContent = c ? "‹" : "›";
  setTimeout(fit, 180);
};
window.addEventListener("resize", fit);

renderProjBar();
render(true);
</script>
</body>
</html>
"""


def export_lightweight_instances_html(
    conn: kuzu.Connection,
    output_path: Path = DEFAULT_LITE_HTML_PATH,
) -> Path:
    """Export an ultra-lightweight, zero-CDN 100% English interactive HTML file for email sharing."""
    raw = build_all_projects_instances(conn)
    diagrams = {
        "official": _translate_diagram_to_en(raw["official"]),
        "projects": [_translate_diagram_to_en(p) for p in raw["projects"]],
    }
    compact_json = json.dumps(diagrams, ensure_ascii=False, separators=(",", ":"))
    html = _LITE_TEMPLATE.replace("__DIAGRAMS_JSON__", compact_json)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


def export_toicar_only_lite_html(
    conn: kuzu.Connection,
    output_path: Path = DEFAULT_TOICAR_LITE_HTML_PATH,
) -> Path:
    """Export an ultra-lightweight (~55 KB) 100% English ToICar-only interactive HTML file."""
    diagrams = {
        "official": _translate_diagram_to_en(OFFICIAL_SCHEMA),
        "projects": [_translate_diagram_to_en(build_project_instances_layout(conn, "ANR-21-CE33-0012"))],
    }
    compact_json = json.dumps(diagrams, ensure_ascii=False, separators=(",", ":"))
    html = (
        _LITE_TEMPLATE
        .replace("<title>EdgeWatch — Real Instances (Interactive)</title>", "<title>EdgeWatch — ToICar Real Instances (Interactive)</title>")
        .replace("__DIAGRAMS_JSON__", compact_json)
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")
    return output_path


def main() -> None:
    db = kuzu.Database(str(DB_DIR))
    conn = kuzu.Connection(db)
    out_all = export_lightweight_instances_html(conn)
    out_toicar = export_toicar_only_lite_html(conn)
    print(f"Exported all-projects lite HTML: {out_all} ({out_all.stat().st_size / 1024:.1f} KB)")
    print(f"Exported ToICar-only lite HTML:  {out_toicar} ({out_toicar.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
