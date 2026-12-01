export const nextActions: Record<string,[string,string]> = {
  draft:["Your complaint is saved. Add your proof and mark it registered once you have contacted the company.","Mark registered"],
  registered:["The complaint is registered with the company. Start tracking its reply.","Start awaiting response"],
  awaiting_response:["You are waiting for the company’s reply. Record the outcome when you hear back.","Record response"],
  overdue:["The reply deadline passed while you were waiting. If the problem is still open, you can escalate it.","Start company escalation"],
  responded:["A response outcome was recorded. If it did not resolve the problem, you can escalate it.","Start company escalation"],
  escalation_drafting:["Company escalation has started. Review the sources and wording before approving the draft.","Escalation draft"],
  approved:["You approved the saved draft. Review the recipient and message before the Mailpit demonstration.","Escalation draft"],
  sent:["The approved company escalation email for the grievance officer was captured in Mailpit.","Case packages"],
  handed_off:["You recorded a completed manual handoff. Keep the docket and supporting files with the complaint.","Case packages"],
  resolved:["The complaint was marked resolved. Close it when your records are complete.","Close complaint"],
  closed:["The complaint is closed. You can still review its evidence and recorded history.","Activity history"],
};
export function activeReply(status:string) {return ["draft","registered","awaiting_response","overdue"].includes(status);}
export function relativeDue(iso:string,now:number) {
  const delta=Date.parse(iso)-now;
  const abs=Math.abs(delta);
  const unit=abs>=86400000?"day":abs>=3600000?"hour":"minute";
  const size={day:86400000,hour:3600000,minute:60000}[unit];
  const count=Math.max(1,Math.ceil(abs/size));
  return (delta<0?"Overdue by ":"Due in ")+count+" "+unit+(count===1?"":"s");
}
const stages=[
  {label:"Created",events:["complaint_created"],states:["draft"]},
  {label:"Registered",events:["registered"],states:["registered"]},
  {label:"Company reply",events:["awaiting_response","overdue","response_rejected","response_partly_resolved","response_no_real_answer","response_resolved"],states:["awaiting_response","overdue","responded"]},
  {label:"Escalation",events:["escalation_drafting","draft_approved","company_email_sent"],states:["escalation_drafting","approved","sent"]},
  {label:"Manual handoff",events:["package_handed_off"],states:["handed_off"]},
  {label:"Resolution",events:["resolved","response_resolved","closed"],states:["resolved","closed"]},
];
export function milestones(status:string,events:{kind:string;occurred_at:string}[]) {
  const current=stages.findIndex(s=>s.states.includes(status));
  return stages.flatMap((stage,i)=>{
    const event=events.find(e=>stage.events.includes(e.kind));
    if (!event && i<current && i!==2) return [];
    return [{label:stage.label,time:event?.occurred_at,state:i===current?"Current":event?"Completed":i<current?"Not recorded":i>=3?"If needed":"Upcoming"}];
  });
}
