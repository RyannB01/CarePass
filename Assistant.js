import TopicSearch, { Reference } from "./TopicSearch";
import { useState, useRef, useEffect } from "react";
import { MessageCircle, ArrowRight } from "lucide-react";

export default function Assistant({ api, pid, show, openImage, clinic }) {
  const [query, setQuery] = useState(""),
    [turns, save] = useState([]),
    [busy, wait] = useState(false),
    [error, warn] = useState("");
  const log = useRef();
  useEffect(() => {
    const box = log.current;
    const latest = box?.lastElementChild;
    if (latest) box.scrollTop += latest.getBoundingClientRect().top - box.getBoundingClientRect().top;
  }, [turns, busy]);
  async function send(question, refkey = "", section = "overview") {
    const q = question.trim();
    if (!q || busy) return;
    wait(true);
    warn("");
    try {
      const data = await api(pid + (clinic ? "/ask" : "/Family/ask"), {
        q,
        previous: turns.at(-1)?.topic || "",
        refkey,
        section,
      });
      save((t) => [...t.slice(-7), { q, ...data }]);
      setQuery("");
    } catch (e) {
      warn(e.message);
      save([]);
    } finally {
      wait(false);
    }
  }
  function jump(tab, id) {
    show(tab);
    requestAnimationFrame(() =>
      requestAnimationFrame(() => {
        const el = document.getElementById(id);
        if (el?.closest("details")) el.closest("details").open = true;
        el?.scrollIntoView({ block: "center" });
        el?.animate(
          [{ background: "#bdeee2" }, { background: "transparent" }],
          { duration: 1800 },
        );
      }),
    );
  }
  return (
    <section className="card assistant">
      <h3>
        <MessageCircle />
        Ask CarePass
      </h3>
      <small>Ask about this profile or get a medical term explained.</small>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send(e.target.q.value);
        }}
      >
        <input
          aria-label="Question"
          name="q"
          placeholder="Ask about this profile…"
          maxLength={300}
          disabled={busy}
          required
        />
        <button disabled={busy}>
          Ask CarePass
          <ArrowRight />
        </button>
      </form>
      <TopicSearch
        query={query}
        api={api}
        pid={clinic ? pid : pid + "/Family"}
        send={send}
        busy={busy}
      />
      {!turns.length && !query.trim() && (
        <div className="suggestions">
          {[
            ...(clinic ? ["Emergency summary"] : []),
            "What changed since the last visit?",
            "What is PMLE?",
            "Show allergies",
            "When was the appendectomy?",
            "Show haemoglobin",
            "Find chest X-rays",
          ].map((q) => (
            <button
              key={q}
              disabled={busy}
              className="chip"
              onClick={() => send(q)}
            >
              {q}
            </button>
          ))}
        </div>
      )}
      <div className="turns" ref={log} aria-live="polite">
        {turns.map((a, i) => (
          <div className="turn" key={i}>
            <div className="question">{a.q}</div>
            {a.correction && <p>I read that as <strong>{a.correction}</strong>.</p>}
            {a.choices && <p>{a.message}</p>}
            {a.choices?.map(item => (
              <button key={item.key} className="topicHit" disabled={busy}
                onClick={() => send(item.name, item.key, a.section)}>
                {item.name}
              </button>
            ))}
            {a.reference && (
              <Reference item={a.reference} send={send} busy={busy} />
            )}
            {a.reference && <h4>In this profile</h4>}
            {!a.choices && a.message && <p className={a.conflict ? "amber" : ""}>{a.message}</p>}
            {a.conflict && a.topic !== "allergy" && (
              <p className="amber">
                Conflicting allergy entries require review.
              </p>
            )}
            {a.labs.map((v, j) => (
              <button
                key={j}
                className="citation"
                onClick={() => jump("Labs", "lab" + v.id)}
              >
                {v.name} · {v.value} {v.unit} · {v.flag}
                <small>
                  #{v.id} · {v.lab} · {v.day} · p. {v.page}
                </small>
              </button>
            ))}
            {a.matches.map((r) => (
              <button
                className="citation"
                key={r.id}
                onClick={() => jump("Records", "r" + r.id)}
              >
                {r.title}
                <small>
                  #{r.id} · {r.source} · {r.day} ·{" "}
                  {r.verified ? "Verified" : "Pending review"}
                </small>
              </button>
            ))}
            {a.quotes.map((x, j) => (
              <button
                key={j}
                className="citation"
                onClick={() => jump("Records", "r" + x.id)}
              >
                “{x.text}”
                <small>
                  PDF #{x.id} · {x.source} · {x.day} · p. {x.page}
                </small>
              </button>
            ))}
            {a.engine.includes("Qwen") && (
              <details>
                <summary>How I found this answer</summary>
                <p>
                  Rules search this chart. Qwen 2.5 3B selects one of up to eight
                  matching excerpts or declines. Templates display the result.
                  Separate checks flag allergy conflicts and missing details.
                </p>
              </details>
            )}
            {clinic && a.action === "Imaging" && (
              <button onClick={() => openImage(a)}>
                {a.compare ? "Open comparison" : "Open scan #" + a.scan.id}
                <ArrowRight />
              </button>
            )}
            {clinic && a.action === "Emergency" && (
              <button
                onClick={() => {
                  show("Emergency");
                  document.querySelector("article nav")?.scrollIntoView();
                }}
              >
                Open emergency summary
                <ArrowRight />
              </button>
            )}
            {clinic && a.action === "Evidence" && (
              <button
                onClick={() => {
                  show("Evidence");
                  document.querySelector("article nav")?.scrollIntoView();
                }}
              >
                Open combined evidence
                <ArrowRight />
              </button>
            )}
            {a.action === "Labs" && (
              <button onClick={() => show("Labs")}>
                Open lab trends
                <ArrowRight />
              </button>
            )}
          </div>
        ))}
        {busy && <p>Checking sources…</p>}
      </div>
      {error && <p role="alert">{error}</p>}
      {turns.length > 0 && (
        <button className="plain" disabled={busy} onClick={() => save([])}>
          Clear conversation
        </button>
      )}
    </section>
  );
}
