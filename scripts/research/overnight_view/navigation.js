const $ = id => document.getElementById(id);
const svg = name => icons[name] || '';
const esc = x => String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const pct = x => x == null ? '待核' : (x*100).toFixed(2)+'%';
const cash = x => x.toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2});
const diff = x => (x>0 ? '+' : '')+pct(x);
const label = {buy:'买入',sell:'卖出',skip:'跳过'};
const titles = {plan:'隔日交易计划',archive:'交易记录',test:'策略检验'};
const plans = DATA.plans;
const days = plans.map(p=>p.date);
const end = days.length-1;
let index=end;
let tab='plan';
function navigate(page, i=index){
  tab = page;
  index = Math.min(end,Math.max(0,i));
  document.querySelector('h1').textContent=titles[page];
  document.querySelectorAll('nav button').forEach(el=>{
    el.setAttribute('aria-pressed',String(el.dataset.page===page));
    $(el.dataset.page).hidden = page!==el.dataset.page;
  });
  $('controls').hidden=page!=='plan';
  $('warning').hidden=true;
  if(page==='plan') display();
  if(page==='archive') archive();
  if(page==='test') evidence();
}
function start(){
  $('logo').innerHTML=svg('chart-candlestick');
  for(const [k,v] of Object.entries({prev:'chevron-left',next:'chevron-right',export:'download'})){
    $(k).innerHTML=svg(v);
  }
  $('date').min=days[0];
  $('date').max=days[end];
  $('date').onchange=e=>{
    const d=e.target.value;
    const i=days.indexOf(d);
    if(i>=0) return navigate('plan',i);
    $('date').value=days[index];
    $('warning').hidden=false;
    $('warning').textContent='所选日期没有交易计划，保留原日期。';
  };
  $('prev').onclick=()=>navigate('plan',index-1);
  $('next').onclick=()=>navigate('plan',index+1);
  $('latest').onclick=()=>navigate('plan',end);
  $('export').onclick=download;
  document.addEventListener('click',e=>{
    const b=e.target.closest('button');
    if(!b) return;
    if(b.dataset.page || b.dataset.show) navigate(b.dataset.page||b.dataset.show);
    if(b.dataset.day){
      navigate('plan',Number(b.dataset.day));
      window.scrollTo(0,0);
    }
  });
  navigate('plan');
}
