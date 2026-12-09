const { test, expect } = require("@playwright/test");
const path = require("node:path");
const script = path.join(__dirname, "../custom_components/daily_brief/frontend/records.js");
test.beforeEach(async ({page})=>{
  await page.setViewportSize({width:390,height:844});
  await page.setContent('<style>html,body{height:100%;margin:0;--primary-text-color:#111;--primary-background-color:#eee;--secondary-background-color:#ddd;--card-background-color:white;--divider-color:#aaa;--primary-color:#078dc0}</style><daily-brief-records></daily-brief-records>');
  await page.addScriptTag({path:script});
  await page.evaluate(()=>{
    const records={anniversaries:[{name:"A",enabled:true,calendar:"solar",date:"2000-01-01",leap:false,mode:"elapsed",remind_days:365},{name:"B",enabled:true,calendar:"solar",date:"2001-02-03",leap:false,mode:"elapsed",remind_days:365}],birthdays:[],growth:[]};
    const revisions={anniversaries:"1",birthdays:"1",growth:"1"};
    const order=["date","weather","alerts","advice","anniversaries","birthdays","growth"];
    const settings={basic:{global_auto:true,history_days:30,default_profile_id:"p",auto:true,title:"每日早报",send_time:"07:27:00",weekdays:["0","1","2","3","4","5","6"],catchup:true,catchup_until:"10:00:00"},
      weather:{use_home:true,latitude:null,longitude:null,place:"",weather_fields:["current","today"],weather_cache_minutes:15,location_max_minutes:120},
      modules:{module_order:order,modules:[...order]},
      notification:{channel:"none",notification_action:"",notify_entities:[],include_title:true,message_field:"message",title_field:"title",notification_data:{}}};
    const settings_revisions={basic:"1",weather:"1",modules:"1",notification:"1"};
    const collections={recipients:[{id:"a",name:"示例甲",enabled:true,location_mode:"home",fallback_mode:"home",place:"",channel:"script",notification_action:"script.example",message_field:"message",title_field:"title",notification_data:{},target_field:"recipient",target_value:"target-a"},{id:"b",name:"示例乙",enabled:true,location_mode:"custom",fallback_mode:"home",latitude:28,longitude:116,place:"示例地点",channel:"script",notification_action:"script.example",message_field:"message",title_field:"title",notification_data:{},target_field:"recipient",target_value:"target-b"}],profiles:[{id:"p",name:"示例方案",enabled:true,recipient_ids:["a","b"],...settings.basic,...settings.modules,weather_fields:["current","today"]}]};
    window.sent=0;window.calls=[];
    document.querySelector("daily-brief-records").hass={
      states:{
        "script.wechat_demo":{state:"off",attributes:{friendly_name:"示例微信通知"}},
        "script.wechat_demo_send_one":{state:"off",attributes:{friendly_name:"微信发送（内部）"}},
        "notify.xiaomi_cn_reset":{state:"unknown",attributes:{friendly_name:"净水器重置滤芯"}},
        "notify.phone":{state:"unknown",attributes:{friendly_name:"手机"}},
        "select.wechat_active_target":{state:"a@im.wechat",attributes:{friendly_name:"示例甲 Active Target",options:["a@im.wechat"]}},
        "select.wechat_active_target_2":{state:"b@im.wechat",attributes:{friendly_name:"示例乙 Active Target",options:["b@im.wechat"]}},
        "person.example":{state:"home",attributes:{friendly_name:"示例成员"}}
      },
      services:{script:{
        example:{fields:{message:{},title:{},recipient:{},event_key:{},ttl_seconds:{}}},
        wechat_demo:{fields:{message:{},title:{},recipient:{},event_key:{},ttl_seconds:{},level:{default:"normal"}}},
        wechat_demo_send_one:{fields:{message:{},recipient:{}}},
        untyped:{}
      },notify:{persistent_notification:{fields:{message:{}}},example:{fields:{message:{}}},mobile_app_phone:{fields:{message:{}}},notify:{fields:{message:{}}},send_message:{fields:{message:{}}}}},
      callWS:async msg=>{
      const snapshot=()=>({today:"2026-12-07",records:JSON.parse(JSON.stringify(records)),revisions:{...revisions},settings:JSON.parse(JSON.stringify(settings)),settings_revisions:{...settings_revisions},collections:JSON.parse(JSON.stringify(collections)),config_revision:"1",default_profile_id:"p",history:[],time_zone:"Asia/Shanghai",profile_defaults:{auto:true,title:"每日早报",send_time:"07:27:00",weekdays:["0","1","2","3","4","5","6"],catchup:true,catchup_until:"10:00:00"},notification_entities:[{entity_id:"notify.phone",platform:"mobile_app",name:"手机"}],notification_actions:{script:["script.example","script.wechat_demo","script.wechat_demo_send_one","script.untyped"],notify:["notify.persistent_notification","notify.example","notify.mobile_app_phone","notify.notify","notify.send_message"]}});
      window.calls.push(msg);
      if(msg.type.endsWith("/get"))return snapshot();
      if(msg.type==="daily_brief/settings/save"){settings[msg.section]=msg.settings;settings_revisions[msg.section]="2";return snapshot()}
      if(msg.type==="daily_brief/collections/save"){if(msg.kind==="recipients"&&msg.items.some(r=>r.target_value==="bad-target"))throw Error("测试：接收目标无效");collections[msg.kind]=msg.items.map((r,i)=>({...r,id:r.id||"new-"+i}));return snapshot()}
      if(msg.type==="daily_brief/preview")return {title:"示例早报",message:"示例专属："+msg.recipient_id,preview_text:"【示例早报】\n\n示例专属："+msg.recipient_id,preview_id:"preview-"+msg.recipient_id};
      if(msg.type==="daily_brief/weather/search")return [{name:"示例城区",latitude:28,longitude:116,country:"中国",admin1:"示例省",admin2:"示例市",admin3:"示例城区",administration:"中国 · 示例省 · 示例市",label:"中国 · 示例省 · 示例市 · 示例城区"},{name:"同名城区",latitude:30,longitude:120,country:"中国",administration:"中国 · 其他省 · 其他市",label:"中国 · 其他省 · 其他市 · 同名城区"}];
      if(msg.type==="daily_brief/send"){window.sent++;return {status:"dispatched"}}
      if(msg.type==="daily_brief/collections/validate"){
        if(msg.kind==="recipients"&&msg.items.some(r=>r.target_value==="bad-target"))throw Error("测试：接收目标无效");
        return {valid:true}
      }
      if(msg.type.endsWith("/validate"))return msg.record;
      if(msg.type.endsWith("/save")){records[msg.kind]=msg.records;revisions[msg.kind]="2";return snapshot()}
      if(msg.type.endsWith("/lunar"))return Array.from({length:13},(_,i)=>({month:i<2?i+1:i===2?2:i,leap:i===2,days:i===2?29:30,past_days:29,weekday:0}));
      throw Error("Unexpected message");
    }};
  });
  await expect(page.getByRole("heading",{name:"Daily Brief"})).toBeVisible();
  await expect(page.locator("[data-tab]")).toHaveCount(8);
});
test("year jump and leap-day selection, batch save",async({page})=>{
  await page.locator('[data-tab="growth"]').click();
  await page.locator("#add").click();
  await page.locator('[data-key=name]').fill("示例");
  await page.locator("#date").click();
  await page.locator("#year").selectOption("2024");
  await page.locator("#month").selectOption("2:0");
  await expect(page.locator('[data-day="29"]')).toBeVisible();
  await expect(page.locator('[data-day="30"]')).toHaveCount(0);
  await expect(page.locator("#ok-picker")).toBeDisabled();
  await page.locator('[data-day="29"]').click();
  await page.locator("#ok-picker").click();
  await expect(page.locator("#date")).toContainText("2024-02-29");
  await page.locator("#confirm-edit").click();
  await expect(page.locator(".row")).toContainText("2024-02-29");
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
});
test("lunar leap month and invalid day excluded",async({page})=>{
  await page.locator('[data-tab="birthdays"]').click();
  await page.locator("#add").click();
  await page.locator('[data-key=name]').fill("示例");
  await page.locator('[data-key=calendar]').selectOption("lunar");
  await page.locator("#date").click();
  await page.locator("#year").selectOption("2023");
  await page.locator("#month").selectOption("2:1");
  await expect(page.locator('[data-day="30"]')).toHaveCount(0);
  await page.locator('[data-day="29"]').click();
  await page.locator("#ok-picker").click();
  await expect(page.locator("#date")).toContainText("农历闰月 2023-02-29");
  await page.locator("#confirm-edit").click();
  await expect(page.locator(".row")).toContainText("农历 闰 2023-02-29");
});
test("drag reorder and discard",async({page})=>{
  await page.locator('[data-tab="anniversaries"]').click();
  const handle=page.locator(".handle").first(),last=page.locator(".row").last();
  const a=await handle.boundingBox(),b=await last.boundingBox();
  await page.mouse.move(a.x+a.width/2,a.y+a.height/2);
  await page.mouse.down();
  await page.mouse.move(b.x+b.width/2,b.y+b.height/2,{steps:8});
  await page.mouse.up();
  await expect(page.locator(".row").first()).toContainText("B");
  await page.locator("#discard").click();
  await expect(page.locator(".row").first()).toContainText("A");
});
test("birthdays forbid future dates",async({page})=>{
  await page.locator('[data-tab="birthdays"]').click();
  await page.locator("#add").click();
  await page.locator("#date").click();
  await expect(page.locator('[data-day="8"]')).toBeDisabled();
});

test("global settings contain only three fields; weather moved to recipient",async({page})=>{
  await expect(page.locator('[data-tab="weather"]')).toHaveCount(0);
  await page.locator('[data-tab="basic"]').click();
  await expect(page.locator("[data-setting]")).toHaveCount(3);
  await page.locator('[data-setting="global_auto"]').uncheck();
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
  await page.locator("#back").click();
  await page.locator('[data-tab="recipients"]').click();
  await page.locator(".edit").first().click();
  await page.locator('[data-c="location_mode"]').selectOption("custom");
  await page.locator("#place-query").fill("示例");
  await page.locator("#place-search").click();
  await expect(page.locator("[data-place]").first()).toContainText("中国 · 示例省 · 示例市");
  await page.locator("[data-place]").first().click();
  await expect(page.locator("#place-query")).toHaveValue("中国 · 示例省 · 示例市 · 示例城区");
  await expect(page.locator('[data-c="latitude"]')).not.toBeVisible();
  await page.locator("#advanced-settings summary").click();
  await expect(page.locator('[data-c="latitude"]')).toHaveValue("28");
  await page.locator("#collection-form button[type=submit]").click();
  await expect(page.locator("#collection-editor")).toHaveCount(0);
  await expect(page.locator("#save")).toHaveCount(0);
});
test("automatic action fields and target selection, save immediately",async({page})=>{
  await page.locator('[data-tab="recipients"]').click();
  await page.locator("#add").click();
  await expect(page.locator('[data-c="location_mode"]')).toHaveValue("home");
  await page.locator('[data-c="name"]').fill("示例丙");
  await page.locator("#delivery-route").selectOption("script:script.wechat_demo");
  await expect(page.locator('[data-c="message_field"]')).not.toBeVisible();
  await page.locator("#target-choice").selectOption("a@im.wechat");
  await expect(page.locator("#target-choice")).toHaveValue("a@im.wechat");
  await page.locator("#collection-form button[type=submit]").click();
  await expect(page.locator("#collection-editor")).toHaveCount(0);
  await expect(page.locator("#save")).toHaveCount(0);
  const data=await page.evaluate(()=>window.calls.filter(x=>x.type==="daily_brief/collections/save").at(-1).items.at(-1));
  expect(data.target_value).toBe("a@im.wechat");
  expect(data.target_field).toBe("recipient");
  expect(data.message_field).toBe("message");
  expect(data.title_field).toBe("title");
  expect(data.event_key_field).toBe("event_key");
  expect(data.ttl_field).toBe("ttl_seconds");
  expect(data.notification_data).toEqual({level:"normal"});
});
test("manual target and server validation stay in editor",async({page})=>{
  await page.locator('[data-tab="recipients"]').click();
  await page.locator("#add").click();
  await page.locator('[data-c="name"]').fill("示例丙");
  await page.locator("#delivery-route").selectOption("script:script.wechat_demo");
  await page.locator("#collection-form button[type=submit]").click();
  await expect(page.locator("#collection-error")).toContainText("接收目标不能为空");
  await page.locator("#target-choice").selectOption("__manual__");
  await page.locator('[data-c="target_value"]').fill("bad-target");
  await page.locator("#collection-form button[type=submit]").click();
  await expect(page.locator("#collection-error")).toContainText("接收目标无效");
  await expect(page.locator("#collection-editor")).toBeVisible();
  await page.locator('[data-c="target_value"]').fill("manual-target");
  await page.locator("#collection-form button[type=submit]").click();
  await expect(page.locator("#collection-editor")).toHaveCount(0);
  const data=await page.evaluate(()=>window.calls.filter(x=>x.type==="daily_brief/collections/save").at(-1).items.at(-1));
  expect(data.target_value).toBe("manual-target");
});
test("unknown action requires explicit routing and modal footer stays visible",async({page})=>{
  await page.locator('[data-tab="recipients"]').click();
  await page.locator("#add").click();
  await page.locator('[data-c="name"]').fill("示例丙");
  await page.locator("#delivery-route").selectOption("__manual_route__");
  await page.locator("#manual-action").fill("script.untyped");
  page.once("dialog",d=>d.accept());
  await page.locator("#use-manual-action").click();
  await expect(page.locator('[data-c="message_field"]')).toBeVisible();
  await page.locator("#collection-form button[type=submit]").click();
  await expect(page.locator("#collection-error")).toContainText("请配置定向参数");
  await page.locator('[data-c="dedicated"]').check();
  const scroll=page.locator("#collection-editor .dialog-scroll");
  await scroll.evaluate(el=>el.scrollTop=el.scrollHeight);
  const footer=await page.locator("#collection-editor .footer").boundingBox(),dialog=await page.locator("#collection-editor").boundingBox();
  expect(footer.y+footer.height).toBeLessThanOrEqual(dialog.y+dialog.height+1);
  await page.locator("#collection-form button[type=submit]").click();
  await expect(page.locator("#collection-editor")).toHaveCount(0);
});
test("profile fixed modules toggle and sort",async({page})=>{
  await page.locator('[data-tab="profiles"]').click();
  await page.locator(".edit").click();
  await expect(page.locator(".module-order .row")).toHaveCount(8);
  await page.locator('[data-cmulti="modules"][data-value="weather"]').uncheck();
  await page.locator(".module-order .handle").first().focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.locator(".module-order .row").first()).toContainText("天气信息");
  await expect(page.locator('[data-cmulti="modules"][data-value="weather"]')).not.toBeChecked();
  await page.locator("#collection-form button[type=submit]").click();
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
});
test("recipient parameters, differentiated preview and confirmed send",async({page})=>{
  await page.locator('[data-tab="recipients"]').click();
  await page.locator(".edit").first().click();
  await page.locator('[data-c="target_value"]').fill("target-new");
  await page.locator("#advanced-settings summary").click();
  await page.locator('[data-c="event_key_field"]').fill("event_key");
  await page.locator("#collection-extra").fill('{"level":"normal"}');
  await page.locator("#collection-form button[type=submit]").click();
  await expect(page.locator("#collection-editor")).toHaveCount(0);
  await expect(page.locator("#save")).toHaveCount(0);
  await page.locator("#back").click();
  await page.locator('[data-tab="preview"]').click();
  await expect(page.locator(".preview")).toContainText("示例专属：a");
  await expect(page.locator(".preview h2")).toHaveCount(0);
  await expect(page.locator(".preview")).toContainText("【示例早报】");
  await page.locator("#preview-recipient").selectOption("b");
  await expect(page.locator(".preview")).toContainText("示例专属：b");
  page.once("dialog",d=>d.dismiss());
  await page.locator("#send").click();
  expect(await page.evaluate(()=>window.sent)).toBe(0);
  page.once("dialog",d=>d.accept());
  await page.locator("#send").click();
  await expect(page.getByRole("status")).toContainText("通知动作已执行");
  expect(await page.evaluate(()=>window.calls.filter(x=>x.type==="daily_brief/send").at(-1).recipient_id)).toBe("b");
  expect(await page.evaluate(()=>window.calls.filter(x=>x.type==="daily_brief/send").at(-1).preview_id)).toBe("preview-b");
  await expect(page.locator("#send")).toBeDisabled();
  await page.locator("#generate").click();
  await expect(page.locator("#send")).toBeEnabled();
});
test("record audience is independent",async({page})=>{
  await page.locator('[data-tab="anniversaries"]').click();
  await page.locator(".edit").first().click();
  await page.locator('[data-key="audience"]').selectOption("selected");
  await page.locator('[data-audience="b"]').check();
  await page.locator("#confirm-edit").click();
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
  const msg=await page.evaluate(()=>window.calls.filter(x=>x.type==="daily_brief/records/save").at(-1));
  expect(msg.records[0].recipient_ids).toEqual(["b"]);
});
test("history filters",async({page})=>{
  await page.locator('[data-tab="history"]').click();
  await expect(page.locator("#history-recipient")).toBeVisible();
  await page.locator("#history-recipient").selectOption("a");
  await expect(page.getByText("暂无通知记录")).toBeVisible();
});
test("one record omits handle, locale sets calendar order",async({page})=>{
  await page.evaluate(()=>{document.querySelector("daily-brief-records")._hass.locale={first_weekday:"sunday",language:"zh-CN"}});
  await page.locator('[data-tab="growth"]').click();
  await page.locator("#add").click();
  await page.locator('[data-key=name]').fill("示例");
  await page.locator("#date").click();
  await expect(page.locator(".weekday").first()).toHaveText("日");
  await page.locator("#ok-picker").click();
  await page.locator("#confirm-edit").click();
  await expect(page.locator(".row")).toHaveCount(1);
  await expect(page.locator(".handle")).toHaveCount(0);
  await expect(page.locator("#save")).toHaveText("保存");
  await page.locator("#save").click();
  await expect(page.locator("#discard")).toBeHidden();
  await page.locator(".edit").click();
  await page.evaluate(()=>{document.querySelector("daily-brief-records")._hass.locale={first_weekday:"monday",language:"zh-CN"}});
  await page.locator("#date").click();
  await expect(page.locator(".weekday").first()).toHaveText("一");
});

test("notification catalog filters device operations and uses compact native selection",async({page})=>{
  await page.locator('[data-tab="recipients"]').click();
  await page.locator("#add").click();
  const select=page.locator("#delivery-route");
  await expect(select.locator('option[value="script:script.wechat_demo"]')).toHaveText("示例微信通知");
  await expect(select.locator('option[value="entity:notify.phone"]')).toHaveText("手机");
  for(const value of ["entity:notify.xiaomi_cn_reset","script:script.wechat_demo_send_one","script:script.untyped","action:notify.notify","action:notify.send_message","action:notify.mobile_app_phone"]){
    await expect(select.locator('option[value="'+value+'"]')).toHaveCount(0)
  }
  await expect(select.locator("optgroup")).toHaveCount(4);
  await expect(page.locator('[data-c="place"]')).not.toBeVisible();
  await expect(page.locator("#route-search")).toHaveCount(0);
  await expect(select.locator('option[value="action:notify.persistent_notification"]')).toHaveText("HA 持久化通知");
  await select.selectOption("script:script.wechat_demo");
  await expect(page.locator("#target-choice option")).toHaveCount(4);
  await page.locator("#advanced-settings summary").click();
  await expect(page.locator('[data-c="place"]')).toBeVisible();
});

test("recipient deletion persists directly and cancellation does not mutate",async({page})=>{
  await page.locator('[data-tab="recipients"]').click();
  await expect(page.locator("#save")).toHaveCount(0);
  page.once("dialog",d=>d.dismiss());
  await page.locator(".delete").first().click();
  await expect(page.locator(".row")).toHaveCount(2);
  page.once("dialog",d=>d.accept());
  await page.locator(".delete").first().click();
  await expect(page.locator(".row")).toHaveCount(1);
  const saved=await page.evaluate(()=>window.calls.filter(x=>x.type==="daily_brief/collections/save").at(-1));
  expect(saved.items.map(x=>x.id)).toEqual(["b"]);
});


test("recipient schedule and blank title overrides persist without changing defaults",async({page})=>{
  await page.locator('[data-tab="profiles"]').click();
  await page.locator(".edit").click();
  await page.locator('[data-recipient-override="b"] summary').click();
  await page.locator('[data-override-toggle="b"][data-key="send_time"]').check();
  await page.locator('[data-override="b"][data-key="send_time"]').fill("08:00");
  await page.locator('[data-override-toggle="b"][data-key="title"]').check();
  await page.locator('[data-override="b"][data-key="title"]').fill("");
  await expect(page.locator('[data-c="send_time"]')).toHaveValue("07:27");
  await page.locator("#collection-form button[type=submit]").click();
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
  const saved=await page.evaluate(()=>window.calls.filter(x=>x.type==="daily_brief/collections/save").at(-1).items[0]);
  expect(saved.recipient_overrides.b).toEqual({send_time:"08:00",title:""});
  expect(saved.send_time).toBe("07:27:00");
  await page.locator(".copy").click();
  await expect(page.locator('[data-c="auto"]')).not.toBeChecked();
});


test("recipient override can be restored and survives temporary deselection",async({page})=>{
  await page.locator('[data-tab="profiles"]').click();
  await page.locator(".edit").click();
  await page.locator('[data-recipient-override="b"] summary').click();
  await page.locator('[data-override-toggle="b"][data-key="send_time"]').check();
  await page.locator('[data-override="b"][data-key="send_time"]').fill("08:00");
  await expect(page.locator('[data-recipient-override="b"] summary')).toContainText("08:00");
  await page.locator('[data-cmulti="recipient_ids"][data-value="b"]').uncheck();
  await page.locator('[data-cmulti="recipient_ids"][data-value="b"]').check();
  const section=page.locator('[data-recipient-override="b"]');
  if(!await section.evaluate(e=>e.open))await section.locator("summary").click();
  await expect(section.locator('[data-override="b"][data-key="send_time"]')).toHaveValue("08:00");
  await section.locator('[data-reset-override="b"]').click();
  await expect(section.locator('[data-override-toggle="b"][data-key="send_time"]')).not.toBeChecked();
});
