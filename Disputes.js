import {useEffect,useState} from "react";

const cp=id=>"CP-"+String(id).padStart(4,"0");
const when=t=>new Date(t*1000).toLocaleString();

export function Mediation({m,plan,submit,busy,apply,close}){
  const [asking,ask]=useState(false);
  const [reason,setReason]=useState("Disagreement");
  const [escalate,setEscalate]=useState(false);
  const d=m.dispute;
  if(!plan.revision)return null;
  if(d?.status==="Open")return <section className="splitItem">
    <b>Hospital review #{d.id} · {d.hospital}</b>
    <small>{d.reason} · {d.selected.length} selected items · Ends {when(d.expires)}</small>
    <p>{d.note}</p>
    {d.deadline && <p role="alert">Respond by {when(d.deadline)}. After this time the assigned hospital admin may separate the profiles without a second approval. Withdraw this request or decline the proposal to object.</p>}
    <small>Either guardian can stop access. A changed chart or proposal ends this review.</small>
    <button className="outline" disabled={busy} onClick={()=>submit("dispute/"+m.id+"/"+d.id+"/close",{},close)}>Withdraw hospital review</button>
  </section>;
  if(!asking && d?.status==="Reviewed" && d.version===plan.version)return <section className="splitItem">
    <b>{d.hospital} · Recommendation</b>
    <p>{d.advice}</p>
    {plan.items.filter(i=>d.selected.includes(i.key)).map(i=><div key={i.key}>
      {i.title} · {d.suggestions[i.key]?cp(d.suggestions[i.key]):"Insufficient evidence"}
    </div>)}
    {plan.mine && <button className="outline" onClick={()=>{setReason("No response");ask(true);}}>Request final review</button>}
    <small>This recommendation does not count as guardian approval. Check the proposed destinations before submitting.</small>
    {Object.values(d.suggestions).some(Boolean) && <button className="outline" disabled={busy} onClick={()=>apply(d.suggestions)}>Use suggested assignments</button>}
  </section>;
  if(!asking)return <button className="outline" disabled={busy} onClick={()=>ask(true)}>Request hospital review</button>;
  return <form className="splitItem mediationForm" onSubmit={e=>{
    e.preventDefault();
    const f=new FormData(e.currentTarget);
    const keys=f.getAll("item");
    f.delete("item");f.set("selected",JSON.stringify(keys));f.set("version",plan.version);
    submit("dispute/"+m.id,f,close);
  }}>
    <h3>Request hospital review</h3>
    <label>Verified hospital<select autoFocus name="site" required defaultValue="">
      <option value="">Select hospital</option>
      {Object.entries(plan.hospitals).map(([key,name])=><option key={key} value={key}>{name}</option>)}
    </select></label>
    <label>Reason<select name="reason" value={reason} onChange={e=>{setReason(e.target.value);setEscalate(false);}}><option>Disagreement</option>{plan.mine && <option>No response</option>}</select></label>
    {reason==="No response" && !plan.legacy && <label className="ack"><input name="escalate" type="checkbox" value="true" checked={escalate} onChange={e=>setEscalate(e.target.checked)}/>Request a binding decision if the other guardian does not respond.</label>}
    {escalate && <p role="alert">Both guardians will see an in-app notice. After 14 full days of silence, the hospital has 7 days to decide. All items below will be shared. A refusal blocks this option.</p>}
    {plan.items.length>0 && <b>{escalate?"All items for final review":"Select disputed items"}</b>}
    {plan.items.map(i=><label className="ack" key={i.key}><input type="checkbox" name="item" value={i.key} key={String(escalate)} defaultChecked={escalate} onClick={e=>{if(escalate)e.preventDefault();}}/>{i.title} · {i.day||i.state} · {i.id?"#"+i.id:i.order.slice(0,8)}</label>)}
    <label>What needs checking?<textarea name="note" maxLength={1000} required/></label>
    <small>Both guardians see the request. The reviewer gets both names, dates of birth, IDs, your note and selected items with proposed destinations, files and doctor decisions. Access ends after {escalate?"21":"seven"} days or earlier if withdrawn, reviewed or superseded. Saved copies cannot be recalled.</small>
    <label className="ack"><input type="checkbox" name="consent" required value="true"/>I agree to share these details for review.</label>
    <button disabled={busy}>Send to hospital</button>
    <button disabled={busy} type="button" className="plain" onClick={()=>ask(false)}>Back</button>
  </form>;
}

export function ReviewDesk({api,run,busy,warning,facility}){
  const [queue,setQueue]=useState([]);
  const [history,setHistory]=useState(null);
  const [audit,setAudit]=useState(null);
  const [binding,setBinding]=useState(false);
  const [detail,show]=useState(null);
  const [message,say]=useState("");
  async function refresh(){
    setBinding(false);setAudit(null);setHistory(null);show(null);setQueue([]);
    setQueue(await api("disputes"));
  }
  useEffect(()=>{api("disputes").then(setQueue).catch(e=>say(e.message));},[]);
  useEffect(()=>{
    if(!detail)return;
    let active=true;
    const timer=setInterval(async()=>{
      try{
        const rows=await api("disputes");
        if(active && !rows.some(r=>r.id===detail.id)){show(null);setQueue(rows);say("Review access ended.");}
      }catch{if(active){show(null);setQueue([]);say("Could not confirm review access.");}}
    },5000);
    return ()=>{active=false;clearInterval(timer)};
  },[detail]);
  return <main className="reviewDesk"><section className="card">
    <small>{facility} · Hospital admin · Simulated verification</small>
    <h2>Family disputes</h2>
    {warning}{message && <p role="status">{message}</p>}
    {history ? <>
      <h3>Case audit log</h3>
      {history.map(row=><button key={row.id} disabled={busy} className="outline" onClick={()=>run(async()=>setAudit(await api("disputes/audit?cid="+row.id)))}>Case #{row.id} / {row.status} / {when(row.opened)}</button>)}
      {audit && <>
        <h3>Case #{audit.case}</h3>
        <button className="plain" onClick={()=>{
          const link=document.createElement("a");
          link.href=URL.createObjectURL(new Blob([JSON.stringify(audit,null,2)],{type:"application/json"}));
          link.download="case-"+audit.case+".json";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000);
        }}>Download audit JSON</button>
        {audit.entries.map(x=><details key={x.id}><summary>{x.at} UTC / {x.action}</summary><small>{x.actor}</small><p>{x.details}</p></details>)}
      </>}
      <button className="plain" onClick={()=>run(refresh)}>Back to cases</button>
    </> : !detail ? <>
      <p>Review only the items shared for each case. Only eligible non-response cases allow a binding decision after the notice period.</p>
      <button className="outline" disabled={busy} onClick={()=>run(async()=>setHistory(await api("disputes/audit")))}>Case audit log</button>
      {queue.length===0 && <p>No open cases.</p>}
      {queue.map(c=><div className="orderItem" key={c.id}>
        <b>Case #{c.id} · {c.reason}</b>
        {c.deadline && <small>Final review opens {when(c.deadline)}</small>}
        <small>{c.count} items · Expires {when(c.expires)}</small>
        <button disabled={busy} onClick={()=>run(async()=>{say("");setBinding(false);show(await api("disputes/"+c.id));})}>Review case #{c.id}</button>
      </div>)}
      <button className="plain" disabled={busy} onClick={()=>run(async()=>{say("");await refresh();})}>Refresh cases</button>
    </> : <form onSubmit={e=>{
      e.preventDefault();
      const f=new FormData(e.currentTarget);
      const choices=Object.fromEntries(detail.items.map(i=>[i.key,Number(f.get(i.key))||null]));
      run(async()=>{
        if(binding){
          if(!confirm("Separate these charts using the recorded evidence? This ends shared access and revokes clinic permissions."))return;
          const sources=Object.fromEntries(detail.items.map(i=>[i.key,f.get("source-"+i.key)]));
          await api("disputes/"+detail.id+"/final",{assignments:JSON.stringify(choices),evidence:JSON.stringify(sources),
            rationale:f.get("advice"),outreach:f.get("outreach"),confirmed:f.get("attest")});
          show(null);say("Final decision recorded. Profiles separated.");await refresh();return;
        }
        await api("disputes/"+detail.id+"/recommend",{recommendations:JSON.stringify(choices),advice:f.get("advice")});
        show(null);say("Recommendation sent to both guardians.");await refresh();
      });
    }}>
      <h3>Case #{detail.id} · {detail.reason}</h3>
      <p>{detail.note}</p>
      {detail.deadline && <div className="hint">
        <p>Notice period ends {when(detail.deadline)}. Review expires {when(detail.expires)}.</p>
        {detail.serverTime<detail.deadline ? <small>Reopen after the deadline to check eligibility. Sending a recommendation closes this case.</small> :
         <label className="ack"><input type="checkbox" checked={binding} onChange={e=>setBinding(e.target.checked)}/>Make a binding decision instead of a recommendation</label>}
      </div>}
      {detail.people.map(p=><p key={p.id}>{cp(p.id)} · {p.name} · {p.dob}</p>)}
      {detail.items.map(i=><div className="splitItem" key={i.key}>
        <b>{i.title} · {i.kind}</b><small>{i.source} · {i.day||when(i.created)} · {i.id?"#"+i.id:i.order.slice(0,8)}</small>
        {i.mime && <a href={"/api/disputes/"+detail.id+"/file/"+i.id} target="_blank" rel="noreferrer">Open shared attachment</a>}
        {i.decisions?.map((d,j)=><small key={j}>{d.at} · {d.facility} · {d.note}</small>)}
        <small>Proposed destination · {i.proposed?cp(i.proposed):"No active proposal"}</small>
        <label>{binding?"Final destination":"Recommended destination"}<select required name={i.key} defaultValue="">
          <option value="">Choose after review</option>
          {detail.people.map(p=><option key={p.id} value={p.id}>{cp(p.id)} · {p.name}</option>)}
          {!binding && <option value="0">Insufficient evidence</option>}
        </select></label>
        {binding && <label>Source reference and evidence linking this item to the child<textarea required minLength={12} maxLength={1000} name={"source-"+i.key}/></label>}
      </div>)}
      {binding && <label>Documented contact attempts, dates and references<textarea required name="outreach" minLength={15} maxLength={1000}/></label>}
      <label>{binding?"Identity evidence and grounds for separation":"Reasoning and next steps for both guardians"}<textarea minLength={binding?30:1} name="advice" maxLength={1500} required/></label>
      {binding && <label className="ack"><input name="attest" type="checkbox" required value="true"/>I checked both identities, the supporting records and outreach evidence. No objection was received.</label>}
      <button disabled={busy}>{binding?"Record final decision":"Send recommendation"}</button>
      <button type="button" className="plain" disabled={busy} onClick={()=>run(refresh)}>Back to cases</button>
    </form>}
  </section></main>;
}
