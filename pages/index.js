import {ReviewDesk} from "../Disputes";
import {MergeSummary} from "../Merge";
import {ProfileForm,FamilyPanel} from "../Family";
import {SignIn,Workplaces} from "../ProviderAccess";
import Sharing from "../Sharing";
import LabOrders from "../LabOrders";
import { ScanID } from "../PatientQR";
import { Diagnostics, AccessHistory } from "../Workflow";
import { UploadTime } from "../ReportViewer";
import { Summary, Grouped, modalities } from "../Dashboard";
import Emergency from "../Emergency";
import Evidence from "../Evidence";
import Assistant from "../Assistant";
import { Projection } from "../Compare";
import Imaging from "../Imaging";
import Labs from "../Labs";
import Head from "next/head";
import { useState, useEffect } from "react";
import {
  HeartPulse,
  ShieldCheck,
  ArrowRight,
  Plus,
  LogOut,
  Paperclip,
  TriangleAlert,
  FileText,
  Clock,
  Check,
  Stethoscope,
  Users,
  Lock,
  Activity,
} from "lucide-react";

async function api(path, body) {
  const r = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "X-Demo": "1" },
          body: body instanceof FormData ? body : new URLSearchParams(body),
        }
      : {},
  );
  const data = await r.json();
  if (r.status===409 && data.detail?.code==="review_dependent") {
    throw Object.assign(new Error("Review matching family profiles."),{matches:data.detail.matches});
  }
  if (!r.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Check the required fields.",
    );
  if (path==="login" || path==="logout" || (path==="workplaces" && body?.action==="switch")) {
    try { localStorage.setItem("carepass-session-change", String(Date.now())); } catch {}
  }
  return data;
}
const date = (d) =>
  new Date(d + "T00:00:00").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
const brand = (
  <strong>
    <HeartPulse size={29} /> CarePass <em>AI</em>
  </strong>
);
const accounts = ["Personal","Doctor","Clinic","Lab"];
const instructions = {
  Personal: "Report allergies or medicines, add a personal note, or attach a copy of a scan or lab report.",
  Doctor: "Document conditions, allergies, medicines, procedures or clinical notes.",
  Clinic: "Record a procedure or upload imaging from your facility.",
  Lab: "Attach a laboratory report for the doctor to review."
};
export default function Home() {
  useEffect(()=>{
    function changed(e) {
      if(e.key==="carepass-session-change") window.location.reload();
    }
    window.addEventListener("storage",changed);
    return ()=>window.removeEventListener("storage",changed);
  },[]);
  const [patientCode, setPatientCode] = useState("");
  const [workspace,setWorkspace]=useState(null);
  const facility=workspace?.site, facilities=workspace?.facilities;
  function update(action,target,done) {
    run(async()=>{
      const info=await api("workplaces",action?{action,target}:undefined);
      setWorkspace(info);
      if(info.site!==facility){setPatientCode("");setFocus(null);show("Records");select(1);open("");notify("");}
      done?.();
    });
  }
  const [staff, setStaff] = useState("");
  const [notice, notify] = useState("");
  const [kind, setKind] = useState("Allergy");
  const [initialBone, setBone] = useState(false);
  const [data, set] = useState(),
    [err, error] = useState(""),
    [pid, select] = useState(1),
    [role, switchTo] = useState("Family"),
    [tab, show] = useState("Records"),
    [modal, open] = useState(""),
    [focus, setFocus] = useState(null),
    [busy, wait] = useState(false);
  const clinic = role === "Clinic",
    base = pid + "/" + role + "/",
    person = data?.people.find((p) => p.id === pid);
  async function run(fn) {
    if (busy) return;
    wait(true);
    error("");
    try {
      await fn();
    } catch (e) {
      error(e.message);
    } finally {
      wait(false);
    }
  }
  async function load(id = pid, view = role) {
    if (staff==="Lab" && view==="Clinic") {
      const inbox=await api(id+"/lab-inbox");
      select(inbox.profile||id);set({...inbox,actor:"Lab",uploadOnly:true,until:0,people:[]});
      switchTo(view);notify("");open("");return;
    }
    const d = await api(id + "/" + view + "/chart");
    select(d.profile||id);
    switchTo(view);
    set(d);
    setKind(d.kinds[0]);
    notify("");
    setFocus(null);
    show(
      id === pid && ["Records", "Labs", "Imaging", "Activity"].includes(tab)
        ? tab
        : "Records",
    );
    open("");

  }
  useEffect(() => {
    const deadline = clinic && data ? data.until * 1000 : 0;
    if (!deadline) return;
    const timer = setTimeout(
      () => {
        set(null);
        switchTo("Family");
        open("");
        setFocus(null);
        error("Clinic access ended. Sign in again.");
      },
      Math.max(0, deadline - Date.now()),
    );
    let active = true;
    async function refreshAccess() {
      try {
        const current = await api(pid + "/access-status");
        if (current.actor === data.actor && current.facility === data.facility && current.until === data.until) return;
      } catch {
        // Close the chart if the grant can no longer be confirmed.
      }
      if (active) {
        set(null);
        open("");
        setFocus(null);
        error("Access changed. Please reopen the shared profile.");
      }
    }
    const poll = setInterval(refreshAccess, 5000);
    return () => {active = false; clearTimeout(timer); clearInterval(poll);};
  }, [data, clinic, pid]);
  const mergeChanged=next=>next.people.find(p=>p.id===pid)?.merged!==person?.merged;
  async function refreshFamily() {
    const next=await api("family");
    if(!next.people.some(p=>p.id===pid)) {
      await load(next.home,"Family");
      notify("Family access ended. Your own profile is open.");
    } else if(mergeChanged(next))await load(pid,"Family");
    else set(old=>old && {...old,...next});
  }
  useEffect(()=>{
    if(clinic || !data || busy) return;
    let active=true;
    async function poll(){
      try{
        const next=await api("family");
        if(!active)return;
        if(!next.people.some(p=>p.id===pid)) {
          set(null);open("");setFocus(null);
          await load(next.home,"Family");
          notify("Family access ended. Your own profile is open.");
        } else if(mergeChanged(next))await load(pid,"Family");
        else if(JSON.stringify(next.links)!==JSON.stringify(data.links)||JSON.stringify(next.merges)!==JSON.stringify(data.merges))set(old=>old && {...old,...next});
      }catch{
        if(active && (person?.linked||person?.merged)){set(null);open("");error("Unable to confirm family access. Sign in again.");}
      }
    }
    const timer=setInterval(poll,(person?.linked||person?.merged||data.merges?.length)?5000:15000);
    return ()=>{active=false;clearInterval(timer)};
  },[clinic,data,busy,pid]);
  const openImage = (a) => {
    setBone(a.scan.kind === "Bone X-ray");
    setFocus({
      id: a.scan.id,
      paired: a.compare,
      previous: a.previous,
      key: Date.now(),
    });
    show("Imaging");
    requestAnimationFrame(() =>
      document.querySelector("article nav")?.scrollIntoView(),
    );
  };
  const decide = (rid, note) =>
    action(pid + "/decision/" + rid, { note }, async () => {
      await load();
      show(tab);
    });
  const warning = err && <p role="alert">{err}</p>;
  const action = (path, body, next = () => load()) =>
    run(async () => {
      await api(path, body);
      await next();
    });
  return (
    <>
      <Head>
        <title>CarePass AI · Family health records</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>
      <header aria-busy={busy}>
        {brand}
        {busy && <small role="status">Saving or loading…</small>}
        <small>CLASSROOM DEMO · SYNTHETIC DATA</small>
        {(data || staff) && (
          <button
            disabled={busy}
            className="plain"
            onClick={() =>
              action("logout", {}, () => {
                set(null);
                switchTo("Family");
                select(1);
                setStaff("");

                setWorkspace(null); setPatientCode("");
                show("Records");
                setFocus(null);
              })
            }
          >
            <LogOut />
            Sign out
          </button>
        )}
      </header>
      {staff==="Hospital admin" ? <ReviewDesk api={api} run={run} busy={busy} warning={warning} facility={facilities[facility].name}/> : !data ? (
        <main className="welcome">
          <section className="hero">
            <label>
              <Activity /> FAMILY HEALTH RECORDS
            </label>
            <h1>
              One family.
              <br />
              <span>One health record</span>
              <br />
              for each of you.
            </h1>
            <p>
              Keep reports, allergies and visits together. Share one profile
              with your clinic when you check in.
            </p>
            <div className="steps">
              <Users /> Select a profile <ArrowRight />
              <ShieldCheck /> Approve access
            </div>
          </section>
          <section className="card login">
            <div className="icon">
              <Lock />
            </div>
            {staff==="Setup" ? <>
              <h2>Create your profile</h2>
              <p>{workspace.email}</p>
              <small>Use fictitious details for this demo. You can add medical history later.</small>
              {warning}
              <ProfileForm busy={busy} save={body=>run(async()=>{
                const info=await api("family/profile",body);
                setStaff("");setWorkspace(null);
                await load(info.profile,"Family");
              })}/>
            </> : staff ? <>
              <h2>{staff==="Lab"?"Find a lab order":staff==="Doctor"?"Your workplaces":facilities[facility].name}</h2>
              <Workplaces info={workspace} update={update} busy={busy}/>
              {warning}
              {facility && (
              <form onSubmit={e => {
                e.preventDefault();
                const id = Number(e.target.patient.value.trim().replace(/^CP-/i, ""));
                run(() => load(id, "Clinic"));
              }}>
                <p>{facilities[facility]?.name} / {staff}</p>
                <ScanID onRead={setPatientCode}/>
                <label>CarePass ID
                  <input value={patientCode} onChange={e=>setPatientCode(e.target.value)} name="patient" placeholder="CP-0001" required pattern="([Cc][Pp]-)?[0-9]{1,8}" />
                </label>
                <small>{staff==="Lab" ? "Only open orders assigned to your lab will appear." : "The family must approve your facility. Never ask for their code."}</small>
                <button disabled={busy}>{staff==="Lab"?"Find orders":"Open profile"} <ArrowRight /></button>
              </form>)}
            </> : <SignIn api={api} busy={busy} run={run} warning={warning} onLogin={async info=>{
              if(info.actor==="Personal")await load(info.profile,"Family");
              else {setStaff(info.actor);setWorkspace(info);}
            }}/>}
          </section>
        </main>
      ) : data.actor==="Lab" ? (
        <main>
          <div className="bar">
            <strong>{facilities[facility].name} / CP-{String(pid).padStart(4,"0")}</strong>
            <button className="outline" onClick={()=>{set(null);setPatientCode("");}}>Change patient</button>
          </div>
          <section className="card">
            {warning}
            {notice && <p className="hint" role="status">{notice}</p>}
            <LabOrders key={pid} data={data} pid={pid} action={action} busy={busy}
              reload={async()=>{await load();notify("Report received. A doctor must review it before verification.");}}/>
            <button className="plain" disabled={busy} onClick={()=>run(()=>load())}>Refresh orders</button>
          </section>
        </main>
      ) : (
        <main>
          <div className="bar">
            {clinic ? (
              <label>
                <Stethoscope /> {data.facility} / {data.actor}
              </label>
            ) : (
              <select
                aria-label="Family profile"
                value={pid}
                onChange={(e) => run(() => load(+e.target.value))}
              >
                {data.people.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} · {p.relation} / CP-{String(p.id).padStart(4,"0")}
                  </option>
                ))}
              </select>
            )}
            {clinic ? (
              <button className="outline" onClick={() => {set(null); setPatientCode(""); open(""); setFocus(null); show("Records");}}>
                {staff==="Doctor"?"Change patient or workplace":staff==="Clinic"?"Change patient or manage doctors":"Change patient"}
              </button>
            ) : (
            <div className="familyActions">
            <button className="outline" disabled={busy} onClick={()=>run(async()=>{
              await refreshFamily();open("Family");
            })}>
              <Users/> Family {(data.links.some(l=>l.incoming && l.status==="Pending")||data.merges.some(m=>m.dispute?.status==="Reviewed"||m.dispute?.status==="Open"||m.reversal==="review"||m.reversal==="stale"||m.state==="Review"||m.state==="Requested" && m.incoming))?"(request)":""}
            </button>
            {!data.readOnly && <button className="outline" onClick={() => open("Share profile")}>
              <ShieldCheck />
              {data.until > Date.now() / 1000 ? "QR & manage access" : "QR & share profile"}
            </button>}</div>)}
          </div>
          <div className="banner">
            <div className="avatar">
              {person.name.split(" ").map((n) => n[0])}
            </div>
            <div>
              <small>
                CP-{String(pid).padStart(4,"0")} {clinic ? " / Shared until " + new Date(data.until*1000).toLocaleTimeString() : " / " + person.relation}
              </small>
              <h2>{person.name}</h2>
              {date(person.dob)}{!data.uploadOnly && " / " + person.gender + " / " + person.blood}
            </div>
            {data.readOnly ? <b>Linked profile / Read only</b> : <button onClick={() => open("Add record")}>
              <Plus />
              Add record
            </button>}
          </div>
          {data.mergeInfo && <section className="card">
            <h3>Combined chart</h3>
            <small>Previous ID CP-{String(data.mergeInfo.people[1].id).padStart(4,"0")} / Original sources retained</small>
            <MergeSummary preview={data.mergeInfo}/>
          </section>}
          {!modal && warning}
          {notice && <p role="status" className="hint">{notice}</p>}
          {data.uploadOnly ? (
            <section className="card">
              <h3>{data.actor} uploads</h3>
              <p>{instructions[data.actor]}</p>
              <p>Confirm the name and date of birth above before uploading. Only the doctor can review the patient chart.</p>
            </section>
          ) : <>
          <Summary data={data} base={base} api={api} show={show} />
          <div className="grid">
            <article>
              <section className="card">
                <nav>
                  {[
                    "Records",

                    "Labs",
                    "Imaging",
                    "Activity",
                    ...(clinic ? ["Clinical review"] : []),
                  ].map((t) => (
                    <button
                      key={t}
                      className={
                        tab === t ||
                        (t === "Clinical review" &&
                          ["Evidence", "Emergency", "Diagnostics"].includes(
                            tab,
                          ))
                          ? "active"
                          : "plain"
                      }
                      onClick={() => {
                        setFocus(null);
                        show(t === "Clinical review" ? "Emergency" : t);
                      }}
                    >
                      {t}
                    </button>
                  ))}
                </nav>
                {clinic &&
                  ["Emergency", "Evidence", "Diagnostics"].includes(tab) && (
                    <div className="pairTabs">
                      {["Emergency", "Evidence", "Diagnostics"].map((t) => (
                        <button
                          key={t}
                          aria-pressed={tab === t}
                          onClick={() => show(t)}
                        >
                          {t}
                        </button>
                      ))}
                    </div>
                  )}
                {clinic && tab === "Diagnostics" ? (
                  <Diagnostics data={data} show={show} />
                ) : clinic && tab === "Emergency" ? (
                  <Emergency pid={pid} api={api} show={show} />
                ) : clinic && tab === "Evidence" ? (
                  <Evidence
                    api={api}
                    pid={pid}
                    show={show}
                    openImage={openImage}
                  />
                ) : tab === "Imaging" ? (
                  <Imaging
                    base={base}
                    notes={data.notes}
                    busy={busy}
                    decide={decide}
                    initialBone={initialBone}
                    key={pid + role + (focus?.key || 0)}
                    focus={focus}
                    pid={pid}
                    clinic={clinic}
                    rows={data.rows}
                    analyze={api}
                    labelScan={(id, meta) =>
                      set((d) =>
                        d
                          ? {
                              ...d,
                              rows: d.rows.map((r) =>
                                r.id === id ? { ...r, ...meta } : r,
                              ),
                            }
                          : d,
                      )
                    }
                  />
                ) : tab === "Labs" ? (
                  <>
                  <LabOrders data={data} pid={pid} busy={busy} action={action}
                    reload={async()=>{await load();show("Labs");}}/>
                  <Labs
                    key={pid + role + (person?.merged||"")}
                    decide={decide}
                    data={data}
                    clinic={clinic}
                    base={base}
                    busy={busy}
                    save={(rid, values) =>
                      action(
                        pid + "/review/" + rid,
                        { payload: JSON.stringify(values) },
                        async () => {
                          await load();
                          show("Labs");
                        },
                      )
                    }
                  />
                  </>
                ) : tab === "Records" ? (
                  <Grouped
                    rows={data.rows}
                    renderRow={(r) => (
                      <div className="row" key={r.id} id={"r" + r.id}>
                        <div className="icon">
                          <FileText />
                        </div>
                        <div className="grow">
                          <small>
                            {modalities.includes(r.kind) ? r.kind + " / " : ""}
                            {date(r.day)}
                          </small>
                          <h4>{r.title}</h4>
                          {r.mime && (
                            <div>
                              <UploadTime r={r} />
                            </div>
                          )}
                          <small>
                            {r.origin && "CP-"+String(r.origin).padStart(4,"0")+" / "}#{r.id} · {r.source} ·{" "}
                            {r.verified ? "Verified" : "Pending review"}
                          </small>
                        </div>
                        {r.mime && (
                          <a
                            aria-label="Download"
                            href={"/api/" + base + "file/" + r.id}
                          >
                            <Paperclip />
                          </a>
                        )}
                        {data.labs.some((l) => l.id === r.id) ? (
                          <button
                            className="outline"
                            onClick={() => show("Labs")}
                          >
                            Lab results
                          </button>
                        ) : (
                          clinic &&
                          !r.verified && (
                            <button
                              className="outline"
                              onClick={() => {
                                if (
                                  confirm("Confirm review of " + r.title + "?")
                                )
                                  action(pid + "/verify/" + r.id, {});
                              }}
                            >
                              <Check />
                              Verify
                            </button>
                          )
                        )}
                      </div>
                    )}
                  />
                ) : (
                  <AccessHistory
                    data={data}
                    open={open}
                    refresh={() => run(() => load())}
                  />
                )}
              </section>
            </article>
            <aside>
              <Assistant
                key={pid + role + (person?.merged||"")}
                api={api}
                pid={pid}
                clinic={clinic}
                show={show}
                openImage={openImage}
              />
            </aside>
          </div>
          </>}
          {modal && (
            <div className="shade">
              <section className="card dialog" role="dialog" aria-label={modal}>
                <h2>{modal}</h2>
                {warning}
                {modal==="Family" ? <FamilyPanel data={data} busy={busy} refresh={()=>run(refreshFamily)}
                  submit={(path,body,done)=>run(async()=>{
                    let result;
                    try { result=await api("family/"+path,body); }
                    catch(err) {
                      if(path==="profile" && err.matches && done){done(err.matches);return;}
                      throw err;
                    }
                    if(body.action==="review")return done(result);
                    if(path==="profile")await load(result.profile,"Family");
                    else if(result.changed){
                      await load(result.open||data.home,"Family");
                      notify(result.open?"Profiles merged. Approve clinic access again if needed.":"Profiles separated. Clinic access ended.");
                    } else {await refreshFamily();done?.();}
                  })}/> : modal === "Add record" ? (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      const body = new FormData(e.target);
                      action(base + "add", body, async () => {
                        await load();
                        notify("Record saved for review.");
                        if (data.uploadOnly) return;
                        if (
                          body.get("kind") === "Lab report" &&
                          body.get("file")?.size
                        )
                          show("Labs");
                        if (modalities.includes(body.get("kind"))) {
                          setFocus({
                            category: body.get("kind"),
                            key: Date.now(),
                          });
                          setBone(body.get("kind") === "Bone X-ray");
                          show("Imaging");
                        }
                      });
                    }}
                  >
                    <label>
                      Added by
                      <select name="author" value={data.actor} onChange={() => {}}>
                        {accounts.map(a => <option key={a} disabled={a !== data.actor} value={a}>{a}</option>)}
                      </select>
                    </label>
                    <small>{instructions[data.actor]} Your account determines which entries you can add.</small>
                    <label>
                      Category
                      <select
                        name="kind"
                        value={kind}
                        onChange={(e) => setKind(e.target.value)}
                      >
                        {data.kinds.map((k) => (
                          <option key={k} value={k}>{k === "Other" ? (clinic ? "Clinical note" : "Personal note") : k}</option>
                        ))}
                      </select>
                    </label>
                    <label>
                      Description
                      <input name="title" required maxLength="200" />
                    </label>
                    <label>
                      Record date
                      <input type="date" name="day" required />
                    </label>
                    <label>
                      Sample attachment · PDF, PNG or JPEG up to 5 MB
                      <input
                        type="file"
                        required={kind === "Lab report" || modalities.includes(kind)}
                        name="file"
                        accept=".pdf,.png,.jpeg,.jpg"
                      />
                    </label>
                    <Projection kind={kind} key={kind} />
                    <button disabled={busy}>
                      {busy ? "Processing report…" : "Save for review"}
                    </button>
                  </form>
                ) : clinic ? (
                  <p>{data.facility} has access until {new Date(data.until*1000).toLocaleTimeString()}. The family controls sharing.</p>
                ) : (
                  <Sharing data={data} pid={pid} person={person} busy={busy}
                    change={(facility,allow)=>action(pid+"/share",{facility,allow},async()=>{
                      await load(pid,"Family");open("Share profile");
                    })}/>
                )}
                <button
                  className="plain"
                  onClick={() => {
                    error("");
                    open("");
                  }}
                >
                  {modal==="Family"?"Done":"Cancel"}
                </button>
              </section>
            </div>
          )}
        </main>
      )}
    </>
  );
}
