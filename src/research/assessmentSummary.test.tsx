import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { AssessmentSummary, summaryFacts } from "./AssessmentSummary";
import type { Assessment } from "./data";
import { clinicalAssessmentLabel, clinicalEvidenceLabel } from "./evidenceLabels";
import { PopulationScenarios } from "./PopulationScenarios";

const fixture = (extra: Partial<Assessment["pedigree"]> = {}) => ({
  clinical_risk: "UNKNOWN",
  pedigree: { coi: null, ...extra },
  population_scenarios: {
    CA: { bounds: { affected: [0, .0101] } },
    LFS: { bounds: { affected: [0, .0331] } },
    SCID: { bounds: { affected: [0, .0066] } },
    OAAM1: { bounds: { affected: [0, .0262] } },
  },
} as Assessment);

describe("compact real mating summary", () => {
  it("renders research ranges without the removed pedigree summary", () => {
    const data = fixture({identity_scenario: {status: "conditional", assumptions: "hypothesis", coi: .0419921875, matched_ids: ["ANC-1"]}});
    const before = JSON.stringify(data);
    const html = renderToStaticMarkup(<AssessmentSummary data={data}/>);
    expect(html).toContain("1.01%");
    expect(html).toContain("3.31%");
    expect(html).toContain("not DNA test results");
    expect(html).toContain("Clinical interpretation requires parental laboratory evidence");
    expect(html).not.toContain("Conditional offspring COI");
    expect(html).not.toContain("Automated explanation");
    expect(html).not.toContain("highest affected-genotype");
    expect(html).not.toMatch(/\bunknown\b/i);
    expect(JSON.stringify(data)).toBe(before);
  });
  it("omits the summary when no valid research ranges were supplied", () => {
    const data = fixture();
    data.population_scenarios = {};
    expect(renderToStaticMarkup(<AssessmentSummary data={data}/>)).toBe("");
    expect(summaryFacts(data).maximum).toBeNull();
    expect(summaryFacts(data).bounds).toEqual([]);
  });
  it("preserves a genuine zero range and rejects nonfinite or inverted ranges", () => {
    const data = fixture();
    data.population_scenarios!.CA!.bounds!.affected = [0, 0];
    data.population_scenarios!.LFS!.bounds!.affected = [0, Number.NaN];
    data.population_scenarios!.SCID!.bounds!.affected = [.02, .01];
    data.population_scenarios!.OAAM1!.bounds!.affected = [0, 0];
    expect(summaryFacts(data).maximum).toBe(0);
    expect(summaryFacts(data).bounds).toEqual([
      { code: "CA", low: 0, high: 0 },
      { code: "OAAM1", low: 0, high: 0 },
    ]);
    const html = renderToStaticMarkup(<AssessmentSummary data={data}/>);
    expect(html).toContain("0.00% – 0.00%");
    expect(html).not.toContain("NaN");
  });
  it("keeps source codes intact while presenting evidence requirements", () => {
    const data = fixture();
    expect(clinicalEvidenceLabel(data.clinical_risk)).toContain("laboratory evidence required");
    expect(clinicalEvidenceLabel(data.clinical_risk, "ar")).toContain("فحص جيني");
    expect(data.clinical_risk).toBe("UNKNOWN");
    expect(clinicalEvidenceLabel("CLEAR")).toBe("CLEAR");
    expect(clinicalAssessmentLabel("UNKNOWN", "synthetic")).toContain("Synthetic benchmark scenario");
    expect(clinicalAssessmentLabel("UNKNOWN", "hypothetical")).toContain("Hypothetical genotype simulation");
  });
  it("describes missing parental clinical evidence without changing research ranges", () => {
    const data = fixture();
    data.population_scenarios = { CA: {
      status: "RESEARCH", clear: null, carrier: null, affected: null,
      bounds: { clear: [.95, .96], carrier: [.02, .04], affected: [0, .0101] },
      parent_evidence: {
        sire: {scenario_type: "PRIOR_ONLY_SCENARIO", founder_q: .02, graph_status: "RESEARCH", clinical_status: "UNKNOWN"},
        dam: {scenario_type: "PRIOR_ONLY_SCENARIO", founder_q: .02, graph_status: "RESEARCH", clinical_status: "UNKNOWN"},
      },
    } };
    const before = JSON.stringify(data);
    const html = renderToStaticMarkup(<PopulationScenarios assessment={data}/>);
    expect(html).not.toMatch(/\bunknown\b/i);
    expect(html).toContain("1.01%");
    expect(html).toContain("Variant-specific laboratory evidence required");
    expect(JSON.stringify(data)).toBe(before);
  });
});
