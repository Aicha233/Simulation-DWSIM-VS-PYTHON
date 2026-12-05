const { useState, useEffect, useRef } = React;

Chart.defaults.color = "#8fa5ba";
Chart.defaults.font.family = "Inter, system-ui, sans-serif";
Chart.defaults.borderColor = "rgba(255,255,255,0.08)";

const DEFAULTS = {
  m_nh3: 1000, T_evap: 20, T_cond: 10, eta_t: 1.0, eta_p: 0.75,
  mode: "design",
  Ts_in: 25, Ts_out: 23.4342, ms: 180771,
  Td_in: 5, Td_out: 7.04328, md: 35356.4,
  dTmin: 0,
};

const fmt = (v, d = 3) =>
  v == null ? "–" : Number(v).toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d });

/* ------------------------------------------------------------------ */
/* Composants génériques                                               */
/* ------------------------------------------------------------------ */
function NumField({ label, unit, value, onChange, step = 1 }) {
  const [txt, setTxt] = useState(String(value));
  useEffect(() => {
    if (parseFloat(txt) !== value) setTxt(String(value));
  }, [value]);
  return (
    <div className="field">
      <label>{label}<span className="unit">{unit}</span></label>
      <input
        type="number" step={step} value={txt}
        onChange={(e) => {
          setTxt(e.target.value);
          const v = parseFloat(e.target.value);
          if (!isNaN(v)) onChange(v);
        }}
      />
    </div>
  );
}

function Slider({ label, value, onChange, min, max, step }) {
  return (
    <div className="slider">
      <div className="row"><span>{label}</span><span>{(value * 100).toFixed(0)} %</span></div>
      <input type="range" min={min} max={max} step={step} value={value}
             onChange={(e) => onChange(parseFloat(e.target.value))} />
    </div>
  );
}

function ChartBox({ type, data, options, plugins, height = 340 }) {
  const ref = useRef(null);
  const chart = useRef(null);
  useEffect(() => {
    if (chart.current) chart.current.destroy();
    chart.current = new Chart(ref.current, {
      type, data, plugins: plugins || [],
      options: { responsive: true, maintainAspectRatio: false, ...options },
    });
    return () => chart.current && chart.current.destroy();
  }, [JSON.stringify(data), JSON.stringify(options)]);
  return <div style={{ height }}><canvas ref={ref} /></div>;
}

const pointLabels = {
  id: "pointLabels",
  afterDatasetsDraw(chart) {
    const ctx = chart.ctx;
    chart.data.datasets.forEach((ds, i) => {
      if (!ds.labelPoints) return;
      chart.getDatasetMeta(i).data.forEach((pt, j) => {
        const l = ds.data[j] && ds.data[j].label;
        if (l && l !== "b" && j < 5) {
          ctx.save();
          ctx.fillStyle = "#e6eef7";
          ctx.font = "600 13px Inter, sans-serif";
          ctx.fillText(l, pt.x + 9, pt.y - 9);
          ctx.restore();
        }
      });
    });
  },
};

const axis = (title, extra = {}) => ({ title: { display: true, text: title }, ...extra });

/* ------------------------------------------------------------------ */
/* Schéma du procédé                                                   */
/* ------------------------------------------------------------------ */
function Tag({ x, y, s }) {
  return (
    <g>
      <rect className="tag" x={x - 78} y={y - 27} width="156" height="54" rx="10" />
      <text x={x} y={y - 9} textAnchor="middle" style={{ fontWeight: 600 }}>Stream {s.name}</text>
      <text x={x} y={y + 6} textAnchor="middle" className="mono">{fmt(s.T, 2)} °C · {fmt(s.P, 2)} atm</text>
      <text x={x} y={y + 20} textAnchor="middle" className="muted">VF = {fmt(s.VF, 4)}</text>
    </g>
  );
}

function Process({ d }) {
  const S = Object.fromEntries(d.streams.map((s) => [s.name, s]));
  const [sin, sout, din, dout] = d.water;
  return (
    <svg className="pfd" viewBox="90 0 720 320" width="100%">
      <defs>
        <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
          <path d="M0,0 L10,5 L0,10 z" fill="#2dd4bf" />
        </marker>
        <marker id="arrh" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M0,0 L10,5 L0,10 z" fill="#fb7185" />
        </marker>
        <marker id="arrc" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M0,0 L10,5 L0,10 z" fill="#60a5fa" />
        </marker>
      </defs>

      {/* tuyauteries */}
      <path className="pipe" d="M290,70 H610" markerEnd="url(#arr)" />
      <path className="pipe" d="M690,100 V200" markerEnd="url(#arr)" />
      <path className="pipe" d="M610,230 H290" markerEnd="url(#arr)" />
      <path className="pipe" d="M210,200 V100" markerEnd="url(#arr)" />

      {/* équipements */}
      <rect className="box" x="130" y="40" width="160" height="60" rx="12" />
      <text x="210" y="66" textAnchor="middle" style={{ fontWeight: 600 }}>X-1 · Turbine</text>
      <text x="210" y="84" textAnchor="middle" className="muted">η = {fmt(d.params.eta_t * 100, 0)} %</text>

      <rect className="box cold" x="610" y="40" width="160" height="60" rx="12" />
      <text x="690" y="66" textAnchor="middle" style={{ fontWeight: 600 }}>HX-3 · Condenseur</text>
      <text x="690" y="84" textAnchor="middle" className="muted">Q = {fmt(d.kpi.Qcond, 1)} kW</text>

      <rect className="box" x="610" y="200" width="160" height="60" rx="12" />
      <text x="690" y="226" textAnchor="middle" style={{ fontWeight: 600 }}>PUMP-1 · Pompe</text>
      <text x="690" y="244" textAnchor="middle" className="muted">η = {fmt(d.params.eta_p * 100, 0)} %</text>

      <rect className="box hot" x="130" y="200" width="160" height="60" rx="12" />
      <text x="210" y="226" textAnchor="middle" style={{ fontWeight: 600 }}>HX-2 · Évaporateur</text>
      <text x="210" y="244" textAnchor="middle" className="muted">Q = {fmt(d.kpi.Qevap, 1)} kW</text>

      {/* courants */}
      <Tag x={450} y={70} s={S["2"]} />
      <Tag x={690} y={150} s={S["3"]} />
      <Tag x={450} y={230} s={S["4"]} />
      <Tag x={210} y={150} s={S["1"]} />

      {/* travaux */}
      <path className="work" d="M210,40 V26" markerEnd="url(#arr)" style={{ stroke: "#fbbf24" }} />
      <text x="210" y="16" textAnchor="middle" style={{ fill: "#fbbf24", fontWeight: 600 }}>⚡ {fmt(d.kpi.Wt, 2)} kW</text>
      <text x="690" y="300" textAnchor="middle" style={{ fill: "#fbbf24", fontWeight: 600 }}>⚡ {fmt(d.kpi.Wp, 2)} kW</text>

      {/* eau */}
      <path className="water-cold" d="M690,26 V40" markerEnd="url(#arrc)" />
      <text x="690" y="14" textAnchor="middle" className="muted">
        Eau profonde {fmt(din.T, 2)} → {fmt(dout.T, 2)} °C · {fmt(din.m, 0)} g/s
      </text>
      <path className="water-hot" d="M210,262 V280" markerEnd="url(#arrh)" />
      <text x="210" y="298" textAnchor="middle" className="muted">
        Eau de surface {fmt(sin.T, 2)} → {fmt(sout.T, 2)} °C
      </text>
      <text x="210" y="312" textAnchor="middle" className="muted">{fmt(sin.m, 0)} g/s</text>
    </svg>
  );
}

/* ------------------------------------------------------------------ */
/* Onglets                                                             */
/* ------------------------------------------------------------------ */
function Kpis({ k }) {
  const items = [
    ["Travail turbine", fmt(k.Wt, 2), "kW", `${fmt(k.Wt_kcal, 0)} kcal/h`],
    ["Travail pompe", fmt(k.Wp, 3), "kW", `${fmt(k.Wp_kcal, 1)} kcal/h`],
    ["Travail net", fmt(k.Wnet, 2), "kW", `Bilan : ${k.balance != null ? k.balance.toExponential(1) : "–"} kW`],
    ["Rendement thermique", fmt(k.eta, 2), "%", `Q évap = ${fmt(k.Qevap, 0)} kW`],
  ];
  return (
    <div className="kpis">
      {items.map(([l, v, u, s]) => (
        <div className="card kpi" key={l}>
          <div className="label">{l}</div>
          <div className="value">{v}<small>{u}</small></div>
          <div className="sub">{s}</div>
        </div>
      ))}
    </div>
  );
}

function Overview({ d }) {
  const a = d.approach;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="card">
        <h3>Schéma du procédé (valeurs en direct)</h3>
        <Process d={d} />
      </div>
      <div className="card">
        <h3>Approches de température</h3>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Échangeur</th><th>Extrémité chaude (K)</th><th>Extrémité froide (K)</th><th>Pincement (K)</th></tr></thead>
            <tbody>
              <tr><td>HX-2 (évaporateur)</td><td>{fmt(a.hx2_hot, 2)}</td><td>{fmt(a.hx2_cold, 2)}</td><td>{fmt(a.hx2_pinch, 2)}</td></tr>
              <tr><td>HX-3 (condenseur)</td><td>{fmt(a.hx3_hot, 3)}</td><td>{fmt(a.hx3_cold, 3)}</td><td>–</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function Results({ d }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="card">
        <h3>Courants d'ammoniac</h3>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Courant</th><th>T (°C)</th><th>P (atm)</th><th>Débit (g/s)</th><th>VF</th><th>H (kJ/kg)</th><th>S (kJ/kg/K)</th></tr></thead>
            <tbody>
              {d.streams.map((s) => (
                <tr key={s.name}>
                  <td>{s.name}</td><td>{fmt(s.T, 5)}</td><td>{fmt(s.P, 5)}</td><td>{fmt(s.m, 1)}</td>
                  <td>{fmt(s.VF, 4)}</td><td>{fmt(s.H, 2)}</td><td>{fmt(s.S, 4)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="grid2">
        <div className="card">
          <h3>Courants d'eau</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Courant</th><th>T (°C)</th><th>Débit (g/s)</th></tr></thead>
              <tbody>
                {d.water.map((w) => (
                  <tr key={w.name}><td>{w.name}</td><td>{fmt(w.T, 5)}</td><td>{fmt(w.m, 1)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="card">
          <h3>Puissances</h3>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Équipement</th><th>kW</th><th>kcal/h</th></tr></thead>
              <tbody>
                {d.duties.map((q) => (
                  <tr key={q.name}><td>{q.name}</td><td>{fmt(q.kW, 3)}</td><td>{fmt(q.kcalh, 2)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

function pillClass(r) {
  if (r.pct != null) {
    const a = Math.abs(r.pct);
    return a < 0.5 ? "ok" : a < 5 ? "warn" : "bad";
  }
  const a = Math.abs(r.diff ?? 0);
  return a < 0.002 ? "ok" : a < 0.02 ? "warn" : "bad";
}

function downloadCSV(rows) {
  const head = ["Grandeur", "Unité", "DWSIM", "Python", "Écart", "Écart (%)"];
  const lines = rows.map((r) => [r.label, r.unit, r.dwsim, r.python, r.diff, r.pct ?? ""].join(";"));
  const blob = new Blob(["\ufeff" + [head.join(";"), ...lines].join("\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "comparaison_dwsim_python.csv";
  a.click();
  URL.revokeObjectURL(a.href);
}

function Compare({ d }) {
  const rows = d.comparison;
  const bars = rows.filter((r) => r.unit !== "-" && r.pct != null);
  const clamp = (v) => Math.max(-10, Math.min(10, v));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="card">
        <div className="row-between">
          <h3>Python (thermo) vs DWSIM</h3>
          <button className="btn" onClick={() => downloadCSV(rows)}>⬇ Exporter CSV</button>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Grandeur</th><th>Unité</th><th>DWSIM</th><th>Python</th><th>Écart</th><th>Écart %</th><th>Statut</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.label}>
                  <td>{r.label}</td><td>{r.unit}</td><td>{fmt(r.dwsim, 5)}</td><td>{fmt(r.python, 5)}</td>
                  <td>{r.diff > 0 ? "+" : ""}{fmt(r.diff, 5)}</td>
                  <td>{r.pct == null ? "–" : (r.pct > 0 ? "+" : "") + fmt(r.pct, 3)}</td>
                  <td><span className={`pill ${pillClass(r)}`}>{{ ok: "OK", warn: "Écart", bad: "Fort" }[pillClass(r)]}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="card">
        <h3>Écarts relatifs (%), tronqués à ±10 %</h3>
        <ChartBox
          type="bar" height={460}
          data={{
            labels: bars.map((r) => r.label),
            datasets: [{
              label: "Python − DWSIM (%)",
              data: bars.map((r) => clamp(r.pct)),
              backgroundColor: bars.map((r) => ({ ok: "#34d399", warn: "#fbbf24", bad: "#f87171" }[pillClass(r)])),
              borderRadius: 4,
            }],
          }}
          options={{
            indexAxis: "y",
            plugins: { legend: { display: false } },
            scales: { x: axis("Écart relatif (%)", { min: -10, max: 10 }) },
          }}
        />
      </div>
      <div className="alert info">
        Le débit d'eau profonde du document (35 356 g/s) suppose une eau à VF = 0,17 (artefact Peng-Robinson dans DWSIM).
        En mode « Vérification » avec ce débit, le modèle Python retrouve le comportement observé dans DWSIM :
        l'eau sort à la température du NH₃ et le NH₃ n'est pas totalement condensé.
      </div>
    </div>
  );
}

function Diagrams({ d }) {
  const g = d.diagrams;
  const dome = g.dome;
  const domeTs = [
    ...dome.T.map((t, i) => ({ x: dome.sL[i], y: t })),
    ...dome.T.map((t, i) => ({ x: dome.sV[i], y: t })).reverse(),
  ];
  const domePh = [
    ...dome.P.map((p, i) => ({ x: dome.hL[i], y: p })),
    ...dome.P.map((p, i) => ({ x: dome.hV[i], y: p })).reverse(),
  ];
  const domeStyle = { showLine: true, pointRadius: 0, borderColor: "rgba(255,255,255,0.45)", borderWidth: 1.5, label: "Saturation" };
  const cycleStyle = (c) => ({
    label: "Cycle", showLine: true, borderColor: c, backgroundColor: c, pointRadius: 5, borderWidth: 2.5,
    labelPoints: true,
  });
  const tip = {
    callbacks: {
      label: (c) => (c.raw.label ? `État ${c.raw.label} : (${c.raw.x.toFixed(3)} ; ${c.raw.y.toFixed(3)})` : ""),
    },
  };
  const hx = (h, title) => ({
    data: {
      datasets: [
        { label: "NH₃", data: h.nh3, showLine: true, borderColor: "#2dd4bf", backgroundColor: "#2dd4bf", pointRadius: 4 },
        { label: "Eau", data: h.water, showLine: true, borderColor: title.includes("HX-2") ? "#fb7185" : "#60a5fa",
          backgroundColor: title.includes("HX-2") ? "#fb7185" : "#60a5fa", pointRadius: 4 },
      ],
    },
    options: {
      plugins: { title: { display: true, text: title } },
      scales: { x: axis("Q cumulée (kW)"), y: axis("T (°C)") },
    },
  });
  const h2 = hx(g.hx2, "HX-2 – évaporateur");
  const h3 = hx(g.hx3, "HX-3 – condenseur");

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <div className="grid2">
        <div className="card">
          <h3>Diagramme T–s</h3>
          <ChartBox
            type="scatter" plugins={[pointLabels]} height={380}
            data={{ datasets: [{ ...domeStyle, data: domeTs }, { ...cycleStyle("#fb7185"), data: g.ts }] }}
            options={{ plugins: { legend: { display: false }, tooltip: tip },
                       scales: { x: axis("s (kJ/kg/K)"), y: axis("T (°C)") } }}
          />
        </div>
        <div className="card">
          <h3>Diagramme P–h</h3>
          <ChartBox
            type="scatter" plugins={[pointLabels]} height={380}
            data={{ datasets: [{ ...domeStyle, data: domePh }, { ...cycleStyle("#38bdf8"), data: g.ph }] }}
            options={{ plugins: { legend: { display: false }, tooltip: tip },
                       scales: { x: axis("h (kJ/kg)"), y: axis("P (atm)", { type: "logarithmic" }) } }}
          />
        </div>
      </div>
      <div className="grid2">
        <div className="card"><ChartBox type="scatter" height={300} data={h2.data} options={h2.options} /></div>
        <div className="card"><ChartBox type="scatter" height={300} data={h3.data} options={h3.options} /></div>
      </div>
    </div>
  );
}

const SENS_VARS = {
  T_evap: { label: "T évaporation (°C)", lo: (p) => p.T_cond + 2, hi: () => 30, step: 0.5 },
  T_cond: { label: "T condensation (°C)", lo: () => 2, hi: (p) => p.T_evap - 2, step: 0.5 },
  eta_t: { label: "Rendement turbine", lo: () => 0.5, hi: () => 1.0, step: 0.01 },
  eta_p: { label: "Rendement pompe", lo: () => 0.4, hi: () => 1.0, step: 0.01 },
};

function Sensitivity({ params }) {
  const [variable, setVariable] = useState("T_evap");
  const [range, setRange] = useState([SENS_VARS.T_evap.lo(params), SENS_VARS.T_evap.hi(params)]);
  const [rows, setRows] = useState([]);

  const changeVar = (v) => {
    setVariable(v);
    setRange([SENS_VARS[v].lo(params), SENS_VARS[v].hi(params)]);
  };

  useEffect(() => {
    const ctl = new AbortController();
    const t = setTimeout(() => {
      fetch("/api/sensitivity", {
        method: "POST", headers: { "Content-Type": "application/json" }, signal: ctl.signal,
        body: JSON.stringify({ params, variable, lo: range[0], hi: range[1], n: 15 }),
      }).then((r) => r.json()).then(setRows).catch(() => {});
    }, 300);
    return () => { clearTimeout(t); ctl.abort(); };
  }, [params, variable, range[0], range[1]]);

  return (
    <div className="card">
      <div className="row-between">
        <h3>Analyse de sensibilité</h3>
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <select value={variable} onChange={(e) => changeVar(e.target.value)}>
            {Object.entries(SENS_VARS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
          <div className="field" style={{ margin: 0, gridTemplateColumns: "auto 90px" }}>
            <span className="unit">min</span>
            <input type="number" step={SENS_VARS[variable].step} value={range[0]}
                   onChange={(e) => setRange([parseFloat(e.target.value) || 0, range[1]])} />
          </div>
          <div className="field" style={{ margin: 0, gridTemplateColumns: "auto 90px" }}>
            <span className="unit">max</span>
            <input type="number" step={SENS_VARS[variable].step} value={range[1]}
                   onChange={(e) => setRange([range[0], parseFloat(e.target.value) || 0])} />
          </div>
        </div>
      </div>
      <ChartBox
        type="line" height={380}
        data={{
          labels: rows.map((r) => fmt(r.x, variable.startsWith("eta") ? 2 : 1)),
          datasets: [
            { label: "Travail net (kW)", data: rows.map((r) => r.Wnet), borderColor: "#34d399", backgroundColor: "#34d399", yAxisID: "y", tension: 0.3 },
            { label: "Rendement (%)", data: rows.map((r) => r.eta), borderColor: "#a78bfa", backgroundColor: "#a78bfa", yAxisID: "y1", tension: 0.3, borderDash: [6, 4] },
          ],
        }}
        options={{
          scales: {
            x: axis(SENS_VARS[variable].label),
            y: axis("Travail net (kW)", { position: "left" }),
            y1: axis("Rendement (%)", { position: "right", grid: { drawOnChartArea: false } }),
          },
        }}
      />
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Application                                                         */
/* ------------------------------------------------------------------ */
function App() {
  const [p, setP] = useState(DEFAULTS);
  const [data, setData] = useState(null);
  const [status, setStatus] = useState("loading");
  const [error, setError] = useState(null);
  const [tab, setTab] = useState("overview");
  const set = (k) => (v) => setP((o) => ({ ...o, [k]: v }));

  useEffect(() => {
    const ctl = new AbortController();
    setStatus("loading");
    const t = setTimeout(async () => {
      try {
        const r = await fetch("/api/simulate", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify(p), signal: ctl.signal,
        });
        const j = await r.json();
        if (!r.ok) throw new Error(j.detail || "Erreur serveur");
        setData({ ...j, params: p });
        setError(null);
        setStatus("ok");
      } catch (e) {
        if (e.name === "AbortError") return;
        setError(e.message);
        setStatus("error");
      }
    }, 350);
    return () => { clearTimeout(t); ctl.abort(); };
  }, [p]);

  const design = p.mode === "design";
  const tabs = [
    ["overview", "Vue d'ensemble"], ["results", "Résultats"], ["compare", "Comparaison DWSIM"],
    ["diagrams", "Diagrammes"], ["sens", "Sensibilité"],
  ];

  return (
    <div className="app">
      <header className="header">
        <div className="logo">🌊</div>
        <div>
          <h1>Cycle de Rankine OTEC à l'ammoniac</h1>
          <p>Simulation Python (thermo · Peng-Robinson) comparée à DWSIM</p>
        </div>
        <div className={`badge ${status}`}>
          <i />{status === "loading" ? "Calcul…" : status === "ok" ? "À jour" : "Erreur"}
        </div>
      </header>

      <aside className="sidebar">
        <div className="card">
          <h3>Paramètres</h3>
          <div className="group-title">Cycle NH₃</div>
          <NumField label="Débit NH₃" unit="g/s" value={p.m_nh3} onChange={set("m_nh3")} step={50} />
          <NumField label="T sortie évaporateur" unit="°C" value={p.T_evap} onChange={set("T_evap")} step={0.5} />
          <NumField label="T sortie condenseur" unit="°C" value={p.T_cond} onChange={set("T_cond")} step={0.5} />
          <Slider label="Rendement turbine" value={p.eta_t} onChange={set("eta_t")} min={0.5} max={1} step={0.01} />
          <Slider label="Rendement pompe" value={p.eta_p} onChange={set("eta_p")} min={0.3} max={1} step={0.01} />

          <div className="group-title">Échangeurs</div>
          <div className="segmented">
            <button className={design ? "active" : ""} onClick={() => set("mode")("design")}>Dimensionnement</button>
            <button className={!design ? "active" : ""} onClick={() => set("mode")("rating")}>Vérification</button>
          </div>

          <div className="group-title">Eau de surface (HX-2)</div>
          <NumField label="T entrée" unit="°C" value={p.Ts_in} onChange={set("Ts_in")} step={0.5} />
          {design
            ? <NumField label="T sortie" unit="°C" value={p.Ts_out} onChange={set("Ts_out")} step={0.1} />
            : <NumField label="Débit" unit="g/s" value={p.ms} onChange={set("ms")} step={1000} />}

          <div className="group-title">Eau profonde (HX-3)</div>
          <NumField label="T entrée" unit="°C" value={p.Td_in} onChange={set("Td_in")} step={0.5} />
          {design
            ? <NumField label="T sortie" unit="°C" value={p.Td_out} onChange={set("Td_out")} step={0.1} />
            : <NumField label="Débit" unit="g/s" value={p.md} onChange={set("md")} step={1000} />}

          <NumField label="Approche min. ΔT" unit="K" value={p.dTmin} onChange={set("dTmin")} step={0.1} />
          <button className="btn" style={{ width: "100%", marginTop: 8 }} onClick={() => setP(DEFAULTS)}>
            Réinitialiser (valeurs du document)
          </button>
        </div>
      </aside>

      <main className="main">
        {error && <div className="alert error">⚠ {error}</div>}
        {data && data.warnings.map((w, i) => <div className="alert warn" key={i}>⚠ {w}</div>)}
        {data && <Kpis k={data.kpi} />}
        <nav className="tabs">
          {tabs.map(([k, l]) => (
            <button key={k} className={tab === k ? "active" : ""} onClick={() => setTab(k)}>{l}</button>
          ))}
        </nav>
        {data && tab === "overview" && <Overview d={data} />}
        {data && tab === "results" && <Results d={data} />}
        {data && tab === "compare" && <Compare d={data} />}
        {data && tab === "diagrams" && <Diagrams d={data} />}
        {tab === "sens" && <Sensitivity params={p} />}
        {!data && !error && <div className="card">Calcul en cours…</div>}
      </main>

      <div className="footer">
        Référence : Borgnakke & Sonntag, Fundamentals of Thermodynamics, 7ᵉ éd. · Backend FastAPI + thermo · Frontend React + Chart.js
      </div>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<App />);