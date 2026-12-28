import {MergeList,RequestMerge} from "./Merge";
import {useState} from "react";

export function ProfileForm({dependent=false,busy,save}) {
  const [matches,setMatches]=useState([]);
  return <form className="patientForm" onChange={e=>{
    if(matches.length && e.target.name!=="reviewed")setMatches([]);
  }} onSubmit={e=>{
    e.preventDefault();
    save(new FormData(e.currentTarget),setMatches);
  }}>
    {dependent && <label>Relationship<select name="relation"><option>Child</option><option>Dependent</option></select></label>}
    <label>Full name<input name="name" required maxLength={100} autoComplete="off"/></label>
    <label>Date of birth<input type="date" required min="1900-01-01" name="dob"/></label>
    <div className="patientPair">
      <label>Gender<select name="gender" defaultValue="Prefer not to say">
        {["Female","Male","Other","Prefer not to say"].map(v=><option key={v}>{v}</option>)}
      </select></label>
      <label>Blood group<select name="blood">
        {["Unknown","A+","A-","B+","B-","AB+","AB-","O+","O-"].map(v=><option key={v}>{v}</option>)}
      </select></label>
    </div>
    <label>Emergency contact (optional)<input name="contact" maxLength={120} placeholder="Name and phone number"/></label>
    <label>Address (optional)<input name="location" maxLength={240}/></label>
    {dependent && <label className="ack"><input name="guardian" type="checkbox" required value="true"/>I am their guardian and they do not already have a CarePass profile.</label>}
    {matches.length>0 && <div className="hint" role="alert" key={matches.join(",")}>
      <b>Same name and date of birth</b>
      <p>Check the existing family {matches.length===1?"profile":"profiles"} before adding another child.</p>
      <p>{matches.map(id=>"CP-"+String(id).padStart(4,"0")).join(", ")}</p>
      <p>If this is the same person, close this form and select their ID from Family profile.</p>
      <label className="ack"><input autoFocus type="checkbox" required name="reviewed" value={matches.join(",")}/>I checked the IDs. This is a different person.</label>
    </div>}
    <button disabled={busy}>{matches.length?"Create separate profile":dependent?"Add dependent":"Create my profile"}</button>
  </form>;
}

export function FamilyPanel({data,busy,submit,refresh}) {
  const [mode,choose]=useState("");
  const children=data.people.filter(p=>p.canInvite);
  if(mode) return <>
    <button className="plain" disabled={busy} onClick={()=>choose("")}>Back to family</button>
    {mode==="merge" ? <RequestMerge childrenList={children} submit={submit} busy={busy} back={()=>choose("")}/> : mode==="guardian" ? <form onSubmit={e=>{
      e.preventDefault();
      submit("guardian",new FormData(e.currentTarget),()=>choose(""));
    }}>
      <label>Dependent<select required name="patient" defaultValue="">
        <option value="" disabled>Choose a profile</option>
        {children.map(p=><option key={p.id} value={p.id}>{p.name} / CP-{String(p.id).padStart(4,"0")}</option>)}
      </select></label>
      <label>Other parent's registered email<input required name="email" type="email" maxLength={254}/></label>
      <p>Once they accept, both of you can view and download records, add records, manage clinic access and cancel orders for this child. Only you can invite or remove co-guardians.</p>
      <button disabled={busy}>Send guardian invitation</button>
    </form> : mode==="dependent" ? <>
      <p>If another parent has already added your child, ask them to invite you as a co-guardian instead.</p> <ProfileForm dependent busy={busy} save={(body,review)=>submit("profile",body,review)}/></> :
      <form onSubmit={e=>{
        e.preventDefault();
        submit("link",new FormData(e.currentTarget),()=>choose(""));
      }}>
        <p>They can approve in their Family menu. You’ll be able to view and download their records. Your own profile stays private.</p>
        <label>Family member’s email<input required type="email" name="email" maxLength={254}/></label>
        <label>Relationship to you<select name="relation">
          {["Parent","Spouse","Child","Sibling","Other"].map(x=><option key={x}>{x}</option>)}
        </select></label>
        <button disabled={busy}>Send link request</button>
      </form>}
  </>;
  return <div className="familyPanel">
    {(data.details?.contact || data.details?.address) && <details>
      <summary>Selected profile details</summary>
      {data.details.contact && <p>Emergency contact / {data.details.contact}</p>}
      {data.details.address && <p>Address / {data.details.address}</p>}
    </details>}
    <p>For a child already in CarePass, the parent who created the profile can invite the other parent here.</p>
    {children.length>0 && <button disabled={busy} onClick={()=>choose("guardian")}>Invite co-guardian</button>}
    <button disabled={busy} onClick={()=>choose("link")}>Link existing account</button>
    <button className="outline" disabled={busy} onClick={()=>choose("dependent")}>Add child or dependent</button>
    {children.length>0 && <button className="outline" disabled={busy} onClick={()=>choose("merge")}>Merge existing profiles</button>}
    <h3>Requests and shared profiles</h3>
    <MergeList items={data.merges} childrenList={children} busy={busy} submit={submit}/>
    {data.links.length===0 && !data.merges.length && <small>No requests or links yet.</small>}
    {data.links.map(l=>{
      const pending=l.status==="Pending";
      const change=action=>submit("link/"+l.id,{action});
      if(l.guardian) return <div key={l.id} className="orderItem">
        <strong>{l.child} / CP-{String(l.childId).padStart(4,"0")} / Co-guardian</strong>
        <small>{l.email}</small>
        {pending && l.incoming ? <>
          <p>Accept only if you are this child's guardian. You will share the same records, QR code and clinic permissions. Your other profiles stay private.</p>
          <button disabled={busy} onClick={()=>change("accept")}>Accept guardian invitation</button>
          <button className="outline" disabled={busy} onClick={()=>change("decline")}>Decline invitation</button>
        </> : <>
          <small>{pending?"Guardian invitation pending":l.incoming?"You manage this profile together. Select it from Family profile.":"This parent can manage the same profile."}</small>
          <button className="outline" disabled={busy} onClick={()=>{
            if(pending || confirm("End shared management for "+l.child+"? Existing records will stay in the chart.")) change(pending?"cancel":"unlink");
          }}>{pending?"Withdraw invitation":l.incoming?"Leave shared profile":"Remove co-guardian"}</button>
        </>}
      </div>;
      return <div key={l.id} className="orderItem">
        <strong>{l.email}</strong>
        <small>{l.incoming?"They listed you as their ":"Relationship to you · "}{l.relation}</small>
        {pending && l.incoming ? <>
          <p>Allow this person to view and download your records, including future updates? Your dependents stay private. You can revoke access later. Saved copies cannot be recalled.</p>
          <button disabled={busy} onClick={()=>change("accept")}>Approve read access</button>
          <button className="outline" disabled={busy} onClick={()=>change("decline")}>Decline</button>
        </> : <>
          <small>{pending?"Waiting for approval":l.incoming?"Can view your profile":"You can view their profile"}</small>
          <button className="outline" disabled={busy} onClick={()=>change(pending?"cancel":"unlink")}>
            {pending?"Withdraw request":l.incoming?"Revoke access":"Unlink profile"}
          </button>
        </>}
      </div>;
    })}
    <button className="plain" disabled={busy} onClick={refresh}>Refresh requests</button>
  </div>;
}
