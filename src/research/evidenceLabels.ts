import { tr, uiLanguage } from "./locale";
/** Presentation labels only. Stored status codes and missing numeric values stay unchanged. */
export type DisplayLanguage = "en" | "ar";

export function needsEvidence(value: string | null | undefined): boolean {
  return value == null || ["", "UNKNOWN", "UNAVAILABLE", "NOT CALCULABLE", "NOT_CALCULABLE", "INSUFFICIENT DATA"]
    .includes(value.trim().toUpperCase());
}

export function recordStatus(value: string | null | undefined, missing = "Evidence review required"): string {
  return tr(needsEvidence(value) ? missing : value!);
}

export function clinicalEvidenceLabel(value: string | null | undefined, language: DisplayLanguage = uiLanguage()): string {
  if (needsEvidence(value)) return language === "ar"
    ? "يلزم دليل من فحص جيني خاص بالمتغير"
    : "Variant-specific laboratory evidence required";
  const arabic: Record<string, string> = { CLEAR: "خالٍ من المتغير", CARRIER: "حامل للمتغير", AFFECTED: "يحمل نسختين من المتغير" };
  return language === "ar" ? arabic[value!.toUpperCase()] ?? value! : value!;
}

export function clinicalAssessmentLabel(value: string | null | undefined, mode = "real", language: DisplayLanguage = uiLanguage()): string {
  if (mode === "synthetic") return language === "ar"
    ? "سيناريو اصطناعي لتقييم النموذج؛ لا يمثل تقييمًا سريريًا"
    : "Synthetic benchmark scenario; not a clinical assessment";
  if (mode === "hypothetical") return language === "ar"
    ? "محاكاة لأنماط جينية مفترضة؛ لا تمثل تقييمًا سريريًا"
    : "Hypothetical genotype simulation; not a clinical assessment";
  if (needsEvidence(value)) return language === "ar"
    ? "التقييم السريري يحتاج إلى نتائج الفحوصات الجينية للأبوين"
    : "Clinical interpretation requires parental laboratory evidence";
  return language === "ar" ? `التقييم المسجل: ${value}` : `Recorded clinical assessment: ${value}`;
}
