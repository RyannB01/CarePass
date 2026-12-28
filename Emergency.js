import { useState, useEffect } from "react";
import { Printer, RefreshCw, ShieldAlert, ArrowUpRight } from "lucide-react";

export default function Emergency({ api, pid, show }) {
  const [brief, set] = useState(null),
    [summary, select] = useState(null),
    [error, warn] = useState(""),
    [tick, reload] = useState(0);
  useEffect(() => {
    let live = true;
    const url = pid + "/emergency";
    set(null);
    select(null);
    warn("");
    async function read() {
      try {
        const chart = await api(url);
        if (!live) return;
        set(chart);
        const handoff = await api(url + "?highlights=true");
        if (live) select(handoff);
      } catch (e) {
        if (live) {
          set(null);
          warn(e.message);
        }
      }
    }
    read();
    return () => {
      live = false;
    };
  }, [pid, tick]);
  const refresh = (
    <button className="outline" onClick={() => reload(tick + 1)}>
      <RefreshCw size={15} />
      Refresh
    </button>
  );
  if (error)
    return (
      <div>
        <p role="alert">{error}</p>
        {refresh}
      </div>
    );
  if (!brief) return <p>Reading this chart…</p>;
  const p = brief.profile;
  function go(id, lab = false) {
    show(lab ? "Labs" : "Records");
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        const el = document.getElementById((lab ? "lab" : "r") + id);
        el?.scrollIntoView({ block: "center" });
        el?.animate(
          [{ background: "#bdeee2" }, { background: "transparent" }],
          { duration: 1800 },
        );
      }),
    );
  }
  function record(r) {
    return (
      <button className="briefLink" key={r.id} onClick={() => go(r.id)}>
        <span>
          {r.title}
          <small>
            #{r.id} · {r.source} · {r.day} ·{" "}
            {r.verified ? "Verified" : "Pending review"}
          </small>
        </span>
        <ArrowUpRight size={15} />
      </button>
    );
  }
  function group(name, rows) {
    return (
      <section>
        <h4>{name}</h4>
        {rows.length ? rows.map(record) : <small>No verified entry</small>}
      </section>
    );
  }
  return (
    <div className="brief">
      <div className="briefHeader">
        <h2>Emergency summary</h2>
        <div>
          {refresh}
          <button className="outline" onClick={() => window.print()}>
            <Printer size={15} />
            Print
          </button>
        </div>
      </div>
      <small>
        Classroom demo · For review ·{" "}
        {new Date(brief.at).toLocaleString("en-IN")}
      </small>
      <div className="briefPerson">
        <b>
          {p.name} · CP-{String(pid).padStart(4,"0")}
        </b>
        <span>
          {p.age} years · {p.gender} · DOB {p.dob}
        </span>
        {p.contact && <span>Emergency contact {p.contact}</span>}
        <span>Blood group {p.blood} · Profile entry</span>
      </div>
      <section
        className={brief.conflict ? "briefAlert conflict" : "briefAlert"}
      >
        <h4>
          <ShieldAlert size={18} />
          {brief.conflict ? "Conflicting allergy records" : "Allergy history"}
        </h4>
        {brief.allergies.map(record)}
        <ul>
          {brief.checks.map((c) => (
            <li key={c}>{c}</li>
          ))}
        </ul>
      </section>
      <section aria-live="polite">
        <h4>Handoff highlights</h4>
        {summary ? (
          <>
            <small>
              {summary.ai ? "Selected by local Qwen" : "Chart selection"} ·
              Verified sources only
            </small>
            {summary.lines.length ? (
              summary.lines.map((line, i) => (
                <button
                  className="briefLink"
                  key={i}
                  onClick={() => go(line.id, !!line.page)}
                >
                  <span>
                    {line.text}{" "}
                    <b>
                      #{line.id}
                      {line.page ? " · p. " + line.page : ""}
                    </b>
                  </span>
                  <ArrowUpRight size={15} />
                </button>
              ))
            ) : (
              <p>No additional verified entries.</p>
            )}
          </>
        ) : (
          <small>Selecting highlights…</small>
        )}
      </section>
      <div className="briefGrid">
        {group("Recorded conditions", brief.conditions)}
        {group("Medication history", brief.medicines)}
        {group("Procedures", brief.procedures)}
        {group("Recent imaging", brief.images.slice(0, 3))}
      </div>
      <section>
        <h4>Latest confirmed lab results</h4>
        {!brief.labs.length && <small>No confirmed measurements.</small>}
        {brief.labs.map((v, i) => (
          <button className="briefLink" key={i} onClick={() => go(v.id, true)}>
            <span>
              {v.name} · {v.value} {v.unit}{" "}
              <b className={["High", "Low"].includes(v.flag) ? "amber" : ""}>
                {v.flag}
              </b>
              <small>
                #{v.id} · {v.lab} · {v.day} · p. {v.page}
                {v.low ? " · Interval " + v.low + "–" + v.high : ""}
              </small>
            </span>
            <ArrowUpRight size={15} />
          </button>
        ))}
      </section>
      <p>
        {brief.pending} pending review · {brief.analyses} temporary imaging
        analyses excluded from verified findings.
      </p>
      <button className="outline more" onClick={() => show("Evidence")}>
        Review all evidence
      </button>
    </div>
  );
}
