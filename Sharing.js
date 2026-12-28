import {useDirectory} from "./ProviderAccess";
import {useState} from "react";
import {PatientQR} from "./PatientQR";

export default function Sharing({pid,person,data,change,busy}) {
  const facilities=useDirectory(data.facilities);
  const [site,select]=useState("");
  const active=Object.entries(data.grants).filter(([,until])=>until*1000>Date.now());
  return <div className="sharing">
    <PatientQR key={pid} pid={pid} name={person.name}/>
    {active.map(([key,until])=><div className="orderItem" key={key}>
      <strong>{facilities[key].name}</strong>
      <small>Shared until {new Date(until*1000).toLocaleTimeString()}</small>
      <button disabled={busy} className="outline" onClick={()=>change(key,false)}>End access for {facilities[key].name}</button>
    </div>)}
    <label>Hospital or clinic
      <select value={site} onChange={e=>select(e.target.value)}>
        <option value="">Choose a facility</option>
        {Object.entries(facilities).filter(([,f])=>f.roles.includes("Doctor")).map(([key,f])=>
          <option key={key} value={key}>{f.name}</option>)}
      </select>
    </label>
    <p>Only the selected facility gets 15 minutes of access. Its doctor can read, download and verify records, add notes and send test orders to a registered lab. Clinic staff can submit procedures and imaging.</p>
    <p>Orders stay open for seven days. Ending access early cancels that facility's pending orders. You can also cancel individual orders under Labs. Downloaded copies cannot be recalled.</p>
    <button disabled={!site||busy||active.some(([id])=>id===site)} onClick={()=>change(site,true)}>Approve 15 minutes</button>
  </div>;
}
