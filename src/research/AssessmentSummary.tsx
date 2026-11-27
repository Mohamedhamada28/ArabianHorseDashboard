import { uiLanguage } from "./locale";
import { useState } from "react";
import { codes, type Assessment } from "./data";
import { researchPercent } from "./PopulationScenarios";
import { clinicalAssessmentLabel } from "./evidenceLabels";

export function summaryFacts(data: Assessment) {
  const bounds = codes.flatMap(code => {
    const range = data.population_scenarios?.[code]?.bounds?.affected;
    return range && range.every(Number.isFinite) && range[0] >= 0 && range[1] <= 1 && range[0] <= range[1]
      ? [{ code, low: range[0], high: range[1] }] : [];
  });
  const maximum = bounds.length ? Math.max(...bounds.map(b => b.high)) : null;
  return { bounds, maximum };
}

export function AssessmentSummary({ data }: { data: Assessment }) {
  const [lang, setLang] = useState<"en" | "ar">(uiLanguage);
  const ar = lang === "ar";
  const t = (en: string, arabic: string) => ar ? arabic : en;
  const { bounds, maximum } = summaryFacts(data);
  // Pedigree results and identity evidence remain in the existing detail section.
  if (!bounds.length) return null;
  // All intervals use the same labelled axis; tiny positive values retain their label.
  const scale = Math.min(1, Math.max(.01, Math.ceil((maximum ?? 0) * 100) / 100));
  return <section className="rs-panel rs-assessment-summary" lang={lang} dir={ar ? "rtl" : "ltr"}>
    <div className="rs-split">
      <div><span className="rs-tag">{t("RESEARCH SUMMARY", "ملخص بحثي")}</span><h2>{t("Research genotype ranges", "ملخص النطاقات الوراثية البحثية")}</h2></div>
      <div className="rs-summary-language" aria-label={t("Summary language", "لغة الملخص")}>
        <button type="button" aria-pressed={!ar} onClick={() => setLang("en")}>English</button>
        <button type="button" aria-pressed={ar} onClick={() => setLang("ar")}>العربية</button>
      </div>
    </div>
    <p className="rs-summary-caption">{t("Possible affected-genotype ranges under the supplied research assumptions. These are not DNA test results or measured clinical risks. All bars use the same percentage scale.", "نطاقات محتملة للنمط الجيني المصاب وفق الافتراضات البحثية المقدمة. ليست نتائج فحوصات جينية أو مخاطر سريرية مقاسة. تستخدم جميع الأشرطة المقياس نفسه.")}</p>
    <div className="rs-affected-chart" dir="ltr">
      {bounds.map(b => <div className="rs-chart-row" key={b.code}>
        <b>{b.code}</b><div className="rs-chart-track" aria-hidden="true"><span style={{left: `${100*b.low/scale}%`, width: `${100*(b.high-b.low)/scale}%`}}/><i style={{left: `${100*b.high/scale}%`}}/></div>
        <span>{researchPercent(b.low)} – {researchPercent(b.high)}</span>
      </div>)}
      <div className="rs-chart-row rs-chart-axis"><span/><div><span>0%</span><span>{researchPercent(scale)}</span></div><span/></div>
    </div>
    <small>{t("OAAM1 refers only to the studied variant.", "يشير OAAM1 إلى المتغير الجيني المدروس فقط.")}</small>
    <p className="rs-summary-caution">{clinicalAssessmentLabel(data.clinical_risk, "real", lang)}</p>
  </section>;
}
