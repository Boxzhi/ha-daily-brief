/* Daily Brief scoped record editor, no global HA component patches. */
const KINDS={anniversaries:"纪念日管理",birthdays:"生日管理",growth:"成长记录"};
const MODES={elapsed:"累计天数",countdown:"倒计时",both:"累计与倒计时",anniversary:"仅当天提醒"};
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const pad=n=>String(n).padStart(2,"0");
const iso=(y,m,d)=>String(y).padStart(4,"0")+"-"+pad(m)+"-"+pad(d);
const parse=v=>{const p=String(v||"").split("-").map(Number);return p.length===3&&p.every(Number.isFinite)&&p[0]>0&&p[1]>0&&p[2]>0?p:null};
const clone=v=>JSON.parse(JSON.stringify(v));
const dateUTC=(y,m,d)=>{const t=new Date(0);t.setUTCFullYear(y,m-1,d);return t};
function solarMonth(y,m,today,future){
  const days=dateUTC(y,m+1,0).getUTCDate(),weekday=dateUTC(y,m,1).getUTCDay();
  let past=days;if(!future){past=0;for(let d=1;d<=days;d++)if(iso(y,m,d)<=today)past=d;}
  return {month:m,leap:false,days,past_days:past,weekday};
}
const styles=`
:host{display:block;height:100%;color:var(--primary-text-color);font-family:var(--paper-font-body1_-_font-family,inherit);font-size:14px}
*{box-sizing:border-box}
main{height:100%;overflow:auto;background:var(--primary-background-color);padding:16px}
.wrap{max-width:680px;margin:auto;padding-bottom:24px}
header,.bar,.row,.nav,.footer{display:flex;align-items:center;gap:8px}
header{margin-bottom:20px}h1{font-size:22px;margin:0;font-weight:600}h2{font-size:18px;margin:0}h3{font-size:16px;margin:0}
a{color:var(--primary-color);text-decoration:none}button,select,input{font:inherit;color:inherit}
button{cursor:pointer;border:0;border-radius:9px;padding:10px 13px;background:var(--secondary-background-color);color:var(--primary-text-color);min-height:40px}
button.primary{background:var(--primary-color);color:var(--text-primary-color,#fff)}
button:disabled{opacity:.45;cursor:not-allowed}button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:18px}.tabs button{flex:1;white-space:nowrap}.tabs button.active{background:var(--primary-color);color:var(--text-primary-color,#fff)}
.list{display:flex;flex-direction:column;gap:8px;margin:12px 0}.row{border:1px solid var(--divider-color);border-radius:12px;background:var(--card-background-color);padding:8px;min-height:58px}
.row.dragging{opacity:.55}.row.target{outline:2px solid var(--primary-color)}.handle{touch-action:none;cursor:grab;padding:7px;background:none;min-width:34px}
.item{flex:1;min-width:0}.item b,.item small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.item small,.muted{color:var(--secondary-text-color)}
.icon{padding:8px;min-width:38px;background:none;font-size:18px}.footer{justify-content:flex-end;flex-wrap:wrap;margin-top:16px}
dialog{color:var(--primary-text-color);background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:20px;padding:20px;width:min(460px,calc(100vw - 24px));max-height:86dvh;overflow:auto;box-shadow:0 12px 35px #0005}
dialog::backdrop{background:#0008}.fields{display:grid;gap:12px;margin:16px 0}label.field{display:grid;gap:5px}input:not([type=checkbox]),select{width:100%;border:1px solid var(--divider-color);background:var(--secondary-background-color);border-radius:8px;padding:9px;min-height:40px}
.check{display:flex;align-items:center;gap:8px;min-height:30px}.check input{accent-color:var(--primary-color);width:19px;height:19px}.date-button{display:flex;justify-content:space-between;width:100%;border:1px solid var(--divider-color)}
.nav{display:grid;grid-template-columns:36px 36px minmax(70px,1fr) minmax(65px,1fr) 36px 36px;gap:4px;margin:14px 0}.nav button{padding:6px;min-width:0}.nav select{padding:5px;min-width:0}
.calendar{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:3px;text-align:center}.calendar button{border-radius:50%;background:none;min-height:38px;padding:4px}.calendar .selected{background:var(--primary-color);color:var(--text-primary-color,#fff)}.calendar .weekday{padding:5px;color:var(--secondary-text-color)}
.error{color:var(--error-color,#d43c3c);margin:10px 0;white-space:pre-wrap}.notice{margin:10px 0;color:var(--secondary-text-color)}
@media(max-width:420px){main{padding:12px}dialog{padding:15px}.nav{grid-template-columns:30px 30px minmax(60px,1fr) minmax(55px,1fr) 30px 30px}.nav button{font-size:13px}}
`;
class DailyBriefRecords extends HTMLElement{
  constructor(){super();this.attachShadow({mode:"open"});this.kind="anniversaries";this.dirty=new Set();this.loading=false;this.error="";this._token=0;this._busy=false}
  set hass(h){this._hass=h;if(this.isConnected&&!this.snapshot&&!this.loading)this.load()}
  connectedCallback(){this.render();if(this._hass&&!this.snapshot&&!this.loading)this.load()}
  get root(){return this.shadowRoot}
  ws(type,extra={}){return this._hass.callWS({type:"daily_brief/"+type,...extra})}
  async load(){this.loading=true;this.error="";this.render();try{this.snapshot=await this.ws("records/get");this.draft=clone(this.snapshot.records);this.dirty.clear()}catch(e){this.error=e.message||"无法读取配置"}finally{this.loading=false;this.render()}}
  list(){return this.draft?.[this.kind]||[]}
  render(){
    this.root.innerHTML='<style>'+styles+'</style><main><div class="wrap"><header><a href="/config/integrations/integration/daily_brief" aria-label="返回集成">‹ 返回</a><h1>Daily Brief</h1></header><div class="tabs">'+Object.entries(KINDS).map(([k,n])=>'<button data-tab="'+k+'" class="'+(k===this.kind?'active':'')+'">'+n+'</button>').join("")+'</div><div class="bar"><h2>'+KINDS[this.kind]+'</h2></div><div id="body">'+(this.loading?"加载中…":this.snapshot?this.listMarkup():"<button id=retry>重新加载</button>")+'</div><div class="error" role="alert">'+esc(this.error)+'</div><div id="dialogs"></div></div></main>';
    this.root.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>{if(this._busy)return;this.kind=b.dataset.tab;this.error="";this.render()});
    this.root.querySelector("header a").onclick=e=>{if(this.dirty.size&&!confirm("尚有未提交的修改，确定离开？"))e.preventDefault()};
    const retry=this.root.querySelector("#retry");if(retry)retry.onclick=()=>this.load();
    if(this.snapshot&&!this.loading)this.bindList()
  }
  listMarkup(){return '<div class="list">'+this.list().map((r,i)=>'<div class="row" data-index="'+i+'"><button class="handle" aria-label="拖动排序，或按上下箭头" title="拖动排序">☰</button><div class="item"><b>'+esc(r.name)+'</b><small>'+esc((r.calendar==="lunar"?"农历 "+(r.leap?"闰 ":""):"")+r.date+(r.enabled===false?" · 已停用":""))+'</small></div><button class="icon edit" aria-label="编辑">✎</button><button class="icon delete" aria-label="删除">⌫</button></div>').join("")+'</div>'+(!this.list().length?'<p class="muted">暂无记录</p>':'')+'<button id="add">＋ 添加</button><div class="footer"><button id="discard" '+(!this.dirty.has(this.kind)||this._busy?'disabled':'')+'>放弃修改</button><button class="primary" id="save" '+(!this.dirty.has(this.kind)||this._busy?'disabled':'')+'>提交</button></div>'}
  bindList(){
    this.root.querySelector("#add").onclick=()=>{if(!this._busy)this.openEditor(-1)};
    this.root.querySelector("#save").onclick=()=>this.save();
    this.root.querySelector("#discard").onclick=()=>{this.draft[this.kind]=clone(this.snapshot.records[this.kind]);this.dirty.delete(this.kind);this.error="";this.render()};
    this.root.querySelectorAll(".row").forEach(row=>{
      const i=Number(row.dataset.index);
      row.querySelector(".edit").onclick=()=>{if(!this._busy)this.openEditor(i)};
      row.querySelector(".delete").onclick=()=>{if(!this._busy&&confirm("删除这条记录？")){this.list().splice(i,1);this.mark()}};
      const handle=row.querySelector(".handle");
      handle.onkeydown=e=>{if(["ArrowUp","ArrowDown"].includes(e.key)){e.preventDefault();this.move(i,i+(e.key==="ArrowUp"?-1:1))}};
      handle.onpointerdown=e=>{if(this._busy||e.button!==0)return;e.preventDefault();handle.setPointerCapture(e.pointerId);row.classList.add("dragging");let target=i;
        const move=ev=>{const rows=[...this.root.querySelectorAll(".row")];const main=this.root.querySelector("main"),bounds=main.getBoundingClientRect();if(ev.clientY<bounds.top+45)main.scrollTop-=20;if(ev.clientY>bounds.bottom-45)main.scrollTop+=20;let best=Infinity;rows.forEach((r,j)=>{const b=r.getBoundingClientRect(),dist=Math.abs(ev.clientY-(b.top+b.bottom)/2);if(dist<best){best=dist;target=j}});rows.forEach((r,j)=>r.classList.toggle("target",j===target&&j!==i))};
        const end=ev=>{handle.removeEventListener("pointermove",move);handle.removeEventListener("pointerup",end);handle.removeEventListener("pointercancel",end);row.classList.remove("dragging");this.root.querySelectorAll(".target").forEach(r=>r.classList.remove("target"));if(ev.type==="pointerup")this.move(i,target)};
        handle.addEventListener("pointermove",move);handle.addEventListener("pointerup",end);handle.addEventListener("pointercancel",end)
      }
    })
  }
  mark(){this.dirty.add(this.kind);this.error="";this.render()}
  move(from,to){if(this._busy||to<0||to>=this.list().length||from===to)return;const [r]=this.list().splice(from,1);this.list().splice(to,0,r);this.mark()}
  async save(){if(this._busy)return;const kind=this.kind;this._busy=true;this.render();try{const s=await this.ws("records/save",{kind,revision:this.snapshot.revisions[kind],records:this.list()});this.snapshot.records[kind]=s.records[kind];this.snapshot.revisions[kind]=s.revisions[kind];this.draft[kind]=clone(s.records[kind]);this.dirty.delete(kind);this.error=""}catch(e){this.error=e.message||"提交失败"}finally{this._busy=false;this.render()}}
  openEditor(index){
    this.editIndex=index;this.edit=index>=0?clone(this.list()[index]):{name:"",enabled:true,date:"",...(this.kind==="growth"?{age:true,days:false,weeks:false}:{calendar:"solar",leap:false,remind_days:this.kind==="birthdays"?30:365,...(this.kind==="birthdays"?{show_age:false}:{mode:"elapsed"})})};
    const area=this.root.querySelector("#dialogs");area.innerHTML='<dialog id="editor"></dialog><dialog id="picker"></dialog>';this.renderEditor();this.root.querySelector("#editor").showModal()
  }
  renderEditor(){
    const r=this.edit,kind=this.kind,dialog=this.root.querySelector("#editor");
    const check=(key,label)=>'<label class="check"><input type="checkbox" data-key="'+key+'" '+(r[key]?'checked':'')+'>'+label+'</label>';
    const select=(key,label,opts)=>'<label class="field">'+label+'<select data-key="'+key+'">'+Object.entries(opts).map(([k,v])=>'<option value="'+k+'" '+(r[key]===k?'selected':'')+'>'+v+'</option>').join("")+'</select></label>';
    dialog.innerHTML='<h2>'+(this.editIndex<0?"添加记录":"编辑记录")+'</h2><form id="edit-form"><div class="fields"><label class="field">名称或昵称<input data-key="name" maxlength="80" required value="'+esc(r.name)+'"></label>'+check("enabled","启用")+(kind==="growth"?"":select("calendar","日期类型",{solar:"公历",lunar:"农历"}))+'<label class="field">日期<button type="button" class="date-button" id="date">'+esc(r.date?(r.calendar==="lunar"?(r.leap?"农历闰月 ":"农历 "):"")+r.date:"选择日期")+'<span>▦</span></button></label>'+(kind==="growth"?check("age","实际年龄")+check("days","出生累计天数")+check("weeks","出生累计周数"):'<label class="field">提前提醒天数<input type="number" min="0" max="365" step="1" required data-key="remind_days" value="'+r.remind_days+'"></label>'+(kind==="birthdays"?check("show_age","生日当天显示年龄"):select("mode","展示方式",MODES)))+'</div><div class="error" id="edit-error" role="alert"></div><div class="footer"><button type="button" id="cancel-edit">取消</button><button type="submit" class="primary" id="confirm-edit">保存</button></div></form>';
    dialog.querySelectorAll("[data-key]").forEach(el=>{const set=()=>{const k=el.dataset.key;const old=r[k];r[k]=el.type==="checkbox"?el.checked:el.type==="number"?Number(el.value):el.value;if(k==="calendar"&&old!==r[k]){r.date="";r.leap=false;this.renderEditor()}};el.addEventListener(el.tagName==="SELECT"?"change":"input",set)});
    dialog.querySelector("#date").onclick=()=>this.openPicker();dialog.querySelector("#cancel-edit").onclick=()=>dialog.close();
    dialog.querySelector("#edit-form").onsubmit=async e=>{e.preventDefault();const error=dialog.querySelector("#edit-error");if(!r.date){error.textContent="请选择有效日期";return}const btn=dialog.querySelector("#confirm-edit");btn.disabled=true;try{const value=await this.ws("records/validate",{kind,record:r});if(!dialog.open||!dialog.isConnected)return;if(this.editIndex<0)this.list().push(value);else this.list()[this.editIndex]=value;dialog.close();this.mark()}catch(ex){error.textContent=ex.message||"记录无效";btn.disabled=false}}
  }
  openPicker(){
    const r=this.edit,today=this.snapshot.today,p=parse(r.date)||parse(today);
    this.cal={year:p[0],month:p[1],leap:!!r.leap,day:r.date?p[2]:null,lunar:r.calendar==="lunar",future:this.kind==="anniversaries",months:[],loading:false,error:"",today};
    const dialog=this.root.querySelector("#picker");dialog.showModal();this.refreshCalendar()
  }
  async refreshCalendar(){
    const c=this.cal,token=++this._token;
    if(c.lunar){c.loading=true;c.error="";this.renderPicker();try{const months=await this.ws("calendar/lunar",{year:c.year});if(token!==this._token||c!==this.cal)return;c.months=months;let match=months.find(m=>m.month===c.month&&m.leap===c.leap);if(!match){match=months.find(m=>m.month===c.month&&!m.leap)||months[0];if(match){c.month=match.month;c.leap=match.leap;c.day=null}}}catch(e){if(token!==this._token||c!==this.cal)return;c.error=e.message||"无法获取农历月份";c.months=[]}c.loading=false}else{c.months=Array.from({length:12},(_,i)=>solarMonth(c.year,i+1,c.today,c.future))}
    if(token!==this._token||c!==this.cal)return;this.renderPicker()
  }
  renderPicker(){
    const c=this.cal,d=this.root.querySelector("#picker");if(!d?.open)return;
    const month=c.months.find(m=>m.month===c.month&&m.leap===c.leap);
    const limit=month?(c.future?month.days:month.past_days):0,valid=!!(c.day&&c.day<=limit&&!c.loading&&!c.error);
    const maxYear=c.future?Math.max(2099,c.year):Math.max(parse(c.today)[0],c.year),minYear=c.lunar?1900:Math.min(1900,c.year);
    const years=Array.from({length:maxYear-minYear+1},(_,i)=>minYear+i);
    const mOpts=c.months.map(m=>'<option value="'+m.month+':'+Number(m.leap)+'" '+(m.month===c.month&&m.leap===c.leap?'selected':'')+'>'+(m.leap?"闰":"")+m.month+'月</option>').join("");
    d.innerHTML='<h2>选择'+(c.lunar?"农历":"公历")+'日期</h2><div class="nav"><button id="prev-y" title="上一年" aria-label="上一年" '+(c.year<=minYear?'disabled':'')+'>«</button><button id="prev-m" aria-label="上一月">‹</button><select id="year" aria-label="年份">'+years.map(y=>'<option '+(y===c.year?'selected':'')+' value="'+y+'">'+y+'年</option>').join("")+'</select><select id="month" aria-label="月份" '+(c.loading?'disabled':'')+'>'+mOpts+'</select><button id="next-m" aria-label="下一月">›</button><button id="next-y" title="下一年" aria-label="下一年" '+(c.year>=maxYear?'disabled':'')+'>»</button></div>'+(c.loading?'<p>加载农历…</p>':c.error?'<p class="error">'+esc(c.error)+'</p><button id="retry-calendar">重试</button>':month?'<div class="calendar">'+["日","一","二","三","四","五","六"].map(x=>'<span class="weekday">'+x+'</span>').join("")+Array.from({length:month.weekday},()=>"<span></span>").join("")+Array.from({length:month.days},(_,i)=>'<button data-day="'+(i+1)+'" class="'+(c.day===i+1?'selected':'')+'" '+(i+1>limit?'disabled':'')+'>'+(i+1)+'</button>').join("")+'</div>':"")+'<div class="footer"><button id="cancel-picker">取消</button><button class="primary" id="ok-picker" '+(!valid?'disabled':'')+'>确定</button></div>';
    const year=y=>{if(y<minYear||y>maxYear)return;c.year=y;c.day=null;if(c.lunar)c.months=[];this.refreshCalendar()};
    const moveMonth=delta=>{if(c.loading||!c.months.length)return;const i=c.months.findIndex(m=>m.month===c.month&&m.leap===c.leap),next=c.months[i+delta];c.day=null;if(next){c.month=next.month;c.leap=next.leap;this.renderPicker()}else{const y=c.year+delta;if(y<minYear||y>maxYear)return;c.month=delta<0?12:1;c.leap=false;year(y)}};
    d.querySelector("#prev-y").onclick=()=>year(c.year-1);d.querySelector("#next-y").onclick=()=>year(c.year+1);d.querySelector("#prev-m").onclick=()=>moveMonth(-1);d.querySelector("#next-m").onclick=()=>moveMonth(1);d.querySelector("#year").onchange=e=>year(Number(e.target.value));d.querySelector("#month").onchange=e=>{const [m,l]=e.target.value.split(":").map(Number);c.month=m;c.leap=!!l;c.day=null;this.renderPicker()};
    d.querySelectorAll("[data-day]").forEach(b=>b.onclick=()=>{c.day=Number(b.dataset.day);this.renderPicker()});
    const retry=d.querySelector("#retry-calendar");if(retry)retry.onclick=()=>this.refreshCalendar();
    d.querySelector("#cancel-picker").onclick=()=>{++this._token;d.close()};d.querySelector("#ok-picker").onclick=()=>{if(!valid)return;this.edit.date=iso(c.year,c.month,c.day);this.edit.leap=c.lunar&&c.leap;d.close();this.renderEditor()}
  }
}
if(!customElements.get("daily-brief-records"))customElements.define("daily-brief-records",DailyBriefRecords);
