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
    const settings={basic:{auto:true,title:"每日早报",send_time:"07:27:00",weekdays:["0","1","2","3","4","5","6"],catchup:true,catchup_until:"10:00:00"},
      weather:{use_home:true,latitude:null,longitude:null,place:"",weather_fields:["current","today"]},
      modules:{module_order:order,modules:[...order]},
      notification:{channel:"none",notification_action:"",notify_entities:[],include_title:true,message_field:"message",title_field:"title",notification_data:{}}};
    const settings_revisions={basic:"1",weather:"1",modules:"1",notification:"1"};
    window.sent=0;
    document.querySelector("daily-brief-records").hass={callWS:async msg=>{
      const snapshot=()=>({today:"2026-12-07",records:JSON.parse(JSON.stringify(records)),revisions:{...revisions},settings:JSON.parse(JSON.stringify(settings)),settings_revisions:{...settings_revisions},time_zone:"Asia/Shanghai",notification_actions:{script:["script.example"],notify:["notify.example"]}});
      if(msg.type.endsWith("/get"))return snapshot();
      if(msg.type==="daily_brief/settings/save"){settings[msg.section]=msg.settings;settings_revisions[msg.section]="2";return snapshot()}
      if(msg.type==="daily_brief/preview")return {title:settings.basic.title,message:"示例早报"};
      if(msg.type==="daily_brief/send"){window.sent++;return {status:"dispatched"}}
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

test("all eight entries and saved basic settings",async({page})=>{
  await page.locator('[data-tab="basic"]').click();
  await page.locator('[data-setting="title"]').fill("测试早报");
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
  await page.locator("#back").click();
  await page.locator('[data-tab="weather"]').click();
  await page.locator('[data-setting="use_home"]').uncheck();
  await expect(page.locator('[data-setting="latitude"]')).toBeVisible();
  await page.locator('[data-setting="latitude"]').fill("28");
  await page.locator('[data-setting="longitude"]').fill("116");
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
  await page.locator("#back").click();
  await page.locator('[data-tab="preview"]').click();
  await expect(page.locator(".preview")).toContainText("测试早报");
  await expect(page.locator("#send")).toBeDisabled();
});
test("fixed modules toggle and sort",async({page})=>{
  await page.locator('[data-tab="modules"]').click();
  await expect(page.locator(".row")).toHaveCount(7);
  await page.locator('[data-value="weather"]').uncheck();
  await page.locator(".handle").first().focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.locator(".row").first()).toContainText("天气信息");
  await expect(page.locator('[data-value="weather"]')).not.toBeChecked();
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
  await expect(page.locator(".row")).toHaveCount(7);
});
test("notification parameters and confirmed send",async({page})=>{
  await page.locator('[data-tab="notification"]').click();
  await page.locator('[data-setting="channel"]').selectOption("script");
  await page.locator('[data-setting="notification_action"]').selectOption("script.example");
  await page.locator("#extra").fill('{"level":"normal"}');
  await page.locator("#save").click();
  await expect(page.locator("#save")).toBeDisabled();
  await page.locator("#back").click();
  await page.locator('[data-tab="preview"]').click();
  await expect(page.locator(".preview")).toContainText("示例早报");
  page.once("dialog",d=>d.dismiss());
  await page.locator("#send").click();
  expect(await page.evaluate(()=>window.sent)).toBe(0);
  page.once("dialog",d=>d.accept());
  await page.locator("#send").click();
  await expect(page.getByRole("status")).toContainText("通知动作已执行");
  expect(await page.evaluate(()=>window.sent)).toBe(1);
});

test("compact controls and weather groups",async({page})=>{
  await page.locator('[data-tab="weather"]').click();
  await expect(page.getByText("天气信息",{exact:true})).toBeVisible();
  await expect(page.getByText("异常提醒",{exact:true})).toBeVisible();
  await expect(page.locator("#discard")).toBeHidden();
  await page.locator('[data-value="sun"]').check();
  await expect(page.locator("#discard")).toBeVisible();
  await page.locator("#discard").click();
  await expect(page.locator("#discard")).toBeHidden();
  await page.locator("#back").click();
  await page.locator('[data-tab="modules"]').click();
  await expect(page.locator(".settings")).toHaveCount(0);
  await expect(page.locator(".row")).toHaveCount(7);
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
