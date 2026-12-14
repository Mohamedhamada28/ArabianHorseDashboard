import { isGuest } from "./session";
import {decimalPlaces} from "./preferences";
import { tr, uiLanguage } from "./locale";
import { AssessmentSummary } from "./AssessmentSummary";
import { researchPercent } from "./PopulationScenarios";
import { PdfButtons } from "./DecisionTools";
import { IdentityCandidates, PopulationScenarios } from "./PopulationScenarios";
import { useState } from "react";
import {
  codes,
  percent,
  useResearch,
  type Horse,
  type Assessment,
  type Code,
  type Distribution,
  type Evaluation,
  type Profile,
  type Summary,
} from "./data";
import { Coefficient, Notice, Selector, horseLabel } from "./Pedigree";
import { clinicalAssessmentLabel, clinicalEvidenceLabel, needsEvidence, recordStatus } from "./evidenceLabels";

const states = ["Clear · N/N", "Carrier · N/mut", "Affected · mut/mut"];
const symbols = ["AA", "Aa", "aa"];
const phenotypes = ["Clear", "Carrier", "Affected"];
function Dosage({
  lab = false,
  label,
  value,
  change,
}: {
  lab?: boolean;
  label: string;
  value: string;
  change: (v: string) => void;
}) {
  return (
    <label>
      {label}
      <select aria-label={label} value={value} onChange={(e) => change(e.target.value)}>
        <option value="">{tr("Select a genotype")}</option>
        {states.map((s, i) => (
          <option value={i} key={s}>
            {lab ? tr(phenotypes[i]) + " (" + symbols[i] + ")" : tr(s)}
          </option>
        ))}
      </select>
    </label>
  );
}
function Outcome({ r }: { r: Distribution }) {
  if ([r.clear, r.carrier, r.affected].some(n => n == null || !Number.isFinite(n))) {
    return <p>{tr("Select both parental genotypes to calculate offspring probabilities.")}</p>;
  }
  return (
    <div className="rs-outcome">
      {(["clear", "carrier", "affected"] as const).map((k) => (
        <div key={k}>
          <small>{tr(k)}</small>
          <b>{percent(r[k])}</b>
        </div>
      ))}
    </div>
  );
}
type Scenario = NonNullable<Profile["genetic_scenarios"]>[string];

export function HorseScenario({ scenario, code }: { scenario?: Scenario; code: Code }) {
  const labels: Record<string,string> = {
    FORWARD_FIXED_REPORT_SCENARIO: "Scenario using reported ancestor genotypes",
    PRIOR_ONLY_SCENARIO: "Founder-prior scenario",
    BLOCKED_PRIOR_ONLY: "Founder-prior scenario · pedigree calculation blocked",
  };
  const values = scenario && [scenario.P_Clear, scenario.P_Carrier, scenario.P_Affected];
  const valid = values && values.every(p => Number.isFinite(p) && p >= 0 && p <= 1)
    && Math.abs(values.reduce((sum,p) => sum+p,0)-1) <= 1e-9;
  const q = scenario?.Founder_q;
  return <section aria-label="Individual research scenario">
    <h3>{code} {tr("research scenario")}</h3>
    <p>{tr("Conditional research estimates for this horse. These are not DNA test results or measured clinical risks.")}</p>
    {!scenario ? <p>{tr("No scenario recorded for this condition.")}</p> : <>
      <p>{tr(labels[scenario.Scenario_Type] ?? "Scenario type unavailable or unrecognized")}</p>
      {valid ? <div className="rs-outcome rs-probabilities">{values.map((p,i) => <div key={i}><small>{tr(["Clear","Carrier","Affected"][i])}</small><b dir="ltr">{percent(p)}</b><progress aria-hidden="true" value={p} max={1}/></div>)}</div>
        : <p>{tr("Incomplete or invalid probability distribution. Estimates are unavailable.")}</p>}
      <details><summary>{tr("Scenario assumptions")}</summary><div>{valid && values.map((v,i)=><p key={i}>{tr(["Clear","Carrier","Affected"][i])} · <bdi>{String(v)}</bdi></p>)}</div><p>{tr("Assumed founder allele frequency (q):")} {typeof q==="number" && Number.isFinite(q) && q>=0 && q<=1 ? q : tr("Unavailable or invalid")}</p></details>
    </>}
  </section>;
}
export function Genetics({ summary }: { summary: Summary }) {
  const [code, setCode] = useState<Code>("CA"),
    [mode, setMode] = useState("real"),
    [id, pick] = useState(""),
    [s, sire] = useState("1"),
    [d, dam] = useState("1");
  const ar = uiLanguage() === "ar";
  const disease = summary.conditions[code];
  const profile = useResearch<Profile>(
    id && mode === "real" ? "horses/" + encodeURIComponent(id) : null,
  );
  const simulation = useResearch<Distribution>(
    mode === "hypothetical" ? "genetics" : null,
    JSON.stringify({
      condition: code,
      sire: s === "" ? null : Number(s),
      dam: d === "" ? null : Number(d),
    }),
  );
  return (
    <>
      <section className="rs-panel">
        <div className="rs-selectors">
          <label> {tr("Tested condition")} <select
              value={code}
              onChange={(e) => setCode(e.target.value as Code)}
            >
              {codes.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label> {tr("Evidence mode")} <select value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="real">{tr("Horse record and research scenario")}</option>
              <option value="hypothetical">{tr("Hypothetical simulation")}</option>
            </select>
          </label>
        </div>
        <h2>{tr(disease.Disease_Name)}</h2>
        <p>{tr(disease.Genetic_Inheritance ?? "")}</p>
        <p>{tr(disease.Variant_Detail)}</p>
        <a href={disease.P3_Reference_Source} target="_blank" rel="noreferrer"> {tr("Variant reference ↗")} </a>
      </section>
      {mode === "real" ? (
        <section className="rs-panel">
          <Selector
            title={tr("Horse for genetic evidence")}
            selected={id}
            onPick={pick}
          />
          {profile.data ? (
            <>
              <h2>{profile.data.horse.name}</h2>
              <section aria-label={tr("Clinical evidence")}><h3>{tr("Clinical evidence")}</h3>
              <b>{clinicalEvidenceLabel(profile.data.clinical[code])}</b>
              <p>
                {needsEvidence(profile.data.clinical[code])
                  ? tr("Add a result for this horse and tested variant to support a clinical interpretation.")
                  : tr("Consult the source and verification level of this recorded result.")}
              </p>
              </section>
              <HorseScenario code={code} scenario={profile.data.genetic_scenarios?.[code]} />
            </>
          ) : id ? (
            <Notice error={profile.error} />
          ) : (
            <p>{tr("Choose a horse to read its clinical record.")}</p>
          )}
        </section>
      ) : (
        <section className="rs-panel">
          <span className="rs-tag">{ar ? "معمل الوراثة التفاعلي" : "Interactive Genetics Lab"}</span>
          <h2>{ar ? "محاكي الوراثة" : "Inheritance Simulator"} · {code}</h2>
          <p>{ar ? "غيّر النمط الجيني للأب أو الأم لاستكشاف الاحتمالات لكل مولود. هذه محاكاة مندلية افتراضية، وليست نتيجة فحص وراثي." : "Change either parent’s genotype to explore the probabilities for each foal. This hypothetical Mendelian simulation does not represent a DNA test result."}</p>
          <div className="rs-selectors">
            <Dosage lab label={tr("Sire genotype")} value={s} change={sire} />
            <Dosage lab label={tr("Dam genotype")} value={d} change={dam} />
          </div>
          {simulation.data ? (
            <>
              {simulation.data.square ? (
                <table className="punnett genetics-lab-square">
                  <caption>
                    {code} {tr("Punnett square · four equally likely allele combinations")} </caption>
                  <thead><tr><td/>{symbols[Number(d)].split("").map((allele,i) => <th key={i} scope="col">{ar ? "الأم" : "Dam"} · <bdi>{allele}</bdi></th>)}</tr></thead>
                  <tbody>
                    {simulation.data.square.map((r, i) => (
                      <tr key={i}>
                        <th scope="row">{ar ? "الأب" : "Sire"} · <bdi>{symbols[Number(s)][i]}</bdi></th>
                        {r.map((n, j) => (
                          <td key={j} data-genotype={n}><strong dir="ltr">{symbols[n]}</strong><span>{tr(phenotypes[n])}</span></td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p>{tr("Select both genotypes to show the Punnett square.")}</p>
              )}
              {simulation.data.square && <div aria-live="polite"><Outcome r={simulation.data}/></div>}
            </>
          ) : (
            <Notice error={simulation.error} />
          )}
        </section>
      )}
    </>
  );
}

function EvaluationPanel() {
  const { data, error } = useResearch<Evaluation>("evaluation");
  const ev = data?.evaluation;
  return (
    <details className="rs-panel">
      <summary>{tr("Model evaluation & training evidence")}</summary>
      {!data ? (
        <Notice error={error} />
      ) : !ev ? (
        <p>{tr("No completed release training run.")}</p>
      ) : (
        <>
          <p>
            {ev.samples.toLocaleString()} {tr("synthetic matings ·")} {ev.families}{" "} {tr("families ·")} {tr(ev.validation)}
          </p>
          <div className="rs-scroll">
            <table>
              <thead>
                <tr>
                  <th>{tr("Algorithm")}</th>
                  <th>{tr("Accuracy")}</th>
                  <th>{tr("Balanced accuracy")}</th>
                  <th>{tr("Macro F1")}</th>
                  <th>{tr("HIGH recall")}</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries({...ev.metrics,...(ev.rule_baseline?{"Mathematical rule":ev.rule_baseline}:{})}).map(([name, m]) => (
                  <tr key={name}>
                    <th>{tr(name)}</th>
                    {[
                      m.accuracy,
                      m.balanced_accuracy,
                      m.macro_f1,
                      m.high_recall,
                    ].map((n, i) => (
                      <td key={i}>{percent(n)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {Object.entries(ev.metrics).map(([name, m]) => (
            <details key={name}>
              <summary>{tr(name)} {tr("· class performance")}</summary>
              <table>
                <thead>
                  <tr>
                    <th>{tr("Actual class")}</th>
                    <th>{tr("Precision")}</th>
                    <th>{tr("Recall")}</th>
                    <th>{tr("Predicted LOW / MEDIUM / HIGH")}</th>
                  </tr>
                </thead>
                <tbody>
                  {["LOW", "MEDIUM", "HIGH"].map((c, i) => (
                    <tr key={c}>
                      <th>{tr(c)}</th>
                      <td>{percent(m.classes[c].precision)}</td>
                      <td>{percent(m.classes[c].recall)}</td>
                      <td>{m.confusion_matrix[i].join(" / ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          ))}
          <p>
            {ev.folds
              .map(
                (f) =>
                  "Fold " +
                  f.fold +
                  " · " +
                  f.train +
                  " train / " +
                  f.validation +
                  " test / " +
                  f.family_overlap +
                  " shared families",
              )
              .join(" | ")}
          </p>
          <details>
            <summary>{tr("Random Forest feature importance")}</summary>
            <table>
              <thead>
                <tr>
                  <th>{tr("Model input")}</th>
                  <th>{tr("Training importance")}</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(ev.feature_importance)
                  .sort((a, b) => b[1] - a[1])
                  .map(([name, n]) => (
                    <tr key={name}>
                      <th>{tr(name)}</th>
                      <td>{percent(n)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </details>
          <p> {tr("The Random Forest learns synthetic screening labels generated by the synthetic rules. Decision Tree provides the evaluation baseline.")} </p>
          <details>
            <summary>{tr("Historical P4 comparison")}</summary>
            {data.historical_p4
              .filter(
                (r) =>
                  /accuracy|recall|macro|group/i.test(
                    String(Object.values(r)[0]),
                  ) ||
                  /accuracy|recall|macro/i.test(
                    r["P4 | GROUP-AWARE ML VALIDATION"] || "",
                  ),
              )
              .map((r, i) => (
                <p key={i}>
                  {r["P4 | GROUP-AWARE ML VALIDATION"]} · {r.VALUE} ·{" "}
                  {r.SUPPORT}
                </p>
              ))}
          </details>
        </>
      )}
    </details>
  );
}
function download(result: Assessment) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(result, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download =
    "breeding-assessment-" +
    result.pedigree.sire.id +
    "-" +
    result.pedigree.dam.id +
    ".json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function PairStudy({ ai = true }: { ai?: boolean }) {
  const [mode, setMode] = useState("real"),
    [sire, setSire] = useState(""),
    [dam, setDam] = useState(""),
    [dosages, setDoses] = useState<Record<string, string>>({}),
    [submitted, submit] = useState(""),
    [bench, setBench] = useState(""),
    [independent, setIndependent] = useState(false),
    [assumeIdentities, setAssumeIdentities] = useState(false);
  const body = JSON.stringify({
    mode,
    sire,
    dam,
    ...(mode === "real" && assumeIdentities ? { assume_workbook_identities: true } : {}),
    ...(mode === "real" && independent ? { assume_independent_genotypes: true } : {}),
    ...(mode === "hypothetical"
      ? {
          dosages: Object.fromEntries(
            codes.map((c) => [
              c,
              ["sire", "dam"].map((k) =>
                dosages[k + c] ? Number(dosages[k + c]) : null,
              ),
            ]),
          ),
        }
      : {}),
  });
  const stable = useResearch<Horse[]>(mode !== "synthetic" && !isGuest() ? "stable" : null);
  const savedHorses = stable.data ?? [];
  const active = body === submitted;
  const { data, error } = useResearch<Assessment>(
    active ? "assessment" : null,
    submitted,
  );
  const examples = useResearch<{
    total: number;
    items: { Scenario_ID: string; Sire_ID: string; Dam_ID: string }[];
  }>(mode === "synthetic" ? "benchmark?q=" + encodeURIComponent(bench) : null);
  return (
    <>
      <section className="rs-panel">
        <h2>{ai ? tr("Select a mating pair") : tr("Expected offspring COI")}</h2>
        <label> {tr("Analysis mode")} <select
            value={mode}
            onChange={(e) => {
              setMode(e.target.value);
              setSire("");
              setDam("");
              setIndependent(false); setAssumeIdentities(false);
              submit("");
            }}
          >
            <option value="real">{tr("Real evidence · studbook horses")}</option>
            <option value="synthetic">{tr("Synthetic · benchmark families")}</option>
            {ai && (
              <option value="hypothetical"> {tr("Hypothetical genotypes · studbook horses")} </option>
            )}
          </select>
        </label>
        {mode === "synthetic" && (
          <div className="rs-selectors">
            <label> {tr("Find benchmark scenario")} <input
                value={bench}
                placeholder={tr("Scenario ID")}
                onChange={(e) => setBench(e.target.value)}
              />
            </label>
            <label> {tr("Use a benchmark pair")} <select
                value=""
                onChange={(e) => {
                  const row = examples.data?.items.find(
                    (r) => r.Scenario_ID === e.target.value,
                  );
                  if (row) {
                    setSire(row.Sire_ID);
                    setDam(row.Dam_ID);
                  }
                }}
              >
                <option value="">{tr("Choose scenario")}</option>
                {examples.data?.items.map((r) => (
                  <option key={r.Scenario_ID}>{r.Scenario_ID}</option>
                ))}
              </select>
            </label>
            {examples.error && <Notice error={examples.error} />}
          </div>
        )}
        {stable.error && <Notice error={stable.error}/>}
        {mode !== "synthetic" && savedHorses.length > 0 && <fieldset><legend>{uiLanguage()==="ar" ? "اختيار من إسطبلي" : "Choose from My Stable"}</legend>
          <div className="rs-selectors">{(["sire","dam"] as const).map(role => {
            const horses = savedHorses.filter(h => h.sex === (role === "sire" ? "Stallion" : "Mare"));
            const current = role === "sire" ? sire : dam;
            return <label key={role}>{role === "sire" ? (uiLanguage()==="ar" ? "الفحل المحفوظ" : "Saved stallion") : (uiLanguage()==="ar" ? "الفرسة المحفوظة" : "Saved mare")}
              <select disabled={!horses.length} value={horses.some(h => h.id === current) ? current : ""} onChange={e => {
                (role === "sire" ? setSire : setDam)(e.target.value);
                setIndependent(false); setAssumeIdentities(false);
              }}><option value="">{horses.length ? tr("Choose a horse") : (uiLanguage()==="ar" ? "لا توجد خيول محفوظة لهذا الدور" : "None saved for this role")}</option>
                {horses.map(h => <option key={h.id} value={h.id}>{h.name} · {h.id}</option>)}
              </select></label>;
          })}</div></fieldset>}
        <div className="rs-selectors" key={mode}>
          <Selector
            title={tr("Sire")}
            compact
            cohort={mode === "synthetic" ? "synthetic" : "real"}
            role="sire"
            selected={sire}
            onPick={(id) => { setSire(id); setIndependent(false); setAssumeIdentities(false); }}
          />
          <Selector
            title={tr("Dam")}
            compact
            cohort={mode === "synthetic" ? "synthetic" : "real"}
            role="dam"
            selected={dam}
            onPick={(id) => { setDam(id); setIndependent(false); setAssumeIdentities(false); }}
          />
        </div>
        {mode === "hypothetical" &&
          codes.map((c) => (
            <div className="rs-selectors" key={c}>
              {["sire", "dam"].map((k) => (
                <Dosage
                  key={k}
                  label={c + " " + tr(k)}
                  value={dosages[k + c] || ""}
                  change={(v) => setDoses({ ...dosages, [k + c]: v })}
                />
              ))}
            </div>
          ))}
        {mode === "real" && <details className="rs-assumptions"><summary>{tr("Optional research assumptions")}{independent || assumeIdentities ? " · enabled" : ""}</summary>
        {ai && mode === "real" && <label className="rs-research-opt-in">
          <input type="checkbox" checked={independent} onChange={e => setIndependent(e.target.checked)} /> {tr("Optional P10 research point estimate: assume independent parental genotypes. This is not established by the pedigree.")} </label>}
        {mode === "real" && <label className="rs-research-opt-in">
          <input type="checkbox" checked={assumeIdentities} onChange={e => setAssumeIdentities(e.target.checked)} /> {tr("Optional research COI: assume matching repeated workbook ancestor IDs identify the same horses. Identities are not verified.")} </label>}
        </details>}
        <button
          className="gold rs-assess-button"
          disabled={!sire || !dam}
          onClick={() => submit(body)}
        >
          {ai ? tr("Assess mating") : tr("Calculate offspring COI")}
        </button>
      </section>
      {active && !data && <Notice error={error} />}
      {data && (
        <>
          <section className="rs-panel">
            <span className="rs-tag">{tr(data.evidence)}</span>
            <h2>
              {horseLabel(data.pedigree.sire)} × {horseLabel(data.pedigree.dam)}
            </h2>
            <p>
              {[data.pedigree.sire, data.pedigree.dam]
                .map((h) =>
                  [h.id, tr(h.sex), h.registration, h.year]
                    .filter(Boolean)
                    .join(" · "),
                )
                .join(" / ")}
            </p>
            {mode==="real" && <div className="pair-result">
              <strong>{tr("Expected offspring COI")} · {tr(data.pedigree.status)}</strong>
              {data.pedigree.coi!=null ? <><bdi className="rs-coi-number">{Number((100*data.pedigree.coi).toFixed(7))}%</bdi>
              <small>{data.pedigree.identity_scope==="Documented"?(uiLanguage()==="ar"?"تطابقت الطريقتان. الهويات المشتركة موثقة، والنتيجة مشروطة بحدود أربعة أجيال.":"Wright and matrix agree. Documented identities, conditional on four-generation coverage."):tr("Wright and matrix agree. Shared identities remain provisional.")}</small></> : <p>{tr(data.pedigree.assumptions)}</p>}
            </div>}
            <p> {tr("Shared ancestor IDs ·")}{" "}
              {data.pedigree.shared.join(", ") || (data.pedigree.coi === null ? tr("Identity evidence required before confirming a match") : tr("None within scope"))}
            </p>
            {data.pedigree.kinship == null && data.pedigree.additive == null ? (
              <p>{tr("Parental kinship and additive relationship require documented shared identities.")}</p>
            ) : <p>{tr("Parental kinship")} {percent(data.pedigree.kinship, "Identity evidence required")} {tr("· Additive relationship")} {percent(data.pedigree.additive, "Identity evidence required")}</p>}
            <p> {tr("Parental pedigree coverage ·")}{" "}
              {data.pedigree.completeness
                .map((n) =>
                  n == null ? tr("Defined simulated founder pedigree") : n.toFixed(decimalPlaces()) + "%",
                )
                .join(" / ")}
            </p>
          </section>
          {ai && mode === "real" && <AssessmentSummary key={uiLanguage()} data={data} />}
          <details className="rs-panel rs-technical" open={!ai || mode !== "real" ? true : undefined}><summary>{tr("Pedigree calculation and identity evidence")}</summary>
          <Coefficient value={data.pedigree} />
          {Object.entries(data.pedigree.identity_evidence??{}).map(([id,record])=><p key={id}>
            <bdi>{id} · {record.basis || tr("Conditional")}</bdi>{" "}
            {record.basis&&record.source?.startsWith("https://")&&<a style={{color:"inherit",textDecoration:"underline"}} href={record.source} target="_blank" rel="noreferrer">{uiLanguage()==="ar"?"المصدر":"Evidence"}</a>}
          </p>)}
          {data.pedigree.identity_scope!=="Documented"&&<IdentityCandidates assessment={data} />}
          {data.pedigree.identity_scenario && data.pedigree.identity_scope==="Documented"&&<p>{uiLanguage()==="ar"?"لا يلزم افتراض إضافي لمطابقة هويات هذا الزوج.":"No extra identity assumption is needed for this pair."}</p>}
          {data.pedigree.identity_scenario && data.pedigree.identity_scope!=="Documented" && <section className="rs-panel">
            <span className="rs-tag">{tr("HYPOTHETICAL IDENTITY MATCH · RESEARCH ONLY")}</span>
            <h2>{tr("Conditional offspring COI")}</h2>
            {data.pedigree.identity_scenario.coi != null ? <>
              <p>{tr("Expected offspring COI ·")} <b className="rs-coi-number">{researchPercent(data.pedigree.identity_scenario.coi)}</b></p>
              <details><summary>{tr("Calculation precision")}</summary><bdi>{String(data.pedigree.identity_scenario.coi)}</bdi></details><p>{tr("Tabular check ·")} {percent(data.pedigree.identity_scenario.tabular)} · {data.pedigree.identity_scenario.path_count} {tr("independent paths")}</p>
              <p>{tr("Assumed shared IDs:")} {data.pedigree.identity_scenario.matched_ids?.join(", ")}</p>
              {!!data.pedigree.identity_scenario.review_ids?.length && <p>{tr("IDs with review records:")} {data.pedigree.identity_scenario.review_ids.join(", ")}</p>}
            </> : <p>{tr(data.pedigree.identity_scenario.reason ?? "")}</p>}
            <p>{tr(data.pedigree.identity_scenario.assumptions)}</p>
            <p>{tr("Documentary identity evidence is needed to establish the recorded-pedigree result. This scenario is not used for clinical risk, ML classification or partner ranking.")}</p>
          </section>}
          </details>
          {ai && mode === "real" && data.population_scenarios && Object.values(data.population_scenarios).some(r => r?.bounds) && <details className="rs-panel rs-technical"><summary>{tr("Full genotype ranges and parental evidence")}</summary><PopulationScenarios assessment={data} /></details>}
          {ai && (
            <section className="rs-panel">
              <h2>{mode === "real" ? tr("Reports") : tr("Breeding assessment")}</h2>
              {mode === "real" ? (
                <p>{clinicalAssessmentLabel(data.clinical_risk, mode)}{tr(". Research scenarios above are not DNA test results.")}</p>
              ) : (
                <>
              <p>{clinicalAssessmentLabel(data.clinical_risk, mode)}</p>
              {codes.map((c) => (
                <div key={c}>
                  <h3>{c}</h3>
                  <Outcome r={data.diseases[c]} />
                </div>
              ))}
              <p> {tr("Deterministic demonstration tier ·")}{" "}
                <b>{recordStatus(data.screening, "Complete parental genotypes and a calculable COI are required")}</b>
              </p>
              <p> {tr("Historical synthetic baseline · Random Forest")} <b>{data.model.status === "ABSTAIN" ? tr("No benchmark prediction for this input") : recordStatus(data.model.label || data.model.status, "A completed benchmark model is required")}</b>{" "}
                {tr(data.model.reason ?? "")}
              </p>
              {data.model.agreement === false && (
                <p role="alert"> {tr("Model disagreement. Use the deterministic screening tier above.")} </p>
              )}
              {data.model.explanation && <details><summary>{tr("Feature contributions to")} {data.model.explanation.class}</summary>
              {Object.entries(data.model.explanation.contributions).map(([k,v])=><p key={k}>{k} · {v>0?"+":""}{(v*100).toFixed(decimalPlaces())} {tr("percentage points")}</p>)}
              <p>{tr("Changes in model probability along tree paths describe model behavior on synthetic data.")}</p></details>}
              {data.model.inputs && (
                <details>
                  <summary>{tr("Inputs used for this prediction")}</summary>
                  <p>
                    {Object.entries(data.model.inputs)
                      .map(([k, v]) => k + " = " + v)
                      .join(" · ")}
                  </p>
                </details>
              )}
              {data.screening && (
                <p> {tr("Within the synthetic demonstration policy, offspring COI of 3.125% enters the MEDIUM band and 12.5% enters HIGH. An affected probability of 25% or more for any tested variant enters HIGH. The higher tier determines the deterministic result.")} </p>
              )}
                </>
              )}
              <p>{tr(data.next_step)}</p>
              <button onClick={() => download(data)}> {tr("Download research data · JSON")} </button><PdfButtons body={submitted}/>
            </section>
          )}
        </>
      )}
      {ai && mode === "synthetic" && <EvaluationPanel />}
    </>
  );
}
