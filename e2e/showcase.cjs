// Run against the local Compose showcase with Mailpit and the approved public corpus indexed.
const { chromium } = require("playwright");
const { randomUUID } = require("node:crypto");
const assert = require("node:assert/strict");
const { readFileSync, mkdirSync } = require("node:fs");

async function run() {
  const {resolve} = require("node:path");
  const out = resolve(__dirname, "../.evaluation/redesign", randomUUID());
  mkdirSync(out,{recursive:true});
  const browser = await chromium.launch({headless:true,executablePath:process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH});
  let step = "signup";
  let page;
  try {
    page = await browser.newPage({viewport:{width:1024,height:900}});
    page.setDefaultTimeout(25000);
    async function checkLayout(screen) {
      for (const width of [1280,390]) {
        await page.setViewportSize({width,height:900});
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),screen+" overflows at "+width);
        await page.evaluate(()=>window.scrollTo(0,0));
        if (["dashboard", "overdue-register", "several-complaints"].includes(screen)) {
          const layout = await page.locator("footer").evaluate(footer => {
            const rect = footer.getBoundingClientRect();
            return {
              mainBottom: document.querySelector("main").getBoundingClientRect().bottom + scrollY,
              footerTop: rect.top + scrollY,
              footerBottom: rect.bottom + scrollY,
              pageBottom: Math.max(innerHeight, document.documentElement.scrollHeight),
            };
          });
          const context = screen + " at " + width + "px: " + JSON.stringify(layout);
          assert.ok(layout.footerTop >= layout.mainBottom - 1, "Footer overlaps main content: " + context);
          assert.ok(Math.abs(layout.footerBottom - layout.pageBottom) <= 1, "Footer misses page bottom: " + context);
        }
        await page.screenshot({path:resolve(out,screen+"-"+width+".png"),fullPage:true});
        if (screen.endsWith("-timeline")) {
          await page.getByRole("region",{name:"Complaint timeline"}).screenshot({path:resolve(out,screen+"-track-"+width+".png")});
        }
      }
      await page.setViewportSize({width:1280,height:900});
    }
    const button = name => page.getByRole("button",{name,exact:true});
    const id = randomUUID().slice(0,8);
    const title = "Undelivered field notebook "+id;
    const source = "Synthetic rehearsal receipt "+id+"\nProduct name: waterproof field notebook.\nAmount paid: INR 417.00.\nOrder reference: BOOK-"+id+".\nPurchase date: 2026-11-01.\nThe seller did not deliver the notebook.";
    await page.goto(process.env.SHOWCASE_URL || "http://localhost:3000");
    const hero = page.getByRole("link",{name:"Start a complaint",exact:true}).first();
    await hero.waitFor();
    await page.keyboard.press("Tab");
    assert.equal(await page.evaluate(()=>document.activeElement.textContent),"Skip to workspace");
    assert.notEqual(await page.evaluate(()=>getComputedStyle(document.activeElement).outlineStyle),"none");
    await page.keyboard.press("Enter");
    assert.equal(await page.evaluate(()=>document.activeElement.id),"workspace");
    await checkLayout("landing");
    await page.getByRole("link",{name:"See how it works"}).click();
    await page.getByRole("heading",{name:"How it works",exact:true}).waitFor();
    const summary = page.locator(".summary-band p");
    await summary.scrollIntoViewIfNeeded();
    await page.waitForFunction(()=>document.querySelectorAll(".summary-band .lit").length>0);
    await page.emulateMedia({reducedMotion:"reduce"});
    await page.waitForFunction(()=>document.querySelectorAll(".summary-band .lit").length===0);
    await page.emulateMedia({reducedMotion:"no-preference"});
    await hero.click();
    const interLoaded = await page.evaluate(async () => {
      const faces = await document.fonts.load('700 16px "Inter Variable"', "ESCALIORA");
      return faces.some(face => face.status === "loaded");
    });
    assert.ok(interLoaded, "The production page must load the bundled Inter Variable face");
    await checkLayout("signup");
    await page.getByLabel("Email",{exact:true}).fill("college-"+id+"@example.com");
    await page.locator("input[name=password]").fill(randomUUID());
    await button("Create account").click();
    await button("New complaint").first().waitFor();
    await page.getByText("Create a complaint to start tracking it.").waitFor();
    await checkLayout("dashboard");
    await button("New complaint").first().click();
    await page.getByLabel("Complaint title").fill(title);
    await page.getByLabel("What happened?").fill("The field notebook never arrived. I asked the seller for a refund.");
    await page.getByLabel("Company",{exact:true}).fill("Rehearsal Stationery");
    await button("Save complaint").click();
    await page.getByText("Your complaint is saved.",{exact:false}).waitFor();
    await page.locator(".due-box").getByText("No active deadline").waitFor();
    await button("Mark registered").waitFor();
    await checkLayout("new-timeline");
    step="upload and confirm manual facts";
    await page.getByRole("navigation",{name:"Complaint sections"}).getByRole("button",{name:"Evidence",exact:true}).click();
    await page.locator('input[type=file]').setInputFiles({name:"notebook-receipt.txt",mimeType:"text/plain",buffer:Buffer.from(source)});
    await button("Upload evidence").click();
    await page.getByText("notebook-receipt.txt",{exact:true}).first().waitFor();
    await checkLayout("evidence");
    await button("Overview").click();
    await button("Edit complaint").click();
    const indiaDateInput = days => new Date(Date.now()+days*86400000+330*60000).toISOString().slice(0,16);
    await page.getByLabel("Response deadline (India time)").fill(indiaDateInput(2));
    await page.getByLabel("Amount paid (INR)").fill("417.00");
    await page.getByLabel("Order or transaction reference").fill("BOOK-"+id);
    await button("Save complaint").click();
    await button("Mark registered").click();
    await button("Start awaiting response").click();
    await page.locator(".case-brief").getByText(/waiting for the company/).waitFor();
    await button("Record response").waitFor();
    assert.ok((await page.locator(".due-box").innerText()).includes("IST"));
    assert.ok((await page.locator(".due-box").innerText()).includes("Due in 2 days"));
    await checkLayout("awaiting-timeline");
    await button("Edit complaint").click();
    const pastDeadline=indiaDateInput(-1);
    await page.getByLabel("Response deadline (India time)").fill(pastDeadline);
    await button("Save complaint").click();
    step="worker overdue transition";
    for (let n=0;n<12 && !(await button("Start company escalation").count());n++) {
      await page.waitForTimeout(2500);
      await page.getByRole("button",{name:/Back to complaints$/}).click();
      await page.getByLabel("Your complaints").getByRole("button",{name:title,exact:true}).click();
      await page.getByRole("button",{name:"Edit complaint"}).waitFor();
    }
    await button("Start company escalation").waitFor();
    await page.getByRole("button",{name:/Back to complaints$/}).click();
    const register = page.getByRole("region",{name:"Your complaints"});
    const row = register.getByRole("listitem").filter({has:button(title)});
    await row.getByText("Overdue",{exact:true}).waitFor();
    assert.ok((await row.locator("time").innerText()).includes(pastDeadline.slice(0,4)));
    await checkLayout("overdue-register");
    await row.getByRole("button",{name:title,exact:true}).click();
    await button("Start company escalation").waitFor();
    await checkLayout("overview");
    await button("Start company escalation").click();
    await page.locator(".case-brief").getByText(/Company escalation has started/).waitFor();
    await page.locator(".due-box").getByText("No active deadline").waitFor();
    await checkLayout("escalation-timeline");
    step="source and draft approvals";
    await button("Review source set 7e3702abe814").click();
    await button("Approve these sources for my drafts").click();
    await button("Prepare local draft").click();
    await page.locator('input[name=citations]').locator("..").filter({hasText:/forty-eight hours/i}).first().getByRole("checkbox").check();
    await page.getByLabel("Requested outcome").selectOption("I request a refund.");
    await button("Save new version").click();
    await page.locator("article a").first().waitFor();
    assert.ok((await page.locator("article").innerText()).includes("417"));
    await checkLayout("draft");
    await button("Approve saved version 2").click();
    await page.getByLabel("Confirmed grievance officer email").fill("rehearsal@example.com");
    await button("Preview email").click();
    await button("Approve and send this email").click();
    await page.locator(".case-brief").getByText(/captured in Mailpit/).waitFor();
    await checkLayout("sent-timeline");
    step="package download";
    await page.locator("section").filter({has:page.getByRole("heading",{name:"Case package",exact:true})}).getByRole("combobox").selectOption("ejagriti");
    await page.getByRole("checkbox",{name:"notebook-receipt.txt"}).check();
    await button("Prepare package for review").click();
    await page.getByText("annexures/annexure-1.pdf",{exact:false}).first().waitFor();
    const preview=page.getByRole("link",{name:"Page 1",exact:true}).last();
    const image=await page.request.get(await preview.getAttribute("href").then(h=>new URL(h,page.url()).href));
    assert.ok(image.ok() && (await image.body()).subarray(1,4).toString()==="PNG");
    await page.getByRole("checkbox",{name:/checked the wording/}).check();
    await button("Approve this package").click();
    await page.getByRole("navigation",{name:"Complaint sections"}).getByRole("button",{name:"Escalation draft",exact:true}).click();
    await page.locator("article a").first().waitFor();
    await page.getByRole("navigation",{name:"Complaint sections"}).getByRole("button",{name:"Evidence",exact:true}).click();
    await page.getByText("notebook-receipt.txt",{exact:true}).first().waitFor();
    await page.getByRole("navigation",{name:"Complaint sections"}).getByRole("button",{name:"Case packages",exact:true}).click();
    await checkLayout("package");
    const [download]=await Promise.all([page.waitForEvent("download"),page.getByText("Download approved ZIP",{exact:true}).click()]);
    const bytes=readFileSync(await download.path());
    assert.equal(bytes.readUInt32LE(0),0x04034b50);
    assert.ok(bytes.includes(Buffer.from("annexures/annexure-1.pdf")));
    await page.getByRole("button",{name:/Back to complaints$/}).click();
    await page.getByText("No complaints currently overdue.").waitFor();
    await button("Open case packages").click();
    await page.getByRole("heading",{name:"Case package",exact:true}).waitFor();
    await page.getByRole("button",{name:/Back to complaints$/}).click();
    await page.getByText("Reminder history",{exact:true}).click();
    await page.getByText(/Reminder recorded/).waitFor();
    for(const extra of ["Missing manual","Late replacement"]){
      await button("New complaint").first().click();
      await page.getByLabel("Complaint title").fill(extra);
      await button("Save complaint").click();
      await page.getByRole("heading",{name:extra,exact:true}).waitFor();
      await page.getByRole("button",{name:/Back to complaints$/}).click();
    }
    await page.waitForFunction(()=>document.querySelectorAll(".case-row").length===3);
    await checkLayout("several-complaints");
    await page.getByRole("contentinfo").getByRole("link",{name:"How it works",exact:true}).click();
    await page.getByRole("heading",{name:"How it works",exact:true}).waitFor();
    console.log("Passed fresh signup, TXT upload, confirmed INR 417, worker overdue, cited draft, Mailpit send and ZIP download.",bytes.length,"bytes");
  } catch (e) {
    console.error("Browser check failed at",step,String(e.message).slice(0,800));
    if(page) console.error("Visible headings:",await page.getByRole("heading").allTextContents(),"Alerts:",await page.getByRole("alert").allTextContents());
    process.exitCode=1;
  } finally { await browser.close(); }
}
run().catch(e=>{console.error(String(e.message).slice(0,500));process.exitCode=1;});



