const titles = {maker:"模型",modality:"模态",openness:"开放状态",market:"市场",stage:"环节"};
const picked = Object.fromEntries(Object.keys(titles).map(k=>[k,new Set()]));
const markets = {CN:"A 股",HK:"港股",US:"美股"};
const series = [...new Set(events.map(e=>e.maker))].sort((a,b)=>a.localeCompare(b,"zh"));
const business = {
  "hk09988":["模型","云服务"], "hk00700":["模型","云服务"], "hk09888":["模型","云服务"],
  "usAMZN.OQ":["模型","云服务"], "usGOOGL.OQ":["模型","云服务"], "usMETA.OQ":["模型"],
  "usMSFT.OQ":["云服务"], "usNVDA.OQ":["芯片"], "usAVGO.OQ":["芯片"]
};
function roles([s,,m]){
  if (parts[s]) return [parts[s].stage];
  return business[s] || [m==="CN" ? "整机" : "模型"];
}
const stages = [...new Set(["模型","云服务","芯片","整机",...stocks.flatMap(roles)])];
const active = (field,key)=>!picked[field].size || picked[field].has(key);
const inStage = stock=>roles(stock).some(r=>active("stage",r));
function columns(){
  const cols = stocks.filter(c=>active("market",c[2]) && inStage(c));
  const preferred = new Set();
  for (const m of picked.maker){
    const primary=events.find(e=>e.maker===m && Object.keys(e.links).some(s=>!/^\d/.test(s)));
    if (primary) preferred.add(Object.keys(primary.links).find(s=>!/^\d/.test(s)));
  }
  const rank=([s])=>preferred.has(s)?0:1;
  return cols.sort((a,b)=>rank(a)-rank(b));
}

function choices(field){
  if(field==="maker") return series.map(m=>[m,brands[m]?m+" · "+brands[m]:m]);
  if(field==="market") return Object.entries(markets);
  if(field==="modality") return ["通用","视觉理解","图像","视频","音频"].map(v=>[v,v]);
  const values=field==="stage"?stages:[...new Set(events.map(e=>e.openness.status))];
  return values.map(v=>[v,v]);
}

const panels = [...document.querySelectorAll(".multi")];
function closeMenu(menu){
  menu.open=false;
  menu.querySelector("summary").focus({preventScroll:true});
}
function buildMenu(menu,title){
  const id=menu.id, options=choices(id), selected=picked[id];
  const weights=id==="openness"?'<button class="public">已公开权重</button>':"";
  menu.innerHTML=`<summary aria-label="${title}"><span></span></summary>
    <div class="popup"><div class="actions"><button class="clear">不限</button>${weights}<button class="done">完成</button></div>
    <div class="items">${options.map(([key,text])=>
      `<label><input type="checkbox" value="${esc(key)}"><span>${esc(text)}</span><small></small></label>`).join("")}</div></div>`;
  const sync=()=>{
    const names=options.filter(([k])=>selected.has(k)).map(([,n])=>n);
    const label=menu.querySelector("summary span");
    label.textContent=names.length===0 ? "全部"+title : names.length===1 ? names[0] : title+" · "+names.length+" 项";
    label.title=names.join("、") || "全部"+title;
    menu.classList.toggle("chosen",!!names.length);
    for(const box of menu.querySelectorAll("input")) box.checked=selected.has(box.value);
  };
  const update=()=>{sync();draw();};
  menu.onchange=ev=>{
    const el=ev.target;
    if(el.checked) selected.add(el.value); else selected.delete(el.value);
    update();
  };
  menu.querySelector(".clear").onclick=()=>{selected.clear();update();};
  menu.querySelector(".done").onclick=()=>closeMenu(menu);
  if(weights) menu.querySelector(".public").onclick=()=>{
    selected.clear();
    selected.add("开源许可"); selected.add("开放权重"); update();
  };
  menu.ontoggle=()=>{
    if(!menu.open) return;
    for(const other of panels) if(other!==menu) other.open=false;
    const popup=menu.querySelector(".popup");
    const box=menu.getBoundingClientRect();
    popup.style.left=Math.max(6,Math.min(box.left,innerWidth-popup.offsetWidth-6))+"px";
    popup.style.top=box.bottom+5+"px";
    popup.style.maxHeight=Math.max(130,innerHeight-box.bottom-15)+"px";
    for(const label of menu.querySelectorAll("label")){
      const v=label.querySelector("input").value;
      const n=id==="market" ? stocks.filter(c=>c[2]===v && inStage(c)).length :
        id==="stage" ? stocks.filter(c=>active("market",c[2]) && roles(c).includes(v)).length :
        events.filter(e=>(id==="openness"?e.openness.status:e[id])===v).length;
      label.querySelector("small").textContent=n+(["market","stage"].includes(id)?" 股":" 条");
    }
  };
  sync();
  return sync;
}
const refreshMenus=panels.map(el=>buildMenu(el,titles[el.id]));
function resetMenus(){
  for(const selection of Object.values(picked)) selection.clear();
  refreshMenus.forEach(sync=>sync());
}
for (const event of ["pointerdown","focusin"])
  document.addEventListener(event,ev=>panels.forEach(p=>{if (!p.contains(ev.target)) p.open=false;}));
document.addEventListener("keydown",ev=>{
  if(ev.key==="Escape") panels.filter(p=>p.open).forEach(closeMenu);
});
window.addEventListener("resize",()=>panels.forEach(p=>p.open=false));
