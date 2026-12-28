import operating from "./evaluation/sensitivity.json";
import { useState } from "react";
import { ScanLine, ArrowRight } from "lucide-react";

export default function Chest({ rows, pid, clinic, analyze, focus }) {
  const [sensitive, setSensitive] = useState(false);
  const scans = rows.filter(
    (r) =>
      r.kind === "Chest X-ray" && ["image/jpeg", "image/png"].includes(r.mime),
  );
  const [rid, select] = useState(
      String(scans.find((s) => s.id === focus?.id)?.id || 0),
    ),
    [report, set] = useState(null),
    [busy, wait] = useState(false),
    [index, choose] = useState(0),
    [alpha, opacity] = useState(75),
    [error, warn] = useState(""),
    [confirmed, confirmView] = useState(false);
  const sample = rid === "0",
    finding = report?.findings[index];
  async function start() {
    wait(true);
    warn("");
    setSensitive(false);
    set(null);
    try {
      const response = await analyze(pid + "/chest/" + rid, {
        frontal: String(confirmed),
      });
      choose(0);
      set(response);
    } catch (e) {
      warn(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="chest">
      <h3>
        <ScanLine />
        Chest X-ray
      </h3>
      <p>DenseNet-121 + NIH heads · CheXpert backbone · Research demo</p>
      <label>
        Image
        <select
          value={rid}
          disabled={busy}
          onChange={(e) => {
            select(e.target.value);
            setSensitive(false);
    set(null);
            warn("");
            confirmView(false);
          }}
        >
          <option value="0">
            Practice image · separate from patient chart
          </option>
          {clinic &&
            scans.map((s) => (
              <option key={s.id} value={s.id}>
                #{s.id} · {s.day} · {s.title}
              </option>
            ))}
        </select>
      </label>
      {sample ? (
        <p>
          Public teaching image by{" "}
          <a
            href="https://commons.wikimedia.org/wiki/File:Chest_Xray_PA_3-8-2010.png"
            target="_blank"
            rel="noreferrer"
          >
            Stillwaterising · CC0
          </a>
          . Results stay separate from this profile.
        </p>
      ) : (
        <>
          <p>
            Use de-identified adult classroom examples only. Image type and
            projection cannot be checked automatically.
          </p>
          <label className="confirm">
            <input
              type="checkbox"
              checked={confirmed}
              onChange={(e) => confirmView(e.target.checked)}
            />
            I checked this is an adult frontal chest X-ray (PA or AP).
          </label>
        </>
      )}
      {!clinic && (
        <p>Open the clinician view to analyse eligible chart uploads.</p>
      )}
      {clinic && !scans.length && (
        <p>
          To use an uploaded image, choose Add record → Chest X-ray and attach a
          PNG or JPEG.
        </p>
      )}
      <button disabled={busy || (!sample && !confirmed)} onClick={start}>
        {busy
          ? "Running on local CPU…"
          : sample
            ? "Run practice analysis"
            : "Analyse selected image"}
        <ArrowRight />
      </button>
      {error && <p role="alert">{error}</p>}
      {report && (
        <div className="cxresults">
          <p>
            <b>
              {sample
                ? "Teaching example · no patient association"
                : "Record #" + rid + " · unverified analysis"}
            </b>
          </p>
          <div className="cxviews">
            <figure>
              <img src={report.original} alt="Full frontal radiograph" />
              <figcaption>Full image</figcaption>
            </figure>
            <figure>
              <div className="cxstack">
                <img src={report.crop} alt="Square model crop" />
                {finding.overlay && (
                  <img
                    style={{ opacity: alpha / 100 }}
                    src={finding.overlay}
                    alt="Grad-CAM overlay"
                  />
                )}
              </div>
              <figcaption>{finding.name} · model crop</figcaption>
            </figure>
          </div>
          {finding.overlay ? (
            <label>
              Overlay {alpha}%
              <input
                type="range"
                min="0"
                max="100"
                value={alpha}
                onChange={(e) => opacity(+e.target.value)}
              />
            </label>
          ) : (
            <p>No positive activation for this finding.</p>
          )}
          <p>
            Choose a finding to change the map. Orange shows areas that
            influenced this score. Each map uses its own scale and cannot
            confirm disease location. A 224 pixel centre crop can omit edges.
            Bright shoulders or corners may reflect positioning or other cues,
            even for low scores.
          </p>
          {report.findings.map((f, i) => (
            <button
              key={f.name}
              aria-pressed={index === i}
              className="finding"
              onClick={() => choose(i)}
            >
              {f.name}
              <b>{f.score.toFixed(4)}</b>
            </button>
          ))}
          {finding?.name === "Atelectasis" && (
            <section>
              <label>
                <input type="checkbox" style={{width:"auto"}} checked={sensitive}
                  onChange={e => setSensitive(e.target.checked)} />
                Show high-sensitivity research threshold
              </label>
              {sensitive && <p>
                Score {finding.score >= operating.score ? "meets" : "is below"} the {operating.score.toFixed(4)} cutoff.
                On 2,000 NIH images this caught {operating.nih.sensitive.tp} of {operating.nih.positives} labelled cases
                and flagged {operating.nih.sensitive.fp} of {operating.nih.total - operating.nih.positives} negatives.
                A low score cannot rule out a finding.
              </p>}
            </section>
          )}
          <p>
            Raw sigmoid scores are uncalibrated. They do not establish a
            diagnosis or urgency. The model uses a 224 × 224 centre crop that
            may omit edges.
          </p>
        </div>
      )}
    </div>
  );
}
