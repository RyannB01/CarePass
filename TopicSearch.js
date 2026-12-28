import { useState, useEffect } from "react";

export default function TopicSearch({ api, pid, send, busy, query }) {
  const [result, setResult] = useState(null);
  const term = query.trim();
  useEffect(() => {
    setResult(null);
    if (busy || term.length < 2 || term.length > 100) return;
    let active = true;
    const timer = setTimeout(async () => {
      try {
        const data = await api(pid + "/topics", { q: term });
        if (active) setResult({ pid, term, items: data.items });
      } catch {
        // Typeahead is optional. Submission handles session errors.
      }
    }, 220);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [term, pid, api, busy]);
  if (busy || result?.term !== term || result.pid !== pid || !result.items.length) return null;
  return (
    <div className="topicList" aria-label="Suggested explanations">
      <small>Quick explanations</small>
      {result.items.map(item => (
        <button type="button" className="topicHit" key={item.key}
          onClick={() => send("What is " + item.name + "?", item.key)}>
          {item.name}
        </button>
      ))}
    </div>
  );
}

export function Reference({ item, send, busy }) {
  const first = item.text.match(/^.{60,260}?[.!?](?=\s)/)?.[0];
  const compact = first && item.text.length > 360 && item.section === "overview";
  return (
    <div className="hint reference">
      <small>GENERAL INFORMATION</small>
      <h4>{item.name}{item.section !== "overview" && " - " + item.section}</h4>
      {item.missing && (
        <p>
          I don't have a separate section on {item.missing}. Here's the overview.
        </p>
      )}
      <p>{compact ? first : item.text}</p>
      {compact && <details><summary>Read more</summary><p>{item.text.slice(first.length).trim()}</p></details>}
      <a href={item.url} target="_blank" rel="noreferrer">
        Read on {item.publisher} ↗
      </a>
      {item.sections.length > 1 && (
        <div className="refSections">
          {item.sections.map((s) => (
            <button
              key={s}
              aria-pressed={s === item.section}
              disabled={busy || s === item.section}
              onClick={() => send(item.name + " · " + s, item.key, s)}
            >
              {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
