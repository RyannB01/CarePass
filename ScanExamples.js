import { useState } from "react";
import { Viewer, UploadTime } from "./ReportViewer";
import scores from "./scanScores.json";

const commons = "https://commons.wikimedia.org/wiki/File:";
const zero = ["CC0", "https://creativecommons.org/publicdomain/zero/1.0/"];
const scans = [
  {
    kind: "Chest X-ray",
    name: "Frontal chest · PA",
    file: "chest.png",
    date: "2010-03-08 21:16:00",
    source: commons + "Chest_Xray_PA_3-8-2010.png",
    credit: "Stillwaterising",
    license: zero,
    model: "DenseNet-121 + NIH heads · saved research scores",
    decision: "Requested a radiologist’s read before recording any findings.",
  },
  {
    kind: "Bone X-ray",
    name: "Hand · FracAtlas IMG0002300",
    file: "fractured_clear.jpg",
    date: "2026-11-28 00:18:11",
    source:
      "https://huggingface.co/spaces/MHkhan50/fracture-xray-check/tree/main/samples",
    credit: "Abedeen et al. · FracAtlas",
    license: ["CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"],
    model: "ConvNeXt-Tiny and YOLO11s · saved research scores",
    decision:
      "Flagged the study for review of the marked regions against the original film.",
  },
  {
    kind: "CT",
    name: "Brain · axial slice 12",
    file: "brainCT.png",
    date: "2019-04-10 04:51:00",
    source: commons + "CT_of_a_normal_brain,_axial_12.png",
    credit: "Mikael Häggström, MD",
    license: zero,
    overview:
      "The source describes this axial view as part of a normal brain CT. The inset shows the level of this slice.",
    decision: "Requested the complete series before signing off on the study.",
  },
  {
    kind: "MRI",
    name: "Brain · cortical surface",
    file: "brainMRI.jpg",
    date: "2017-11-20 17:40:00",
    source: commons + "MRI_brain_surface_normal.jpg",
    credit: "Ptrump16",
    license: [
      "CC BY-SA 4.0",
      "https://creativecommons.org/licenses/by-sa/4.0/",
    ],
    overview:
      "The published MRI shows the surface of the brain. The contributor describes this view as normal.",
    decision:
      "Recorded the reference view and deferred assessment until all sequences were available.",
  },
  {
    kind: "Ultrasound",
    name: "Gallbladder",
    file: "gallstones.png",
    date: "2011-03-18 10:21:00",
    source: commons + "Gallstones.PNG",
    credit: "James Heilman, MD",
    license: [
      "CC BY-SA 3.0",
      "https://creativecommons.org/licenses/by-sa/3.0/",
    ],
    overview:
      "The source reports a 1.9 cm stone at the gallbladder neck and wall thickening of 4 mm. The arrow marks the stone.",
    decision:
      "Forwarded the reported measurements and image for clinician review.",
  },
];
export default function ScanExamples({ filter, tools }) {
  const [choice, choose] = useState("Chest X-ray");
  const s = scans.find(
    (item) => item.kind === (filter === "All" ? choice : filter),
  );
  const path = "/examples/" + s.file;
  return (
    <section className="examples study">
      <h3>Public teaching scan</h3>
      <small>Separate from this patient’s chart and summary</small>
      <Viewer
        key={path}
        src={path}
        title={s.kind + " · " + s.name}
        download={path}
      >
        {filter === "All" ? (
          <select
            aria-label="Teaching scan"
            value={choice}
            onChange={(e) => choose(e.target.value)}
          >
            {scans.map((v) => (
              <option key={v.kind}>{v.kind}</option>
            ))}
          </select>
        ) : (
          <b>{s.kind}</b>
        )}
      </Viewer>
      <h4>{s.name}</h4>
      <UploadTime r={{ uploaded_at: s.date }} label="Source upload" />
      <div className="reviews">
        <div>
          <b>AI overview</b>
          <small>
            {s.model ||
              "Published description · AI summary only, no image model"}
          </small>
          {s.overview ||
            (s.kind === "Chest X-ray" ? (
              Object.entries(scores.chest).map(([name, score]) => (
                <div className="scoreline" key={name}>
                  <span>{name}</span>
                  {score.toFixed(3)}
                </div>
              ))
            ) : (
              <>
                Fracture score {scores.bone.score.toFixed(3)} ·{" "}
                {scores.bone.boxes} candidate regions. Regions may overlap.
              </>
            ))}
          {s.model && (
            <>
              <small>Model scores from 0 to 1. These are not diagnoses.</small>
              <button className="outline" onClick={() => tools(s.kind)}>
                Open X-ray tools
              </button>
            </>
          )}
        </div>
        <div>
          <b>Doctor decision</b>
          <small>Simulated classroom example</small>
          {s.decision}
        </div>
      </div>
      <small>
        <a href={s.source} target="_blank" rel="noreferrer">
          {s.credit}
        </a>{" "}
        ·{" "}
        <a href={s.license[1]} target="_blank" rel="noreferrer">
          {s.license[0]}
        </a>{" "}
        · Original image
      </small>
    </section>
  );
}
