TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Engineering inspection report</title>
<style>
:root{--ink:#0f1115;--mute:#5b6472;--line:#e3e6ea;--bg:#f6f7f9;--pass:#1b7f3b;--fail:#b3261e;--warn:#a86400;--na:#6b7280}
*{box-sizing:border-box}html,body{margin:0;height:100%;font-family:Inter,"Segoe UI",Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg);font-size:13px}
header{height:58px;display:flex;align-items:center;justify-content:space-between;padding:0 16px;background:#0f1115;color:#fff}
header .t{font-weight:800;letter-spacing:.4px;font-size:15px}header .s{color:#aab2bf;font-size:12px;margin-top:2px}
.badge{display:inline-block;padding:2px 8px;border-radius:3px;color:#fff;font-weight:700;font-size:11px;letter-spacing:.3px}
#wrap{display:flex;height:calc(100% - 58px)}#stage{position:relative;flex:1;min-width:0;background:radial-gradient(circle at 50% 40%,#ffffff,#e9ecf0)}
#side{width:430px;max-width:46vw;background:#fff;border-left:1px solid var(--line);display:flex;flex-direction:column}
#tabs{display:flex;flex-wrap:wrap;border-bottom:1px solid var(--line)}#tabs button{flex:1;padding:9px 4px;border:0;background:none;font-weight:600;color:var(--mute);cursor:pointer;font-size:12px;border-bottom:2px solid transparent}
#tabs button.on{color:var(--ink);border-bottom-color:var(--ink)}#panel{overflow:auto;padding:12px 14px;flex:1}
#modes{position:absolute;top:10px;left:10px;right:10px;display:flex;flex-wrap:wrap;gap:5px;z-index:5}
#modes button{border:1px solid #cfd4da;background:rgba(255,255,255,.92);padding:5px 9px;border-radius:14px;font-size:11.5px;cursor:pointer;font-weight:600}
#modes button.on{background:#0f1115;color:#fff;border-color:#0f1115}#modes button.na{color:#9aa1ab;border-style:dashed}
#legend{position:absolute;left:12px;bottom:12px;background:rgba(255,255,255,.95);border:1px solid var(--line);border-radius:6px;padding:9px 11px;width:300px;z-index:5;font-size:11.5px}
#legend canvas{width:100%;height:12px;display:block;border-radius:2px;margin:6px 0 2px}#legend .row{display:flex;justify-content:space-between;color:var(--mute)}
#tools{position:absolute;right:12px;bottom:12px;background:rgba(255,255,255,.95);border:1px solid var(--line);border-radius:6px;padding:9px 11px;width:250px;z-index:5;font-size:11.5px}
#tools label{display:flex;align-items:center;gap:6px;margin:4px 0}#tools input[type=range]{flex:1}#tools select{font-size:11px}
.tbtn{border:1px solid #cfd4da;background:#fff;border-radius:4px;padding:3px 7px;font-size:11px;cursor:pointer;margin:2px 2px 0 0}.tbtn.on{background:#0f1115;color:#fff}
#labels{position:absolute;inset:0;pointer-events:none;z-index:4}.lab{position:absolute;transform:translate(-50%,-130%);color:#fff;font-weight:700;font-size:10.5px;padding:2px 5px;border-radius:3px;white-space:nowrap;pointer-events:auto;cursor:pointer;box-shadow:0 1px 3px rgba(0,0,0,.3)}
.lab.dim{opacity:.35}h3{margin:14px 0 6px;font-size:12px;text-transform:uppercase;letter-spacing:.6px}
table{border-collapse:collapse;width:100%;font-size:11.5px}th{text-align:left;background:#0f1115;color:#fff;padding:4px 6px;font-weight:600}td{border-bottom:1px solid var(--line);padding:4px 6px;vertical-align:top}
.def{border:1px solid var(--line);border-left:4px solid;border-radius:4px;padding:8px 10px;margin-bottom:8px;cursor:pointer}.def:hover{background:#f7f8fa}.def.sel{outline:2px solid #0f1115}
.def .h{font-weight:800}.kv{display:grid;grid-template-columns:96px 1fr;gap:2px 8px;font-size:11.5px;margin-top:5px}.kv div:nth-child(odd){color:var(--mute)}
.tiles{display:grid;grid-template-columns:repeat(2,1fr);gap:6px}.tile{border:1px solid var(--line);border-radius:5px;padding:8px}.tile .l{color:var(--mute);font-size:10.5px;text-transform:uppercase}.tile .v{margin-top:4px}
.big{font-size:22px;font-weight:900}.mute{color:var(--mute)}#measure{position:absolute;top:52px;left:12px;background:#0f1115;color:#fff;padding:5px 9px;border-radius:4px;font-size:12px;z-index:6;display:none}
#desc{margin-top:4px;color:var(--mute);font-size:11px;line-height:1.35}
</style></head><body>
<header><div><div class="t">ENGINEERING INSPECTION REPORT <span id="hname"></span></div><div class="s" id="hsub"></div></div><div id="hverdict"></div></header>
<div id="wrap"><div id="stage"><div id="modes"></div><div id="labels"></div><div id="measure"></div>
<div id="legend"><b id="lt"></b><canvas id="lc" width="300" height="12"></canvas><div class="row"><span id="lmin"></span><span id="lthr"></span><span id="lmax"></span></div><div id="desc"></div></div>
<div id="tools"><b>Inspection tools</b>
<label>Section <select id="secax"><option value="">off</option><option value="x">X</option><option value="y">Y</option><option value="z">Z</option></select><input id="secv" type="range" min="0" max="1" step="0.002" value="0.5"><button class="tbtn" id="secflip">flip</button></label>
<label><input type="checkbox" id="xray"> Transparent overlay</label>
<label id="defrow">Deformation <input id="defs" type="range" min="0" max="1" step="0.01" value="0"><span id="defl">x0</span></label>
<div id="defbtns"><button class="tbtn" id="dtrue">True scale x1</button><button class="tbtn" id="dex">Exaggerated</button><button class="tbtn" id="dnone">Undeformed</button></div>
<div style="margin-top:4px"><button class="tbtn" id="meas">Measure distance</button><button class="tbtn" id="ba" style="display:none">Before / after</button><button class="tbtn" id="reset">Reset view</button><button class="tbtn" id="shot">Snapshot</button></div>
<label><input type="checkbox" id="showlab" checked> Defect markers</label></div>
</div><div id="side"><div id="tabs"></div><div id="panel"></div></div></div>
<script>window.__DATA__=/*__DATA__*/;</script>
<script>/*__THREE__*/</script>
<script>/*__ORBIT__*/</script>
<script>
{const D=window.__DATA__;const THREE=window.THREE;const OrbitControls=window.OrbitControls;
const SC={PASS:"#1b7f3b",FAIL:"#b3261e",WARNING:"#a86400","NOT RUN":"#6b7280","CONDITIONAL PASS":"#a86400",INCOMPLETE:"#4b5563",REVIEW:"#a86400",CORRECTED:"#1b7f3b",Critical:"#b3261e",Major:"#d9480f",Minor:"#a86400",Observation:"#5f6b7a"};
const badge=s=>`<span class="badge" style="background:${SC[s]||'#444'}">${s}</span>`;const esc=s=>String(s??"-").replace(/[&<>]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;"}[c]));
const fmt=v=>v==null?"-":(typeof v==="number"?(Math.abs(v)<1e5?(+v.toFixed(4)).toString():v.toExponential(3)):Array.isArray(v)?v.map(fmt).join(", "):esc(v));
document.getElementById("hname").textContent="| "+D.meta.name;
document.getElementById("hsub").textContent=`Version ${D.meta.version} · ${D.meta.date_time.slice(0,16).replace("T"," ")} · ${D.printer} · ${D.material} · ${D.meta.print_orientation}`;
document.getElementById("hverdict").innerHTML=`<span style="font-size:12px;color:#aab2bf;margin-right:8px">Overall assessment</span>`+badge(D.assessment.overall);
// ---------- scene
const stage=document.getElementById("stage");const R=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,alpha:true});R.setPixelRatio(Math.min(devicePixelRatio,2));R.localClippingEnabled=true;stage.appendChild(R.domElement);
const scene=new THREE.Scene();const cam=new THREE.PerspectiveCamera(35,1,0.1,1e5);const ctl=new OrbitControls(cam,R.domElement);ctl.enableDamping=true;
scene.add(new THREE.HemisphereLight(0xffffff,0x8a919c,1.6));const dl=new THREE.DirectionalLight(0xffffff,1.6);dl.position.set(1,1.4,2);scene.add(dl);const dl2=new THREE.DirectionalLight(0xffffff,.5);dl2.position.set(-1,-.6,-1);scene.add(dl2);
const plane=new THREE.Plane(new THREE.Vector3(1,0,0),0);let secSign=1;
const meshes={};const box=new THREE.Box3();
for(const [k,g] of Object.entries(D.geo)){const geo=new THREE.BufferGeometry();const p=new Float32Array(g.pos);geo.setAttribute("position",new THREE.BufferAttribute(p,3));geo.userData.base=p.slice();geo.computeVertexNormals();
 geo.setAttribute("color",new THREE.BufferAttribute(new Float32Array(p.length).fill(0.75),3));
 const mat=new THREE.MeshStandardMaterial({vertexColors:true,metalness:.05,roughness:.62,side:THREE.DoubleSide,flatShading:k!=="fea"&&k!=="warp",clippingPlanes:[],polygonOffset:true,polygonOffsetFactor:1});
 const m=new THREE.Mesh(geo,mat);m.visible=false;scene.add(m);meshes[k]=m;if(k==="part"){geo.computeBoundingBox();box.copy(geo.boundingBox)}}
// feature edges on the part for crisp CAD reading
const eg=new THREE.EdgesGeometry(meshes.part.geometry,25);const edges=new THREE.LineSegments(eg,new THREE.LineBasicMaterial({color:0x1d2330,transparent:true,opacity:.55,clippingPlanes:[]}));scene.add(edges);
const size=box.getSize(new THREE.Vector3()).length();const centre=box.getCenter(new THREE.Vector3());
function resetView(){cam.position.copy(centre).add(new THREE.Vector3(0.9,-1.25,0.8).normalize().multiplyScalar(size*1.35));cam.up.set(0,0,1);ctl.target.copy(centre);cam.near=size/500;cam.far=size*50;cam.updateProjectionMatrix();}
resetView();
function resize(){const w=stage.clientWidth,h=stage.clientHeight;R.setSize(w,h);cam.aspect=w/h;cam.updateProjectionMatrix();}addEventListener("resize",resize);resize();
// ---------- colour maps
const CM=D.cmaps;function lut(name,t){const a=CM[name]||CM.turbo;t=Math.min(1,Math.max(0,t));const x=t*(a.length-1),i=Math.floor(x),f=x-i;const c0=a[i],c1=a[Math.min(i+1,a.length-1)];return [c0[0]+(c1[0]-c0[0])*f,c0[1]+(c1[1]-c0[1])*f,c0[2]+(c1[2]-c0[2])*f];}
const STEEL=[0.72,0.75,0.79];
let cur=null,defScale=0,showOrig=false;
function applyMode(m){cur=m;document.querySelectorAll("#modes button").forEach(b=>b.classList.toggle("on",b.dataset.k===m.key));
 Object.values(meshes).forEach(x=>x.visible=false);const gk=showOrig&&D.geo.original?"original":m.geom;const mesh=meshes[gk];mesh.visible=true;edges.visible=(gk==="part"||gk==="original");
 const col=mesh.geometry.attributes.color;const vals=D.geo[gk][m.key];
 for(let i=0;i<col.count;i++){let c=STEEL;if(!m.plain&&vals){const t=(vals[i]-m.vmin)/(m.vmax-m.vmin||1);c=lut(m.cmap,t);}col.setXYZ(i,c[0],c[1],c[2]);}
 col.needsUpdate=true;applyDeform();drawLegend(m);updateLabels(true);setXray();setSection();
 document.getElementById("defrow").style.display=document.getElementById("defbtns").style.display=m.deform?"":"none";}
function maxDisp(key){const g=D.geo.fea;if(!g)return 0;const d=g[key==="mode1"?"mode1disp":"dvec"];let mx=0;for(let i=0;i<d.length;i+=3){mx=Math.max(mx,Math.hypot(d[i],d[i+1],d[i+2]));}return mx;}
function exFactor(){const md=maxDisp(cur?.key);return md>0?(cur&&cur.key==="mode1"?0.15:0.08)*size/md:1;}
function applyDeform(){const m=meshes.fea;if(!m)return;const g=D.geo.fea;const pos=m.geometry.attributes.position;const base=m.geometry.userData.base;const d=g[cur?.key==="mode1"?"mode1disp":"dvec"];
 const s=cur&&cur.deform?defScale:0;for(let i=0;i<pos.count*3;i++){pos.array[i]=base[i]+d[i]*s;}pos.needsUpdate=true;m.geometry.computeVertexNormals();
 document.getElementById("defl").textContent=s===0?"undeformed":(Math.abs(s-1)<1e-6?"x1 true scale":"x"+s.toFixed(s<10?1:0));}
document.getElementById("defs").oninput=e=>{const ex=exFactor();const v=+e.target.value;defScale=v<0.02?0:(v<0.06?1:Math.pow(ex,v));applyDeform();};
document.getElementById("dtrue").onclick=()=>{defScale=1;applyDeform();};document.getElementById("dex").onclick=()=>{defScale=exFactor();applyDeform();};document.getElementById("dnone").onclick=()=>{defScale=0;applyDeform();};
function drawLegend(m){const c=document.getElementById("lc"),x=c.getContext("2d");document.getElementById("lt").textContent=m.label+(m.unit?` (${m.unit})`:"");document.getElementById("desc").textContent=m.desc||"";
 if(m.plain){x.fillStyle="#b8bfc9";x.fillRect(0,0,300,12);document.getElementById("lmin").textContent="";document.getElementById("lmax").textContent="";document.getElementById("lthr").textContent="";return;}
 for(let i=0;i<300;i++){const c3=lut(m.cmap,i/299);x.fillStyle=`rgb(${c3.map(v=>Math.round(v*255)).join(",")})`;x.fillRect(i,0,1,12);}
 if(m.thr!=null){const tx=(m.thr-m.vmin)/(m.vmax-m.vmin)*300;if(tx>=0&&tx<=300){x.fillStyle="#000";x.fillRect(tx-1,0,2,12);}}
 document.getElementById("lmin").textContent=fmt(m.vmin);document.getElementById("lmax").textContent=fmt(m.vmax);document.getElementById("lthr").textContent=m.thr!=null?`| ${m.thrLabel||"threshold"} ${fmt(m.thr)}`:"";}
// ---------- mode chips
const MB=document.getElementById("modes");D.modes.forEach(m=>{const b=document.createElement("button");b.textContent=m.label;b.dataset.k=m.key;if(m.available===false){b.classList.add("na");b.title=m.reason;b.onclick=()=>{drawLegend({label:m.label+": not available",plain:true,desc:m.reason});};}else b.onclick=()=>applyMode(m);MB.appendChild(b);});
// ---------- defect markers + labels
const LAB=document.getElementById("labels");const defs=D.defects.filter(d=>d.location);const labs=[];
const mg=new THREE.SphereGeometry(size*0.007,16,12);
defs.forEach(d=>{const s=new THREE.Mesh(mg,new THREE.MeshBasicMaterial({color:SC[d.severity]||"#444",depthTest:false}));s.position.set(...d.location);s.renderOrder=10;scene.add(s);
 const el=document.createElement("div");el.className="lab";el.style.background=SC[d.severity]||"#444";el.textContent=d.id;el.onclick=()=>focusDefect(d.id);LAB.appendChild(el);labs.push({d,el,s});});
let selId=null;function updateLabels(){const show=document.getElementById("showlab").checked;const w=stage.clientWidth,h=stage.clientHeight;const v=new THREE.Vector3();
 labs.forEach(({d,el,s})=>{const isDim=cur&&cur.markers==="dims";const vis=show&&(!cur||!cur.markers||(isDim?["DM","HL"].includes(d.id.slice(0,2)):true));el.style.display=vis?"":"none";s.visible=vis;
  v.set(...d.location).project(cam);el.style.left=((v.x+1)/2*w)+"px";el.style.top=((1-v.y)/2*h)+"px";el.classList.toggle("dim",selId&&selId!==d.id);});}
document.getElementById("showlab").onchange=updateLabels;
function focusDefect(id){selId=id;const d=D.defects.find(x=>x.id===id);if(!d||!d.location)return;const t=new THREE.Vector3(...d.location);const dir=cam.position.clone().sub(ctl.target).normalize();
 const start=ctl.target.clone(),sp=cam.position.clone(),ep=t.clone().add(dir.multiplyScalar(size*0.38));let k=0;const anim=()=>{k+=0.06;const e=k<1?1-Math.pow(1-k,3):1;ctl.target.lerpVectors(start,t,e);cam.position.lerpVectors(sp,ep,e);if(k<1)requestAnimationFrame(anim);};anim();
 const fieldMode={stress:"vm",szz:"layer",thickness:"thick",overhang:"overhang"}[d.field];const m=D.modes.find(x=>x.key===fieldMode&&x.available!==false);if(m&&cur.key!==m.key)applyMode(m);
 tab("Defects");setTimeout(()=>{const el=document.getElementById("d_"+id);if(el){el.scrollIntoView({block:"center"});document.querySelectorAll(".def").forEach(x=>x.classList.toggle("sel",x.id==="d_"+id));}},50);}
// ---------- tools
function setXray(){const on=document.getElementById("xray").checked;Object.values(meshes).forEach(m=>{m.material.transparent=on;m.material.opacity=on?0.38:1;m.material.depthWrite=!on;m.material.needsUpdate=true;});}
document.getElementById("xray").onchange=setXray;
function setSection(){const ax=document.getElementById("secax").value;const v=+document.getElementById("secv").value;const planes=ax?[plane]:[];
 if(ax){const i={x:0,y:1,z:2}[ax];const n=new THREE.Vector3();n.setComponent(i,-secSign);const lo=box.min.getComponent(i),hi=box.max.getComponent(i);const c=lo+(hi-lo)*v;plane.normal.copy(n);plane.constant=secSign*c;}
 Object.values(meshes).forEach(m=>{m.material.clippingPlanes=planes;m.material.needsUpdate=true;});edges.material.clippingPlanes=planes;}
["secax","secv"].forEach(id=>document.getElementById(id).oninput=setSection);document.getElementById("secflip").onclick=()=>{secSign*=-1;setSection();};
document.getElementById("reset").onclick=()=>{selId=null;resetView();};
if(window!==window.top)document.getElementById("shot").style.display="none";
document.getElementById("shot").onclick=()=>{const a=document.createElement("a");a.href=R.domElement.toDataURL("image/png");a.download=`${D.meta.name}_${cur.key}.png`;a.click();};
if(D.geo.original){const b=document.getElementById("ba");b.style.display="";b.onclick=()=>{showOrig=!showOrig;b.classList.toggle("on",showOrig);b.textContent=showOrig?"Showing ORIGINAL":"Before / after";applyMode(cur);};}
let measuring=false,mpts=[],mline=null;const MS=document.getElementById("measure");const ray=new THREE.Raycaster();
document.getElementById("meas").onclick=e=>{measuring=!measuring;e.target.classList.toggle("on",measuring);mpts=[];MS.style.display=measuring?"block":"none";MS.textContent="Click two points on the part";if(mline){scene.remove(mline);mline=null;}};
R.domElement.addEventListener("click",ev=>{if(!measuring)return;const r=R.domElement.getBoundingClientRect();const p=new THREE.Vector2((ev.clientX-r.left)/r.width*2-1,-(ev.clientY-r.top)/r.height*2+1);ray.setFromCamera(p,cam);
 const vis=Object.values(meshes).filter(m=>m.visible);const hit=ray.intersectObjects(vis)[0];if(!hit)return;mpts.push(hit.point.clone());
 if(mpts.length===2){if(mline)scene.remove(mline);mline=new THREE.Line(new THREE.BufferGeometry().setFromPoints(mpts),new THREE.LineBasicMaterial({color:0xff0066,depthTest:false}));mline.renderOrder=20;scene.add(mline);
  const d=mpts[0].distanceTo(mpts[1]);const dd=mpts[1].clone().sub(mpts[0]);MS.textContent=`Distance ${d.toFixed(3)} mm  (dx ${dd.x.toFixed(2)}, dy ${dd.y.toFixed(2)}, dz ${dd.z.toFixed(2)})`;mpts=[];}
 else MS.textContent=`Point 1 at (${hit.point.x.toFixed(2)}, ${hit.point.y.toFixed(2)}, ${hit.point.z.toFixed(2)}); click point 2`;});
// ---------- side panel
const TABS={Summary(){const a=D.assessment;let h=`<div class="big" style="color:${SC[a.overall]}">${a.overall}</div><p>${esc(a.print_ready_claim)}</p><div class="tiles">`;
 for(const [c,s] of Object.entries(a.categories))h+=`<div class="tile"><div class="l">${c}</div><div class="v">${badge(s)}</div></div>`;
 const cnt=s=>D.defects.filter(d=>d.severity===s&&d.status!=="CORRECTED").length;
 h+=`</div><div class="tiles" style="margin-top:6px"><div class="tile"><div class="l">Critical</div><div class="big" style="color:${SC.Critical}">${cnt("Critical")}</div></div><div class="tile"><div class="l">Major / minor</div><div class="big" style="color:${SC.Major}">${cnt("Major")+cnt("Minor")}</div></div></div>`;
 h+=`<h3>Reasons</h3><ul>${a.reasons.map(r=>`<li>${esc(r)}</li>`).join("")}</ul>`;if(a.human_intervention)h+=`<h3>Human intervention</h3><ul>${a.human_intervention.map(r=>`<li>${esc(r)}</li>`).join("")}</ul>`;
 h+=`<h3>Test modules</h3><table><tr><th>Test</th><th>Status</th><th>Result</th></tr>${D.results.map(t=>`<tr><td>${t.test}</td><td>${badge(t.status)}</td><td>${esc(t.summary)}</td></tr>`).join("")}</table>`;return h;},
 Defects(){if(!D.defects.length)return "<p>No defects recorded.</p>";return D.defects.map(d=>`<div class="def" id="d_${d.id}" style="border-left-color:${SC[d.severity]}" data-id="${d.id}"><div class="h">${d.id} ${badge(d.severity)} ${badge(d.status)}</div><div>${esc(d.title)}</div>
 <div class="kv"><div>Measured</div><div>${fmt(d.measured)}</div><div>Limit</div><div>${fmt(d.limit)}</div><div>Deviation</div><div>${fmt(d.deviation)}</div><div>Location</div><div>${fmt(d.location)}</div><div>Finding</div><div>${esc(d.explanation)}</div><div>Correction</div><div>${esc(d.correction)}</div><div>Retest</div><div>${esc(d.retest)}</div></div></div>`).join("");},
 Dimensions(){return `<table><tr><th>Feature</th><th>Req.</th><th>Actual</th><th>Dev.</th><th>Tol.</th><th></th></tr>${D.dims.map(d=>`<tr><td>${esc(d.name)}</td><td>${fmt(d.requested)}</td><td>${fmt(d.actual)}</td><td>${fmt(d.deviation)}</td><td>${fmt(d.tolerance)}</td><td>${badge(d.status)}</td></tr>`).join("")||"<tr><td colspan=6>No dimensional specification supplied.</td></tr>"}</table><p class="mute">mm and degrees; measured from the CAD kernel.</p>`;},
 Structural(){const s=D.structural;if(!s||s.max_von_mises_MPa==null)return "<p><b>NOT RUN.</b> No loads, constraints and material supplied, so no strength claim is made.</p>";
  return `<div class="kv"><div>Max von Mises</div><div>${fmt(s.max_von_mises_MPa)} MPa</div><div>Interlayer tension</div><div>${fmt(s.max_sigma_zz_tension_MPa)} MPa</div><div>Max displacement</div><div>${fmt(s.max_displacement_mm)} mm</div><div>Safety factor</div><div>${fmt(s.safety_factor)} (req. ${fmt(s.required_safety_factor)})</div>
  <div>Modal</div><div>${s.modal&&s.modal.frequencies_hz?s.modal.frequencies_hz.map(f=>f.toFixed(1)).join(", ")+" Hz":"not requested"}</div><div>Buckling</div><div>${s.buckling&&s.buckling.factors?fmt(s.buckling.factors[0]):"not requested"}</div><div>Loads</div><div>${esc(JSON.stringify(s.loads))}</div></div>
  <h3>Assumptions</h3><ul>${(s.assumptions||[]).map(a=>`<li>${esc(a)}</li>`).join("")}</ul><p class="mute">${esc(s.limitations)}</p>`;},
 Manufacturing(){const s=D.slicer;let h=`<div class="kv"><div>Print time</div><div>${fmt(s.estimated_time)}</div><div>Filament</div><div>${fmt(s.filament_g)} g</div><div>Layers</div><div>${fmt(s.layers)}</div><div>Support (if enabled)</div><div>${fmt(s.support_extra_cm3)} cm3</div></div>`;
  h+=`<h3>Orientation study</h3><table><tr><th>Orientation</th><th>Time</th><th>g</th><th>Supp.</th><th>Load across layers %</th><th>Score</th></tr>${D.orientation.map(r=>`<tr><td>${esc(r.orientation)}</td><td>${r.fits?esc(r.print_time):"does not fit"}</td><td>${fmt(r.filament_g)}</td><td>${fmt(r.support_ratio)}</td><td>${fmt(r.load_across_layers_pct)}</td><td>${fmt(r.score)}</td></tr>`).join("")}</table>`;return h;},
 Actions(){let h=`<table><tr><th>Issue</th><th>Action</th><th>Status</th></tr>${D.defects.map(d=>`<tr><td><b>${d.id}</b></td><td>${esc(d.correction)}</td><td>${d.status==="CORRECTED"?badge("CORRECTED"):esc(d.retest)}</td></tr>`).join("")}</table>`;
  if(D.repairs.length)h+=`<h3>Repair log</h3><table><tr><th>#</th><th>Modification</th></tr>${D.repairs.map(r=>`<tr><td>${r.iteration}</td><td>${esc(r.modification)}</td></tr>`).join("")}</table>`;
  h+=`<h3>Not assessed</h3><table><tr><th>Analysis</th><th>Needed</th></tr>${D.notAssessed.map(([a,b])=>`<tr><td>${esc(a)}</td><td>${esc(b)}</td></tr>`).join("")}</table>`;return h;}};
const TB=document.getElementById("tabs");const PN=document.getElementById("panel");function tab(n){document.querySelectorAll("#tabs button").forEach(b=>b.classList.toggle("on",b.textContent===n));PN.innerHTML=TABS[n]();
 PN.querySelectorAll(".def").forEach(el=>el.onclick=()=>focusDefect(el.dataset.id));}
Object.keys(TABS).forEach(n=>{const b=document.createElement("button");b.textContent=n;b.onclick=()=>tab(n);TB.appendChild(b);});tab("Summary");
applyMode(D.modes[0]);
(function loop(){requestAnimationFrame(loop);ctl.update();R.render(scene,cam);updateLabels();})();
window.__viewer={meshes,applyMode,D,scene};window.__ready=true;}
</script></body></html>"""
