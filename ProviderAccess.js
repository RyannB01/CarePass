import {useState,useEffect} from "react";

export function SignIn({api,run,busy,warning,onLogin}) {
  const [mode,setMode]=useState("login");
  const [email,setEmail]=useState("");
  const [code,setCode]=useState("");
  const [examples,setExamples]=useState([]);
  const register=mode==="register";
  function back() {
    run(async()=>{});
    if(code) setCode("");
    else {setMode("login");setEmail("");}
  }
  function requestCode(body) {
    run(async()=>{
      const result=await api(register?"register":"code",body);
      setCode(result.demoCode);
    });
  }
  return <>
    <h2>{code?"Enter your code":register?"Register a facility":mode==="demo"?"Choose a demo account":"Sign in to CarePass"}</h2>
    {mode==="demo" && !code && <div className="demoOptions">
      {Array.from(new Set(examples.map(x=>x.facility))).map(site=>
        <div key={site||"personal"}>
          {site && <small>{site}</small>}
          <div className="demoRoles">
            {examples.filter(x=>x.facility===site).map(x=>
              <button className="outline" key={x.email} disabled={busy} title={x.email} onClick={()=>{
                setEmail(x.email);
                requestCode({email:x.email});
              }}>{x.role==="Personal"?"Family":x.role==="Clinic"?"Staff":x.role}</button>)}
          </div>
        </div>)}
    </div>}
    <form key={mode} onSubmit={e=>{
      e.preventDefault();
      const body=new FormData(e.currentTarget);
      if(code) run(async()=>{
        try { await onLogin(await api("login",body)); }
        catch(err){setCode("");throw err;}
      });
      else requestCode(body);
    }}>
      {mode!=="demo" && <div className="providerFields" hidden={!!code}>
        {register && <>
          <label>Facility type<select name="kind"><option>Hospital</option><option>Clinic</option><option>Lab</option></select></label>
          <label>Facility name<input name="name" required minLength={2} maxLength={80}/></label>
          <label>City or branch<input name="location" required minLength={2} maxLength={60} placeholder="Pune, Baner"/></label>
        </>}
        <label>{register?"Facility work email":"Email"}<input type="email" name="email" autoComplete="email" required value={email} onChange={e=>setEmail(e.target.value)} placeholder="name@example.com"/></label>
        {register && <small>Use a separate address for each facility. You can invite doctors after registration.</small>}
      </div>}
      {code && <>
        <p>{email}</p>
        <p className="hint">Demo code <b>{code}</b> · valid for two minutes</p>
        <label>One-time code<input autoFocus name="otp" required autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6}/></label>
      </>}
      {warning}
      {(code||mode!=="demo") && <button disabled={busy}>{code?"Verify and continue":"Get demo code"}</button>}
    </form>
    {mode==="login" && !code ? <>
      <small className="demoNote">New patients can register with email. Demo codes appear here.</small>
      <div className="loginLinks">
        <button className="outline" disabled={busy} onClick={()=>run(async()=>{
          const list=await api("examples");
          setExamples(list);setMode("demo");
        })}>Try a demo account</button>
        <button className="plain" disabled={busy} onClick={()=>run(async()=>{setMode("register");setEmail("");})}>Register a hospital, clinic or lab</button>
      </div>
    </> : <button className="plain" disabled={busy} onClick={back}>{code?"Back / request another code":"Back to sign in"}</button>}
  </>;
}
export function Workplaces({info,update,busy}) {
  const {actor,email,facilities,site,members}=info;
  const active=members.filter(m=>m.status==="Active");
  const pending=members.filter(m=>m.status==="Invited");
  return <div className="workspacePanel">
    <small>{email}</small>
    {actor==="Doctor" && <>
      {active.length>0 && <label>Current workplace
        <select disabled={busy} value={site||""} onChange={e=>update("switch",e.target.value)}>
          <option disabled value="">Choose a hospital or clinic</option>
          {active.map(m=><option key={m.facility} value={m.facility}>{facilities[m.facility].name}</option>)}
        </select>
      </label>}
      {!active.length && <p>Ask a hospital or clinic to invite this email. Accept an invitation to get started.</p>}
      {pending.map(m=><div className="orderItem" key={m.facility}>
        <small>Workplace invitation</small>
        <strong>{facilities[m.facility].name}</strong>
        <button disabled={busy} onClick={()=>update("accept",m.facility)}>Accept invitation</button>
        <button className="plain" disabled={busy} onClick={()=>update("decline",m.facility)}>Decline</button>
      </div>)}
    </>}
    {actor==="Clinic" && <details>
      <summary>Manage doctors ({active.length} active)</summary>
      <form onSubmit={e=>{
        e.preventDefault();
        const input=e.currentTarget.elements.doctor;
        update("invite",input.value,()=>{input.value=""});
      }}>
        <label>Doctor's email<input required type="email" name="doctor" placeholder="doctor@example.com"/></label>
        <button disabled={busy}>Invite doctor</button>
        <small>Ask the doctor to sign in with this email and accept. The demo sends no messages.</small>
      </form>
      {members.map(m=><div className="orderItem" key={m.doctor}>
        <strong>{m.doctor}</strong><small>{m.status}</small>
        <button disabled={busy} className="outline" onClick={()=>{
          if(confirm("Remove "+m.doctor+" from "+facilities[site].name+"?"))update("remove",m.doctor);
        }}>{m.status==="Active"?"Remove doctor":"Withdraw invitation"}</button>
      </div>)}
    </details>}
    {actor!=="Lab" && <button disabled={busy} className="plain" onClick={()=>update()}>Refresh memberships</button>}
  </div>;
}

export function useDirectory(initial) {
  const [directory,setDirectory]=useState(initial);
  useEffect(()=>{
    let active=true;
    const refresh=()=>fetch("/api/directory").then(r=>r.ok?r.json():null).then(d=>{
      if(active && d)setDirectory(d);
    }).catch(()=>{});
    refresh();
    window.addEventListener("focus",refresh);
    return ()=>{active=false;window.removeEventListener("focus",refresh)};
  },[initial]);
  return directory||initial;
}
