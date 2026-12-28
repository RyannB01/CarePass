import { useState } from "react";
import { Download, ZoomIn, ZoomOut } from "lucide-react";

export function UploadTime({ r, label = "Uploaded" }) {
  if (!r.uploaded_at)
    return (
      <small>
        {r.source === "Lake Clinic (sample)"
          ? "Built-in sample · no upload"
          : "Upload time unavailable"}
      </small>
    );
  const iso = r.uploaded_at.replace(" ", "T") + "Z";
  return (
    <small>
      {label}{" "}
      <time dateTime={iso}>
        {new Date(iso).toLocaleString("en-IN", {
          weekday: "short",
          day: "numeric",
          month: "short",
          year: "numeric",
          hour: "numeric",
          minute: "2-digit",
          hour12: true,
          timeZone: "Asia/Kolkata",
        })}{" "}
        IST
      </time>
    </small>
  );
}
export function Viewer({ src, title, download, children }) {
  const [zoom, set] = useState(false);
  const [failed, fail] = useState(false);
  return (
    <div className="viewer">
      <div className="tools">
        {children}
        {!failed && (
          <button className="plain" onClick={() => set(!zoom)}>
            {zoom ? <ZoomOut /> : <ZoomIn />}
            {zoom ? "Fit" : "Zoom"}
          </button>
        )}
        <a download href={download}>
          <Download size={16} />
          Download original
        </a>
      </div>
      {failed ? (
        <p>Preview unavailable. You can still download the original.</p>
      ) : (
        <div
          className={zoom ? "paper enlarged" : "paper"}
          tabIndex={0}
          aria-label={title}
        >
          <img
            loading="lazy"
            src={src}
            alt={title}
            onError={() => fail(true)}
            style={{
              width: zoom ? "190%" : "100%",
              maxWidth: "none",
              display: "block",
            }}
          />
        </div>
      )}
    </div>
  );
}
export default function ReportViewer({ r, base }) {
  const [page, go] = useState(1);
  const count = r.pages?.length || r.page_count || 1;
  return (
    <>
      <UploadTime r={r} />
      <Viewer
        key={page}
        src={"/api/" + base + "preview/" + r.id + "/" + page}
        download={"/api/" + base + "file/" + r.id}
        title={r.title + " · page " + page}
      >
        {count > 1 ? (
          <select
            value={page}
            aria-label="Report page"
            onChange={(e) => go(+e.target.value)}
          >
            {Array.from({ length: count }).map((_, i) => (
              <option key={i} value={i + 1}>
                Page {i + 1} of {count}
              </option>
            ))}
          </select>
        ) : (
          <small>
            {r.mime === "application/pdf" ? "PDF · 1 page" : "Report image"}
          </small>
        )}
      </Viewer>
    </>
  );
}

const examples = [
  [
    "Routine haematology",
    "hematology.jpg",
    "Freshman404",
    "Hematology-blood_test.jpg",
  ],
  [
    "Complete blood count",
    "cbc.jpg",
    "Dr Graham Beards",
    "Example_of_a_Complete_Blood_Count.jpg",
  ],
];
export function Examples() {
  const [index, choose] = useState(0);
  const [title, file, author, source] = examples[index];
  const path = "/examples/" + file;
  return (
    <section className="examples">
      <h3>Public blood reports</h3>
      <small>
        Teaching examples only · excluded from the selected patient’s record, AI
        summary and trends.
      </small>
      <Viewer key={file} src={path} title={title} download={path}>
        <select
          aria-label="Public blood report"
          value={index}
          onChange={(e) => choose(+e.target.value)}
        >
          {examples.map(([name], i) => (
            <option key={name} value={i}>
              {name}
            </option>
          ))}
        </select>
      </Viewer>
      <small>
        {author} ·{" "}
        <a
          target="_blank"
          rel="noreferrer"
          href={"https://commons.wikimedia.org/wiki/File:" + source}
        >
          Wikimedia Commons
        </a>{" "}
        ·{" "}
        <a
          href="https://creativecommons.org/licenses/by-sa/4.0/"
          target="_blank"
          rel="noreferrer"
        >
          CC BY-SA 4.0
        </a>{" "}
        · Original image
      </small>
    </section>
  );
}
