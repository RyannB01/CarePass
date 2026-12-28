import {Mediation} from "./Disputes";
import {useState} from "react";
import {ScanID} from "./PatientQR";
const cp=id=>"CP-"+String(id).padStart(4,"0");

function SelectChild({childrenList,name}){
  return <label>Your dependent<select required name={name} defaultValue="">
    <option value="" disabled>Select a child</option>
    {childrenList.map(p=><option value={p.id} key={p.id}>{p.name} / {cp(p.id)}</option>)}
  </select></label>;
}

const consent="Both guardians will see the children's names, dates of birth, gender, blood groups, record counts and possible overlaps. No files are shared until both approve.";

export function RequestMerge({childrenList,submit,busy,back}){
  const [scan,setScan]=useState(false);
  const [qr,setQR]=useState("");
  return <form onSubmit={e=>{
    e.preventDefault();
    const form=new FormData(e.currentTarget);
    if(scan)form.set("qr_target",String(Number(qr.slice(3))));
    submit("merge",form,back);
  }}>
    <h3>Merge duplicate profiles</h3>
    <p>Use this only if two guardians registered the same child separately. Your selected ID will remain primary.</p>
    <SelectChild childrenList={childrenList} name="patient"/>
    {scan ? <>
      <ScanID onRead={setQR}/>
      <small>{qr||"Scan the other child's CarePass QR code."}</small>
    </> : <label>Other guardian's email<input name="email" required type="email" maxLength={254}/></label>}
    <button type="button" className="plain" onClick={()=>{setQR("");setScan(!scan);}}>{scan?"Use email instead":"Use the other profile's QR code"}</button>
    <small>The receiving guardian will see your email and selected ID.</small>
    <p>{consent}</p>
    <button disabled={busy||(scan&&!qr)}>Request merge preview</button>
  </form>;
}

export function MergeSummary({preview,review=false}){
  return <>
    {review && preview.people.map(p=><div key={p.id} className="orderItem">
      <strong>{p.name} / {cp(p.id)}</strong>
      <small>{p.dob} · {p.gender} · Blood group {p.blood}</small>
      <div>{Object.entries(p.counts).map(([name,n])=>name+" ("+n+")").join(", ")||"No records"}</div>
      <small>{p.orders} open lab orders</small>
    </div>)}
    {preview.conflicts.length>0 && <p role="alert">Check conflicting details: {preview.conflicts.join(", ")}. {preview.conflicts.includes("blood") && "Blood group will display as unknown until reviewed."}</p>}
    {preview.duplicates.length>0 && <p>Matching files or entries · {preview.duplicates.map(ids=>ids.map(i=>"#"+i).join(" and ")).join(", ")}. Both sources are retained.</p>}
    {preview.studies.length>0 && <p>Review same-day scans of the same type · {preview.studies.map(ids=>ids.map(i=>"#"+i).join(" and ")).join(", ")}. Images may differ.</p>}
  </>;
}

function Reversal({m,busy,submit}){
  const [plan,setPlan]=useState(null);
  const [choices,setChoices]=useState({});
  const [confirming,confirm]=useState(false);
  const path="merge/"+m.id;
  function review(){
    submit(path,{action:"review"},next=>{
      setPlan(next);setChoices(next.proposal||{});confirm(!!next.proposal);
    });
  }
  if(!plan)return <>
    {m.dispute && <div className="hint">Hospital review #{m.dispute.id} / {m.dispute.hospital} / {m.dispute.status}
      {m.dispute.status==="Open" && m.dispute.deadline && <p role="alert">Respond by {new Date(m.dispute.deadline*1000).toLocaleString()}. The hospital can decide after this deadline. Open Manage hospital review to object.</p>}
      {m.dispute.status==="Reviewed" && <p>{m.dispute.advice}</p>}
    </div>}
    {m.reversal==="waiting" && <p role="status">You approved these assignments. Waiting for the other guardian.</p>}
    {m.reversal==="review" && <p role="status">The other guardian proposed a separation. Check both lists before approving.</p>}
    {m.reversal==="stale" && <p role="alert">The chart changed. Both guardians must review a new proposal.</p>}
    {m.revision>0 && <button className="plain" disabled={busy} onClick={review}>{m.dispute?.status==="Open"?"Manage hospital review":m.dispute?.status==="Reviewed"?"View recommendation":"Dispute assignments"}</button>}
    <button className="outline" disabled={busy} onClick={review}>{m.reversal==="review"?"Review proposed assignments":m.reversal==="waiting"?"View your proposal":"Reverse merge"}</button>
  </>;
  const unchanged=plan.proposal && plan.items.every(i=>choices[i.key]===plan.proposal[i.key]);
  const waiting=unchanged && plan.mine;
  const profiles=m.preview.people;
  const left=plan.items.filter(i=>!choices[i.key]).length;
  const label=p=>p.name+" / "+cp(p.id);
  const describe=i=><>
    <b>{i.title}</b>
    <small>{i.kind} / {i.day||new Date(i.created*1000).toLocaleDateString()} / {i.source}</small>
    {i.id && <small>Record #{i.id} / {i.verified?"Verified":"Pending review"}</small>}
    {i.order && <small>Order {i.order.slice(0,8)} / {i.lab||i.state} {i.id && " / moves with this result"}</small>}
    {i.mime && <a href={"/api/"+m.primary+"/Family/file/"+i.id}>Download original</a>}
  </>;
  return <section className="splitReview">
    <h3>{confirming?"Check both profiles":"Assign records before separating"}</h3>
    <small>Both guardians must approve unless a hospital issues a final non-response decision. Changes replace the previous approval. Until you agree, both guardians retain access to the combined chart.</small>
    <small>Original records return to their source. Files and decisions follow their record. Assign each new result together with its order.</small>
    <Mediation m={m} plan={plan} submit={submit} busy={busy} close={()=>setPlan(null)}
      apply={suggestions=>{setChoices(old=>({...old,...Object.fromEntries(Object.entries(suggestions).filter(([,v])=>v))}));confirm(false);}}/>
    {plan.legacy && <p role="alert">Older merge. Some original records from {cp(m.primary)} may also be listed. Check the sources carefully.</p>}
    {!confirming ? <>
      <b role="status">{left} of {plan.items.length} still to assign</b>
      {plan.items.map(i=><div className="splitItem" key={i.key}>
        {describe(i)}
        <label>Assign to
          <select aria-label={"Assign "+i.title+" "+i.key} disabled={busy} value={choices[i.key]||""}
            onChange={e=>setChoices({...choices,[i.key]:Number(e.target.value)})}>
            <option value="">Choose a child</option>
            {profiles.map(p=><option key={p.id} value={p.id}>{label(p)}</option>)}
          </select>
        </label>
      </div>)}
      <button disabled={busy||left>0} onClick={()=>confirm(true)}>Review assignments</button>
    </> : <>
      {profiles.map(p=>{
        const assigned=plan.items.filter(i=>choices[i.key]===p.id);
        return <div key={p.id}>
          <b>{label(p)}</b>
          {assigned.length===0 && <small>No additional items</small>}
          {assigned.map(i=><div className="splitItem" key={i.key}>{describe(i)}</div>)}
        </div>;
      })}
      <p>Each guardian will regain access only to their original child. Clinic access ends for both profiles. Saved copies cannot be recalled.</p>
      {waiting ? <p role="status">Waiting for the other guardian.</p> :
        <button disabled={busy} onClick={()=>submit(path,{action:"reverse",version:plan.version,assignments:JSON.stringify(choices)},()=>setPlan(null))}>
          {unchanged?"Approve and separate profiles":plan.proposal?"Approve and send revised assignments":"Approve and send for review"}
        </button>}
      <button className="outline" disabled={busy} onClick={()=>confirm(false)}>Edit assignments</button>
    </>}
    {plan.proposal && <button className="outline" disabled={busy} onClick={()=>submit(path,{action:"withdraw",version:plan.version},()=>setPlan(null))}>{plan.mine?"Withdraw my approval":"Decline proposal"}</button>}
    <button className="plain" disabled={busy} onClick={review}>Refresh review and reset choices</button>
    <button className="plain" disabled={busy} onClick={()=>setPlan(null)}>Close review</button>
  </section>;
}

export function MergeList({items,childrenList,busy,submit}){
  return items.map(m=>{
    const act=(action,extra={})=>submit("merge/"+m.id,{action,...extra});
    return <div className="orderItem" key={m.id}>
      <h3>{m.state==="Merged"?"Shared child":"Merge request"} · {cp(m.primary)}</h3>
      <small>{m.email}</small>
      {m.state==="Requested" && (m.incoming ? <form onSubmit={e=>{
        e.preventDefault();act("pair",{child:new FormData(e.currentTarget).get("child")});
      }}>
        <p>Check the ID with the other guardian first. {consent}</p>
        <SelectChild childrenList={childrenList.filter(p=>!m.target||p.id===m.target)} name="child"/>
        <button disabled={busy}>Share preview</button>
      </form> : <p>Waiting for the other guardian to select their child's profile.</p>)}
      {m.state==="Review" && <>
        <MergeSummary preview={m.preview} review/>
        <p>Both parents will manage {cp(m.primary)}. The old ID {cp(m.secondary)} will open this chart. The primary profile supplies demographics. Clinic grants end and lab orders stay open.</p>
        <small>Reversal needs both guardians or an evidence-based hospital decision after a 14-day non-response notice. Original records return to their source. Downloaded copies cannot be recalled.</small>
        {m.preview.conflicts.includes("dob") ? <p role="alert">Different birth dates. Merge unavailable.</p> :
          m.approved ? <p>You approved. Waiting for the other guardian.</p> :
          <form key={m.preview.version} onSubmit={e=>{e.preventDefault();act("approve",{version:m.preview.version});}}>
            <label className="ack"><input type="checkbox" required/>I verified both IDs belong to the same child.</label>
            <button disabled={busy}>Approve merge</button>
          </form>}
      </>}
      {m.state==="Merged" ? <>
        <small>Previous ID {cp(m.secondary)} · Both guardians manage one chart.</small>
        <Reversal key={m.revision+"-"+m.reversal+"-"+m.dispute?.status+"-"+m.dispute?.id} m={m} busy={busy} submit={submit}/>
      </> : <button className="outline" disabled={busy} onClick={()=>act("cancel")}>{m.incoming?"Decline merge":"Withdraw merge"}</button>}
    </div>;
  });
}
