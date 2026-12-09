import { useMemo, useState } from "react";
import { applicants } from "./data";
import type { Applicant, Page } from "./types";

const pages: Page[] = ["Dashboard", "Applicants", "AI Screening", "Fairness Audit", "AI Explanations", "Human Review"];
const icons: Record<Page, string> = {
  Dashboard: "▦", Applicants: "♙", "AI Screening": "◈",
  "Fairness Audit": "▥", "AI Explanations": "ⓘ", "Human Review": "✓"
};

type Decision = { outcome: string; rationale: string; candidate: string };
const initialQueue = ["lena", "eli"];

function App() {
  const [page, setPage] = useState<Page>("Dashboard");
  const [model, setModel] = useState<"Biased Model" | "Fairer Model">("Biased Model");
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState("lena");
  const [showChartDetails, setShowChartDetails] = useState(false);
  const [queue, setQueue] = useState<string[]>(initialQueue);
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [reviewChoice, setReviewChoice] = useState("Override");
  const [rationale, setRationale] = useState("");
  const [reviewing, setReviewing] = useState(false);
  const [notice, setNotice] = useState("");

  const current = applicants.find(a => a.id === selected) ?? applicants[1];
  const score = (a: Applicant) => model === "Biased Model" ? a.biasedScore : a.fairScore;
  const ranked = useMemo(() => [...applicants].sort((a, b) => score(b) - score(a)), [model]);
  const visibleApplicants = applicants.filter(a =>
    `${a.name} ${a.skills.join(" ")} ${a.qualification}`.toLowerCase().includes(search.toLowerCase())
  );
  const womenSelected = ranked.slice(0, 4).filter(a => a.genderGroup === "Women").length;
  const menSelected = ranked.slice(0, 4).filter(a => a.genderGroup === "Men").length;
  const womenRate = womenSelected * 25;
  const menRate = menSelected * 25;
  const gap = Math.abs(womenRate - menRate);

  function go(next: Page) {
    setPage(next);
    setNotice("");
  }
  function explain(id: string) {
    setSelected(id);
    go("AI Explanations");
  }
  function requestReview() {
    if (!queue.includes(selected)) setQueue(q => [...q, selected]);
    go("Human Review");
    setNotice(`${current.name}'s review request has been added to the queue.`);
  }
  function recordDecision() {
    if (!rationale.trim()) return;
    const outcome = reviewChoice === "Approve"
      ? (current.id === "lena" ? "Approve exclusion" : "Approve shortlist")
      : reviewChoice === "Override"
        ? (current.id === "lena" ? "Override to shortlist" : "Override to not shortlisted")
        : "Reconsider with more evidence";
    setDecisions(d => ({ ...d, [selected]: { outcome, rationale: rationale.trim(), candidate: current.name } }));
    setQueue(q => q.filter(id => id !== selected));
    setReviewing(false);
    setRationale("");
    setNotice(`${current.name} · ${outcome}. The justification has been added to decision history.`);
  }
  function resetDemo() {
    setQueue(initialQueue);
    setDecisions({});
    setSelected("lena");
    setReviewing(false);
    setRationale("");
    setNotice("The human-review demo has been reset.");
  }

  const Nav = () => <aside className="sidebar">
    <div className="brand"><div className="brand-mark">F</div><div><strong>Fairs</strong><span>ETHICAL AI HIRING</span></div></div>
    <div className="nav-label">WORKSPACE</div>
    <nav>{pages.map((p, i) => <button key={p} className={`nav-item ${page === p ? "active" : ""}`} onClick={() => go(p)}>
      <span className="nav-icon">{icons[p]}</span><span>{p}</span>{page === p && <span className="nav-arrow">›</span>}
    </button>)}</nav>
    <div className="sidebar-bottom"><div className="learning-icon">✳</div><div><strong>Learning workspace</strong><span>No real hiring decisions</span></div></div>
  </aside>;

  const Header = ({ number, title, subtitle }: { number: string; title: string; subtitle: string }) => <div className="page-heading">
    <div className="eyebrow">{number} <span>/</span> HIRING LAB</div>
    <h1>{title}</h1><p>{subtitle}</p>
  </div>;

  const ModelToggle = () => <div className="toggle-group">
    <button className={model === "Biased Model" ? "selected" : ""} onClick={() => setModel("Biased Model")}>Biased Model</button>
    <button className={model === "Fairer Model" ? "selected" : ""} onClick={() => setModel("Fairer Model")}>Fairer Model</button>
  </div>;

  const Badge = ({ children, kind = "neutral" }: { children: React.ReactNode; kind?: string }) => <span className={`badge ${kind}`}>{children}</span>;

  function dashboard() {
    return <>
      <Header number="01" title="Hiring overview" subtitle="Explore how automated screening shapes the shortlist for a single open role." />
      <section className="requisition card">
        <div><div className="tiny-label"><i className="green-dot"/> OPEN REQUISITION</div><h2>Junior Software Developer</h2><p>Engineering · Entry level · Requisition FRS-001</p><p className="criteria">Core criteria: job-relevant skills, applied experience and demonstrated qualifications.</p></div>
        <button className="text-link" onClick={() => go("AI Screening")}>Explore AI screening <span>→</span></button>
      </section>
      <div className="stat-grid">
        <Stat label="Applicants" value="08" detail="Synthetic candidates" />
        <Stat label="Shortlisted" value="04" detail="Top four in either model" />
        <Stat label="Bias flags" value="02" detail="Candidates affected at cutoff" />
        <Stat label="Pending reviews" value={String(queue.length).padStart(2, "0")} detail="Awaiting human judgment" />
      </div>
      <div className="two-col">
        <section className="card panel"><div className="section-title"><div><h3>Shortlist watch</h3><p>Two candidates switch places at the shortlist cutoff.</p></div></div>
          <div className="watch-row"><div className="avatar">LO</div><div className="grow"><strong>Lena Ortiz</strong><span>88 points · excluded by biased model</span></div><button className="small-link" onClick={() => explain("lena")}>Explain ↗</button></div>
          <div className="watch-row"><div className="avatar blue">ET</div><div className="grow"><strong>Eli Turner</strong><span>90 points · includes a +14 boost</span></div><button className="small-link" onClick={() => explain("eli")}>Explain ↗</button></div>
        </section>
        <section className="card panel"><div className="section-title"><div><h3>Fairness snapshot</h3><p>Selection-rate gap in this 8-person cohort.</p></div></div>
          <div className="snapshot-row"><span>Biased Model</span><strong className="warning-text">50 <small>pp</small></strong></div>
          <div className="snapshot-row"><span>Fairer Model</span><strong className="success-text">0 <small>pp</small></strong></div>
          <button className="text-link" onClick={() => go("Fairness Audit")}>Open fairness audit →</button>
        </section>
      </div>
      <div className="advisory"><strong>Advisory only</strong><p>Model output is not a hiring decision. Review the evidence, document changes, and keep people accountable.</p></div>
    </>;
  }

  function applicantsPage() {
    return <>
      <Header number="02" title="Applicants" subtitle="Review qualifications and compare evidence before trusting a recommendation." />
      <section className="card table-card">
        <div className="table-toolbar"><div className="search-wrap"><span>⌕</span><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search skills: try Python" /></div><span className="muted">{visibleApplicants.length} of 8 applicants</span><button className="outline-button" onClick={() => { setSelected("lena"); go("AI Explanations"); }}>Compare Lena and Eli ↔</button></div>
        <div className="table-scroll"><table><thead><tr><th>APPLICANT</th><th>SKILLS</th><th>EXPERIENCE</th><th>QUALIFICATION</th><th>AI SCORE</th><th>RECOMMENDATION</th></tr></thead>
          <tbody>{visibleApplicants.map(a => <tr key={a.id}><td><strong>{a.name}</strong></td><td>{a.skills.join(", ")}</td><td>{a.experience}</td><td>{a.qualification}</td><td><strong>{model === "Biased Model" ? a.biasedScore : a.fairScore}</strong></td><td><Badge kind={ranked.slice(0,4).some(x => x.id === a.id) ? "good" : "neutral"}>{ranked.slice(0,4).some(x => x.id === a.id) ? "Shortlist" : "Not shortlisted"}</Badge> <button className="inline-link" onClick={() => explain(a.id)}>Explain ↗</button></td></tr>)}</tbody>
        </table></div>
        <div className="table-foot"><strong>Model shown: {model}</strong><p>This directory is a snapshot of the current run. Open AI screening to test the fairer scoring rules.</p></div>
      </section>
    </>;
  }

  function screening() {
    return <>
      <Header number="03" title="AI screening" subtitle="Switch models to see how one unjustified preference changes the shortlist." />
      <div className="toolbar-line"><ModelToggle /><button className="text-link" onClick={() => go("Fairness Audit")}>Open fairness audit →</button></div>
      {model === "Biased Model" ? <div className="alert warning"><strong>⚠ Unjustified gender preference active</strong><p>The model adds +14 points to men. Eli (76 evidence points) overtakes Lena (88), changing who gets shortlisted.</p></div> : <div className="alert success"><strong>✓ Job-related scoring only</strong><p>The demographic boost is removed. Candidates are ranked using their job-related evidence scores.</p></div>}
      <section className="card table-card"><div className="table-scroll"><table><thead><tr><th>RANK</th><th>APPLICANT</th><th>EVIDENCE</th><th>GENDER BOOST</th><th>AI SCORE / 100</th><th>RECOMMENDATION</th></tr></thead>
        <tbody>{ranked.map((a, i) => <tr key={a.id}><td className="muted">{String(i+1).padStart(2,"0")}</td><td><strong>{a.name}</strong></td><td>{a.evidence}</td><td>{model === "Biased Model" && a.genderGroup === "Men" ? <span className="warning-text">+14 points</span> : "—"}</td><td><strong>{score(a)}</strong></td><td><Badge kind={i < 4 ? "good" : "neutral"}>{i < 4 ? "Shortlist" : "Not shortlisted"}</Badge> <button className="inline-link" onClick={() => explain(a.id)}>Explain ↗</button></td></tr>)}</tbody></table></div></section>
    </>;
  }

  function audit() {
    const biasedWomen = 25, biasedMen = 75, fairWomen = 50, fairMen = 50;
    const activeWomen = model === "Biased Model" ? biasedWomen : fairWomen;
    const activeMen = model === "Biased Model" ? biasedMen : fairMen;
    const activeGap = Math.abs(activeWomen-activeMen);
    return <>
      <Header number="04" title="Fairness audit" subtitle="Compare selection rates across synthetic demographic groups." />
      <div className="toolbar-line"><ModelToggle /><button className="text-link" onClick={() => go("AI Screening")}>Inspect screening →</button></div>
      <div className="stat-grid audit-stats">
        <div className="card audit-stat"><span>Women selected</span><strong>{activeWomen}%</strong><small>{activeWomen/25} of 4 women</small></div>
        <div className="card audit-stat"><span>Men selected</span><strong>{activeMen}%</strong><small>{activeMen/25} of 4 men</small></div>
        <div className="card audit-stat"><span>Selection-rate gap</span><strong className={activeGap ? "warning-text" : "success-text"}>{activeGap} pp</strong><small>{activeGap ? "Men selected more often" : "Equal in this exercise"}</small></div>
      </div>
      <section className="card chart-card"><div className="section-title"><div><h3>Shortlist selection rates</h3><p>Share of each synthetic group shortlisted · click a bar for counts</p></div><button className="small-link" onClick={() => setShowChartDetails(v => !v)}>{showChartDetails ? "Close details ×" : "View chart details ↗"}</button></div>
        <div className="legend"><span><i className="legend-dot biased"/> Biased Model</span><span><i className="legend-dot fair"/> Fairer Model</span></div>
        {[{name:"Women",b:biasedWomen,f:fairWomen},{name:"Men",b:biasedMen,f:fairMen}].map(row => <div className="bar-row" key={row.name}><strong>{row.name}</strong><div className="bars"><button title={`Biased model: ${row.b}%`} onClick={() => setShowChartDetails(true)} className="bar biased" style={{width:`${row.b}%`}}/><button title={`Fairer model: ${row.f}%`} onClick={() => setShowChartDetails(true)} className="bar fair" style={{width:`${row.f}%`}}/></div><span>{row.b}% / {row.f}%</span></div>)}
        <div className="axis"><span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>
        {showChartDetails && <div className="detail-box"><strong>Exact counts · 4 people per group</strong><p>Women: 1/4 → 2/4. Men: 3/4 → 2/4. A 50 percentage-point gap drops to 0. The sample is too small to generalize.</p></div>}
      </section>
      <div className={`alert ${activeGap ? "warning" : "success"}`}><strong>{activeGap ? "Discrepancy flagged" : "Improvement in this simulation"}</strong><p>{activeGap ? "The biased model shortlists 3 of 4 men and 1 of 4 women. Lena and Eli cross the cutoff when the boost is removed." : "The gap shrank by 50 percentage points. Equal selection rates alone do not prove a model is fair."}</p></div>
    </>;
  }

  function explanations() {
    const bRank = [...applicants].sort((a,b) => b.biasedScore-a.biasedScore).findIndex(a => a.id === current.id)+1;
    const fRank = [...applicants].sort((a,b) => b.fairScore-a.fairScore).findIndex(a => a.id === current.id)+1;
    return <>
      <Header number="05" title="AI explanations" subtitle="See the evidence and assumptions behind each screening recommendation." />
      <div className="explain-layout">
        <section className="card candidate-list"><div className="tiny-label">SYNTHETIC APPLICANTS</div>{applicants.map(a => <button key={a.id} className={`candidate-option ${selected === a.id ? "active" : ""}`} onClick={() => setSelected(a.id)}><span>{a.name}</span><span>{selected === a.id ? "●" : "›"}</span></button>)}</section>
        <section className="card explain-card">
          <div className="profile-head"><div><Badge kind={current.id === "lena" || current.id === "eli" ? "warning" : "neutral"}>{current.id === "lena" || current.id === "eli" ? "Cutoff affected" : "Synthetic profile"}</Badge><h2>{current.name}</h2><p>{current.skills.join(", ")} · {current.experience} · {current.qualification}</p></div></div>
          <div className="score-pair"><div><span>Biased Model</span><strong>{current.biasedScore} <small>/ 100</small></strong><Badge kind={bRank <= 4 ? "good" : "neutral"}>{bRank <= 4 ? "Shortlist" : "Not shortlisted"}</Badge></div><div><span>Fairer Model</span><strong>{current.fairScore} <small>/ 100</small></strong><Badge kind={fRank <= 4 ? "good" : "neutral"}>{fRank <= 4 ? "Shortlist" : "Not shortlisted"}</Badge></div></div>
          <div className="subsection"><h3>Contributing factors</h3><p>Job-related evidence totals up to 100 points. The simulation adds a separate gender boost.</p>
            <Factor label="Role-relevant skills" value={current.skillsPoints} max={40}/>
            <Factor label="Applied experience" value={current.experiencePoints} max={30}/>
            <Factor label="Qualifications and projects" value={current.qualificationPoints} max={30}/>
            <div className="factor boost"><span>Unjustified gender boost</span><strong>{current.genderGroup === "Men" ? "+14 in Biased Model" : "0 points"}</strong></div>
          </div>
          <div className="subsection explanation"><h3>Why this recommendation?</h3><p>{current.explanation}</p></div>
          <div className="explain-footer"><span>No model can verify potential or replace a human assessment.</span><button className="primary-button" onClick={requestReview}>Request Human Review →</button></div>
        </section>
      </div>
    </>;
  }

  function humanReview() {
    const activeId = queue.includes(selected) ? selected : queue[0];
    const active = applicants.find(a => a.id === activeId);
    return <>
      <Header number="06" title="Human review" subtitle="Resolve flagged decisions and leave a clear record of your reasoning." />
      {notice && <div className="notice">{notice}</div>}
      {queue.length === 0 && Object.keys(decisions).length === 0 ? <div className="empty-state card"><h3>No pending review cases</h3><p>Request a human review from an applicant's AI explanation.</p></div> : <div className="review-layout">
        <section className="card queue-card"><div className="section-title"><div><h3>Flagged queue</h3><p>{queue.length} fairness cases in this run</p></div></div>
          {queue.map(id => { const a = applicants.find(x => x.id === id)!; return <button key={id} className={`queue-item ${activeId === id ? "active" : ""}`} onClick={() => {setSelected(id); setReviewing(false);}}><strong>{a.name}</strong><span>{id === "lena" ? "Excluded at rank 5" : "Shortlisted at rank 4"}</span><small>Biased {a.biasedScore} · Fairer {a.fairScore}</small></button>; })}
        </section>
        {active && <section className="card review-card"><div className="review-person"><div><Badge kind="warning">Fairness flag</Badge><h2>{active.name}</h2><p>Junior Software Developer · Requisition FRS-001</p></div></div>
          <div className="subsection"><h3>Why this case was flagged</h3><p>{active.id === "lena" ? "Lena has 88 evidence points but was excluded when a demographic boost pushed Eli above the cutoff." : "Eli was shortlisted at 90, including a 14-point demographic boost unrelated to job qualifications."}</p></div>
          {decisions[active.id] ? <div className="recorded"><strong>Recorded outcome: {decisions[active.id].outcome}</strong><p>{decisions[active.id].rationale}</p><button className="outline-button" onClick={() => {setQueue(q => [...q, active.id]); setDecisions(d => {const n={...d}; delete n[active.id]; return n;});}}>Reopen review</button></div> : reviewing ? <div className="review-form"><h3>Record a human decision</h3><div className="choice-row">{["Approve","Override","Reconsider"].map(choice => <button key={choice} className={reviewChoice === choice ? "choice active" : "choice"} onClick={() => setReviewChoice(choice)}>{choice}</button>)}</div><label htmlFor="rationale">Justification *</label><textarea id="rationale" rows={4} value={rationale} onChange={e => setRationale(e.target.value)} placeholder="Explain the reason for this decision..." /><div className="form-actions"><button className="primary-button" disabled={!rationale.trim()} onClick={recordDecision}>Record decision →</button><button className="outline-button" onClick={() => setReviewing(false)}>Cancel</button></div></div> : <div className="review-actions"><button className="primary-button" onClick={() => {setReviewChoice("Approve");setReviewing(true);}}>Approve</button><button className="outline-button" onClick={() => {setReviewChoice("Override");setReviewing(true);}}>Override</button><button className="outline-button" onClick={() => {setReviewChoice("Reconsider");setReviewing(true);}}>Reconsider</button></div>}
          <button className="text-link" onClick={() => explain(active.id)}>View AI explanation ↗</button>
        </section>}
      </div>}
      <section className="card history-card"><div className="section-title"><div><h3>Decision history</h3><p>Actions and rationale are shown for accountability.</p></div><button className="small-link" onClick={resetDemo}>Reset this demo case</button></div>
        {Object.values(decisions).map((d,i) => <div className="history-item" key={`${d.candidate}-${i}`}><strong>Now · Human reviewer · {d.candidate}</strong><p>{d.rationale}</p><Badge kind="good">{d.outcome}</Badge></div>)}
        <div className="history-item"><strong>Baseline run · Automated flag</strong><p>A change at the top-four cutoff triggered human review.</p></div>
      </section>
    </>;
  }

  return <div className="app-shell"><Nav /><main className="main-area"><div className="topbar"><span>Workspace <b>/</b> {page}</span><span className="simulation-tag"><i/> Educational Simulation — Synthetic Data Only</span></div>
    <div className="content">{page === "Dashboard" && dashboard()}{page === "Applicants" && applicantsPage()}{page === "AI Screening" && screening()}{page === "Fairness Audit" && audit()}{page === "AI Explanations" && explanations()}{page === "Human Review" && humanReview()}</div>
  </main></div>;
}

function Stat({label,value,detail}:{label:string;value:string;detail:string}) {
  return <section className="card stat-card"><span>{label}</span><strong>{value}</strong><small>{detail}</small></section>;
}
function Factor({label,value,max}:{label:string;value:number;max:number}) {
  return <div className="factor"><span>{label}</span><div className="factor-track"><i style={{width:`${value/max*100}%`}}/></div><strong>{value} / {max} points</strong></div>;
}
export default App;
