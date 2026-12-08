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
    const collections={recipients:[{id:"a",name:"示例甲",enabled:true,location_mode:"home",fallback_mode:"default",place:"",channel:"script",notification_action:"script.example",message_field:"message",title_field:"title",notification_data:{},target_field:"recipient",target_value:"target-a"},{id:"b",name:"示例乙",enabled:true,location_mode:"custom",fallback_mode:"default",latitude:28,longitude:116,place:"示例地点",channel:"script",notification_action:"script.example",message_field:"message",title_field:"title",notification_data:{},target_field:"recipient",target_value:"target-b"}],profiles:[{id:"p",name:"示例方案",enabled:true,recipient_ids:["a","b"],...settings.basic,...settings.modules,weather_fields:["current","today"]}]};
    window.sent=0;window.calls=[];
    document.querySelector("daily-brief-records").hass={callWS:async msg=>{
      const snapshot=()=>({today:"2026-12-07",records:JSON.parse(JSON.stringify(records)),revisions:{...revisions},settings:JSON.parse(JSON.stringify(settings)),settings_revisions:{...settings_revisions},collections:JSON.parse(JSON.stringify(collections)),config_revision:"1",default_profile_id:"p",history:[],time_zone:"Asia/Shanghai",notification_actions:{script:["script.example"],notify:["notify.example"]}});
      window.calls.push(msg);
      if(msg.type.endsWith("/get"))return snapshot();
      if(msg.type==="daily_brief/settings/save"){settings[msg.section]=msg.settings;settings_revisions[msg.section]="2";return snapshot()}
      if(msg.type==="daily_brief/collections/save"){collections[msg.kind]=msg.items.map((r,i)=>({...r,id:r.id||"new-"+i}));return snapshot()}
      if(msg.type==="daily_brief/preview")return {title:"示例早报",message:"示例专属："+msg.recipient_id};
      if(msg.type==="daily_brief/weather/search")return [{name:"示例城市",latitude:28,longitude:116,country:"中国"}];
      if(msg.type==="daily_brief/send"){window.sent++;return {status:"dispatched"}}
      if(msg.type.endsWith("/validate"))return msg.record;
      if(msg.type.endsWith("/save")){records[msg.kind]=msg.records;revisions[msg.kind]="2";return snapshot()}
      if(msg.type.endsWith("/lunar"))return Array.from({length:13},(_,i)=>({month:i<2?i+1:i===2?2:i,leap:i===2,days:i===2?29:30,past_days:29,weekday:0}));
      throw Error("Unexpected message");
    }};
  });
  await expect(page.getByRole("heading",{name:"Daily Brief"})).toBeVisible();
  await expect(page.locator("[data-tab]")).toHaveCount(9);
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

test("global and weather settings",async({page})=>{
  await page.locator('[data-tab="basic"]').click();
  await page.locator('[data-setting="global_auto"]').uncheck();
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
  await page.locator("#back").click();
  await page.locator('[data-tab="weather"]').click();
  await page.locator('[data-setting="use_home"]').uncheck();
  await page.locator("#place-query").fill("示例");
  await page.locator("#place-search").click();
  await page.locator("[data-place]").click();
  await expect(page.locator('[data-setting="latitude"]')).toHaveValue("28");
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
});
test("profile fixed modules toggle and sort",async({page})=>{
  await page.locator('[data-tab="profiles"]').click();
  await page.locator(".edit").click();
  await expect(page.locator(".module-order .row")).toHaveCount(7);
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
  await page.locator('[data-c="event_key_field"]').fill("event_key");
  await page.locator("#collection-extra").fill('{"level":"normal"}');
  await page.locator("#collection-form button[type=submit]").click();
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
  await page.locator("#back").click();
  await page.locator('[data-tab="preview"]').click();
  await expect(page.locator(".preview")).toContainText("示例专属：a");
  await page.locator("#preview-recipient").selectOption("b");
  await expect(page.locator(".preview")).toContainText("示例专属：b");
  page.once("dialog",d=>d.dismiss());
  await page.locator("#send").click();
  expect(await page.evaluate(()=>window.sent)).toBe(0);
  page.once("dialog",d=>d.accept());
  await page.locator("#send").click();
  await expect(page.getByRole("status")).toContainText("通知动作已执行");
  expect(await page.evaluate(()=>window.calls.filter(x=>x.type==="daily_brief/send").at(-1).recipient_id)).toBe("b");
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
