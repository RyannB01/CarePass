import { useState } from "react";
import { modalities } from "./Dashboard";
import { Clock } from "lucide-react";
export function Diagnostics({ data, show }) {
  const [filter, choose] = useState("To review");
  const eligible = data.rows.filter(
    (r) => r.kind === "Lab report" || modalities.includes(r.kind),
  );
  const decided = (r) => data.notes.some((n) => n.record === r.id);
  const items = eligible.filter(
    (r) =>
      filter === "All" ||
      (filter === "To review"
        ? !r.verified || !decided(r)
        : r.verified && decided(r)),
  );
  function open(r) {
    const lab = data.labs.some((v) => v.id === r.id);
    const study = modalities.includes(r.kind) && r.verified;
    show(lab ? "Labs" : study ? "Imaging" : "Records");
    requestAnimationFrame(() =>
      requestAnimationFrame(() =>
        document
          .getElementById((lab ? "lab" : study ? "study" : "r") + r.id)
          ?.scrollIntoView({ block: "start" }),
      ),
    );
  }
  return (
    <section className="diagnostic">
      <h3>Diagnostic review</h3>
      <small>
        Active profile only · open a study to verify its source or record a
        decision.
      </small>
      <div className="filters">
        {["To review", "Reviewed", "All"].map((x) => (
          <button
            key={x}
            className={filter === x ? "active" : "plain"}
            onClick={() => choose(x)}
          >
            {x}
          </button>
        ))}
      </div>
      {!items.length && <p>No reports in this queue.</p>}
      {items.map((r) => (
        <div key={r.id} className="row">
          <div className="grow">
            <small>
              {r.day} · {r.kind} · #{r.id}
            </small>
            <h4>{r.title}</h4>
            <small>
              {!r.verified
                ? "Check original"
                : !decided(r)
                  ? "Decision pending"
                  : "Decision recorded"}
            </small>
          </div>
          <button className="outline" onClick={() => open(r)}>
            Open
          </button>
        </div>
      ))}
    </section>
  );
}
export function AccessHistory({ data, open, refresh }) {
  const [filter, set] = useState("All events");
  const rows = data.events.filter(
    (r) =>
      filter === "All events" ||
      (filter === "Access changes"
        ? /granted|revoked/i.test(r.event)
        : /verified|confirmed|decision|added/i.test(r.event)),
  );
  return (
    <section className="accessHistory">
      <h3>Access administration</h3>
      <small>Selected profile · simulated roles · latest 50 events</small>
      <p>
        {data.until > Date.now() / 1000
          ? "Temporary sharing is active."
          : "No active clinic access."}
      </p>
      <div className="filters">
        {!data.readOnly && <button onClick={() => open("Share profile")}>{data.actor==="Doctor"?"View access":"Manage access"}</button>}
        <button className="outline" onClick={refresh}>
          Refresh log
        </button>
      </div>
      <select
        aria-label="Activity filter"
        value={filter}
        onChange={(e) => set(e.target.value)}
      >
        {["All events", "Access changes", "Record updates"].map((k) => (
          <option key={k}>{k}</option>
        ))}
      </select>
      {!rows.length && <p>No matching events in this window.</p>}
      {rows.map((e, i) => (
        <div className="row" key={i}>
          <Clock />
          <div>
            {e.event}
            <br />
            <small>{e.at} UTC</small>
          </div>
        </div>
      ))}
    </section>
  );
}
