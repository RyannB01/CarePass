import { useState } from "react";

export function Projection({ kind }) {
  const [include, toggle] = useState(false);
  const bone = kind === "Bone X-ray";
  if (!bone && kind !== "Chest X-ray") return null;
  return (
    <div className="metadata">
      <label className="confirm">
        <input
          type="checkbox"
          checked={include}
          onChange={(e) => toggle(e.target.checked)}
        />
        Add details for future comparison
      </label>
      {include && (
        <>
          {bone ? (
            <div className="pairFields">
              <label>
                Region
                <select name="site" required defaultValue="">
                  <option disabled value="">
                    Choose
                  </option>
                  {[
                    "Hand",
                    "Wrist",
                    "Forearm",
                    "Shoulder",
                    "Hip",
                    "Femur",
                    "Knee",
                    "Lower leg",
                    "Ankle",
                  ].map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </label>
              <label>
                Side
                <select name="side" required defaultValue="">
                  <option disabled value="">
                    Choose
                  </option>
                  <option>Left</option>
                  <option>Right</option>
                </select>
              </label>
            </div>
          ) : (
            <>
              <input type="hidden" name="site" value="Chest" />
              <input type="hidden" name="side" value="Both" />
            </>
          )}
          <label>
            Projection
            <select name="view" required defaultValue="">
              <option disabled value="">
                As marked on scan
              </option>
              <option>PA</option>
              <option>AP</option>
              {bone && (
                <>
                  <option>Lateral</option>
                  <option>Oblique</option>
                </>
              )}
            </select>
          </label>
        </>
      )}
    </div>
  );
}

export default function Compare({
  bone,
  rows,
  pid,
  clinic,
  analyze,
  labelScan,
  focus,
}) {
  const kind = bone ? "Bone X-ray" : "Chest X-ray";
  const studies = rows.filter(
    (r) =>
      r.kind === kind && r.view && ["image/jpeg", "image/png"].includes(r.mime),
  );
  const [a, previous] = useState(
      String(studies.find((s) => s.id === focus?.previous)?.id || ""),
    ),
    [b, current] = useState(
      String(studies.find((s) => s.id === focus?.id)?.id || ""),
    ),
    [ok, confirm] = useState(false),
    [live, source] = useState(!!focus?.paired && clinic);
  const [result, set] = useState(null),
    [error, warn] = useState(""),
    [busy, wait] = useState(false);
  const [cut, slide] = useState(50),
    [mode, display] = useState("Wipe");
  function reset() {
    set(null);
    confirm(false);
    warn("");
    slide(50);
    display("Wipe");
  }
  function select(label, value, change) {
    return (
      <label>
        {label}
        <select
          required
          disabled={busy}
          value={value}
          onChange={(e) => {
            change(e.target.value);
            reset();
          }}
        >
          <option value="">Choose study</option>
          {studies.map((s) => (
            <option key={s.id} value={s.id}>
              #{s.id} · {s.day} · {s.site} {bone ? s.side : ""} {s.view} ·{" "}
              {s.title}
            </option>
          ))}
        </select>
      </label>
    );
  }
  async function run() {
    wait(true);
    warn("");
    set(null);
    try {
      set(
        await analyze(
          pid + "/compare",
          live ? { kind, previous: a, current: b, confirmed: ok } : { kind },
        ),
      );
    } catch (e) {
      warn(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="chest compare">
      <h3>{bone ? "Bone" : "Chest"} X-ray comparison</h3>
      {clinic && (
        <label>
          Source
          <select
            disabled={busy}
            value={live ? "chart" : "practice"}
            onChange={(e) => {
              source(e.target.value === "chart");
              reset();
            }}
          >
            <option value="practice">Practice · positioning test</option>
            <option value="chart">Patient chart</option>
          </select>
        </label>
      )}
      {!live ? (
        <>
          <p>
            One {bone ? "FracAtlas hand" : "public chest"} image, shifted with
            adjusted exposure for a controlled test. Anatomy is unchanged. No
            patient information is used.
          </p>
          {!clinic && (
            <p>Chart comparisons are available in the clinician view.</p>
          )}
        </>
      ) : (
        <>
          {rows
            .filter(
              (r) =>
                r.kind === kind &&
                !r.view &&
                ["image/jpeg", "image/png"].includes(r.mime),
            )
            .map((r) => (
              <details key={r.id}>
                <summary>
                  Label #{r.id} · {r.day} · {r.title}
                </summary>
                <a href={"/api/" + pid + "/Clinic/file/" + r.id}>
                  Check original
                </a>
                <form
                  onSubmit={async (e) => {
                    e.preventDefault();
                    const data = new FormData(e.target);
                    if (!data.get("view")) {
                      warn("Select Add details and complete the fields first.");
                      return;
                    }
                    reset();
                    wait(true);
                    try {
                      labelScan(
                        r.id,
                        await analyze(pid + "/projection/" + r.id, data),
                      );
                    } catch (e) {
                      warn(e.message);
                    } finally {
                      wait(false);
                    }
                  }}
                >
                  <Projection kind={kind} />
                  <button disabled={busy}>Save details</button>
                </form>
              </details>
            ))}
          {studies.length < 2 && (
            <p>
              Upload two adult {kind} records on different dates. Select{" "}
              <b>Add details for future comparison</b> on each upload. Only
              labelled PNG or JPEG studies appear here.
            </p>
          )}
          {select("Previous", a, previous)}
          {select("Current", b, current)}
          <label className="confirm">
            <input
              type="checkbox"
              checked={ok}
              disabled={busy}
              onChange={(e) => confirm(e.target.checked)}
            />
            I checked the patient, region, side, projection and positioning
            against both originals.
          </label>
        </>
      )}
      <button
        disabled={busy || (live && (!a || !b || !ok || a === b))}
        onClick={run}
      >
        {busy
          ? "Aligning and scoring…"
          : live
            ? "Compare studies"
            : "Run positioning test"}
      </button>
      {error && <p role="alert">{error}</p>}
      {result && (
        <>
          <div className="pairTabs">
            {["Wipe", "Side by side", "Difference"].map((t) => (
              <button
                key={t}
                aria-pressed={mode === t}
                onClick={() => display(t)}
              >
                {t}
              </button>
            ))}
          </div>
          {mode === "Wipe" ? (
            <>
              <div className="wipe">
                <img src={result.current} alt="Current" />
                <img
                  style={{ clipPath: "inset(0 " + (100 - cut) + "% 0 0)" }}
                  src={result.aligned}
                  alt="Aligned previous"
                />
                <i style={{ left: cut + "%" }} />
              </div>
              <input
                type="range"
                min="0"
                max="100"
                value={cut}
                aria-label="Compare aligned images"
                onChange={(e) => slide(+e.target.value)}
              />
              <div className="count">
                Aligned previous<span>Current</span>
              </div>
            </>
          ) : mode === "Difference" ? (
            <>
              <img
                className="diffMap"
                src={result.difference}
                alt="Absolute pixel difference"
              />
              <p>
                Amber marks pixel differences after alignment and intensity
                matching. Blue excludes non-overlap. Position, exposure and
                breathing can all affect the map.
              </p>
            </>
          ) : (
            <div className="cxviews">
              {["previous", "current"].map((k) => (
                <figure key={k}>
                  <img src={result[k]} alt={k} />
                  <figcaption>{k} · before alignment</figcaption>
                </figure>
              ))}
            </div>
          )}
          <div className="count">
            Image overlap <b>{(result.overlap * 100).toFixed(1)}%</b>
          </div>
          <div className="count">
            Structural similarity (SSIM)<b>{result.ssim.toFixed(3)}</b>
          </div>
          <div className="count">
            Mean pixel error · before → after{" "}
            <b>
              {result.before.toFixed(4)} → {result.after.toFixed(4)}
            </b>
          </div>
          <p>
            These measures describe image alignment. They cannot establish
            improvement or worsening.
          </p>
          {result.note && <p>{result.note}</p>}
          {result.scores.length > 0 && (
            <>
              <h3>Independent model outputs</h3>
              <table>
                <thead>
                  <tr>
                    <th>Measure</th>
                    <th>Previous</th>
                    <th>Current</th>
                  </tr>
                </thead>
                <tbody>
                  {result.scores.map((s) => (
                    <tr key={s.name}>
                      <td>{s.name}</td>
                      {[s.old, s.new].map((v, i) => (
                        <td key={i}>
                          {s.name === "Candidate boxes" ? v : v.toFixed(4)}
                          {s.name === "Fracture screening" && v > 0.2 && v < 0.8
                            ? " · uncertain"
                            : ""}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
              <p>
                Each input is scored before alignment. Even the controlled
                positioning test can shift scores. No clinical change is
                inferred.
              </p>
            </>
          )}
        </>
      )}
    </div>
  );
}
