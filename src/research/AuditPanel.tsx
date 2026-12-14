export function AuditPanel({m,ar}:{m:Record<string,number>, ar:boolean}){
  const t=(en:string,arabic:string)=>ar?arabic:en;
  return <section className="rs-panel audit-panel">
    <span className="rs-tag">{t("Pedigree audit","تدقيق النسب")} · {m.audits}</span>
    <h2>{t("Which conflicts did kNN find?","ما التعارضات التي رصدها kNN؟")}</h2>
    <p>{t("Parent claims reviewed against published sources","هويات راجعنا نسبها بمصادر منشورة")} · {m.reviewed} / {m.total}</p>
    <div className="audit-grid">
      {[[t("Audit rules","قواعد التدقيق"),m.rule_hits,m.rules],[t("5 nearest neighbors","أقرب ٥ جيران"),m.hits,m.flagged]].map(([title,hits,count])=>
        <div key={title}><strong>{title}</strong><h3><bdi>{hits} / {m.reviewed}</bdi> {t("found","تم رصدها")}</h3>
        <small>{count} {t("identities flagged overall","هوية مرشحة للمراجعة إجمالًا")}</small></div>)}
    </div>
    <p>{t("Additional reviewed conflicts found by kNN","تعارضات إضافية مؤيدة بالمصادر اكتشفها النموذج")} · {m.extra}</p>
    <p>{t("The reviewed cases came from the original audit. Without independently reviewed negatives, these counts cannot estimate accuracy or false alarms. Use scores for review priority only.","الحالات المدعومة بمصادر اختيرت من التدقيق الأصلي. لا توجد عينة مستقلة من السجلات السليمة لحساب الدقة أو الإنذارات الكاذبة. الدرجة لترتيب المراجعة فقط.")}</p>
    <details><summary>{t("Features, scores and evidence","الخصائص والدرجات والأدلة")}</summary>
      <p>{t("Before P7 corrections, we grouped occurrences by ID, normalized names with Unicode NFKC, case folding and spacing, and counted trees, distinct names, roles, sires and dams. Tree, sire and dam counts use ln(1 + count). Rules flag multiple names, roles or parents on one side.","جمعنا سجلات ما قبل تصحيحات P7 حسب المعرّف، ووحّدنا كتابة الأسماء والمسافات وحالة الحروف. حسبنا عدد الأشجار والأسماء المختلفة وأدوار النسب والآباء والأمهات. استخدمنا اللوغاريتم الطبيعي للعدد زائد واحد للأشجار والآباء والأمهات. القواعد ترصد تعدد الأسماء أو الأدوار أو اختلاف الأب أو الأم.")}</p>
      <p>{t("The anomaly score is the mean Euclidean distance to five other identities. Larger means more unusual. Reviewed IDs and their candidate parents were excluded from the reference set. The highest 5% of reference scores set the threshold, including ties.","الدرجة متوسط المسافة الإقليدية لأقرب خمس هويات أخرى. ارتفاعها يعني إن السجل أقل شيوعًا. استبعدنا الهويات المراجعة والآباء والأمهات المرشحين من مجموعة المقارنة. الحد مأخوذ من أعلى ٥٪ من الدرجات مع احتساب التعادلات.")}</p>
      <p>{t("Reference size","حجم مجموعة المقارنة")} · {m.reference} — {t("Threshold","الحد")} · {m.threshold}</p>
      <p>{t("Identities supported in multiple trees","هويات بأدلة في أكثر من شجرة")} · {m.documented}</p>
      <p>{t("Trees with evidence at every occurrence","أشجار بأدلة لكل ظهور")} · GAZAL AL SHAQAB {m.gazal} · PADRONS PSYCHE {m.psyche}</p>
      <p>{t("Random Forest remains a historical synthetic rule benchmark. It makes no clinical prediction.","الغابة العشوائية تجربة تاريخية لمحاكاة القواعد على بيانات اصطناعية، ولا تقدم تنبؤًا سريريًا.")}</p>
    </details>
  </section>
}
