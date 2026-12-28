import { useEffect, useState } from "react";
import { MessageCircle, Sparkles } from "lucide-react";
export const modalities = [
  "Chest X-ray",
  "Bone X-ray",
  "CT",
  "MRI",
  "Ultrasound",
];
const negative = (r) =>
  /^(no known allergies|no allergies|none|nka)\.?$/i.test(r.title.trim());
const key = (r) => r.title.trim().toLowerCase().replace(/\s+/g, " ");
function unique(rows) {
  return [...new Map(rows.map((r) => [key(r), r])).values()];
}
function labText(r) {
  if (!r.verified) return "Awaiting confirmation of extracted values.";
  if (!r.results.length) return "No structured values.";
  const flags = r.results.filter((v) => ["High", "Low"].includes(v.flag));
  const missing = r.results.filter((v) => v.flag === "No interval").length;
  return (
    (flags
      .map(
        (v) =>
          v.name +
          " " +
          v.value +
          " " +
          v.unit +
          " (" +
          v.flag.toLowerCase() +
          ")",
      )
      .join(", ") || "No flags in supplied intervals.") +
    (missing ? " · " + missing + " without intervals" : "")
  );
}
export function Summary({ data, base, api, show }) {
  const [picked, set] = useState(null);
  useEffect(() => {
    let active = true;
    set(null);
    api(base + "highlights")
      .then((v) => {
        if (active) set(v);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [base, data, api]);
  const rows = data.rows.filter((r) => r.verified);
  const by = (k) => unique(rows.filter((r) => r.kind === k));
  const allergies = by("Allergy").filter((r) => !negative(r));
  const lab = data.labs.find((r) => r.verified);
  const scan = rows.find((r) => modalities.includes(r.kind));
  function link(tab) {
    show(tab);
    document.querySelector("article nav")?.scrollIntoView({ block: "start" });
  }
  function names(list) {
    return list.map((r) => r.title).join(", ") || "None verified";
  }
  const selected = (r) => picked?.ai && picked.ids.includes(r.id);
  return (
    <section className="card digest">
      <div className="digestTop">
        <h3>
          <Sparkles /> AI summary
        </h3>
        <button
          onClick={() => {
            document
              .querySelector(".assistant")
              ?.scrollIntoView({ block: "center" });
            document
              .querySelector(".assistant input[name=q]")
              ?.focus({ preventScroll: true });
          }}
        >
          <MessageCircle />
          Ask CarePass
        </button>
      </div>
      <div className="facts">
        <div className="risk">
          <b>Allergies</b>
          {allergies.length
            ? names(allergies)
            : by("Allergy")[0]?.title || "No verified entry"}
          {data.conflict && (
            <small>Conflicting history · verify both sources</small>
          )}
          {data.rows
            .filter((r) => r.kind === "Allergy" && !r.verified && !negative(r))
            .map((r) => (
              <small key={r.id}>Pending · {r.title}</small>
            ))}
        </div>
        <div>
          <b>Conditions</b>
          {names(by("Condition"))}
        </div>
        <div>
          <b>Medication history</b>
          {names(by("Medication"))}
        </div>
        <div>
          <b>Procedures</b>
          {names(by("Procedure"))}
        </div>
      </div>
      <div className="quick">
        {lab && (
          <button className="plain" onClick={() => link("Labs")}>
            <b>Latest lab · {lab.day} ↗</b>
            {labText(lab)}
          </button>
        )}
        {scan && (
          <button className="plain" onClick={() => link("Imaging")}>
            <b>
              {scan.kind} · {scan.day} ↗
            </b>
            {scan.title}
          </button>
        )}
      </div>
      <small>
        {picked?.ai
          ? "Local AI highlights · " +
            rows
              .filter(selected)
              .map((r) => "#" + r.id + " " + r.title)
              .join(" · ")
          : "Verified chart overview · rule-based"}{" "}
      </small>
    </section>
  );
}
export function Grouped({ rows, renderRow }) {
  return [
    ["Allergies", "Allergy"],
    ["Conditions", "Condition"],
    ["Medications", "Medication"],
    ["Procedures", "Procedure"],
    ["Lab reports", "Lab report"],
    ["Imaging", "Scans"],
    ["Other records", "Other"],
  ].map(([title, k]) => {
    const items = rows.filter((r) =>
      k === "Scans" ? modalities.includes(r.kind) : r.kind === k,
    );
    if (!items.length) return null;
    const grouped = new Map();
    for (const r of items) {
      const id = r.sameEntry || (
        k === "Allergy" && negative(r)
          ? "absence"
          : ["Condition", "Allergy", "Medication"].includes(k)
            ? key(r)
            : r.id);
      if (!grouped.has(id)) grouped.set(id, []);
      grouped.get(id).push(r);
    }
    return (
      <section className="recordGroup" key={k}>
        <h3>{title}</h3>
        {[...grouped]
          .sort(([a], [b]) => Number(a === "absence") - Number(b === "absence"))
          .map(([id, list]) =>
            id === "absence" || list.length > 1 ? (
              <details
                key={id}
                open={list.some((r) => !r.verified) && id !== "absence"}
              >
                <summary>
                  {id === "absence"
                    ? "No allergies reported " +
                      (list.some((r) => !r.verified) ? "(pending review)" : "")
                    : list[0].title}{" "}
                  · {list.length} {list.length === 1 ? "source" : "sources"}
                </summary>
                {list.map(renderRow)}
              </details>
            ) : (
              renderRow(list[0])
            ),
          )}
      </section>
    );
  });
}
export function Review({ r, notes, clinic, decide, busy }) {
  const history = notes.filter((n) => n.record === r.id);
  const lab = r.kind === "Lab report" || r.results;
  return (
    <div className="reviews">
      <div>
        <b>AI overview</b>
        <small>
          {lab
            ? "Report interval rules"
            : "Chart description only · no pixel analysis"}
        </small>
        {lab
          ? labText(r)
          : !r.verified
            ? "Awaiting verification."
            : r.source === "Lake Clinic (sample)"
              ? r.title.split(" - ").slice(1).join(" - ")
              : r.title}
      </div>
      <div>
        <b>Doctor decision</b>
        {history.length ? (
          history.map((n, i) => (
            <div key={i}>
              <small>
                {n.sample ? "Sample decision" : n.facility || "Clinic"} · {n.at}
              </small>
              {n.note}
            </div>
          ))
        ) : (
          <div>No decision recorded.</div>
        )}
        {clinic && !!r.verified && (
          <details>
            <summary>Add decision</summary>
            <form
              key={history.length}
              onSubmit={(e) => {
                e.preventDefault();
                decide(r.id, e.currentTarget.note.value);
              }}
            >
              <textarea
                name="note"
                aria-label="Doctor decision"
                required
                maxLength={600}
              />
              <button disabled={busy}>Save decision</button>
            </form>
          </details>
        )}
      </div>
    </div>
  );
}
