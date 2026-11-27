"""Local, deterministic explanations of release results; no external provider is configured."""

from typing import Protocol


class ExplanationProvider(Protocol):
    def summarize(self, public_result: dict, language: str) -> str: ...


def explain_coi(result):
    f = result["coi"]
    if f is None:
        return {
            "en": "Insufficient pedigree evidence. Review the recorded parent identities.",
            "ar": "أدلة النسب غير كافية. راجع هوية الأب والأم في مستندات التسجيل.",
        }
    return {
        "en": f"Recorded pedigree F is {f:.3%} under the documented founder assumptions. Status: {result['status']}.",
        "ar": f"معامل زواج الأقارب في النسب المسجل {f:.3%} وفق افتراضات المؤسسين. حالة الدليل {result['status']}.",
    }
