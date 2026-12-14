import {displayPercent} from "./preferences";
import { tr, uiLanguage } from "./locale";
import { codes, type Assessment, type ResearchScenario } from "./data";
import { clinicalEvidenceLabel } from "./evidenceLabels";

const outcomes = ["clear", "carrier", "affected"] as const;
const labels = { clear: "Clear", carrier: "Carrier", affected: "Affected" };
const evidenceLabel = (value: string) =>
  value === "FORWARD_FIXED_REPORT_SCENARIO" ? tr("Ancestor-report scenario") :
  value === "PRIOR_ONLY_SCENARIO" ? tr("Prior-only scenario") : tr("Research scenario");
// Avoid displaying a small positive bound as a confirmed zero.
export const researchPercent = (value: number) =>
  !Number.isFinite(value) ? "Research distribution required" :
  displayPercent(value);

function Range({ scenario, outcome }: { scenario: ResearchScenario; outcome: typeof outcomes[number] }) {
  const bound = scenario.bounds?.[outcome];
  if (!bound) return <span>{tr("Parental research distributions required")}</span>;
  return <div className="rs-research-range">
    <small>{tr(labels[outcome])}</small>
    <b>{researchPercent(bound[0])} – {researchPercent(bound[1])}</b>
    <div className="rs-range-track" aria-hidden="true">
      <span style={{left: `${100 * bound[0]}%`, width: `${100 * (bound[1] - bound[0])}%`}} />
    </div>
    {scenario.assumption && scenario[outcome] != null &&
      <small>{tr("Independent-genotype scenario:")} {researchPercent(scenario[outcome])}</small>}
  </div>;
}

export function PopulationScenarios({ assessment }: { assessment: Assessment }) {
  const rows = assessment.population_scenarios;
  if (!rows || !codes.some(c => rows[c]?.bounds)) return null;
  return <section className="rs-panel rs-research-scenarios" aria-label="Research genotype scenarios">
    <span className="rs-tag">{tr("RESEARCH ONLY · NOT DNA TESTS")}</span>
    <h2>{tr("Possible offspring genotype ranges")}</h2>
    <p>{tr("Ranges are calculated from the two parental research distributions, allowing any dependence between their genotypes. They are conditional on the supplied assumptions, not measured risks or confidence intervals. Each outcome has its own possible minimum and maximum; endpoints do not necessarily occur together.")}</p>
    {codes.map(c => {
      const row = rows[c];
      if (!row?.bounds) return <p key={c}>{c}{tr(": parental research distributions are needed to calculate a range.")}</p>;
      return <div className="rs-research-disease" key={c}>
        <h3>{c} {tr("· conditional research scenario")}</h3>
        <div className="rs-research-grid">{outcomes.map(o => <Range key={o} scenario={row} outcome={o}/>)}</div>
        {row.parent_evidence && <p className="rs-research-evidence">{tr("Sire:")} {evidenceLabel(row.parent_evidence.sire.scenario_type)} · {clinicalEvidenceLabel(row.parent_evidence.sire.clinical_status)}<br/>{tr("Dam:")} {evidenceLabel(row.parent_evidence.dam.scenario_type)} · {clinicalEvidenceLabel(row.parent_evidence.dam.clinical_status)}</p>}
        {row.assumption && <p>{tr("Optional point estimate assumes independent parental genotypes; shared ancestry may invalidate it.")}</p>}
      </div>;
    })}
    <p>{tr("OAAM1 covers the tested variant only, not all forms of OAAM. These ranges do not resolve cross-root pedigree identities or permit a clinical ML classification.")}</p>
  </section>;
}

export function IdentityCandidates({ assessment }: { assessment: Assessment }) {
  const ar = uiLanguage()==="ar";
  const candidates = assessment.pedigree.identity_candidates;
  if (!candidates?.length) return null;
  return <details className="rs-identity-review">
    <summary>{candidates.length} {ar?"هويات مشتركة محتملة":"potential shared identities"}</summary>
    <p>{ar?"نميّز بين المطابقة المدعومة بمستندات والتطابق المشروط للمعرّف والاسم. لا يثبت مصدر الأبوين كل ظهور في الشجرة.":"Documented matches and conditional ID matches are shown separately. A source for parentage cannot establish every occurrence."}</p>
    {candidates.map(c => <p key={c.candidate_id}><b>{c.names.join(" / ") || c.candidate_id}</b> · {c.candidate_id} · {assessment.pedigree.identity_evidence?.[c.candidate_id]?.basis ?? (ar?"بلا إثبات مستقل":"No independent match")}
      {assessment.pedigree.identity_evidence?.[c.candidate_id]?.source && <a target="_blank" rel="noreferrer" href={assessment.pedigree.identity_evidence[c.candidate_id].source!}> ↗ {ar?"مصدر النسب":"Parentage source"}</a>}<br/><small>{tr("Sire positions:")} {c.sire_positions.join(", ")} {tr("· Dam positions:")} {c.dam_positions.join(", ")}</small></p>)}
  </details>;
}
