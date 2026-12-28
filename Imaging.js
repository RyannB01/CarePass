import ScanExamples from "./ScanExamples";
import ReportViewer, { UploadTime } from "./ReportViewer";
import { Review, modalities } from "./Dashboard";
import Compare from "./Compare";
import { useState } from "react";
import { Bone, ScanLine } from "lucide-react";
import Chest from "./Chest";

export default function Imaging({ initialBone, ...props }) {
  const [paired, pair] = useState(!!props.focus?.paired);
  const [bone, set] = useState(initialBone);
  const [filter, choose] = useState(
    props.focus?.category || (props.focus ? "X-ray tools" : "All"),
  );
  const records = props.rows.filter(
    (r) =>
      modalities.includes(r.kind) && (filter === "All" || filter === r.kind),
  );
  return (
    <>
      <div className="filters">
        {["All", ...modalities, "X-ray tools"].map((k) => (
          <button
            className={filter === k ? "active" : "plain"}
            key={k}
            onClick={() => choose(k)}
          >
            {k}
          </button>
        ))}
      </div>
      {filter !== "X-ray tools" ? (
        <>
          <ScanExamples
            filter={filter}
            tools={(kind) => {
              set(kind === "Bone X-ray");
              pair(false);
              choose("X-ray tools");
            }}
          />
          <h3>Patient imaging</h3>
          {!records.length && <p>No studies filed here yet.</p>}
          {records.map((r) => (
            <section key={r.id} id={"study" + r.id} className="report">
              <small>
                #{r.id} / {r.day} / {r.source} /{" "}
                {r.verified ? "Verified" : "Pending review"}
              </small>
              <h3>
                {r.kind} / {r.title.split(" - ")[0]}
              </h3>
              {!r.verified && <p>{r.title}</p>}
              {r.mime ? (
                <ReportViewer r={r} base={props.base} />
              ) : (
                <UploadTime r={r} />
              )}
              <Review r={r} {...props} />
            </section>
          ))}
        </>
      ) : (
        <>
          <div className="switcher">
            <button aria-pressed={!bone} onClick={() => set(false)}>
              <ScanLine />
              Chest
            </button>
            <button aria-pressed={bone} onClick={() => set(true)}>
              <Bone />
              Bone
            </button>
          </div>
          <div className="pairTabs">
            <button aria-pressed={!paired} onClick={() => pair(false)}>
              Single scan
            </button>
            <button aria-pressed={paired} onClick={() => pair(true)}>
              Compare
            </button>
          </div>
          {paired ? (
            <Compare key={String(bone)} bone={bone} {...props} />
          ) : bone ? (
            <Fracture {...props} />
          ) : (
            <Chest {...props} />
          )}
        </>
      )}
    </>
  );
}

const examples = [
  ["Hand · example 1", "Fracture annotated", "IMG0002300"],
  ["Hand · example 2", "Fracture annotated", "IMG0001938"],
  ["Hip · example 3", "No fracture annotated", "IMG0001244"],
];
function Fracture({ clinic, rows, pid, analyze, focus }) {
  const scans = rows.filter(
    (r) =>
      r.kind === "Bone X-ray" && ["image/png", "image/jpeg"].includes(r.mime),
  );
  const [rid, select] = useState(
      String(scans.find((s) => s.id === focus?.id)?.id || -1),
    ),
    [confirmed, check] = useState(false),
    [result, set] = useState(null),
    [busy, wait] = useState(false),
    [error, warn] = useState(""),
    [visible, toggle] = useState(true);
  const [ranked, setRanked] = useState(false);
  const shown = ranked && result?.teachingBoxes ? result.teachingBoxes : result?.boxes;
  const sample = +rid < 0,
    example = examples[-rid - 1];
  async function run() {
    wait(true);
    warn("");
    set(null);
    toggle(true);
    setRanked(false);
    try {
      set(
        await analyze(pid + "/fracture/" + rid, {
          confirmed: String(confirmed),
        }),
      );
    } catch (e) {
      warn(e.message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="chest">
      <h3>
        <Bone />
        Bone X-ray
      </h3>
      <p>
        FracAtlas · ConvNeXt-Tiny screening and YOLO11s localisation. Classroom
        use only.
      </p>
      <label>
        Image
        <select
          disabled={busy}
          value={rid}
          onChange={(e) => {
            select(e.target.value);
            set(null);
            check(false);
            warn("");
          }}
        >
          {examples.map(([name], i) => (
            <option value={-1 - i} key={i}>
              {name}
            </option>
          ))}
          {clinic &&
            scans.map((r) => (
              <option key={r.id} value={r.id}>
                #{r.id} · {r.day} · {r.title}
              </option>
            ))}
        </select>
      </label>
      {sample ? (
        <p>
          Teaching image {example[2]} ·{" "}
          <a
            href="https://doi.org/10.1038/s41597-023-02432-4"
            target="_blank"
            rel="noreferrer"
          >
            Abedeen et al., FracAtlas
          </a>{" "}
          · CC BY 4.0. Separate from this profile.
        </p>
      ) : (
        <label className="confirm">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(e) => check(e.target.checked)}
          />
          I checked the image is a de-identified adult hand, leg, hip or
          shoulder radiograph.
        </label>
      )}
      {!clinic && (
        <p>For chart images, use the clinician view after granting access.</p>
      )}
      {clinic && !scans.length && (
        <p>
          Attach a JPEG or PNG under Add record → Bone X-ray to review a chart
          image.
        </p>
      )}
      <button disabled={busy || (!sample && !confirmed)} onClick={run}>
        {busy ? "Running both models…" : "Run fracture analysis"}
      </button>
      {error && <p role="alert">{error}</p>}
      {result && (
        <section className="boneResult">
          <div className="count">
            <b>Image score</b>
            <b>{result.score.toFixed(4)}</b>
          </div>
          <p>
            {result.review
              ? "Uncertain score · classification withheld for review."
              : result.above
                ? "Above the research screening threshold."
                : "Below the research screening threshold."}{" "}
            This score is not a clinical probability.
          </p>
          {sample && result.teachingBoxes && (
            <section>
              <label>
                <input type="checkbox" style={{width:"auto"}} checked={ranked}
                  onChange={e => {setRanked(e.target.checked); toggle(true);}} />
                Compare experimental localisation
              </label>
              {ranked && <p>Teaching only. The ranker proposes a region on almost every image.
                It matched 20 of 110 reference boxes in a pediatric wrist test.
                The box score comes from the original detector. The image score stays unchanged.</p>}
            </section>
          )}
          <div className="boneViewer">
            <img src={result.image} alt="Musculoskeletal X-ray preview" />
            {visible &&
              shown.map(({ rect: [x, y, r, b] }, i) => (
                <div
                  key={i}
                  className="boneBox"
                  style={{
                    left: x * 100 + "%",
                    top: y * 100 + "%",
                    width: (r - x) * 100 + "%",
                    height: (b - y) * 100 + "%",
                  }}
                >
                  <span>{i + 1}</span>
                </div>
              ))}
          </div>
          {shown.length ? (
            <>
              <button className="outline" onClick={() => toggle(!visible)}>
                {visible ? "Hide boxes" : "Show boxes"}
              </button>
              {shown.map((b, i) => (
                <div key={i} className="count">
                  Candidate {i + 1}
                  <b>Box score {b.score.toFixed(3)}</b>
                </div>
              ))}
              <p>
                Boxes are independent model suggestions. They can be wrong or
                mark multiple views of one injury.
              </p>
            </>
          ) : (
            <p className="alert">
              No box reached the detector threshold. This cannot rule out a
              fracture.
            </p>
          )}
          {sample && (
            <div className="hint">
              <b>Dataset label</b> · {example[1]}
            </div>
          )}
          <details>
            <summary>How to read the outputs</summary>
            <p>
              The whole-image classifier uses a 0.37005 threshold. Scores
              between 0.20 and 0.80 are withheld as uncertain. The separate
              detector displays candidates scoring at least 0.25 after
              suppression above 0.70 IoU. Neither model checks anatomy. Results
              are temporary and stay out of the verified record.
            </p>
          </details>
        </section>
      )}
    </div>
  );
}
