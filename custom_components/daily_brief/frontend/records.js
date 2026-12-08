/* Daily Brief scoped record editor, no global HA component patches. */
const KINDS={anniversaries:"纪念日管理",birthdays:"生日管理",growth:"成长记录"};
const SECTIONS={basic:"基础设置",weather:"天气设置",...KINDS,modules:"消息模块管理",notification:"通知设置",preview:"消息预览"};
const GROUPS=[["基础配置",["basic","weather"]],["个人记录",["anniversaries","birthdays","growth"]],["消息配置",["modules","notification","preview"]]];
const MODULES={date:"日期及星期",weather:"天气信息",alerts:"天气异常提醒",advice:"生活建议",anniversaries:"纪念日",birthdays:"生日提醒",growth:"成长记录"};
function firstWeekday(locale){
  const weekdays=["sunday","monday","tuesday","wednesday","thursday","friday","saturday"];
  const explicit=weekdays.indexOf(locale?.first_weekday);
  if(explicit>=0)return explicit;
  try{
    const language=new Intl.Locale(locale?.language||"zh-CN");
    const info=language.getWeekInfo?.()||language.weekInfo;
    if(Number.isInteger(info?.firstDay))return info.firstDay%7;
    const region=language.maximize().region;
    if(["AF","BH","DJ","DZ","EG","IQ","IR","JO","KW","LY","OM","QA","SD","SY"].includes(region))return 6;
    if(["US","CA","JP","TW","HK","MO","PH","BR","MX","IN","IL","SA","KR","SG","TH","ID","AU","NZ"].includes(region))return 0;
  }catch(e){/* default to Monday if locale unavailable */}
  return 1;
}
const WEATHER={current:"当前天气",today:"今日预报",feels_like:"体感温度",humidity:"湿度",wind:"风向风力",rain:"降雨提醒",cooling:"降温提醒",air:"PM2.5异常",uv:"紫外线异常",visibility:"能见度异常",sun:"日出日落"};
const icons={back:"arrow-left",next:"chevron-right",prev:"chevron-left",first:"chevron-double-left",last:"chevron-double-right",drag:"drag-horizontal-variant",edit:"pencil-outline",delete:"trash-can-outline",plus:"plus",close:"close",calendar:"calendar",basic:"cog-outline",weather:"weather-partly-cloudy",anniversaries:"heart-outline",birthdays:"cake-variant-outline",growth:"baby-face-outline",modules:"format-list-bulleted",notification:"bell-outline",preview:"message-text-outline"};
const icon=name=>'<ha-icon icon="mdi:'+icons[name]+'" aria-hidden="true"></ha-icon>';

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
.group{margin:0 0 20px}.group-title{color:var(--secondary-text-color);font-size:13px;font-weight:500;margin:12px 0 8px}.group-list{border:1px solid var(--divider-color);border-radius:12px;background:var(--card-background-color);overflow:hidden}.entry{display:flex;align-items:center;gap:14px;width:100%;text-align:left;background:none;border-radius:0;min-height:54px;padding:12px 16px}.entry+.entry{border-top:1px solid var(--divider-color)}.entry span{flex:1}.entry small,.entry ha-icon{color:var(--secondary-text-color)}.icon,.handle,.date-button,#add{display:inline-flex;align-items:center;justify-content:center;gap:5px}.date-button{justify-content:space-between}.settings{max-width:100%;padding:16px;background:var(--card-background-color);border-radius:12px;border:1px solid var(--divider-color)}.switch-line{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:40px}.toggle{appearance:none;width:var(--ha-switch-width,48px);height:var(--ha-switch-size,24px);border-radius:999px;background:var(--ha-switch-background-color,var(--ha-color-fill-disabled-quiet-resting,#777));border:1px solid var(--ha-switch-border-color,var(--ha-color-border-neutral-normal,transparent));position:relative;cursor:pointer;flex:none;margin:0;box-sizing:border-box}.toggle:before{content:"";position:absolute;width:var(--ha-switch-thumb-size,18px);height:var(--ha-switch-thumb-size,18px);border-radius:50%;left:2px;top:50%;transform:translateY(-50%);background:var(--ha-switch-thumb-background-color,var(--ha-color-on-neutral-normal,#fff));box-shadow:var(--ha-switch-thumb-box-shadow,var(--ha-box-shadow-s,none))}.toggle:checked{background:var(--ha-switch-checked-background-color,var(--ha-color-fill-primary-normal-resting,var(--primary-color)));border-color:var(--ha-switch-checked-border-color,var(--ha-color-border-primary-loud,transparent))}.toggle:checked:before{left:auto;right:2px;background:var(--ha-switch-checked-thumb-background-color,var(--ha-color-on-primary-normal,#fff))}.toggle:disabled{opacity:.3;cursor:not-allowed}.module-list{margin:0}.row .toggle{margin:0 4px 0 0}.check .toggle{width:var(--ha-switch-width,48px);height:var(--ha-switch-size,24px)}.check{justify-content:space-between}.footer [hidden]{display:none!important}.week{display:flex;gap:5px;flex-wrap:wrap}.week label{flex:1;min-width:32px;position:relative}.week input{position:absolute;opacity:0}.week span{display:block;text-align:center;border-radius:10px;padding:12px 4px;background:var(--secondary-background-color)}.week input:checked+span{background:var(--primary-color);color:var(--text-primary-color,#fff)}.week input:focus-visible+span{outline:2px solid var(--primary-color)}textarea{font:inherit;color:inherit;background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:8px;padding:10px;width:100%;resize:vertical}.preview{background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:12px;padding:18px}.message{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7;margin-top:12px}dialog:focus{outline:none}dialog .footer button{border-radius:24px}dialog .footer button:not(.primary){background:transparent;color:var(--primary-color)}.picker-heading{display:flex;gap:12px;align-items:center}.picker-heading small{color:var(--secondary-text-color)}hr{border:0;border-top:1px solid var(--divider-color);margin:12px 0}.nav button{display:flex;align-items:center;justify-content:center;background:none}.nav ha-icon{--mdc-icon-size:20px}.calendar button{aspect-ratio:1;max-height:44px;width:100%;max-width:44px;margin:auto}.calendar button:disabled{opacity:.25}.nav select{border:0;background:var(--secondary-background-color)}@media(max-width:420px){main{padding:12px}dialog{padding:15px}.nav{grid-template-columns:30px 30px minmax(60px,1fr) minmax(55px,1fr) 30px 30px}.nav button{font-size:13px}}
`;
class DailyBriefRecords extends HTMLElement{
  constructor(){super();this.attachShadow({mode:"open"});this.kind="home";this.dirty=new Set();this.loading=false;this.error="";this._token=0;this._busy=false;this.previewData=null;this.previewStatus=""}
  set hass(h){this._hass=h;if(this.isConnected&&!this.snapshot&&!this.loading)this.load()}
  connectedCallback(){this.render();if(this._hass&&!this.snapshot&&!this.loading)this.load()}
  get root(){return this.shadowRoot}
  ws(type,extra={}){return this._hass.callWS({type:"daily_brief/"+type,...extra})}
  async load(){this.loading=true;this.error="";this.render();try{this.snapshot=await this.ws("records/get");this.draft=clone(this.snapshot.records);this.settingDraft=clone(this.snapshot.settings||{});this.extraText=undefined;this.dirty.clear()}catch(e){this.error=e.message||"无法读取配置"}finally{this.loading=false;this.render()}}
  list(){return this.draft?.[this.kind]||[]}
  render(){
    const ready=!!this.snapshot&&!this.loading,home=this.kind==="home";
    const body=this.loading?"加载中…":!ready?"<button id=retry>重新加载</button>":home?this.homeMarkup():KINDS[this.kind]?this.listMarkup():this.kind==="preview"?this.previewMarkup():this.settingsMarkup();
    this.root.innerHTML='<style>'+styles+'</style><main><div class="wrap"><header><button class="icon" id="back" aria-label="返回">'+icon("back")+'</button><h1>'+esc(home?"Daily Brief":SECTIONS[this.kind])+'</h1></header><div id="body">'+body+'</div><div class="error" role="alert">'+esc(this.error)+'</div><div id="dialogs"></div></div></main>';
    this.root.querySelector("#back").onclick=()=>{if(this._busy)return;if(!home){this.navigate("home");return}if(this.dirty.size&&!confirm("尚有未提交的修改，确定离开？"))return;location.href="/config/integrations/integration/daily_brief"};
    const retry=this.root.querySelector("#retry");if(retry)retry.onclick=()=>this.load();
    if(!ready)return;
    if(home)this.root.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>this.navigate(b.dataset.tab));
    else if(KINDS[this.kind])this.bindList();
    else if(this.kind==="preview")this.bindPreview();
    else this.bindSettings();
  }
  navigate(kind){if(this._busy)return;this.kind=kind;this.error="";this.previewStatus="";this.render();if(kind==="preview")this.generatePreview()}
  homeMarkup(){return GROUPS.map(([title,keys])=>'<div class="group"><div class="group-title">'+title+'</div><div class="group-list">'+keys.map(k=>'<button class="entry" data-tab="'+k+'">'+icon(k)+'<span>'+SECTIONS[k]+'</span>'+(this.dirty.has(k)?'<small>未保存</small>':'')+icon("next")+'</button>').join("")+'</div></div>').join("")}
  settingsMarkup(){
    const k=this.kind,r=this.settingDraft[k];if(!r)return '<button id="retry">重新加载</button>';
    const chk=(key,label,checked)=>'<label class="switch-line"><span>'+label+'</span><input class="toggle" type="checkbox" data-setting="'+key+'" '+(checked?'checked':'')+'></label>';
    const input=(key,label,type="text")=>'<label class="field">'+label+'<input data-setting="'+key+'" type="'+type+'" '+(type==="number"?'step="any"':'')+' value="'+esc(type==="time"?String(r[key]||"").slice(0,5):r[key])+'"></label>';
    const select=(key,label,opts)=>'<label class="field">'+label+'<select data-setting="'+key+'">'+Object.entries(opts).map(([v,n])=>'<option value="'+esc(v)+'" '+(r[key]===v?'selected':'')+'>'+esc(n)+'</option>').join("")+'</select></label>';
    const multi=(key,opts)=>Object.entries(opts).map(([v,label])=>'<label class="switch-line"><span>'+esc(label)+'</span><input class="toggle" type="checkbox" data-multi="'+key+'" data-value="'+esc(v)+'" '+((r[key]||[]).includes(v)?'checked':'')+'></label>').join("");
    let content="";
    if(k==="basic")content=chk("auto","自动推送",r.auto)+input("title","消息标题")+input("send_time","推送时间","time")+'<small class="muted">HA 系统时区：'+esc(this.snapshot.time_zone)+'</small><div class="group-title">推送日期</div><div class="week">'+["一","二","三","四","五","六","日"].map((x,i)=>'<label><input type="checkbox" data-multi="weekdays" data-value="'+i+'" '+(r.weekdays.includes(String(i))?'checked':'')+'><span>'+x+'</span></label>').join("")+'</div>'+chk("catchup","错过后补发",r.catchup)+(r.catchup?input("catchup_until","最晚补发时间","time"):"");
    if(k==="weather")content=chk("use_home","使用 HA 家庭位置",r.use_home)+(r.use_home?"":input("latitude","纬度","number")+input("longitude","经度","number"))+input("place","地区显示名称（可选）")+'<div class="group-title">天气信息</div>'+multi("weather_fields",Object.fromEntries(Object.entries(WEATHER).filter(([key])=>["current","today","feels_like","humidity","wind","sun"].includes(key))))+'<div class="group-title">异常提醒</div>'+multi("weather_fields",Object.fromEntries(Object.entries(WEATHER).filter(([key])=>["rain","cooling","air","uv","visibility"].includes(key))));
    if(k==="modules")content='<div class="list">'+r.module_order.map((v,i)=>'<div class="row" data-index="'+i+'"><button class="handle" aria-label="拖动排序，或按上下箭头">'+icon("drag")+'</button><div class="item">'+esc(MODULES[v])+'</div><input aria-label="'+esc(MODULES[v])+'" class="toggle" type="checkbox" data-multi="modules" data-value="'+v+'" '+(r.modules.includes(v)?'checked':'')+'></div>').join("")+'</div>';
    if(k==="notification"){
      content=select("channel","通知方式",{none:"未配置 / 禁用",entity:"通知实体",action:"通知动作",script:"自定义脚本"});
      if(r.channel==="entity"){
        const entities=Object.fromEntries(Object.entries(this._hass.states||{}).filter(([id])=>id.startsWith("notify.")).map(([id,s])=>[id,(s.attributes?.friendly_name||id)+" · "+id]));
        for(const id of r.notify_entities||[])if(!entities[id])entities[id]=id;
        content+='<div class="group-title">通知实体</div>'+multi("notify_entities",entities)+chk("include_title","传递标题",r.include_title);
      }else if(r.channel!=="none"){
        const domain=r.channel==="script"?"script":"notify",actions=this.snapshot.notification_actions?.[domain]||[];
        const opts={"":"请选择"};for(const a of actions)opts[a]=a;if(r.notification_action&&!opts[r.notification_action])opts[r.notification_action]=r.notification_action;
        content+=select("notification_action","通知动作",opts)+input("message_field","消息参数名称")+input("title_field","标题参数名称（空白不传）");
      }
      if(r.channel!=="none")content+='<label class="field">附加参数（JSON 对象）<textarea id="extra" rows="4" spellcheck="false">'+esc(this.extraText??JSON.stringify(r.notification_data||{},null,2))+'</textarea></label>';
    }
    return (k==="modules"?'<div class="module-list">'+content+'</div>':'<div class="settings fields">'+content+'</div>')+this.footerMarkup();
  }
  footerMarkup(){return '<div class="footer"><button id="discard" '+(!this.dirty.has(this.kind)?'hidden ':'')+(this._busy?'disabled':'')+'>放弃修改</button><button class="primary" id="save" '+(!this.dirty.has(this.kind)||this._busy?'disabled':'')+'>保存</button></div>'}
  bindSettings(){
    const r=this.settingDraft[this.kind],dirty=()=>{this.dirty.add(this.kind);this.error="";for(const id of ["#save","#discard"]){const b=this.root.querySelector(id);if(b){b.disabled=false;b.hidden=false}}};
    if(!r)return;
    this.root.querySelectorAll("[data-setting]").forEach(el=>{const key=el.dataset.setting;el.addEventListener(el.type==="checkbox"||el.tagName==="SELECT"?"change":"input",()=>{if(this._busy)return;const old=r[key];r[key]=el.type==="checkbox"?el.checked:el.type==="number"?(el.value===""?null:Number(el.value)):el.value;if(key==="channel"&&old!==r[key]){const domain=r.channel==="script"?"script":"notify";if(!String(r.notification_action||"").startsWith(domain+"."))r.notification_action=""}dirty();if(["channel","catchup","use_home"].includes(key))this.render()})});
    this.root.querySelectorAll("[data-multi]").forEach(el=>el.onchange=()=>{if(this._busy)return;const key=el.dataset.multi,v=el.dataset.value;const list=r[key]||[];r[key]=el.checked?[...list.filter(x=>x!==v),v]:list.filter(x=>x!==v);dirty()});
    const extra=this.root.querySelector("#extra");if(extra)extra.oninput=()=>{this.extraText=extra.value;dirty()};
    this.root.querySelector("#discard").onclick=()=>{this.settingDraft[this.kind]=clone(this.snapshot.settings[this.kind]);this.dirty.delete(this.kind);if(this.kind==="notification")this.extraText=undefined;this.error="";this.render()};
    this.root.querySelector("#save").onclick=()=>this.saveSettings();
    if(this.kind==="modules")this.root.querySelectorAll(".row").forEach(row=>this.bindDrag(row,Number(row.dataset.index)));
  }
  async saveSettings(){if(this._busy)return;const section=this.kind,data=clone(this.settingDraft[section]);if(section==="notification"&&data.channel!=="none"){try{if(this.extraText!==undefined)data.notification_data=JSON.parse(this.extraText);if(!data.notification_data||Array.isArray(data.notification_data)||typeof data.notification_data!=="object")throw Error()}catch(e){this.error="附加参数必须是有效 JSON 对象";this.render();return}}
    this._busy=true;this.render();try{const s=await this.ws("settings/save",{section,revision:this.snapshot.settings_revisions[section],settings:data});this.snapshot.settings[section]=s.settings[section];this.snapshot.settings_revisions[section]=s.settings_revisions[section];this.settingDraft[section]=clone(s.settings[section]);if(section==="notification")this.extraText=undefined;this.dirty.delete(section);this.error=""}catch(e){this.error=e.message||"保存失败"}finally{this._busy=false;this.render()}}
  previewMarkup(){return (this.dirty.size?'<p class="notice">预览及发送使用已保存配置，未保存的修改不会生效。</p>':'')+'<div class="preview">'+(this.previewData?'<h2>'+esc(this.previewData.title)+'</h2><div class="message">'+esc(this.previewData.message)+'</div>':'<p class="muted">暂无预览</p>')+'</div><div class="notice" role="status">'+esc(this.previewStatus)+'</div><div class="footer"><button id="generate" '+(this._busy?'disabled':'')+'>重新生成</button><button class="primary" id="send" '+(this._busy||!this.previewData?.message||this.snapshot.settings?.notification?.channel==="none"?'disabled':'')+'>手动发送</button></div>'}
  bindPreview(){this.root.querySelector("#generate").onclick=()=>this.generatePreview();this.root.querySelector("#send").onclick=()=>this.sendPreview()}
  async generatePreview(){if(this._busy)return;this._busy=true;this.error="";this.previewStatus="正在生成…";this.previewData=null;this.render();try{this.previewData=await this.ws("preview");this.previewStatus=""}catch(e){this.error=e.message||"预览生成失败";this.previewStatus=""}finally{this._busy=false;this.render()}}
  async sendPreview(){if(this._busy||!confirm("确认立即发送一条每日早报？手动发送可能重复。"))return;this._busy=true;this.error="";this.previewStatus="正在发送…";this.render();try{const result=await this.ws("send",{confirmed:true});this.previewStatus=result.status==="dispatched"?"通知动作已执行，请核实接收端":"请核实通知状态："+result.status}catch(e){this.error=e.message||"发送结果不确定，请先核实接收端";this.previewStatus=""}finally{this._busy=false;this.render()}}
  listMarkup(){return '<div class="list">'+this.list().map((r,i)=>'<div class="row" data-index="'+i+'">'+(this.list().length>1?'<button class="handle" aria-label="拖动排序，或按上下箭头" title="拖动排序">'+icon("drag")+'</button>':'')+'<div class="item"><b>'+esc(r.name)+'</b><small>'+esc((r.calendar==="lunar"?"农历 "+(r.leap?"闰 ":""):"")+r.date+(r.enabled===false?" · 已停用":""))+'</small></div><button class="icon edit" aria-label="编辑">'+icon("edit")+'</button><button class="icon delete" aria-label="删除">'+icon("delete")+'</button></div>').join("")+'</div>'+(!this.list().length?'<p class="muted">暂无记录</p>':'')+'<button id="add">'+icon("plus")+' 添加</button>'+this.footerMarkup()}
  bindList(){
    this.root.querySelector("#add").onclick=()=>{if(!this._busy)this.openEditor(-1)};
    this.root.querySelector("#save").onclick=()=>this.save();
    this.root.querySelector("#discard").onclick=()=>{this.draft[this.kind]=clone(this.snapshot.records[this.kind]);this.dirty.delete(this.kind);this.error="";this.render()};
    this.root.querySelectorAll(".row").forEach(row=>{
      const i=Number(row.dataset.index);
      row.querySelector(".edit").onclick=()=>{if(!this._busy)this.openEditor(i)};
      row.querySelector(".delete").onclick=()=>{if(!this._busy&&confirm("删除这条记录？")){this.list().splice(i,1);this.mark()}};
      this.bindDrag(row,i);
    })
  }
  bindDrag(row,i){
      const handle=row.querySelector(".handle");
      if(!handle)return;
      handle.onkeydown=e=>{if(["ArrowUp","ArrowDown"].includes(e.key)){e.preventDefault();this.move(i,i+(e.key==="ArrowUp"?-1:1))}};
      handle.onpointerdown=e=>{if(this._busy||e.button!==0)return;e.preventDefault();handle.setPointerCapture(e.pointerId);row.classList.add("dragging");let target=i;
        const move=ev=>{const rows=[...this.root.querySelectorAll(".row")];const main=this.root.querySelector("main"),bounds=main.getBoundingClientRect();if(ev.clientY<bounds.top+45)main.scrollTop-=20;if(ev.clientY>bounds.bottom-45)main.scrollTop+=20;let best=Infinity;rows.forEach((r,j)=>{const b=r.getBoundingClientRect(),dist=Math.abs(ev.clientY-(b.top+b.bottom)/2);if(dist<best){best=dist;target=j}});rows.forEach((r,j)=>r.classList.toggle("target",j===target&&j!==i))};
        const end=ev=>{handle.removeEventListener("pointermove",move);handle.removeEventListener("pointerup",end);handle.removeEventListener("pointercancel",end);row.classList.remove("dragging");this.root.querySelectorAll(".target").forEach(r=>r.classList.remove("target"));if(ev.type==="pointerup")this.move(i,target)};
        handle.addEventListener("pointermove",move);handle.addEventListener("pointerup",end);handle.addEventListener("pointercancel",end)
      }
  }
  mark(){this.dirty.add(this.kind);this.error="";this.render()}
  move(from,to){const list=this.kind==="modules"?this.settingDraft.modules.module_order:this.list();if(this._busy||to<0||to>=list.length||from===to)return;const [r]=list.splice(from,1);list.splice(to,0,r);this.mark()}
  async save(){if(this._busy)return;const kind=this.kind;this._busy=true;this.render();try{const s=await this.ws("records/save",{kind,revision:this.snapshot.revisions[kind],records:this.list()});this.snapshot.records[kind]=s.records[kind];this.snapshot.revisions[kind]=s.revisions[kind];this.draft[kind]=clone(s.records[kind]);this.dirty.delete(kind);this.error=""}catch(e){this.error=e.message||"提交失败"}finally{this._busy=false;this.render()}}
  openEditor(index){
    this.editIndex=index;this.edit=index>=0?clone(this.list()[index]):{name:"",enabled:true,date:"",...(this.kind==="growth"?{age:true,days:false,weeks:false}:{calendar:"solar",leap:false,remind_days:this.kind==="birthdays"?30:365,...(this.kind==="birthdays"?{show_age:false}:{mode:"elapsed"})})};
    const area=this.root.querySelector("#dialogs");area.innerHTML='<dialog id="editor"></dialog><dialog id="picker"></dialog>';this.renderEditor();this.root.querySelector("#editor").showModal()
  }
  renderEditor(){
    const r=this.edit,kind=this.kind,dialog=this.root.querySelector("#editor");
    const check=(key,label)=>'<label class="check"><span>'+label+'</span><input class="toggle" type="checkbox" data-key="'+key+'" '+(r[key]?'checked':'')+'></label>';
    const select=(key,label,opts)=>'<label class="field">'+label+'<select data-key="'+key+'">'+Object.entries(opts).map(([k,v])=>'<option value="'+k+'" '+(r[key]===k?'selected':'')+'>'+v+'</option>').join("")+'</select></label>';
    dialog.innerHTML='<h2>'+(this.editIndex<0?"添加记录":"编辑记录")+'</h2><form id="edit-form"><div class="fields"><label class="field">名称或昵称<input data-key="name" maxlength="80" required value="'+esc(r.name)+'"></label>'+check("enabled","启用")+(kind==="growth"?"":select("calendar","日期类型",{solar:"公历",lunar:"农历"}))+'<label class="field">日期<button type="button" class="date-button" id="date">'+esc(r.date?(r.calendar==="lunar"?(r.leap?"农历闰月 ":"农历 "):"")+r.date:"选择日期")+''+icon("calendar")+'</button></label>'+(kind==="growth"?check("age","实际年龄")+check("days","出生累计天数")+check("weeks","出生累计周数"):'<label class="field">提前提醒天数<input type="number" min="0" max="365" step="1" required data-key="remind_days" value="'+r.remind_days+'"></label>'+(kind==="birthdays"?check("show_age","生日当天显示年龄"):select("mode","展示方式",MODES)))+'</div><div class="error" id="edit-error" role="alert"></div><div class="footer"><button type="button" id="cancel-edit">取消</button><button type="submit" class="primary" id="confirm-edit">保存</button></div></form>';
    dialog.querySelectorAll("[data-key]").forEach(el=>{const set=()=>{const k=el.dataset.key;const old=r[k];r[k]=el.type==="checkbox"?el.checked:el.type==="number"?Number(el.value):el.value;if(k==="calendar"&&old!==r[k]){r.date="";r.leap=false;this.renderEditor()}};el.addEventListener(el.tagName==="SELECT"?"change":"input",set)});
    dialog.querySelector("#date").onclick=()=>this.openPicker();dialog.querySelector("#cancel-edit").onclick=()=>dialog.close();
    dialog.querySelector("#edit-form").onsubmit=async e=>{e.preventDefault();const error=dialog.querySelector("#edit-error");if(!r.date){error.textContent="请选择有效日期";return}const btn=dialog.querySelector("#confirm-edit");btn.disabled=true;try{const value=await this.ws("records/validate",{kind,record:r});if(!dialog.open||!dialog.isConnected)return;if(this.editIndex<0)this.list().push(value);else this.list()[this.editIndex]=value;dialog.close();this.mark()}catch(ex){error.textContent=ex.message||"记录无效";btn.disabled=false}}
  }
  openPicker(){
    const r=this.edit,today=this.snapshot.today,p=parse(r.date)||parse(today);
    this.cal={year:p[0],month:p[1],leap:!!r.leap,day:r.date?p[2]:(r.calendar==="lunar"?null:p[2]),lunar:r.calendar==="lunar",future:this.kind==="anniversaries",months:[],loading:false,error:"",today};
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
    if(month&&c.day>month.days)c.day=null;const limit=month?(c.future?month.days:month.past_days):0,valid=!!(c.day&&c.day<=limit&&!c.loading&&!c.error);
    const maxYear=c.future?Math.max(2099,c.year):Math.max(parse(c.today)[0],c.year),minYear=c.lunar?1900:Math.min(1900,c.year);
    const years=Array.from({length:maxYear-minYear+1},(_,i)=>minYear+i);
    const mOpts=c.months.map(m=>'<option value="'+m.month+':'+Number(m.leap)+'" '+(m.month===c.month&&m.leap===c.leap?'selected':'')+'>'+(m.leap?"闰":"")+m.month+'月</option>').join("");
    const start=firstWeekday(this._hass?.locale),week=["日","一","二","三","四","五","六"];
    d.innerHTML='<div class="picker-heading"><button class="icon" id="close-picker" aria-label="关闭">'+icon("close")+'</button><div><small>'+(c.lunar?"农历 ":"")+c.year+'年</small><h2>'+c.month+'月'+(c.day?c.day+"日":"")+'</h2></div></div><hr><div class="nav"><button id="prev-y" title="上一年" aria-label="上一年" '+(c.year<=minYear?'disabled':'')+'>'+icon("first")+'</button><button id="prev-m" aria-label="上一月">'+icon("prev")+'</button><select id="year" aria-label="年份">'+years.map(y=>'<option '+(y===c.year?'selected':'')+' value="'+y+'">'+y+'年</option>').join("")+'</select><select id="month" aria-label="月份" '+(c.loading?'disabled':'')+'>'+mOpts+'</select><button id="next-m" aria-label="下一月">'+icon("next")+'</button><button id="next-y" title="下一年" aria-label="下一年" '+(c.year>=maxYear?'disabled':'')+'>'+icon("last")+'</button></div>'+(c.loading?'<p>加载农历…</p>':c.error?'<p class="error">'+esc(c.error)+'</p><button id="retry-calendar">重试</button>':month?'<div class="calendar">'+Array.from({length:7},(_,i)=>week[(start+i)%7]).map(x=>'<span class="weekday">'+x+'</span>').join("")+Array.from({length:(month.weekday-start+7)%7},()=>"<span></span>").join("")+Array.from({length:month.days},(_,i)=>'<button data-day="'+(i+1)+'" class="'+(c.day===i+1?'selected':'')+'" '+(i+1>limit?'disabled':'')+'>'+(i+1)+'</button>').join("")+'</div>':"")+'<div class="footer"><button id="cancel-picker">取消</button><button class="primary" id="ok-picker" '+(!valid?'disabled':'')+'>确定</button></div>';
    const year=y=>{if(y<minYear||y>maxYear)return;c.year=y;c.day=null;if(c.lunar)c.months=[];this.refreshCalendar()};
    const moveMonth=delta=>{if(c.loading||!c.months.length)return;const i=c.months.findIndex(m=>m.month===c.month&&m.leap===c.leap),next=c.months[i+delta];c.day=null;if(next){c.month=next.month;c.leap=next.leap;this.renderPicker()}else{const y=c.year+delta;if(y<minYear||y>maxYear)return;c.month=delta<0?12:1;c.leap=false;year(y)}};
    d.querySelector("#prev-y").onclick=()=>year(c.year-1);d.querySelector("#next-y").onclick=()=>year(c.year+1);d.querySelector("#prev-m").onclick=()=>moveMonth(-1);d.querySelector("#next-m").onclick=()=>moveMonth(1);d.querySelector("#year").onchange=e=>year(Number(e.target.value));d.querySelector("#month").onchange=e=>{const [m,l]=e.target.value.split(":").map(Number);c.month=m;c.leap=!!l;c.day=null;this.renderPicker()};
    d.querySelectorAll("[data-day]").forEach(b=>b.onclick=()=>{c.day=Number(b.dataset.day);this.renderPicker()});
    const retry=d.querySelector("#retry-calendar");if(retry)retry.onclick=()=>this.refreshCalendar();
    d.querySelector("#cancel-picker").onclick=d.querySelector("#close-picker").onclick=()=>{++this._token;d.close()};d.querySelector("#ok-picker").onclick=()=>{if(!valid)return;this.edit.date=iso(c.year,c.month,c.day);this.edit.leap=c.lunar&&c.leap;d.close();this.renderEditor()}
  }
}
if(!customElements.get("daily-brief-records"))customElements.define("daily-brief-records",DailyBriefRecords);
