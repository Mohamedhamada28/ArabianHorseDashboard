"""Bilingual report presentation: evidence requirements, no imputed values.

The renderer never changes source statuses, enables assumptions or calculates
scientific results. Numeric cells use LTR direction even in Arabic reports.
"""
import base64
import math
from datetime import UTC, datetime
from numbers import Real
from pathlib import Path

from fpdf import FPDF

OUTCOMES = (("clear", "Clear", "خالٍ من المتغير"),
            ("carrier", "Carrier", "حامل للمتغير"),
            ("affected", "Affected", "النمط الجيني المصاب"))
CODES = ("CA", "LFS", "SCID", "OAAM1")
MISSING_TEXT = {"", "unknown", "none", "null", "not stated in source", "not available", "n/a", "—"}


def _number(value):
    return isinstance(value, Real) and not isinstance(value, bool) and math.isfinite(value)


def _percent(value, places=2):
    if not _number(value):
        return None
    if 0 < value * 100 < 10 ** -places:
        return f"<{10 ** -places:.{places}f}%"
    return f"{value * 100:.{places}f}%"


def _text(value):
    if value is None:
        return None
    value = str(value).strip()
    return None if value.casefold() in MISSING_TEXT else value


def _ranges(row):
    bounds, valid = row.get("bounds") or {}, {}
    for key, _, _ in OUTCOMES:
        pair = bounds.get(key)
        if (not isinstance(pair, (list, tuple)) or len(pair) != 2
                or not all(_number(v) for v in pair)
                or not 0 <= pair[0] <= pair[1] <= 1):
            return None
        valid[key] = pair
    return valid


def _distribution(row):
    values = [row.get(key) for key, _, _ in OUTCOMES]
    return (all(_number(v) and 0 <= v <= 1 for v in values)
            and math.isclose(sum(values), 1, abs_tol=1e-6))


def _font_files():
    for regular, bold in (
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ):
        if Path(regular).is_file():
            return regular, bold if Path(bold).is_file() else regular
    raise ValueError("A Unicode report font is required")


class _Report(FPDF):
    def footer(self):
        self.set_y(-13)
        self.set_font("Report", size=8)
        self.set_text_color(85, 102, 120)
        self.set_text_shaping(True, direction="ltr")
        self.cell(0, 5, f"Arabian Horse Research  |  {self.page_no()}", align="C")


def render_report(result, disease_refs, language):
    if language not in {"en", "ar"}:
        raise ValueError("Report language must be en or ar")
    arabic = language == "ar"

    def t(en, ar):
        return ar if arabic else en

    regular, bold = _font_files()
    pdf = _Report()
    pdf.set_margins(16, 15, 16)
    pdf.set_auto_page_break(True, margin=19)
    pdf.add_font("Report", fname=regular)
    pdf.add_font("Report", style="B", fname=bold)
    pdf.set_title(t("Arabian horse breeding assessment", "تقرير تقييم تزاوج الخيل العربية"))
    pdf.set_author("Arabian Horse Research Prototype")
    pdf.add_page()

    def style(size=10, strong=False, ltr=False):
        pdf.set_font("Report", style="B" if strong else "", size=size)
        pdf.set_text_color(23, 49, 72)
        pdf.set_text_shaping(True, direction="rtl" if arabic and not ltr else "ltr")

    def paragraph(value, size=10, strong=False, ltr=False, gap=1):
        if not _text(value):
            return
        style(size, strong, ltr)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, 5.6, str(value), align="R" if arabic and not ltr else "L",
                       new_x="LMARGIN", new_y="NEXT")
        if gap:
            pdf.ln(gap)

    def ensure(height):
        if pdf.get_y() + height > pdf.page_break_trigger:
            pdf.add_page()

    def heading(en, ar, size=12):
        ensure(18)
        pdf.ln(2)
        paragraph(t(en, ar), size, strong=True, gap=2)

    def metric(label, value, prominent=False):
        """Value and label are separate cells, avoiding RTL percentage reversal."""
        if value is None:
            return
        ensure(13 if prominent else 9)
        height = 11 if prominent else 8
        y = pdf.get_y()
        pdf.set_fill_color(246, 248, 250)
        pdf.rect(pdf.l_margin, y, pdf.epw, height, style="F")
        entries = [(label, False, pdf.epw * .60), (str(value), True, pdf.epw * .40)]
        if arabic:
            entries.reverse()
        x = pdf.l_margin
        for text, is_value, width in entries:
            pdf.set_xy(x + 2, y)
            style(15 if prominent and is_value else 10, strong=is_value, ltr=is_value)
            pdf.cell(width - 4, height, text, align="C" if is_value else ("R" if arabic else "L"))
            x += width
        pdf.set_xy(pdf.l_margin, y + height + 1)

    def numeric_table(values):
        ensure(20)
        columns = list(reversed(OUTCOMES)) if arabic else list(OUTCOMES)
        width, top = pdf.epw / 3, pdf.get_y()
        for i, (key, en, ar) in enumerate(columns):
            x = pdf.l_margin + i * width
            pdf.set_xy(x, top)
            pdf.set_fill_color(242, 246, 249)
            style(9)
            pdf.cell(width, 7, t(en, ar), align="C", fill=True)
            pdf.set_xy(x, top + 7)
            style(10, strong=True, ltr=True)
            pdf.cell(width, 8, values[key], align="C")
        pdf.set_xy(pdf.l_margin, top + 17)

    def evidence_type(value):
        return {
            "FORWARD_FIXED_REPORT_SCENARIO": t("Ancestor-report scenario", "سيناريو يستند إلى تقرير عن سلف"),
            "PRIOR_ONLY_SCENARIO": t("Prior-assumption scenario", "سيناريو يستند إلى افتراضات إحصائية"),
        }.get(value, t("Research scenario", "سيناريو بحثي"))

    mode = result.get("evidence", "REAL RECORD")
    real = mode == "REAL RECORD"
    pedigree = result["pedigree"]
    identity = pedigree.get("identity_scenario")
    scenarios = result.get("population_scenarios") or {}
    diseases = result.get("diseases") or {}
    mode_text = {
        "REAL RECORD": t("STUDBOOK RECORDS - RESEARCH ASSESSMENT", "سجلات خيول - تقييم بحثي"),
        "SYNTHETIC": t("SYNTHETIC BENCHMARK - DEMONSTRATION", "بيانات اصطناعية - عرض بحثي"),
        "HYPOTHETICAL": t("HYPOTHETICAL PARENTAL GENOTYPES", "أنماط جينية افتراضية للأبوين"),
    }.get(mode, t("RESEARCH ASSESSMENT", "تقييم بحثي"))
    paragraph(mode_text, 9, strong=True)
    paragraph(t("Arabian horse breeding assessment", "تقرير تقييم تزاوج الخيل العربية"), 18, strong=True)
    paragraph(datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"), 8, ltr=True, gap=3)

    for role, label in (("sire", t("Sire", "الأب")), ("dam", t("Dam", "الأم"))):
        horse = pedigree[role]
        paragraph(label, 10, strong=True, gap=0)
        paragraph("  |  ".join(filter(None, (_text(horse.get("name")), _text(horse.get("id"))))),
                  11, strong=True, ltr=True, gap=0)
        if _text(horse.get("arabic")):
            paragraph(horse["arabic"], 10, gap=0)
        details = []
        if _text(horse.get("registration")):
            details.append("Reg. " + str(horse["registration"]))
        if _number(horse.get("year")):
            details.append(str(int(horse["year"])))
        if _text(horse.get("registry")):
            details.append(str(horse["registry"]))
        paragraph("  |  ".join(details), 8, ltr=True, gap=3)

    heading("Pedigree result", "نتيجة تحليل النسب")
    if _number(pedigree.get("coi")):
        metric(t("Offspring COI from recorded pedigree", "معامل النسل من النسب المسجل"),
               _percent(pedigree["coi"]), prominent=True)
        metric(t("Parental kinship", "قرابة الأبوين"), _percent(pedigree.get("kinship"), 4))
        metric(t("Additive relationship", "معامل العلاقة الإضافية"), _percent(pedigree.get("additive"), 4))
        paragraph(t("The coefficient is conditional on the recorded pedigree and its founder assumptions.",
                    "المعامل مشروط بالنسب المسجل وافتراضات المؤسسين المستخدمة في الحساب."), 9)
        if pedigree.get("assumptions"):
            paragraph(t("Calculation scope:", "نطاق الحساب المسجل:"), 8)
            paragraph(pedigree["assumptions"].replace("unknown founders", "founders with unrecorded ancestry"), 8, ltr=True)
    elif not identity or not _number(identity.get("coi")):
        paragraph(t("Documented ancestor identity links between both parental trees are required for a pedigree-based mating coefficient.",
                    "يتطلب معامل التزاوج المبني على النسب توثيق روابط هوية الأسلاف بين شجرتي الأبوين."), 10)

    if identity and _number(identity.get("coi")):
        metric(t("Conditional offspring COI", "معامل النسل المشروط"), _percent(identity["coi"]), prominent=True)
        paragraph(t("Research scenario - unverified identity matches", "سيناريو بحثي - مطابقة هويات غير موثقة"), 9, strong=True)
        metric(t("Detailed coefficient", "المعامل بتفصيل أكبر"), _percent(identity["coi"], 6))
        metric(t("Independent matrix check", "التحقق بطريقة المصفوفة"), _percent(identity.get("tabular"), 6))
        if _number(identity.get("path_count")):
            metric(t("Independent pedigree paths", "مسارات النسب المستقلة"), identity["path_count"])
        paragraph(t(
            "Matching ANC workbook IDs with matching names are assumed to identify the same ancestors. Other identities remain distinct. Compatible parent links from both four-generation trees are combined; founders with unrecorded ancestry are assumed unrelated and non-inbred. Unmatched aliases, missing ancestry or incorrect IDs may change the result.",
            "يفترض السيناريو أن معرفات الأسلاف المتطابقة في الملف ذات الأسماء المتطابقة تخص الخيول نفسها، وتبقى بقية الهويات منفصلة. تدمج علاقات الأبوين المتوافقة من شجرتي الأجيال الأربعة، ويفترض عدم قرابة المؤسسين الذين لا تسجل أنسابهم وعدم زواج الأقارب لديهم. قد تغير الأسماء البديلة أو الأنساب الناقصة أو المعرفات الخاطئة النتيجة."
        ), 9)
        paragraph(t("Documented identity evidence is still required. This scenario is not used for clinical risk, ML classification or partner ranking.",
                    "ما زال توثيق أدلة الهوية مطلوبا. لا يستخدم هذا السيناريو لتحديد الخطر السريري أو تصنيف التعلم الآلي أو ترتيب شركاء التزاوج."), 9)
        for field, en, ar in (("matched_ids", "Assumed shared IDs", "معرفات الأسلاف المفترضة"),
                              ("review_ids", "IDs with review records", "معرفات لها سجلات مراجعة")):
            if identity.get(field):
                paragraph(t(en, ar), 8, strong=True, gap=0)
                paragraph(", ".join(identity[field]), 8, ltr=True)
    elif identity:
        paragraph(t("The requested identity scenario needs further pedigree review.",
                    "يتطلب سيناريو الهوية المطلوب مراجعة إضافية لأدلة النسب."), 9)
        reason = _text(identity.get("reason"))
        if reason:
            translated = {
                "No repeated workbook ancestor IDs; no conditional match established.": "لا توجد معرفات أسلاف متكررة بين الشجرتين لبناء هذا السيناريو.",
                "Blocked, special local certificate, or unsupported pedigree status.": "حالة أحد السجلين محجوبة أو تستند إلى شهادة محلية خاصة أو لا يدعمها هذا السيناريو.",
                "Invalid local pedigree.": "تحتاج البنية المسجلة لشجرة النسب إلى تصحيح.",
                "Parent-role conflict under proposed identities.": "توجد أدوار أبوية متعارضة في الهويات المفترضة.",
                "Proposed identity merge produces an invalid pedigree.": "ينتج عن دمج الهويات المفترضة نسب غير صالح للحساب.",
            }.get(reason)
            paragraph(translated if arabic and translated else reason, 9, ltr=not (arabic and translated))

    completeness = pedigree.get("completeness") or []
    if any(_number(v) for v in completeness):
        heading("Pedigree coverage", "اكتمال مواضع النسب", 11)
        for role, value in zip((t("Sire", "الأب"), t("Dam", "الأم")), completeness):
            if _number(value):
                metric(role, f"{value:.2f}%")
    ranged = {c: _ranges(scenarios.get(c) or {}) for c in CODES}
    if real and not any(_distribution(r) for r in diseases.values()):
        evidence_note = t("Variant-specific parental laboratory results are not established by this assessment. ",
                          "لا يثبت هذا التقييم نتائج فحوصات معملية خاصة بالمتغيرات الجينية للأبوين. ")
        if any(ranged.values()):
            evidence_note += t("The genetic values below are conditional research scenarios.",
                               "القيم الوراثية أدناه سيناريوهات بحثية مشروطة.")
        else:
            evidence_note += t("A genetic estimate requires supported parental genotype inputs or explicitly documented research distributions.",
                               "يتطلب التقدير الوراثي أنماطا جينية مدعومة بالأدلة للأبوين أو توزيعات بحثية موثقة الافتراضات.")
        paragraph(evidence_note, 9, strong=True)

    if any(ranged.values()):
        pdf.add_page()
        heading("Conditional research genotype ranges", "نطاقات وراثية بحثية مشروطة", 16)
        paragraph(t("These are not DNA test results, measured clinical risks or confidence intervals. The ranges allow every dependence structure consistent with the supplied parental research distributions. Each outcome has its own minimum and maximum; the endpoints need not occur together.",
                    "هذه القيم ليست نتائج فحوصات الحمض النووي أو مخاطر سريرية مقاسة أو فترات ثقة. تسمح النطاقات بكل صور الاعتماد المتوافقة مع التوزيعات البحثية المقدمة للأبوين. لكل ناتج حده الأدنى والأعلى، وقد لا تتحقق الحدود معا."), 9)
        for code in CODES:
            row, bounds = scenarios.get(code) or {}, ranged[code]
            if bounds is None:
                paragraph(t(f"{code}: parental research distributions are required.", f"يتطلب {code} توزيعات بحثية للأبوين."), 9)
                continue
            ensure(50 if row.get("assumption") else 32)
            paragraph(code, 11, strong=True, ltr=True)
            numeric_table({key: f"{_percent(pair[0], 4)} - {_percent(pair[1], 4)}" for key, pair in bounds.items()})
            evidence = row.get("parent_evidence") or {}
            if evidence:
                paragraph(t("Sire: ", "الأب: ") + evidence_type(evidence.get("sire", {}).get("scenario_type"))
                          + " / " + t("Dam: ", "الأم: ") + evidence_type(evidence.get("dam", {}).get("scenario_type")), 8)
            if row.get("assumption") and _distribution(row):
                paragraph(t("Optional estimate assuming independent parental genotypes:",
                            "تقدير اختياري بافتراض استقلال النمطين الجينيين للأبوين:"), 8)
                numeric_table({key: _percent(row[key], 4) for key, _, _ in OUTCOMES})
        paragraph(t("OAAM1 covers the studied variant only, not every form of OAAM. Shared ancestry may invalidate an optional independence assumption.",
                    "يشمل اختبار OAAM1 المتغير الجيني المدروس فقط، ولا يستبعد كل صور OAAM. وقد يبطل النسب المشترك افتراض الاستقلال الاختياري."), 9)
    else:
        complete = {c: diseases[c] for c in CODES if c in diseases and _distribution(diseases[c])}
        if complete:
            heading("Inheritance from supplied genotypes", "الوراثة وفق الأنماط الجينية المقدمة", 14)
            paragraph(t("Probabilities describe the supplied genotypes within this analysis mode. Synthetic and hypothetical inputs are demonstrations, not laboratory results.",
                        "تصف الاحتمالات الأنماط الجينية المقدمة ضمن وضع التحليل المختار. المدخلات الاصطناعية والافتراضية أمثلة بحثية وليست نتائج معملية."), 9)
            for code, row in complete.items():
                ensure(28)
                paragraph(code, 11, strong=True, ltr=True)
                numeric_table({key: _percent(row[key], 4) for key, _, _ in OUTCOMES})
        missing = [c for c in CODES if c not in complete]
        if missing and not real:
            paragraph(t("Supply both parental genotypes to calculate: ", "أدخل النمطين الجينيين للأبوين لحساب: ") + ", ".join(missing), 9)

    if not real:
        tier = result.get("screening")
        if tier in {"LOW", "MEDIUM", "HIGH"}:
            heading("Research classification", "التصنيف البحثي", 11)
            paragraph(t("Mathematical demonstration tier: ", "فئة العرض بالقواعد الرياضية: ") + tier, 9)
        model = result.get("model") or {}
        if mode == "SYNTHETIC" and model.get("label") in {"LOW", "MEDIUM", "HIGH"}:
            paragraph("Random Forest: " + model["label"], 10, ltr=True)
            paragraph(t("This model summarizes synthetic rule-based labels; it is not a clinical prediction.",
                        "يلخص النموذج فئات اصطناعية مشتقة من قواعد حسابية، ولا يمثل تنبؤا سريريا."), 9)
            if _text(model.get("version")):
                paragraph(model["version"], 8, ltr=True)
        elif mode == "SYNTHETIC":
            paragraph(t("The model input requirements are not met for this pairing.", "لم تستوف مدخلات هذا الزوج متطلبات تصنيف النموذج."), 9)

    heading("Disease reference sources", "المصادر المرجعية للأمراض", 10)
    for code in CODES:
        source = _text((disease_refs.get(code) or {}).get("P3_Reference_Source"))
        if source:
            paragraph(code + "  " + source, 8, ltr=True, gap=0)
    if _text(result.get("dataset_sha256")):
        paragraph(t("Dataset fingerprint (SHA-256)", "بصمة إصدار البيانات (SHA-256)"), 8, gap=0)
        paragraph(result["dataset_sha256"], 7, ltr=True)
    paragraph(t("Academic research prototype. Review pedigree identities and obtain variant-specific parental laboratory evidence before a breeding decision.",
                "نموذج أولي للبحث الأكاديمي. راجع هويات الأسلاف واحصل على أدلة معملية خاصة بالمتغيرات الجينية للأبوين قبل قرار التزاوج."), 9)
    return {"filename": "breeding-assessment-" + language + ".pdf",
            "base64": base64.b64encode(bytes(pdf.output())).decode("ascii")}
