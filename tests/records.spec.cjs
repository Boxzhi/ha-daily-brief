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
    document.querySelector("daily-brief-records").hass={callWS:async msg=>{
      const snapshot=()=>({today:"2026-12-07",records:JSON.parse(JSON.stringify(records)),revisions:{...revisions}});
      if(msg.type.endsWith("/get"))return snapshot();
      if(msg.type.endsWith("/validate"))return msg.record;
      if(msg.type.endsWith("/save")){records[msg.kind]=msg.records;revisions[msg.kind]="2";return snapshot()}
      if(msg.type.endsWith("/lunar"))return Array.from({length:13},(_,i)=>({month:i<2?i+1:i===2?2:i,leap:i===2,days:i===2?29:30,past_days:29,weekday:0}));
      throw Error("Unexpected message");
    }};
  });
  await expect(page.getByRole("heading",{name:"纪念日管理"})).toBeVisible();
  await expect(page.locator(".row")).toHaveCount(2);
});
test("year jump and leap-day selection, batch save",async({page})=>{
  await page.getByRole("button",{name:"成长记录",exact:true}).click();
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
  await page.getByRole("button",{name:"生日管理",exact:true}).click();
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
  await page.getByRole("button",{name:"生日管理",exact:true}).click();
  await page.locator("#add").click();
  await page.locator("#date").click();
  await expect(page.locator('[data-day="8"]')).toBeDisabled();
});
