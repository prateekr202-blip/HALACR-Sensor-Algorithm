import { useEffect, useState } from "react";

const COLORS = { Direct: "#8a8f8c", LEACH: "#c2571a", HELACR: "#146c4b", "HELACR-noLink": "#3b63b8" };
const METRICS = [["FND", "First node dies (round)"], ["HND", "Half the nodes dead (round)"],
  ["LND", "Last node dies (round)"], ["PDR", "Delivery ratio"], ["delivered", "Readings delivered"]];

const CSS = `
body{margin:0;background:#edf0e8;color:#17251e;font-family:system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:24px}
h1{margin:0 0 4px;font:700 30px Georgia,serif} h2{font:700 18px Georgia,serif;margin:0 0 10px}
section{background:#fff;border-radius:6px;padding:16px;margin-top:16px}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:16px}
svg{width:100%;height:auto} input[type=range]{width:100%}
button{background:#17251e;color:#fff;border:0;border-radius:4px;padding:8px 16px;cursor:pointer}
.bar{display:grid;grid-template-columns:110px 1fr 60px;gap:8px;align-items:center;font-size:13px}
.bar i{display:block;height:12px}
`;

const energyColor = (f) => `hsl(${Math.round(120 * f)} 65% 40%)`;

function Network({ data }) {
  const [k, setK] = useState(0);
  const [play, setPlay] = useState(false);
  const [sel, setSel] = useState(null);
  const snaps = data.snapshots, s = snaps[k], bs = data.config.n, pos = data.nodes;

  useEffect(() => {
    if (!play) return;
    const t = setInterval(() => setK((v) => {
      if (v >= snaps.length - 1) { setPlay(false); return v; }
      return v + 1;
    }), 500);
    return () => clearInterval(t);
  }, [play, snaps.length]);

  const xy = (i) => [pos[i][0], 125 - pos[i][1]];
  const live = (i) => i === bs || s.e[i] > 0;
  const line = (a, b, key, props) => {
    const [x1, y1] = xy(a), [x2, y2] = xy(b);
    return <line key={key} x1={x1} y1={y1} x2={x2} y2={y2} {...props} />;
  };
  const alive = s.e.filter((e) => e > 0).length;

  return (
    <section>
      <h2>HELACR network at round {s.round}</h2>
      <button onClick={() => { if (k >= snaps.length - 1) setK(0); setPlay(!play); }}>{play ? "Pause" : "Play"}</button>
      <input type="range" aria-label="Round" min="0" max={snaps.length - 1} value={k}
        onChange={(e) => { setPlay(false); setK(+e.target.value); }} />
      <p>{alive} of {bs} nodes alive. Total energy left: {s.e.reduce((a, b) => a + b, 0).toFixed(2)} J</p>
      <div className="two">
        <svg viewBox="-5 -6 110 136" role="img" aria-label="Sensor field map">
          {Object.entries(s.members).map(([i, h]) => live(+i) && live(h) &&
            line(+i, h, "m" + i, { stroke: "#b7c2b9", strokeWidth: 0.3 }))}
          {Object.entries(s.routes).map(([i, path]) => live(+i) && path.slice(1).map((b, j) =>
            live(path[j]) && live(b) && line(path[j], b, i + "-" + j, { stroke: "#3b63b8", strokeWidth: 0.7 })))}
          {s.e.map((e, i) => {
            const [x, y] = xy(i), head = s.heads.includes(i) && e > 0;
            return <circle key={i} cx={x} cy={y} r={head ? 2.4 : 1.5} onClick={() => setSel(i)}
              fill={e > 0 ? energyColor(e / data.config.e0) : "#c9ccc8"}
              stroke={sel === i ? "#d100a0" : head ? "#000" : "none"} strokeWidth="0.6" style={{ cursor: "pointer" }} />;
          })}
          <rect x={xy(bs)[0] - 3} y={xy(bs)[1] - 3} width="6" height="6" fill="#17251e" />
          <text x={xy(bs)[0] + 5} y={xy(bs)[1] + 1.5} fontSize="4">Base Station</text>
        </svg>
        <div>
          <p>Green means full energy, red means nearly empty, grey means dead.</p>
          <p>Large outlined circles are Cluster Heads. Blue lines are routes to the Base Station; thin lines join members to their head.</p>
          {sel === null ? <p><b>Click a node to inspect it.</b></p> : (
            <p><b>Node {sel}</b><br />Energy: {s.e[sel]} J<br />
              Role: {s.e[sel] <= 0 ? "dead" : s.heads.includes(sel) ? "Cluster Head" : "member"}<br />
              {s.members[sel] !== undefined && <>Cluster Head: {s.members[sel]}<br /></>}
              {s.routes[sel] && <>Route: {s.routes[sel].map((v) => (v === bs ? "BS" : v)).join(" → ")}</>}
            </p>)}
        </div>
      </div>
    </section>
  );
}

function LineChart({ data, field, title }) {
  const names = Object.keys(data.series);
  const all = names.flatMap((n) => data.series[n]);
  const maxR = Math.max(1, ...all.map((p) => p.round)), maxV = Math.max(...all.map((p) => p[field]));
  return (
    <section>
      <h2>{title}</h2>
      <svg viewBox="0 0 400 220" role="img" aria-label={title}>
        <path d="M40 10V190H390" fill="none" stroke="#999" />
        {names.map((n) => <polyline key={n} fill="none" stroke={COLORS[n]} strokeWidth="2"
          points={data.series[n].map((p) => `${40 + (350 * p.round) / maxR},${190 - (180 * p[field]) / maxV}`).join(" ")} />)}
        <text x="36" y="16" fontSize="11" textAnchor="end">{Math.round(maxV)}</text>
        <text x="36" y="192" fontSize="11" textAnchor="end">0</text>
        <text x="390" y="206" fontSize="11" textAnchor="end">round {maxR}</text>
      </svg>
      {names.map((n) => <span key={n} style={{ color: COLORS[n], marginRight: 12 }}><b>{n}</b></span>)}
    </section>
  );
}

export default function App() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/results.json")
      .then((r) => r.json())
      .then(setData)
      .catch(() => setError("Could not load results.json. Copy it into the public folder and reload."));
  }, []);

  if (!data) return <main><style>{CSS}</style><p>{error || "Loading results…"}</p></main>;
  const names = Object.keys(data.summary);

  return (
    <main>
      <style>{CSS}</style>
      <h1>HELACR: energy and link-aware routing</h1>
      <p>Simulated results for {data.config.n} nodes, {data.config.e0} J each. Link quality is modelled, not measured.</p>
      <Network data={data} />
      <div className="two">
        <LineChart data={data} field="alive" title="Nodes alive (one layout)" />
        <LineChart data={data} field="energy" title="Total energy left in J (one layout)" />
      </div>
      <div className="two">
        {METRICS.map(([key, label]) => {
          const max = Math.max(...names.map((n) => data.summary[n][key].mean));
          return (
            <section key={key}>
              <h2>{label}</h2>
              {names.map((n) => {
                const { mean, sd } = data.summary[n][key];
                return (
                  <div className="bar" key={n} title={`standard deviation ${sd}`}>
                    <span>{n}</span>
                    <span><i style={{ width: `${(100 * mean) / max}%`, background: COLORS[n] }} /></span>
                    <span>{key === "PDR" ? (100 * mean).toFixed(1) + "%" : Math.round(mean)}</span>
                  </div>
                );
              })}
            </section>
          );
        })}
      </div>
      <p>Bar charts average {data.config.seeds} random layouts. The map and line charts show the first layout only.</p>
    </main>
  );
}
