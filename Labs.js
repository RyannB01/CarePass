import ReportViewer, { Examples } from "./ReportViewer";
import { Review } from "./Dashboard";
import { useState } from "react";

function Trends({ reports }) {
  const groups = new Map();
  for (const r of [...reports].reverse()) {
    if (!r.verified) continue;
    for (const v of r.results) {
      const key = v.name + " · " + v.unit + " · " + r.lab;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push({ ...v, day: r.day, id: r.id });
    }
  }
  const series = [...groups.entries()].filter(
    ([, vs]) =>
      vs.length > 1 && new Set(vs.map((v) => v.day)).size === vs.length,
  );
  const [choice, choose] = useState("");
  if (!series.length)
    return (
      <p>
        Trends appear after two verified reports from the same lab with matching
        tests, units and distinct dates.
      </p>
    );
  const [name, values] = series.find(([key]) => key === choice) || series[0];
  const nums = values.map((v) => Number(v.value)),
    min = Math.min(...nums),
    max = Math.max(...nums);
  const times = values.map((v) => Date.parse(v.day));
  const points = nums.map((n, i) => [
    24 + (432 * (times[i] - times[0])) / (times.at(-1) - times[0]),
    min === max ? 60 : 100 - (80 * (n - min)) / (max - min),
  ]);
  return (
    <div className="trend">
      <label>
        Verified trend
        <select value={name} onChange={(e) => choose(e.target.value)}>
          {series.map(([key]) => (
            <option key={key}>{key}</option>
          ))}
        </select>
      </label>
      <svg viewBox="0 0 480 124" width="100%" aria-label={name} role="img">
        {[20, 60, 100].map((y) => (
          <path key={y} d={"M24 " + y + " H456"} stroke="#cbdedc" />
        ))}
        <polyline
          points={points.map((p) => p.join(",")).join(" ")}
          fill="none"
          stroke="#08796e"
          strokeWidth="3"
        />
        {points.map(([x, y], i) => (
          <circle key={i} cx={x} cy={y} r="5" fill="#08796e">
            <title>
              {values[i].day} · {nums[i]}
            </title>
          </circle>
        ))}
      </svg>
      {values.map((v, i) => (
        <div className="count" key={i}>
          <a href={"#lab" + v.id}>{v.day}</a>
          <b>
            {v.value} {v.unit}
          </b>
          {v.flag}
        </div>
      ))}
    </div>
  );
}

function Report({ r, notes, decide, units, clinic, base, save, busy }) {
  const [rows, set] = useState(r.results);
  const editing = clinic && !r.verified;
  function change(i, patch) {
    set(rows.map((v, j) => (j === i ? { ...v, ...patch } : v)));
  }
  return (
    <section className="report" id={"lab" + r.id}>
      <small>
        #{r.id} · Test date {r.day} ·{" "}
        {r.verified ? "Verified · " + r.lab : "Draft · Check against original"}
      </small>
      <h3>{r.title}</h3>
      <ReportViewer r={r} base={base} />
      <Review {...{ r, notes, decide, clinic, busy }} />

      {r.pages.map((p, i) => (
        <details key={i}>
          <summary>
            Page {i + 1} ·{" "}
            {p.confidence === null
              ? "PDF text"
              : "OCR score " + p.confidence + "/100"}
          </summary>
          {p.tableRows > 0 && <p>Table scan found up to {p.tableRows} candidate rows. Check each against the original.</p>}
          <pre>{p.text || "No text detected."}</pre>
        </details>
      ))}
      {!rows.length && (
        <p>No supported rows extracted. Review the source file.</p>
      )}
      {!editing ? (
        rows.map((v, i) => (
          <div className="reading" key={i}>
            <b>{v.name}</b>
            <span>
              {v.value || "Check original"} {v.unit}
            </span>
            <small>
              p. {v.page} · {v.low ? v.low + " – " + v.high : "No interval"}
            </small>
            <b className={v.flag === "In range" ? "" : "amber"}>{v.flag}</b>
          </div>
        ))
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            save(r.id, { lab: e.target.lab.value, results: rows });
          }}
        >
          <label>
            Issuing laboratory
            <input
              required
              name="lab"
              maxLength={80}
              placeholder="As printed on report"
            />
          </label>
          {rows.map((v, i) => (
            <fieldset key={i}>
              {v.disputed && (
                <p role="alert">
                  Uncertain OCR or decimal. Check the original and re-enter this
                  row.
                </p>
              )}
              <label>
                Test
                <select
                  value={v.name}
                  onChange={(e) =>
                    change(i, {
                      name: e.target.value,
                      unit: units[e.target.value][0],
                      value: "",
                      low: "",
                      high: "",
                    })
                  }
                >
                  {Object.keys(units).map((u) => (
                    <option key={u}>{u}</option>
                  ))}
                </select>
              </label>
              <div className="fields">
                {["value", "low", "high"].map((k) => (
                  <label key={k}>
                    {k}
                    <input
                      required={k === "value"}
                      inputMode="decimal"
                      value={v[k]}
                      onChange={(e) => change(i, { [k]: e.target.value })}
                    />
                  </label>
                ))}
                <label>
                  Units
                  <select
                    value={v.unit}
                    onChange={(e) => change(i, { unit: e.target.value })}
                  >
                    {units[v.name].map((u) => (
                      <option key={u}>{u}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Page
                  <select
                    value={v.page}
                    onChange={(e) => change(i, { page: +e.target.value })}
                  >
                    {r.pages.map((_, j) => (
                      <option key={j}>{j + 1}</option>
                    ))}
                  </select>
                </label>
                <button
                  type="button"
                  className="plain"
                  onClick={() => set(rows.filter((_, j) => j !== i))}
                >
                  Remove
                </button>
              </div>
            </fieldset>
          ))}
          <button
            type="button"
            className="outline"
            onClick={() =>
              set([
                ...rows,
                {
                  name: "Haemoglobin",
                  unit: "g/dL",
                  page: 1,
                  value: "",
                  low: "",
                  high: "",
                },
              ])
            }
          >
            Add result
          </button>
          <label className="confirm">
            <input type="checkbox" required />I checked the date, values, units
            and intervals against the original.
          </label>
          <button disabled={!rows.length || busy}>Confirm results</button>
        </form>
      )}
    </section>
  );
}
export default function Labs({ data, ...props }) {
  return (
    <div>
      <Examples />
      <h3>Patient blood tests</h3>
      <small>
        Attach a PDF, JPEG or PNG using Add record and choose Lab report. Check
        extracted values against the original.
      </small>
      <details>
        <summary>Download synthetic reports to try</summary>
        <p>
          Use the filename as the record date and Demo Lab as the issuing
          laboratory.
        </p>
        {["2025-01-10.pdf", "2025-04-10.pdf", "2025-07-10.png"].map((n) => (
          <p key={n}>
            <a download href={"/examples/" + n}>
              {n}
            </a>
          </p>
        ))}
      </details>
      <details>
        <summary>View trends</summary>
        <Trends reports={data.labs} />
      </details>
      {data.labs.map((r) => (
        <Report
          key={r.id + "-" + r.verified}
          r={r}
          notes={data.notes}
          units={data.units}
          {...props}
        />
      ))}
    </div>
  );
}
