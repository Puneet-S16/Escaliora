import assert from "node:assert/strict";
import test from "node:test";
import {activeReply, milestones, relativeDue} from "../lib/progress.ts";

test("reply deadline becomes historical after a response or escalation",()=>{
  for(const status of ["draft","registered","awaiting_response","overdue"]) assert.equal(activeReply(status),true);
  for(const status of ["responded","sent","escalation_drafting","closed"]) assert.equal(activeReply(status),false);
  const due="2026-12-03T10:00:00Z";
  assert.equal(relativeDue(due,Date.parse("2026-12-01T10:00:00Z")),"Due in 2 days");
  assert.equal(relativeDue(due,Date.parse("2026-12-04T10:00:00Z")),"Overdue by 1 day");
});
test("an early resolution does not invent escalation or manual handoff",()=>{
  const events=["response_resolved","awaiting_response","evidence_added","registered","complaint_created"]
    .map((kind,i)=>({kind,occurred_at:new Date(100000-i*1000).toISOString()}));
  const result=milestones("resolved",events);
  assert.deepEqual(result.map(s=>s.label),["Created","Registered","Company reply","Resolution"]);
  assert.deepEqual(result.map(s=>s.state),["Completed","Completed","Completed","Current"]);
  assert.equal(result.at(-1).time,events[0].occurred_at);
});
test("upcoming steps have no fabricated dates",()=>{
  const rows=milestones("draft",[{kind:"complaint_created",occurred_at:"2026-12-01T09:00:00Z"}]);
  assert.ok(rows.slice(1).every(s=>s.time===undefined && ["Upcoming","If needed"].includes(s.state)));
});
