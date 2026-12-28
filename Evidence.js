import { useState, useEffect } from "react";
import { ClipboardList, ArrowUpRight, RefreshCw } from "lucide-react";

export default function Evidence({ api, pid, show, openImage }) {
  const [data, set] = useState(null),
    [error, warn] = useState(""),
    [revision, refresh] = useState(0);
  useEffect(() => {
    let active = true;
    set(null);
    warn("");
    api(pid + "/evidence")
      .then((d) => {
        if (active) set(d);
      })
      .catch((e) => {
        if (active) warn(e.message);
      });
    return () => {
      active = false;
    };
  }, [pid, revision]);
  if (error) return <p role="alert">{error}</p>;
  if (!data) return <p>Collecting chart evidence…</p>;
  const { records, labs, results, latest, pending, priorDay } = data;
  const source = (id) => records.find((r) => r.id === id);
  const verified = records.filter((r) => r.verified);
  const images = records.filter((r) =>
    ["Bone X-ray", "Chest X-ray", "CT", "MRI", "Ultrasound"].includes(r.kind),
  );
  function jump(tab, id) {
    show(tab);
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        const el = document.getElementById(id);
        el?.scrollIntoView({ block: "center" });
        el?.animate(
          [{ background: "#bdeee2" }, { background: "transparent" }],
          { duration: 1800 },
        );
      }),
    );
  }
  const record = (r) => (
    <button
      className="evSource"
      key={r.id}
      onClick={() => jump("Records", "r" + r.id)}
    >
      <span>
        {r.title}
        <small>
          #{r.id} · {r.kind} · {r.source} · {r.day} ·{" "}
          {r.verified ? "Verified" : "Pending review"}
        </small>
      </span>
      <ArrowUpRight />
    </button>
  );
  const lab = (v) => (
    <button className="evRef" onClick={() => jump("Labs", "lab" + v.id)}>
      #{v.id} · {v.day} · p. {v.page}
    </button>
  );
  const docs = verified.filter((r) => ["Other", "Lab report"].includes(r.kind));
  return (
    <div className="ev">
      <div className="evHeading">
        <h3>
          <ClipboardList />
          Combined evidence
        </h3>
        <button
          aria-label="Refresh evidence"
          className="outline"
          onClick={() => refresh(revision + 1)}
        >
          <RefreshCw size={16} />
        </button>
      </div>
      <p>
        {verified.length} verified {verified.length===1?"record":"records"} · {pending} pending ·{" "}
        {results.length} temporary {results.length===1?"analysis":"analyses"}
      </p>
      <h4>Allergies</h4>
      {data.conflict && (
        <p className="amber">
          Sources disagree. Both entries are shown for review.
        </p>
      )}
      {records.some((r) => r.kind === "Allergy") ? (
        records.filter((r) => r.kind === "Allergy").map(record)
      ) : (
        <p>No allergy information recorded.</p>
      )}
      <h4>Latest verified entries</h4>
      {latest.length ? (
        <>
          <small>
            {latest[0].day} ·{" "}
            {priorDay
              ? "Previous record date " + priorDay
              : "No earlier verified date"}
          </small>
          {latest.map(record)}
        </>
      ) : (
        <p>No verified entries yet.</p>
      )}
      <h4>Medical history</h4>
      {["Condition", "Procedure", "Medication"].map((k) => (
        <div key={k}>
          {verified.some((r) => r.kind === k) ? (
            verified.filter((r) => r.kind === k).map(record)
          ) : (
            <p>{k} · no verified entries</p>
          )}
        </div>
      ))}
      <h4>Confirmed blood tests</h4>
      {!labs.length && (
        <p>No confirmed measurements. Draft OCR values stay in Labs.</p>
      )}
      {labs.map((v, i) => (
        <div key={i} className="evBlock">
          <div className="evHeading">
            <b>
              {v.name} · {v.value} {v.unit}
            </b>
            <strong className={["High", "Low"].includes(v.flag) ? "amber" : ""}>
              {v.flag}
            </strong>
          </div>
          <small>
            {v.lab}
            {v.low ? " · Report interval " + v.low + " – " + v.high : ""}
          </small>
          {lab(v)}
          {v.prior ? (
            <>
              <div>
                Previous {v.prior.value} {v.unit} · Change {v.delta} {v.unit==="%"?"percentage points":v.unit}
              </div>
              {lab(v.prior)}
            </>
          ) : (
            <small>
              {v.ambiguous
                ? "Multiple results on one date. No change calculated."
                : "No prior result with the same test, lab and units."}
            </small>
          )}
        </div>
      ))}
      <h4>Imaging and model outputs</h4>
      <p>
        Only analyses of chart uploads during this access period appear here.
        Scores are unverified research outputs.
      </p>
      {!images.length && <p>No imaging records.</p>}
      {images.map((r) => (
        <div className="evBlock" key={r.id}>
          {record(r)}
          {results
            .filter((x) => x.id === r.id)
            .map((x, i) => (
              <div className="evAnalysis" key={i}>
                <b>{x.type} · Unverified</b>
                {x.previous && (
                  <>
                    <p>Earlier study · alignment SSIM {x.ssim.toFixed(3)}</p>
                    {record(source(x.previous))}
                  </>
                )}
                {x.review && (
                  <p className="amber">Uncertain score · review required</p>
                )}
                {x.scores.map((s) => (
                  <div className="evHeading" key={s.name}>
                    {s.name}
                    <b>
                      {s.old !== undefined ? format(s.old, s.name) + " → " : ""}
                      {format(s.new, s.name)}
                    </b>
                  </div>
                ))}
                {x.previous && (
                  <button
                    className="outline"
                    onClick={() =>
                      openImage({
                        scan: r,
                        compare: true,
                        previous: x.previous,
                      })
                    }
                  >
                    Open pair
                  </button>
                )}
              </div>
            ))}
          {["Chest X-ray", "Bone X-ray"].includes(r.kind) &&
            ["image/png", "image/jpeg"].includes(r.mime) && (
              <button
                className="outline"
                onClick={() => openImage({ scan: r })}
              >
                Open scan #{r.id}
              </button>
            )}
        </div>
      ))}
      {docs.length > 0 && (
        <>
          <h4>Reports and supporting records</h4>
          {docs.map(record)}
        </>
      )}
      {pending > 0 && (
        <>
          <h4>Awaiting review</h4>
          {records.filter((r) => !r.verified).map(record)}
        </>
      )}
    </div>
  );
}
function format(v, name) {
  return name === "Candidate boxes" ? String(v) : v.toFixed(4);
}
