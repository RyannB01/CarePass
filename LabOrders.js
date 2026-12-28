import {useDirectory} from "./ProviderAccess";
import { useState } from "react";
import { FlaskConical } from "lucide-react";

function stamp(time) {
  return new Date(time*1000).toLocaleString("en-IN",{dateStyle:"medium",timeStyle:"short"});
}
export default function LabOrders({data,pid,busy,action,reload}) {
  const facilities=useDirectory(data.facilities);
  const [creating, toggle] = useState(false);
  const [selected, choose] = useState("");
  const lab=data.actor==="Lab", doctor=data.actor==="Doctor";
  const refresh = async () => { await reload(); toggle(false);choose(""); };
  return <section className="labOrders">
    <h3><FlaskConical size={20}/> Lab orders</h3>
    <p>{lab ? "Check the ID and order number against your requisition. Only the requested tests can be submitted. You cannot read the chart." :
      "The assigned lab can submit one report per order for seven days, even after the visit ends. Cancel an open order to stop uploads."}</p>
    {doctor && <button className="outline" onClick={()=>toggle(!creating)}>{creating?"Close order form":"Order lab tests"}</button>}
    {creating && <form onSubmit={e=>{
      e.preventDefault();
      action(pid+"/orders",new FormData(e.target),refresh);
    }}>
      <fieldset><legend>Tests in this report</legend>
        {Object.keys(data.units).map(t=><label key={t}><input type="checkbox" name="tests" value={t}/>{t}</label>)}
      </fieldset>
      <small>Select only tests that will arrive together. Each separate report needs its own order.</small>
      <label>Receiving lab
        <select required name="destination" defaultValue="">
          <option value="">Choose a lab</option>
          {Object.entries(facilities).filter(([,f])=>f.roles.includes("Lab")).map(([key,f])=>
            <option value={key} key={key}>{f.name}</option>)}
        </select>
      </label>
      <button disabled={busy}>Send lab order</button>
    </form>}
    {!data.orders.length && <p>{lab?"No open orders for this ID. Check the ID or ask the ordering doctor.":"No orders yet."}</p>}
    {data.orders.map(o=><div className="orderItem" key={o.id}>
      <small>Order {o.id.slice(0,8)} / {o.state}</small>
      <small>{o.issuer} to {o.destination}</small>
      <h4>{o.tests.join(" · ")}</h4>
      <small>Ordered {stamp(o.created)}{o.state==="Open"?" · Due "+stamp(o.due):o.record?" · Report #"+o.record:""}</small>
      {!data.readOnly && o.state==="Open" && (lab ?
        selected===o.id ? <form onSubmit={e=>{
          e.preventDefault();
          const f=new FormData(e.target);
          f.set("order_id",o.id);f.set("author","Lab");f.set("kind","Lab report");f.set("title",o.tests.join(" / "));
          action(pid+"/Clinic/add",f,refresh);
        }}>
          <label>Report date<input type="date" name="day" required/></label>
          <label>PDF, PNG or JPEG up to 5 MB<input type="file" required name="file" accept=".pdf,.png,.jpg,.jpeg"/></label>
          <label className="ack"><input type="checkbox" required/>I checked the patient ID, order and report contents.</label>
          <button disabled={busy}>{busy?"Checking report…":"Submit for doctor review"}</button>
          <button type="button" className="plain" disabled={busy} onClick={()=>choose("")}>Close</button>
        </form> :
        <button disabled={busy} onClick={()=>choose(o.id)}>Attach report</button>
      : <button className="plain" disabled={busy} onClick={()=>{
        if(confirm("Cancel this order? The lab will no longer be able to upload a report for it."))action(pid+"/orders/"+o.id+"/cancel",{},refresh);
      }}>Cancel order</button>)}
    </div>)}
  </section>;
}
