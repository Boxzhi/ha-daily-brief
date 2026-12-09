/* Daily Brief scoped record editor, no global HA component patches. */
const KINDS={anniversaries:"纪念日管理",birthdays:"生日管理",growth:"成长记录"};
const SECTIONS={basic:"基础设置",...KINDS,recipients:"通知接收人管理",profiles:"通知方案管理",preview:"消息预览",history:"通知记录"};
const GROUPS=[["基础配置",["basic","recipients"]],["个人记录",["anniversaries","birthdays","growth"]],["通知配置",["profiles","preview"]],["运行管理",["history"]]];
const MODULES={date:"日期及星期",weather:"天气信息",alerts:"天气异常提醒",advice:"生活建议",anniversaries:"纪念日",birthdays:"生日提醒",growth:"成长记录",custom:"自定义内容"};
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
const WEATHER={current:"当前天气",today:"今日预报",feels_like:"体感温度",humidity:"湿度",wind:"风向风力",rain:"降雨提醒",cooling:"降温提醒",air:"PM2.5异常",uv:"紫外线异常",visibility:"能见度异常",sun:"日出日落",remaining:"今日剩余天气",tomorrow:"明日天气",next24:"未来24小时内天气",air_quality:"空气质量",official_alerts:"官方气象预警",minutely:"未来两小时降水",tomorrow_cooling:"明日明显降温",tomorrow_rain:"明日降水提醒"};
const icons={back:"arrow-left",next:"chevron-right",prev:"chevron-left",first:"chevron-double-left",last:"chevron-double-right",drag:"drag-horizontal-variant",edit:"pencil-outline",delete:"trash-can-outline",plus:"plus",close:"close",calendar:"calendar",search:"magnify",basic:"cog-outline",weather:"weather-partly-cloudy",anniversaries:"heart-outline",birthdays:"cake-variant-outline",growth:"baby-face-outline",recipients:"account-multiple-outline",profiles:"bell-outline",history:"history",preview:"message-text-outline"};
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
#collection-editor .fields{gap:9px}#collection-editor .group-title{margin:8px 0 2px}#collection-editor .switch-line{min-height:36px}#collection-editor label.field{gap:4px}#collection-editor .place-search{display:grid;grid-template-columns:minmax(0,1fr) 44px;gap:8px;align-items:center}#place-search{padding:0;display:flex;align-items:center;justify-content:center;width:44px;min-width:44px;height:40px;white-space:nowrap}#place-search ha-icon{--mdc-icon-size:22px}#place-results:empty{display:none}#place-results:not(:empty){border:1px solid var(--divider-color);border-radius:8px;overflow:auto;max-height:230px}#place-results .entry{display:block;min-height:48px;padding:9px 12px}#place-results .entry b,#place-results .entry small{display:block;overflow-wrap:anywhere}#place-results .entry small{margin-top:3px}#place-results .muted{padding:8px 12px;margin:0}#collection-editor .advanced-fields{gap:8px}#collection-editor .error:empty{display:none}

select{height:40px!important;min-height:40px!important;-webkit-appearance:none;appearance:none;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='20' height='20' viewBox='0 0 24 24'%3E%3Cpath d='m7 10 5 5 5-5' fill='none' stroke='%23999' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E")!important;background-repeat:no-repeat!important;background-position:right 8px center!important;padding-right:32px!important}#collection-editor[open],#editor[open]{display:flex;flex-direction:column;overflow:hidden;max-height:75dvh}#collection-form,#edit-form{display:flex;flex-direction:column;min-height:0;overflow:hidden}#collection-form .dialog-scroll,#edit-form .fields{overflow:auto;min-height:0;overscroll-behavior:contain;padding:3px;flex:1}#collection-form .footer,#edit-form .footer{flex:none;margin-top:10px}#collection-editor h2,#editor h2{flex:none}#collection-form .fields{margin:8px 0}details#advanced-settings{border-top:1px solid var(--divider-color);padding-top:12px}details summary{cursor:pointer;padding:8px 0}details .advanced-fields{padding-top:4px}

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
.group{margin:0 0 20px}.group-title{color:var(--secondary-text-color);font-size:13px;font-weight:500;margin:12px 0 8px}.group-list{border:1px solid var(--divider-color);border-radius:12px;background:var(--card-background-color);overflow:hidden}.entry{display:flex;align-items:center;gap:14px;width:100%;text-align:left;background:none;border-radius:0;min-height:54px;padding:12px 16px}.entry+.entry{border-top:1px solid var(--divider-color)}.entry span{flex:1}.entry small,.entry ha-icon{color:var(--secondary-text-color)}.icon,.handle,.date-button,#add{display:inline-flex;align-items:center;justify-content:center;gap:5px}.date-button{justify-content:space-between}.settings{max-width:100%;padding:16px;background:var(--card-background-color);border-radius:12px;border:1px solid var(--divider-color)}.switch-line{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:40px}.toggle{appearance:none;width:var(--ha-switch-width,48px);height:var(--ha-switch-size,24px);border-radius:999px;background:var(--ha-switch-background-color,var(--ha-color-fill-disabled-quiet-resting,#777));border:1px solid var(--ha-switch-border-color,var(--ha-color-border-neutral-normal,transparent));position:relative;cursor:pointer;flex:none;margin:0;box-sizing:border-box}.toggle:before{content:"";position:absolute;width:var(--ha-switch-thumb-size,18px);height:var(--ha-switch-thumb-size,18px);border-radius:50%;left:2px;top:50%;transform:translateY(-50%);background:var(--ha-switch-thumb-background-color,var(--ha-color-on-neutral-normal,#fff));box-shadow:var(--ha-switch-thumb-box-shadow,var(--ha-box-shadow-s,none))}.toggle:checked{background:var(--ha-switch-checked-background-color,var(--ha-color-fill-primary-normal-resting,var(--primary-color)));border-color:var(--ha-switch-checked-border-color,var(--ha-color-border-primary-loud,transparent))}.toggle:checked:before{left:auto;right:2px;background:var(--ha-switch-checked-thumb-background-color,var(--ha-color-on-primary-normal,#fff))}.toggle:disabled{opacity:.3;cursor:not-allowed}.module-list{margin:0}.row .toggle{margin:0 4px 0 0}.check .toggle{width:var(--ha-switch-width,48px);height:var(--ha-switch-size,24px)}.check{justify-content:space-between}.footer [hidden]{display:none!important}.week{display:flex;gap:5px;flex-wrap:wrap}.week label{flex:1;min-width:32px;position:relative}.week input{position:absolute;opacity:0}.week span{display:block;text-align:center;border-radius:10px;padding:12px 4px;background:var(--secondary-background-color)}.week input:checked+span{background:var(--primary-color);color:var(--text-primary-color,#fff)}.week input:focus-visible+span{outline:2px solid var(--primary-color)}textarea{font:inherit;color:inherit;background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:8px;padding:10px;width:100%;resize:vertical}.preview{background:var(--card-background-color);border:1px solid var(--divider-color);border-radius:12px;padding:18px}.message{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.7;margin-top:0}dialog:focus{outline:none}dialog .footer button{border-radius:24px}dialog .footer button:not(.primary){background:transparent;color:var(--primary-color)}.picker-heading{display:flex;gap:12px;align-items:center}.picker-heading small{color:var(--secondary-text-color)}hr{border:0;border-top:1px solid var(--divider-color);margin:12px 0}.nav button{display:flex;align-items:center;justify-content:center;background:none}.nav ha-icon{--mdc-icon-size:20px}.calendar button{aspect-ratio:1;max-height:44px;width:100%;max-width:44px;margin:auto}.calendar button:disabled{opacity:.25}.nav select{border:0;background:var(--secondary-background-color)}@media(max-width:420px){main{padding:12px}dialog{padding:15px}.nav{grid-template-columns:30px 30px minmax(60px,1fr) minmax(55px,1fr) 30px 30px}.nav button{font-size:13px}}
`;
class DailyBriefRecords extends HTMLElement{
  constructor(){super();this.attachShadow({mode:"open"});this.kind="home";this.dirty=new Set();this.loading=false;this.error="";this._token=0;this._busy=false;this.previewData=null;this.previewStatus=""}
  set hass(h){this._hass=h;if(this.isConnected&&!this.snapshot&&!this.loading)this.load()}
  connectedCallback(){this.render();if(this._hass&&!this.snapshot&&!this.loading)this.load()}
  get root(){return this.shadowRoot}
  ws(type,extra={}){return this._hass.callWS({type:"daily_brief/"+type,...extra})}
  async load(){this.loading=true;this.error="";this.render();try{this.snapshot=await this.ws("records/get");if(!this._hass.services||!Object.keys(this._hass.services).length){try{this.serviceDescriptions=await this._hass.callWS({type:"get_services"})}catch(e){this.serviceDescriptions={}}}this.draft=clone(this.snapshot.records);this.settingDraft=clone(this.snapshot.settings||{});this.collections=clone(this.snapshot.collections||{});this.extraText=undefined;this.dirty.clear()}catch(e){this.error=e.message||"无法读取配置"}finally{this.loading=false;this.render()}}
  list(){return this.draft?.[this.kind]||[]}
  render(){
    const ready=!!this.snapshot&&!this.loading,home=this.kind==="home";
    const body=this.loading?"加载中…":!ready?"<button id=retry>重新加载</button>":home?this.homeMarkup():KINDS[this.kind]?this.listMarkup():this.kind==="preview"?this.previewMarkup():this.kind==="history"?this.historyMarkup():["recipients","profiles"].includes(this.kind)?this.collectionMarkup():this.settingsMarkup();
    this.root.innerHTML='<style>'+styles+'</style><main><div class="wrap"><header><button class="icon" id="back" aria-label="返回">'+icon("back")+'</button><h1>'+esc(home?"Daily Brief":SECTIONS[this.kind])+'</h1></header><div id="body">'+body+'</div><div class="error" role="alert">'+esc(this.error)+'</div><div id="dialogs"></div></div></main>';
    this.root.querySelector("#back").onclick=()=>{if(this._busy)return;if(!home){this.navigate("home");return}if(this.dirty.size&&!confirm("尚有未提交的修改，确定离开？"))return;location.href="/config/integrations/integration/daily_brief"};
    const retry=this.root.querySelector("#retry");if(retry)retry.onclick=()=>this.load();
    if(!ready)return;
    if(home)this.root.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>this.navigate(b.dataset.tab));
    else if(KINDS[this.kind])this.bindList();
    else if(this.kind==="preview")this.bindPreview();
    else if(this.kind==="history")this.bindHistory();
    else if(["recipients","profiles"].includes(this.kind))this.bindCollection();
    else this.bindSettings();
  }
  navigate(kind){if(this._busy)return;if(this.dirty.size&&kind!==this.kind){if(!confirm("尚有未保存的修改，确定放弃？"))return;this.applySnapshot(this.snapshot)}this.kind=kind;this.error="";this.previewStatus="";this.render();if(kind==="preview"){this.previewProfile=this.snapshot.default_profile_id;this.previewRecipient=this.previewTargets()[0]?.id||"";this.generatePreview()}if(kind==="history")this.refreshHistory()}
  homeMarkup(){return GROUPS.map(([title,keys])=>'<div class="group"><div class="group-title">'+title+'</div><div class="group-list">'+keys.map(k=>'<button class="entry" data-tab="'+k+'">'+icon(k)+'<span>'+SECTIONS[k]+'</span>'+(this.dirty.has(k)?'<small>未保存</small>':'')+icon("next")+'</button>').join("")+'</div></div>').join("")}
  settingsMarkup(){
    const r=this.settingDraft.basic;
    const opts=(this.collections.profiles||[]).map(p=>'<option value="'+esc(p.id)+'" '+(r.default_profile_id===p.id?'selected':'')+'>'+esc(p.name)+'</option>').join("");
    return '<div class="settings fields"><label class="switch-line"><span>全局自动推送</span><input class="toggle" type="checkbox" data-setting="global_auto" '+(r.global_auto?'checked':'')+'></label><label class="field">默认通知方案<select data-setting="default_profile_id">'+(opts||'<option value="">暂无方案</option>')+'</select></label><label class="field">通知历史保留天数<input data-setting="history_days" type="number" min="1" max="365" step="1" value="'+esc(r.history_days)+'"></label></div>'+this.footerMarkup()
  }
  footerMarkup(){return '<div class="footer"><button id="discard" '+(!this.dirty.has(this.kind)?'hidden ':'')+(this._busy?'disabled':'')+'>放弃修改</button><button class="primary" id="save" '+(!this.dirty.has(this.kind)||this._busy?'disabled':'')+'>保存</button></div>'}
  bindSettings(){
    const r=this.settingDraft.basic;
    this.root.querySelectorAll("[data-setting]").forEach(el=>el.addEventListener(el.type==="number"?"input":"change",()=>{if(this._busy)return;r[el.dataset.setting]=el.type==="checkbox"?el.checked:el.type==="number"?(el.value===""?null:Number(el.value)):el.value;this.dirty.add("basic");this.root.querySelector("#save").disabled=false;this.root.querySelector("#discard").hidden=false}));
    this.root.querySelector("#discard").onclick=()=>{this.applySnapshot(this.snapshot);this.error="";this.render()};
    this.root.querySelector("#save").onclick=()=>this.saveSettings()
  }
  async saveSettings(){if(this._busy)return;this._busy=true;this.render();try{const s=await this.ws("settings/save",{section:"basic",revision:this.snapshot.settings_revisions.basic,settings:this.settingDraft.basic});this.applySnapshot(s);this.error=""}catch(e){this.error=e.message||"保存失败"}finally{this._busy=false;this.render()}}
  applySnapshot(s){this.snapshot=s;this.draft=clone(s.records);this.settingDraft=clone(s.settings);this.collections=clone(s.collections||{});this.dirty.clear()}
  recipients(){return this.collections?.recipients||[]}
  profiles(){return this.collections?.profiles||[]}
  nameOf(id){return this.recipients().find(r=>r.id===id)?.name||"已删除接收人"}
  audienceText(r){return r.audience==="all"?"全部接收人":r.audience==="selected"&&r.recipient_ids?.length?r.recipient_ids.map(i=>this.nameOf(i)).join("、"):"不通知"}
  collectionMarkup(){
    const k=this.kind,list=this.collections[k]||[];
    return '<div class="list">'+list.map((r,i)=>'<div class="row" data-index="'+i+'"><div class="item"><b>'+esc(r.name)+'</b><small>'+esc(k==="recipients"?(r.legacy?"旧版群发目标 · ":"")+(r.channel==="entity"?(r.notify_entities||[]).join("、"):r.notification_action||"未配置"):r.recipient_ids.map(x=>this.nameOf(x)+" "+String(r.recipient_overrides?.[x]?.send_time??r.send_time).slice(0,5)+(r.auto===false||r.recipient_overrides?.[x]?.auto===false?"（手动）":"")).join(" · "))+'</small><small>'+esc(r.enabled?"":"已停用")+'</small></div><button class="icon edit" aria-label="编辑">'+icon("edit")+'</button>'+(k==="profiles"?'<button class="icon copy" aria-label="复制">'+icon("plus")+'</button>':'')+'<button class="icon delete" aria-label="删除">'+icon("delete")+'</button></div>').join("")+'</div>'+(!list.length?'<p class="muted">暂无记录</p>':'')+'<button id="add" '+(this._busy?'disabled':'')+'>'+icon("plus")+' 添加</button>'+(k==="recipients"?"":this.footerMarkup())
  }
  bindCollection(){
    const k=this.kind,list=this.collections[k];
    this.root.querySelector("#add").onclick=()=>this.openCollectionEditor(-1);
    if(k!=="recipients"){
      this.root.querySelector("#discard").onclick=()=>{this.applySnapshot(this.snapshot);this.render()};
      this.root.querySelector("#save").onclick=()=>this.saveCollection();
    }
    this.root.querySelectorAll(".row").forEach(row=>{
      const i=Number(row.dataset.index);
      row.querySelector(".edit").onclick=()=>{if(!this._busy)this.openCollectionEditor(i)};
      row.querySelector(".delete").onclick=()=>{if(this._busy)return;if(confirm(k==="recipients"?"删除后会清理关联通知方案及个人记录的接收范围，确定删除？":"确定删除通知方案？")){if(k==="recipients")this.deleteRecipient(i);else{list.splice(i,1);this.mark()}}};
      const copy=row.querySelector(".copy");if(copy)copy.onclick=()=>this.openCollectionEditor(-1,{...clone(list[i]),id:"",name:list[i].name+" 副本",auto:false});
    })
  }
  async deleteRecipient(index){
    if(this._busy)return;
    const items=this.collections.recipients.filter((_,i)=>i!==index);
    this._busy=true;this.error="";this.render();
    try{const s=await this.ws("collections/save",{kind:"recipients",revision:this.snapshot.config_revision,items});this.applySnapshot(s)}catch(e){this.error=e.message||"删除失败"}finally{this._busy=false;this.render()}
  }
  async saveCollection(){
    if(this._busy)return;
    const k=this.kind;this._busy=true;this.render();
    try{const s=await this.ws("collections/save",{kind:k,revision:this.snapshot.config_revision,items:this.collections[k]});this.applySnapshot(s);this.error=""}catch(e){this.error=e.message||"保存失败"}finally{this._busy=false;this.render()}
  }
  openCollectionEditor(index,copy){
    const k=this.kind;
    const defaults=k==="recipients"?{name:"",enabled:true,location_mode:"home",fallback_mode:"home",fallback_place:"",place_label:"",fallback_place_label:"",location_entity:"",latitude:null,longitude:null,place:"",channel:"script",notification_action:"",notify_entities:[],include_title:true,message_field:"message",title_field:"title",notification_data:{},target_field:"",target_value:"",event_key_field:"",ttl_field:"",dedicated:false}:{...clone(this.snapshot.profile_defaults||{title:"每日早报",send_time:"07:27:00",weekdays:["0","1","2","3","4","5","6"],catchup:true,catchup_until:"10:00:00"}),name:"",enabled:true,auto:false,recipient_ids:[],modules:Object.keys(MODULES).filter(x=>x!=="custom"),module_order:Object.keys(MODULES),weather_fields:this.snapshot.profile_defaults?.weather_fields||["current","today","feels_like","humidity","wind","rain","cooling","air","uv","visibility","official_alerts"],recipient_overrides:{},custom_text:"",valid_minutes:null};
    this.collectionIndex=index;this.collectionEdit=copy||(index>=0?clone(this.collections[k][index]):defaults);
    this.overrideOpen=new Set();
    if(k==="profiles"){const r=this.collectionEdit;r.recipient_overrides??={};r.custom_text??="";r.valid_minutes??=null;r.module_order=[...new Set([...r.module_order,...Object.keys(MODULES)])]}
    this.collectionExtra=JSON.stringify(this.collectionEdit.notification_data||{},null,2);this.collectionAdvanced=false;this.manualTarget=false;this.manualRoute=false;this.manualAction="";
    this.root.querySelector("#dialogs").innerHTML='<dialog id="collection-editor"></dialog>';
    this.renderCollectionEditor();this.root.querySelector("#collection-editor").showModal();
  }
  selectedPlace(r){
    return r.location_mode==="entity"?r.fallback_place_label||r.fallback_place:r.place_label||r.place
  }
  searchMarkup(r){
    const selected=Number.isFinite(r.latitude)&&Number.isFinite(r.longitude);
    return '<label class="field">'+(r.location_mode==="entity"?"备用地点":"城市或地点")+'<div class="place-search"><input id="place-query" aria-label="城市或地点" placeholder="搜索城市、区县或地点" value="'+esc(selected?this.selectedPlace(r)||"":"")+'"><button type="button" id="place-search" aria-label="搜索地点">'+icon("search")+'</button></div></label><div id="selected-place" class="muted" hidden></div><div id="place-results"></div>'
  }
  bindSearch(root,r,changed){
    const b=root.querySelector("#place-search"),input=root.querySelector("#place-query");if(!b||!input)return;
    const result=root.querySelector("#place-results"),selected=root.querySelector("#selected-place");
    const original=input.value;
    let sequence=0;
    const updateSelected=()=>{
      const differs=input.value!==original;
      selected.hidden=!differs;
      selected.textContent=differs?(Number.isFinite(r.latitude)&&Number.isFinite(r.longitude)?"当前已选："+(original||"手动坐标")+"；请选择搜索结果以更换地点":"请从搜索结果选择地点"):"";
    };
    input.oninput=()=>{sequence++;b.disabled=false;result.replaceChildren();updateSelected()};
    input.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();b.click()}};
    b.onclick=async()=>{
      const q=input.value.trim(),token=++sequence;
      if(q.length<2){result.innerHTML='<p class="muted">请输入至少2个字符</p>';return}
      b.disabled=true;result.innerHTML='<p class="muted">搜索中…</p>';
      try{
        const rows=await this.ws("weather/search",{query:q});
        if(!result.isConnected||sequence!==token)return;
        result.innerHTML=rows.map((x,i)=>'<button type="button" data-place="'+i+'" class="entry"><b>'+esc(x.name)+'</b>'+(x.administration?'<small>'+esc(x.administration)+'</small>':'')+'</button>').join("")||'<p class="muted">未找到地点，可在高级设置中手动填写坐标。</p>';
        result.querySelectorAll("[data-place]").forEach(el=>el.onclick=()=>{
          const x=rows[Number(el.dataset.place)];r.latitude=x.latitude;r.longitude=x.longitude;
          // Keep the weather title short, while preserving the full selection label.
          const name=x.name,label=x.label||name;
          if(r.location_mode==="entity"){r.fallback_place=name;r.fallback_place_label=label}
          else{r.place=name;r.place_label=label}
          changed()
        })
      }catch(e){if(result.isConnected&&sequence===token)result.textContent=e.message||"搜索失败"}
      finally{if(sequence===token)b.disabled=false}
    }
  }
  actionFields(action){
    const [domain,service]=String(action||"").split(".");
    const desc=(this._hass.services||{})[domain]?.[service]||this.serviceDescriptions?.[domain]?.[service];
    const fields=desc?.fields||{};
    const flattened={};
    for(const [k,v] of Object.entries(fields)){if(v?.fields)Object.assign(flattened,v.fields);else flattened[k]=v}
    return flattened
  }
  routeValue(r){return r.channel==="entity"?(r.legacy?"legacy-entity":r.notify_entities?.[0]?"entity:"+r.notify_entities[0]:""):r.notification_action?r.channel+":"+r.notification_action:""}
  routeCatalog(){
    const groups={script:[],mobile:[],other:[]};
    const states=this._hass.states||{};
    const entities=this.snapshot.notification_entities||[];
    const internal=(id,name)=>/内部|internal|(?:^|_)send_one(?:_|\s|$)/i.test(id+" "+name);
    const blocked=id=>["notify.notify","notify.send_message"].includes(id)||/^(notify)\.(?:xiaomi|miot|yunmai|linp|linptech|ftd|isa|loock|yeelink)(?:_|\.)/i.test(id);
    const add=(group,value,name,id)=>groups[group].push({value,name,id});
    for(const e of entities){
      if(blocked(e.entity_id))continue;
      add(e.platform==="mobile_app"?"mobile":"other","entity:"+e.entity_id,e.name||e.entity_id,e.entity_id)
    }
    for(const [domain,channel] of [["script","script"],["notify","action"]]){
      for(const id of this.snapshot.notification_actions?.[domain]||[]){
        if(blocked(id))continue;
        const [,service]=id.split("."),meta=(this._hass.services||{})[domain]?.[service]||this.serviceDescriptions?.[domain]?.[service];
        const name=id==="notify.persistent_notification"?"HA 持久化通知":states[id]?.attributes?.friendly_name||meta?.name||id;
        if(channel==="script"&&internal(id,name))continue;
        const f=this.actionFields(id);
        const message=Object.keys(f).some(k=>["message","text","body","content"].includes(k));
        if(!message)continue;
        // Prefer the registered mobile entity when the matching legacy mobile action exists.
        if(id.startsWith("notify.mobile_app_")&&entities.some(e=>e.platform==="mobile_app"&&e.entity_id==="notify."+id.slice("notify.mobile_app_".length)))continue;
        add(channel==="script"?"script":id.startsWith("notify.mobile_app_")?"mobile":"other",channel+":"+id,name,id)
      }
    }
    for(const rows of Object.values(groups)){
      const names=rows.map(x=>x.name);
      for(const x of rows)if(names.filter(n=>n===x.name).length>1)x.name+=" · "+x.id;
      rows.sort((a,b)=>a.name.localeCompare(b.name,"zh-CN"));
    }
    return groups
  }
  routeOptions(r){
    const catalog=this.routeCatalog(),current=this.routeValue(r);
    const groups=[["自定义通知脚本",catalog.script],["移动设备通知",catalog.mobile],["其他通知",catalog.other]];
    const all=groups.flatMap(([,rows])=>rows);
    let html='<option value="">请选择</option>';
    for(const [name,rows] of groups){
      const filtered=rows;
      if(filtered.length)html+='<optgroup label="'+name+'">'+filtered.map(x=>'<option value="'+esc(x.value)+'" '+(!this.manualRoute&&x.value===current?'selected':'')+'>'+esc(x.name)+'</option>').join("")+'</optgroup>';
    }
    if(current&&!all.some(x=>x.value===current)&&!this.manualRoute){
      html+='<optgroup label="已配置动作"><option value="'+esc(current)+'" selected>'+esc(this._hass.states?.[r.notification_action]?.attributes?.friendly_name||r.notification_action||r.notify_entities?.[0]||"原通知目标")+'</option></optgroup>'
    }
    return html+'<optgroup label="高级"><option value="__manual_route__" '+(this.manualRoute?'selected':'')+'>手动配置通知动作</option></optgroup>'
  }
  applyManualRoute(r){
    const id=this.manualAction.trim(),domain=id.split(".")[0],channel=domain==="script"?"script":domain==="notify"?"action":"";
    const d=this.root.querySelector("#collection-editor");
    const error=d.querySelector("#collection-error");
    if(!channel||!this.snapshot.notification_actions?.[domain]?.includes(id)||["notify.notify","notify.send_message"].includes(id)){
      error.textContent="请输入已注册的专属通知脚本或通知动作";return
    }
    if(!confirm("请确认该动作仅用于消息通知，不会执行设备控制或非预期操作。")){
      return
    }
    this.configureRoute(r,channel+":"+id);
    this.manualRoute=true;this.manualAction=id;this.collectionAdvanced=true;this.renderCollectionEditor()
  }
  targetOptions(r){
    const fields=this.actionFields(r.notification_action),field=fields[r.target_field],opts={};
    const values=field?.selector?.select?.options;
    if(Array.isArray(values))for(const item of values){const v=typeof item==="string"?item:item?.value;if(typeof v==="string"&&v.trim())opts[v]=typeof item==="string"?item:item.label||v}
    // Optional discovery of existing HA WeChat target selectors; no integration dependency.
    if(["recipient","target"].includes(r.target_field)&&/wechat|微信/i.test([r.notification_action,field?.name,field?.description].join(" "))){
      for(const [id,s] of Object.entries(this._hass.states||{})){
        if(!/^select\.wechat_active_target(_\d+)?$/.test(id))continue;
        const label=(s.attributes?.friendly_name||id).replace(/ Active Target$/,"");
        const targets=(s.attributes?.options||[]).filter(v=>typeof v==="string"&&v.endsWith("@im.wechat"));
        for(const v of targets)opts[v]=targets.length===1?label:label+" · "+v;
      }
    }
    return opts
  }
  configureRoute(r,route){
    const i=route.indexOf(":"),channel=i<0?"none":route.slice(0,i),action=i<0?"":route.slice(i+1);
    Object.assign(r,{channel,notification_action:channel==="entity"?"":action,notify_entities:channel==="entity"?[action]:[],include_title:true,message_field:"message",title_field:"title",target_field:"",target_value:"",event_key_field:"",ttl_field:"",dedicated:false,notification_data:{}});
    this.collectionExtra="{}";this.manualTarget=false;this.collectionAdvanced=false;
    if(!["script","action"].includes(channel))return;
    const f=this.actionFields(action),known=Object.keys(f).length>0;
    const find=keys=>keys.find(k=>Object.hasOwn(f,k))||"";
    r.message_field=find(["message","text","body","content"])||"message";
    r.title_field=known?find(["title","subject"]):"title";
    r.target_field=find(["recipient","target","recipient_id","user_id","chat_id"]);
    r.event_key_field=find(["event_key","idempotency_key"]);
    r.ttl_field=find(["ttl_seconds","ttl"]);
    if(f.level&&(f.level.default==="normal"||(f.level.selector?.select?.options||[]).some(x=>x==="normal"||x?.value==="normal"))){r.notification_data.level="normal";this.collectionExtra=JSON.stringify(r.notification_data,null,2)}
    if(!known||!find(["message","text","body","content"]))this.collectionAdvanced=true;
  }
  overrideMarkup(r){
    const schedule=[...(r.auto?[["auto","自动推送","bool"]]:[]),["send_time","推送时间","time"],["weekdays","推送星期","days"],["catchup","错过后补发","bool"],["catchup_until","最晚补发时间","time"],["valid_minutes","通知有效期（分钟，可留空）","number"]];
    const fields=[["title","消息标题（可留空）","text"],["modules","消息模块及顺序","modules"],["weather_fields","天气字段","weather"],["custom_text","自定义文字","textarea"]];
    const field=(id,o,key,label,type)=>{
      const own=Object.prototype.hasOwnProperty.call(o,key),v=own?o[key]:r[key],attrs=' data-override="'+esc(id)+'" data-key="'+key+'"';
      let control="";
      if(own){
        if(type==="bool")control='<label class="switch-line"><span>启用</span><input class="toggle" type="checkbox"'+attrs+' '+(v?'checked':'')+'></label>';
        else if(type==="days")control='<div class="week">'+["一","二","三","四","五","六","日"].map((day,i)=>'<label><input type="checkbox"'+attrs+' data-choice="'+i+'" '+(v.includes(String(i))?'checked':'')+'><span>'+day+'</span></label>').join("")+'</div>';
        else if(type==="weather")control=Object.entries(WEATHER).map(([k,name])=>'<label class="switch-line"><span>'+esc(name)+'</span><input class="toggle" type="checkbox"'+attrs+' data-choice="'+k+'" '+(v.includes(k)?'checked':'')+'></label>').join("");
        else if(type==="modules")control='<div class="list override-module-order" data-owner="'+esc(id)+'">'+(o.module_order||r.module_order).map((k,i)=>'<div class="row" data-index="'+i+'"><button type="button" class="handle" aria-label="拖动排序，或按上下箭头">'+icon("drag")+'</button><div class="item">'+esc(MODULES[k])+'</div><input class="toggle" type="checkbox"'+attrs+' data-choice="'+k+'" '+(v.includes(k)?'checked':'')+'></div>').join("")+'</div>';
        else if(type==="textarea")control='<textarea rows="3"'+attrs+' maxlength="2000">'+esc(v)+'</textarea>';
        else control='<input type="'+type+'"'+attrs+(type==="number"?' min="1" max="1440" step="1"':'')+' value="'+esc(type==="time"?String(v).slice(0,5):v)+'">';
      }
      return '<label class="switch-line"><span>'+label+'</span><span class="muted">'+(own?"独立":"继承")+'</span><input type="checkbox" class="toggle" data-override-toggle="'+esc(id)+'" data-key="'+key+'" '+(own?'checked':'')+'></label>'+control;
    };
    return r.recipient_ids.map(id=>{
      const o=r.recipient_overrides[id]||{},time=o.send_time??r.send_time;
      return '<details data-recipient-override="'+esc(id)+'" '+(this.overrideOpen.has(id)?'open':'')+'><summary>'+esc(this.nameOf(id))+' · '+esc(String(time).slice(0,5))+(Object.keys(o).length?' · 独立配置':'')+'</summary><div class="fields advanced-fields">'+[...schedule,...fields].filter(([key])=>(key!=="catchup_until"||(o.catchup??r.catchup))&&(key!=="custom_text"||(o.modules??r.modules).includes("custom"))).map(x=>field(id,o,...x)).join("")+(Object.keys(o).length?'<button type="button" data-reset-override="'+esc(id)+'">恢复方案默认配置</button>':"")+'</div></details>';
    }).join("");
  }
  bindOverrides(d,r){
    d.querySelectorAll("[data-recipient-override]").forEach(el=>el.ontoggle=()=>{if(el.open)this.overrideOpen.add(el.dataset.recipientOverride);else this.overrideOpen.delete(el.dataset.recipientOverride)});
    d.querySelectorAll("[data-reset-override]").forEach(el=>el.onclick=()=>{delete r.recipient_overrides[el.dataset.resetOverride];this.renderCollectionEditor()});
    d.querySelectorAll("[data-override-toggle]").forEach(el=>el.onchange=()=>{
      const id=el.dataset.overrideToggle,key=el.dataset.key,o=r.recipient_overrides[id]??={};
      if(el.checked){o[key]=clone(r[key]);if(key==="modules")o.module_order=clone(r.module_order)}
      else{delete o[key];if(key==="modules")delete o.module_order}
      if(!Object.keys(o).length)delete r.recipient_overrides[id];
      this.overrideOpen.add(id);this.renderCollectionEditor();
    });
    d.querySelectorAll("[data-override]").forEach(el=>{
      const key=el.dataset.key,id=el.dataset.override,choice=el.dataset.choice;
      el.addEventListener(el.type==="checkbox"?"change":"input",()=>{
        const o=r.recipient_overrides[id];
        if(choice!==undefined){const list=o[key]||[];o[key]=el.checked?[...list.filter(x=>x!==choice),choice]:list.filter(x=>x!==choice)}
        else o[key]=el.type==="checkbox"?el.checked:el.type==="number"?(el.value===""?null:Number(el.value)):el.value;
        if(key==="send_time"){const summary=el.closest("details")?.querySelector("summary");if(summary)summary.textContent=this.nameOf(id)+" · "+String(o.send_time).slice(0,5)+" · 独立配置"}
        if(key==="catchup"||key==="modules")this.renderCollectionEditor();
      });
    });
    d.querySelectorAll(".override-module-order").forEach(list=>list.querySelectorAll(".row").forEach(row=>this.bindDrag(row,Number(row.dataset.index),d.querySelector(".dialog-scroll"),(a,b)=>{
      const order=r.recipient_overrides[list.dataset.owner].module_order;
      if(a===b||b<0||b>=order.length)return;
      const [v]=order.splice(a,1);order.splice(b,0,v);this.renderCollectionEditor();
    })));
  }
  renderCollectionEditor(){
    const r=this.collectionEdit,k=this.kind,d=this.root.querySelector("#collection-editor");const scroll=d.querySelector('.dialog-scroll')?.scrollTop||0;
    const input=(key,label,type="text")=>'<label class="field">'+label+'<input data-c="'+key+'" type="'+type+'" '+(type==="number"?'step="any"':'')+' value="'+esc(type==="time"?String(r[key]||"").slice(0,5):r[key])+'"></label>';
    const check=(key,label)=>'<label class="switch-line"><span>'+label+'</span><input class="toggle" type="checkbox" data-c="'+key+'" '+(r[key]?'checked':'')+'></label>';
    const select=(key,label,opts)=>'<label class="field">'+label+'<select data-c="'+key+'">'+Object.entries(opts).map(([v,n])=>'<option value="'+esc(v)+'" '+(r[key]===v?'selected':'')+'>'+esc(n)+'</option>').join("")+'</select></label>';
    const multi=(key,opts)=>Object.entries(opts).map(([v,n])=>'<label class="switch-line"><span>'+esc(n)+'</span><input class="toggle" type="checkbox" data-cmulti="'+key+'" data-value="'+esc(v)+'" '+((r[key]||[]).includes(v)?'checked':'')+'></label>').join("");
    let body=input("name","名称")+check("enabled","启用");
    if(k==="recipients"){
      body+='<div class="group-title">天气位置</div>'+select("location_mode","定位方式",{home:"HA 家庭位置",custom:"指定城市或地点",entity:"跟随位置实体"});
      if(r.location_mode==="entity"){const opts={"":"请选择",...Object.fromEntries(Object.entries(this._hass.states||{}).filter(([id])=>id.startsWith("person.")||id.startsWith("device_tracker.")).map(([id,s])=>[id,(s.attributes?.friendly_name||id)+" · "+id]))};if(r.location_entity&&!opts[r.location_entity])opts[r.location_entity]=r.location_entity;
        body+=select("location_entity","位置实体",opts)+select("fallback_mode","备用位置",{home:"HA 家庭位置",custom:"指定地点",none:"不展示天气"})}
      const custom=r.location_mode==="custom"||r.location_mode==="entity"&&r.fallback_mode==="custom";
      if(custom){
        body+=this.searchMarkup(r);
      }
      body+='<div class="group-title">通知渠道</div>';
      let advanced=input("place","地区显示名称（可选）")+(r.location_mode==="entity"&&r.fallback_mode==="custom"?input("fallback_place","备用地点显示名称（可选）"):"")+(custom?input("latitude","纬度","number")+input("longitude","经度","number"):"");
      if(r.legacy){
        body+='<p class="notice">原通知目标可能群发。请新增独立接收人，再停用原目标。</p><div class="muted">'+esc(r.notification_action||(r.notify_entities||[]).join("、"))+'</div>';
      }else{
        body+='<label class="field">通知动作<select id="delivery-route" aria-label="通知动作">'+this.routeOptions(r)+'</select></label>';
        if(this.manualRoute)body+='<div class="bar"><input id="manual-action" aria-label="动作 ID" placeholder="script.xxx / notify.xxx" value="'+esc(this.manualAction)+'"><button id="use-manual-action" type="button">使用</button></div>';
      }
      if(r.channel==="entity"){
        advanced+=check("include_title","传递标题");
      }else if(r.notification_action){
        const fields=this.actionFields(r.notification_action),known=Object.keys(fields).length>0;
        if(!r.legacy){
          const choices=this.targetOptions(r),keys=Object.keys(choices),manual=this.manualTarget||!!r.target_value&&!keys.includes(r.target_value);
          if(r.target_field){
            if(keys.length){
              body+='<label class="field">接收目标<select id="target-choice"><option value="">请选择</option>'+Object.entries(choices).map(([v,n])=>'<option value="'+esc(v)+'" '+(!manual&&r.target_value===v?'selected':'')+'>'+esc(n)+'</option>').join("")+'<option value="__manual__" '+(manual?'selected':'')+'>手动输入</option></select></label>';
              if(manual)body+=input("target_value","接收目标 ID");
            }else body+=input("target_value","接收目标");
          }else{
            body+=input("target_field","定向参数名称（如 recipient）");
            body+=check("dedicated","该动作仅发送给此人");
          }
        }
        advanced+=input("message_field","消息参数名称")+input("title_field","标题参数名称（空白不传）");
        if(!r.legacy&&r.target_field)advanced+=input("target_field","定向参数名称");
        advanced+=input("event_key_field","幂等键参数（可选）")+input("ttl_field","有效期参数（可选）");
        if(!known&&!r.legacy)body+='<small class="muted">未识别到动作字段，请核对高级设置。</small>';
      }
      if(r.channel!=="none"&&(r.notification_action||r.channel==="entity"))advanced+='<label class="field">附加参数（JSON 对象）<textarea id="collection-extra" rows="3" spellcheck="false">'+esc(this.collectionExtra)+'</textarea></label>';
      if(advanced)body+='<details id="advanced-settings" '+(this.collectionAdvanced?'open':'')+'><summary>高级设置</summary><div class="fields advanced-fields">'+advanced+'</div></details>';
    }else{
      body+=input("title","消息标题（可留空）")+check("auto","自动推送")+input("send_time","默认推送时间","time")+'<div class="week">'+["一","二","三","四","五","六","日"].map((x,i)=>'<label><input type="checkbox" data-cmulti="weekdays" data-value="'+i+'" '+(r.weekdays.includes(String(i))?'checked':'')+'><span>'+x+'</span></label>').join("")+'</div>'+check("catchup","错过后补发")+(r.catchup?input("catchup_until","最晚补发时间","time"):"")+input("valid_minutes","通知有效期（分钟，留空按补发截止或180分钟）","number")+'<div class="group-title">通知接收人</div>'+multi("recipient_ids",Object.fromEntries(this.recipients().map(x=>[x.id,x.name+(x.enabled?"":"（已停用）")])) )+this.overrideMarkup(r)+'<div class="group-title">消息模块（拖动排序）</div><div class="list module-order">'+r.module_order.map((v,i)=>'<div class="row" data-index="'+i+'"><button type="button" class="handle" aria-label="拖动排序，或按上下箭头">'+icon("drag")+'</button><div class="item">'+esc(MODULES[v])+'</div><input class="toggle" aria-label="'+esc(MODULES[v])+'" type="checkbox" data-cmulti="modules" data-value="'+v+'" '+(r.modules.includes(v)?'checked':'')+'></div>').join("")+'</div><div class="group-title">天气信息</div>'+multi("weather_fields",Object.fromEntries(Object.entries(WEATHER).filter(([v])=>["current","today","feels_like","humidity","wind","sun","remaining","tomorrow","next24","air_quality"].includes(v))))+'<div class="group-title">异常提醒</div>'+multi("weather_fields",Object.fromEntries(Object.entries(WEATHER).filter(([v])=>["rain","cooling","air","uv","visibility","official_alerts","minutely","tomorrow_cooling","tomorrow_rain"].includes(v))))+(r.modules.includes("custom")?'<label class="field">自定义内容<textarea data-c="custom_text" rows="4" maxlength="2000">'+esc(r.custom_text)+'</textarea></label>':"")
    }
    d.innerHTML='<h2>'+(this.collectionIndex<0?"添加":"编辑")+(k==="recipients"?"接收人":"通知方案")+'</h2><form id="collection-form"><div class="dialog-scroll"><div class="fields">'+body+'</div></div><div class="error" id="collection-error" role="alert"></div><div class="footer"><button type="button" id="collection-cancel">取消</button><button type="submit" class="primary">保存</button></div></form>';
    d.querySelector(".dialog-scroll").scrollTop=scroll;
    const route=d.querySelector("#delivery-route");if(route)route.onchange=()=>{if(route.value==="__manual_route__"){this.configureRoute(r,"");this.manualRoute=true;this.manualAction="";this.collectionAdvanced=true}else{this.manualRoute=false;this.manualAction="";this.configureRoute(r,route.value)}this.renderCollectionEditor()};
    const manual=d.querySelector("#manual-action");if(manual)manual.oninput=()=>{this.manualAction=manual.value};
    const use=d.querySelector("#use-manual-action");if(use)use.onclick=()=>this.applyManualRoute(r);
    const target=d.querySelector("#target-choice");if(target)target.onchange=()=>{this.manualTarget=target.value==="__manual__";r.target_value=this.manualTarget?"":target.value;this.renderCollectionEditor()};
    const details=d.querySelector("#advanced-settings");if(details)details.ontoggle=()=>{this.collectionAdvanced=details.open};
    d.querySelectorAll("[data-c]").forEach(el=>{const key=el.dataset.c;el.addEventListener(el.type==="checkbox"||el.tagName==="SELECT"?"change":"input",()=>{const previous=r[key];r[key]=el.type==="checkbox"?el.checked:el.type==="number"?(el.value===""?null:Number(el.value)):el.value;
      if(key==="location_mode"&&previous!==r[key]){r.place="";r.place_label="";if(r[key]==="custom"){r.latitude=null;r.longitude=null}if(r[key]==="entity"&&r.fallback_mode==="custom"){r.fallback_place="";r.fallback_place_label="";r.latitude=null;r.longitude=null}}
      if(key==="fallback_mode"&&previous!==r[key]){r.fallback_place="";r.fallback_place_label="";if(r[key]==="custom"){r.latitude=null;r.longitude=null}}
      if(["latitude","longitude"].includes(key)&&previous!==r[key]){if(r.location_mode==="entity")r.fallback_place_label="";else r.place_label="";const q=d.querySelector("#place-query");if(q)q.value=""}
      if(["location_mode","fallback_mode","catchup","auto"].includes(key))this.renderCollectionEditor();
      if(key==="send_time"&&k==="profiles")d.querySelectorAll("[data-recipient-override]").forEach(detail=>{const id=detail.dataset.recipientOverride,o=r.recipient_overrides[id]||{};detail.querySelector("summary").textContent=this.nameOf(id)+" · "+String(o.send_time??r.send_time).slice(0,5)+(Object.keys(o).length?" · 独立配置":"")});
    });if(key==="target_field")el.onchange=()=>{if(r.target_field)r.dedicated=false;this.manualTarget=false;this.renderCollectionEditor()}});
    d.querySelectorAll("[data-cmulti]").forEach(el=>el.onchange=()=>{const key=el.dataset.cmulti,v=el.dataset.value,list=r[key]||[];r[key]=el.checked?[...list.filter(x=>x!==v),v]:list.filter(x=>x!==v);if(key==="recipient_ids"||key==="modules")this.renderCollectionEditor()});
    if(k==="profiles")this.bindOverrides(d,r);
    const extra=d.querySelector("#collection-extra");if(extra)extra.oninput=()=>{this.collectionExtra=extra.value};
    this.bindSearch(d,r,()=>this.renderCollectionEditor());
    d.querySelectorAll(".module-order .row").forEach(row=>this.bindDrag(row,Number(row.dataset.index),d.querySelector(".dialog-scroll"),(a,b)=>{if(a===b||b<0||b>=r.module_order.length)return;const [v]=r.module_order.splice(a,1);r.module_order.splice(b,0,v);this.renderCollectionEditor()}));
    d.querySelector("#collection-cancel").onclick=()=>{if(!this._busy)d.close()};
    d.oncancel=e=>{if(this._busy)e.preventDefault()};
    d.querySelector("#collection-form").onsubmit=async e=>{
      e.preventDefault();const submit=d.querySelector('button[type="submit"]');if(submit.disabled)return;submit.disabled=true;const controls=[...d.querySelectorAll("input,select,textarea,button")].filter(el=>el!==submit&&!el.disabled);controls.forEach(el=>el.disabled=true);
      try{
        if(!r.name.trim())throw Error("请输入名称");
        if(k==="recipients"){
          r.notification_data=JSON.parse(this.collectionExtra||"{}");
          if(!r.notification_data||Array.isArray(r.notification_data)||typeof r.notification_data!=="object")throw Error("附加参数必须为 JSON 对象");
          if(this.manualRoute&&(!r.notification_action||r.notification_action!==this.manualAction.trim()))throw Error("请先确认手动通知动作");
          if(r.target_field&&!String(r.target_value||"").trim())throw Error("接收目标不能为空");
          if(!r.legacy&&r.notification_action&&!r.target_field&&!r.dedicated)throw Error("请配置定向参数或确认该动作仅发送给此人");
        }
        if(k==="profiles")r.recipient_overrides=Object.fromEntries(Object.entries(r.recipient_overrides).filter(([id])=>r.recipient_ids.includes(id)));
        const items=clone(this.collections[k]);
        if(this.collectionIndex<0)items.push(clone(r));else items[this.collectionIndex]=clone(r);
        if(k==="recipients"){
          this._busy=true;
          const saved=await this.ws("collections/save",{kind:k,revision:this.snapshot.config_revision,items});
          this.applySnapshot(saved);this.error="";this._busy=false;d.close();this.render();
        }else{
          await this.ws("collections/validate",{kind:k,revision:this.snapshot.config_revision,items});
          if(!d.open||!d.isConnected)return;
          this.collections[k]=items;d.close();this.mark()
        }
      }catch(ex){if(d.isConnected)d.querySelector("#collection-error").textContent=ex.message||"配置无效"}finally{this._busy=false;submit.disabled=false;controls.forEach(el=>el.disabled=false)}
    }
  }

  previewTargets(){const p=this.profiles().find(x=>x.id===this.previewProfile);return this.recipients().filter(r=>r.enabled&&p?.recipient_ids.includes(r.id))}
  previewMarkup(){
    const opts=(list,current)=>list.map(x=>'<option value="'+esc(x.id)+'" '+(x.id===current?'selected':'')+'>'+esc(x.name)+'</option>').join("");
    const targets=this.previewTargets();
    return '<div class="fields"><label class="field">通知方案<select id="preview-profile" '+(this._busy?'disabled':'')+'>'+opts(this.profiles(),this.previewProfile)+'</select></label><label class="field">通知接收人<select id="preview-recipient" '+(this._busy?'disabled':'')+'>'+opts(targets,this.previewRecipient)+'</select></label></div><div class="preview">'+(this.previewData?'<div class="message">'+esc(this.previewData.preview_text??this.previewData.message)+'</div>':'<p class="muted">暂无预览</p>')+'</div><div class="notice" role="status">'+esc(this.previewStatus)+'</div><div class="footer"><button id="generate" '+(this._busy?'disabled':'')+'>重新生成</button><button id="send-all" '+(this._busy||!targets.length?'disabled':'')+'>发送整套方案</button><button class="primary" id="send" '+(this._busy||!this.previewData?.message||!this.previewData?.preview_id||!this.previewRecipient?'disabled':'')+'>发送给当前接收人</button></div>'
  }
  bindPreview(){
    this.root.querySelector("#preview-profile").onchange=e=>{this.previewProfile=e.target.value;this.previewRecipient=this.previewTargets()[0]?.id||"";this.generatePreview()};
    this.root.querySelector("#preview-recipient").onchange=e=>{this.previewRecipient=e.target.value;this.generatePreview()};
    this.root.querySelector("#generate").onclick=()=>this.generatePreview();this.root.querySelector("#send").onclick=()=>this.sendPreview(false);this.root.querySelector("#send-all").onclick=()=>this.sendPreview(true)
  }
  async generatePreview(){if(this._busy||!this.previewProfile)return;this._busy=true;this.error="";this.previewStatus="正在生成…";this.previewData=null;this.render();try{this.previewData=await this.ws("preview",{profile_id:this.previewProfile,...(this.previewRecipient?{recipient_id:this.previewRecipient}:{})});this.previewStatus=""}catch(e){this.error=e.message||"预览生成失败";this.previewStatus=""}finally{this._busy=false;this.render()}}
  async sendPreview(all){if(this._busy||(!all&&!this.previewData?.preview_id))return;const names=all?this.previewTargets().map(x=>x.name).join("、"):this.nameOf(this.previewRecipient);if(!confirm("确认立即发送给 "+names+"？手动发送可能重复。"))return;this._busy=true;this.error="";this.previewStatus="正在发送…";if(!all&&this.previewData){this._sendPreviewId=this.previewData.preview_id;this.previewData.preview_id=null}this.render();try{const result=await this.ws("send",{confirmed:true,profile_id:this.previewProfile,...(!all?{recipient_id:this.previewRecipient,...(this._sendPreviewId?{preview_id:this._sendPreviewId}:{})}:{})});this.previewStatus=result.status==="dispatched"?"通知动作已执行，请核实接收端":"请核实通知状态："+result.status;if(!all&&this.previewData)this.previewData.preview_id=null}catch(e){this.error=e.message||"发送结果不确定，请先核实接收端";this.previewStatus=""}finally{this._sendPreviewId=null;this._busy=false;this.render()}}
  historyMarkup(){
    const profiles=Object.fromEntries(this.profiles().map(p=>[p.id,p.name]));
    const opts=(list,current)=>'<option value="">全部</option>'+list.map(x=>'<option value="'+esc(x.id)+'" '+(x.id===current?'selected':'')+'>'+esc(x.name)+'</option>').join("");
    const rows=(this.snapshot.history||[]).filter(x=>(!this.historyProfile||x.profile_id===this.historyProfile)&&(!this.historyRecipient||x.recipient_id===this.historyRecipient)&&(!this.historyDate||String(x.time).slice(0,10)===this.historyDate));
    const labels={dispatched:"已提交",delivery_unknown:"结果不确定",generation_failed:"生成失败",sending:"正在发送",cancelled:"配置变更，已取消",expired_before_dispatch:"已过有效期",skipped_empty:"无内容，已跳过"};
    return '<div class="fields"><label class="field">通知方案<select id="history-profile">'+opts(this.profiles(),this.historyProfile)+'</select></label><label class="field">接收人<select id="history-recipient">'+opts(this.recipients(),this.historyRecipient)+'</select></label></div><label class="field">发送日期<input id="history-date" type="date" value="'+esc(this.historyDate||"")+'"></label><button id="refresh-history">刷新</button><div class="list">'+rows.map(x=>'<div class="row"><div class="item"><b>'+esc(this.nameOf(x.recipient_id))+'</b><small>'+esc(profiles[x.profile_id]||"已删除方案")+' · '+esc(new Date(x.time).toLocaleString())+'</small><small>'+esc(x.trigger==="catchup"?"补发":x.automatic?"自动推送":"手动发送")+'</small></div><span>'+esc(labels[x.status]||x.status)+'</span></div>').join("")+'</div>'+(!rows.length?'<p class="muted">暂无通知记录</p>':'')
  }
  bindHistory(){this.root.querySelector("#history-date").onchange=e=>{this.historyDate=e.target.value;this.render()};this.root.querySelector("#history-profile").onchange=e=>{this.historyProfile=e.target.value;this.render()};this.root.querySelector("#history-recipient").onchange=e=>{this.historyRecipient=e.target.value;this.render()};this.root.querySelector("#refresh-history").onclick=()=>this.refreshHistory()}
  async refreshHistory(){try{const s=await this.ws("records/get");this.applySnapshot(s);this.render()}catch(e){this.error=e.message||"读取失败";this.render()}}
  listMarkup(){return '<div class="list">'+this.list().map((r,i)=>'<div class="row" data-index="'+i+'">'+(this.list().length>1?'<button class="handle" aria-label="拖动排序，或按上下箭头" title="拖动排序">'+icon("drag")+'</button>':'')+'<div class="item"><b>'+esc(r.name)+'</b><small>'+esc((r.calendar==="lunar"?"农历 "+(r.leap?"闰 ":""):"")+r.date+(r.enabled===false?" · 已停用":""))+'</small><small>通知：'+esc(this.audienceText(r))+'</small></div><button class="icon edit" aria-label="编辑">'+icon("edit")+'</button><button class="icon delete" aria-label="删除">'+icon("delete")+'</button></div>').join("")+'</div>'+(!this.list().length?'<p class="muted">暂无记录</p>':'')+'<button id="add">'+icon("plus")+' 添加</button>'+this.footerMarkup()}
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
  bindDrag(row,i,scope=this.root,mover=(a,b)=>this.move(a,b)){
      const handle=row.querySelector(".handle");
      if(!handle)return;
      handle.onkeydown=e=>{if(["ArrowUp","ArrowDown"].includes(e.key)){e.preventDefault();mover(i,i+(e.key==="ArrowUp"?-1:1))}};
      handle.onpointerdown=e=>{if(this._busy||e.button!==0)return;e.preventDefault();handle.setPointerCapture(e.pointerId);row.classList.add("dragging");let target=i;
        const move=ev=>{const rows=[...scope.querySelectorAll(".row")];const main=scope===this.root?this.root.querySelector("main"):scope,bounds=main.getBoundingClientRect();if(ev.clientY<bounds.top+45)main.scrollTop-=20;if(ev.clientY>bounds.bottom-45)main.scrollTop+=20;let best=Infinity;rows.forEach((r,j)=>{const b=r.getBoundingClientRect(),dist=Math.abs(ev.clientY-(b.top+b.bottom)/2);if(dist<best){best=dist;target=j}});rows.forEach((r,j)=>r.classList.toggle("target",j===target&&j!==i))};
        const end=ev=>{handle.removeEventListener("pointermove",move);handle.removeEventListener("pointerup",end);handle.removeEventListener("pointercancel",end);row.classList.remove("dragging");scope.querySelectorAll(".target").forEach(r=>r.classList.remove("target"));if(ev.type==="pointerup")mover(i,target)};
        handle.addEventListener("pointermove",move);handle.addEventListener("pointerup",end);handle.addEventListener("pointercancel",end)
      }
  }
  mark(){this.dirty.add(this.kind);this.error="";this.render()}
  move(from,to){const list=this.kind==="modules"?this.settingDraft.modules.module_order:this.list();if(this._busy||to<0||to>=list.length||from===to)return;const [r]=list.splice(from,1);list.splice(to,0,r);this.mark()}
  async save(){if(this._busy)return;const kind=this.kind;this._busy=true;this.render();try{const s=await this.ws("records/save",{kind,revision:this.snapshot.revisions[kind],records:this.list()});this.applySnapshot(s);this.error=""}catch(e){this.error=e.message||"提交失败"}finally{this._busy=false;this.render()}}
  openEditor(index){
    this.editIndex=index;this.edit=index>=0?clone(this.list()[index]):{name:"",enabled:true,date:"",audience:"none",recipient_ids:[],...(this.kind==="growth"?{age:true,days:false,weeks:false}:{calendar:"solar",leap:false,remind_days:this.kind==="birthdays"?30:365,...(this.kind==="birthdays"?{show_age:false}:{mode:"elapsed"})})};
    const area=this.root.querySelector("#dialogs");area.innerHTML='<dialog id="editor"></dialog><dialog id="picker"></dialog>';this.renderEditor();this.root.querySelector("#editor").showModal()
  }
  renderEditor(){
    const r=this.edit,kind=this.kind,dialog=this.root.querySelector("#editor");
    const check=(key,label)=>'<label class="check"><span>'+label+'</span><input class="toggle" type="checkbox" data-key="'+key+'" '+(r[key]?'checked':'')+'></label>';
    const select=(key,label,opts)=>'<label class="field">'+label+'<select data-key="'+key+'">'+Object.entries(opts).map(([k,v])=>'<option value="'+k+'" '+(r[key]===k?'selected':'')+'>'+v+'</option>').join("")+'</select></label>';
    dialog.innerHTML='<h2>'+(this.editIndex<0?"添加记录":"编辑记录")+'</h2><form id="edit-form"><div class="fields"><label class="field">名称或昵称<input data-key="name" maxlength="80" required value="'+esc(r.name)+'"></label>'+check("enabled","启用")+(kind==="growth"?"":select("calendar","日期类型",{solar:"公历",lunar:"农历"}))+'<label class="field">日期<button type="button" class="date-button" id="date">'+esc(r.date?(r.calendar==="lunar"?(r.leap?"农历闰月 ":"农历 "):"")+r.date:"选择日期")+''+icon("calendar")+'</button></label>'+(kind==="growth"?check("age","实际年龄")+check("days","出生累计天数")+check("weeks","出生累计周数"):'<label class="field">提前提醒天数<input type="number" min="0" max="365" step="1" required data-key="remind_days" value="'+r.remind_days+'"></label>'+(kind==="birthdays"?check("show_age","生日当天显示年龄"):select("mode","展示方式",MODES)))+'<hr>'+select("audience","通知接收范围",{none:"不通知",all:"全部接收人（含未来新增）",selected:"指定接收人"})+(r.audience==="selected"?this.recipients().map(x=>'<label class="check"><span>'+esc(x.name)+'</span><input class="toggle" type="checkbox" data-audience="'+esc(x.id)+'" '+((r.recipient_ids||[]).includes(x.id)?'checked':'')+'></label>').join(""):"")+'</div><div class="error" id="edit-error" role="alert"></div><div class="footer"><button type="button" id="cancel-edit">取消</button><button type="submit" class="primary" id="confirm-edit">保存</button></div></form>';
    dialog.querySelectorAll("[data-key]").forEach(el=>{const set=()=>{const k=el.dataset.key;const old=r[k];r[k]=el.type==="checkbox"?el.checked:el.type==="number"?Number(el.value):el.value;if(k==="calendar"&&old!==r[k]){r.date="";r.leap=false;this.renderEditor()}else if(k==="audience"&&old!==r[k]){r.recipient_ids=[];this.renderEditor()}};el.addEventListener(el.tagName==="SELECT"?"change":"input",set)});
    dialog.querySelectorAll("[data-audience]").forEach(el=>el.onchange=()=>{const id=el.dataset.audience;r.recipient_ids=el.checked?[...(r.recipient_ids||[]).filter(x=>x!==id),id]:(r.recipient_ids||[]).filter(x=>x!==id)});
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
