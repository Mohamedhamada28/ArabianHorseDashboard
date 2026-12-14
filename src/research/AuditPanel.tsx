import { useState } from "react";

// Pinned offline run. Only aggregate counts and public source links reach the client.
const budgets = [10,25,50,100];
const counts = {"context":[[1,6],[1,10],[4,16],[4,26]],"frequency":[[0,0],[0,1],[0,2],[0,7]],"hybrid":[[3,0],[4,5],[4,13],[4,25]],"iforest":[[2,1],[2,7],[3,13],[4,26]],"knn":[[0,0],[2,7],[3,14],[4,25]],"lof":[[0,0],[0,0],[1,3],[3,15]],"no_frequency":[[0,0],[3,3],[4,13],[4,27]],"no_registry":[[0,0],[2,7],[3,15],[4,24]],"ocsvm":[[2,4],[2,7],[3,15],[4,23]],"rules":[[3,0],[4,3],[4,7],[4,14]]};
const findings: [string,string,string,string[]][] = [["ANC-00131","DF Halifa","Al Lahab / Al Lahas",["https://eahs.ae/horseDetails?horseId=12f8d4c4-c350-4808-8fb3-b383e1662cd4","https://www.arabianessence.tv/events/the-1st-sharjah-kalba-arabian-horse-festival/224/horses/sg-rowadah/74283/","https://www.arabianessence.tv/horses/sg-labib-ae/73792/"]],["ANC-00803","AB Nastrapsy","Nastrada / Z Nastrada",["https://kaahc.gov.sa/sites/default/files/2024-04/VOL.%2098_compressed.pdf#page=191","https://www.arabianessence.tv/events/the-arabian-horse-show-for-local-breeders-2026/1064/horses/exagon-os/34432/","https://arabigan.com/wp-content/uploads/2013/09/anc1b-1.pdf#page=2"]],["ANC-01521","JJ Salina","5852 · ANC-01521 / ANC-04151",["https://eahs.ae/horseDetails?horseId=26ab390c-04fc-413d-86fa-5b39d7cae46d&title=JJ+SALINA","https://www.arabianessence.tv/horses/jj-salina/1646/"]],["ANC-03309","El Nabila B","218 Elf Layla Walayla B / Elf Layla Walayla B",["https://arablo.hu/wp-content/uploads/2011/10/el-nabila-b-ahw-07-2009-pedigree.pdf#page=2","https://www.rosecityarabians.com/breeding-program/titan-as","https://thebestin.show/animals/atticus-enb/"]]];
const fmt=(v:number)=>Number(v.toFixed(1))+"%";

export function AuditPanel({m,ar}:{m:Record<string,number>,ar:boolean}) {
  const [j,setJ]=useState(1);
  const k=budgets[j];
  const t=(en:string,arabic:string)=>ar?arabic:en;
  const methods:[keyof typeof counts,string][]=[
    ["rules",t("Registry rules","قواعد السجل")],["hybrid",t("Rules + kNN","القواعد مع kNN")],
    ["frequency",t("Rarity","الندرة")],["knn","kNN"],["iforest","Isolation Forest"],
    ["lof","Local Outlier Factor"],["ocsvm","One-Class SVM"]
  ];
  if(m.total!==6031) return null;
  return <section className="rs-panel audit-panel" aria-labelledby="audit-results">
    <span className="rs-tag">{t("Pedigree audit · P5","تدقيق الأنساب · P5")}</span>
    <h2 id="audit-results">{t("Registry rules remain the primary check","قواعد السجل هي الأساس")}</h2>
    <p>{t("Rules caught all four documented conflicts in the independent panel. AI found no additional confirmed conflict and remains experimental. It cannot change identities.","رصدت القواعد التعارضات الأربعة الموثقة في عينة التقييم. لم يكتشف الذكاء الاصطناعي تعارضًا إضافيًا مؤكدًا، ويقتصر دوره التجريبي على ترتيب المراجعة دون تغيير الهويات.")}</p>
    <div className="audit-grid">
      <div><strong>{t("6,031 identities scored","تقييم ٦٬٠٣١ هوية")}</strong><p>{t("244 flagged by the full rules, including registration checks.","رشحت القواعد الكاملة ٢٤٤ هوية، بما فيها تعارضات التسجيل.")}</p></div>
      <div><strong>{t("50 / 317 adjudicated · 15.8%","حُسمت ٥٠ من ٣١٧ حالة · ١٥٫٨٪")}</strong><p>{t("4 conflicts, 46 supported parent pairs, 267 unresolved.","٤ تعارضات و٤٦ زوجًا من الآباء تؤيدهم الأدلة و٢٦٧ حالة غير محسومة.")}</p></div>
    </div>
    <label>{t("Review budget","عدد المراجعات")}{" "}
      <select value={j} onChange={e=>setJ(Number(e.target.value))}>{budgets.map((v,i)=><option key={v} value={i}>{v}</option>)}</select>
    </label>
    <div style={{overflowX:"auto",maxWidth:"100%"}}>
      <table style={{minWidth:680,width:"100%",textAlign:"start",fontVariantNumeric:"tabular-nums"}}>
        <thead><tr>{[t("Method","الطريقة"),t("Hits","مؤكد"),t("Normal","سليم"),t("Open","معلق"),t("Coverage","التغطية"),t("Precision bounds","حدود الدقة")+" @"+k,t("Reviews / hit","مراجعات لكل تعارض")].map(x=><th style={{padding:"10px 5px",textAlign:"start"}} key={x}>{x}</th>)}</tr></thead>
        <tbody>{methods.map(([id,name])=>{
          const [h,n]=counts[id][j];
          return <tr key={id} style={{fontWeight:id==="rules"?700:400}}>
            {[name,h,n,k-h-n,fmt(100*(h+n)/k),fmt(100*h/k)+" – "+fmt(100*(k-n)/k),h?Number((k/h).toFixed(2)):"—"].map((v,i)=>
              <td style={{padding:"8px 5px",borderTop:"1px solid #849b9638"}} key={i}><bdi>{v}</bdi></td>)}
          </tr>
        })}</tbody>
      </table>
    </div>
    <small>{t("Bounds allow every open case to be either correct or anomalous. Normal applies only to the reviewed parent pair. At budgets above 17 the rules list fills unused slots by a fixed tie order. No reliable error rate, time saving or clinical inference follows.","تفترض الحدود أن الحالات المعلقة قد تكون سليمة أو متعارضة. السلامة تخص علاقة الوالدين المراجعة فقط. بعد ١٧ حالة تستخدم القواعد ترتيبًا ثابتًا لملء الأماكن المتبقية. لا نستنتج معدل خطأ أو توفير وقت أو نتيجة طبية.")}</small>
    <details><summary>{t("Four conflicts and their sources","التعارضات الأربعة ومصادرها")}</summary>
      {findings.map(([id,name,claim,urls])=><p key={id}><strong>{name}</strong> <bdi>{id} · {claim}</bdi>{" "}{urls.map((url,i)=><a key={url} target="_blank" rel="noreferrer" href={url}>[{i+1}] </a>)}</p>)}
    </details>
    <details><summary>{t("Why these scores are experimental","تفسير الدرجات التجريبية")}</summary>
      <p>{t("kNN measures the mean distance to five development identities. In ANC-02326, minority parent claims contributed 31.59 of 33.57 distance units. The identity is unresolved. Distance is not a probability.","يقيس kNN متوسط المسافة إلى أقرب خمس هويات تدريبية. في ANC-02326 ساهم اختلاف ترشيحات الآباء الأقل شيوعًا بمقدار ٣١٫٥٩ من ٣٣٫٥٧. ما زالت الهوية معلقة. المسافة ليست احتمالًا.")}</p>
      <p>{t("20 folds checked. Zero overlap of known identity, direct family, alias, EAHS number or pedigree root within each split. Scaling used training records only. Missing ancestry may hide relatedness.","فحصنا ٢٠ تقسيمًا دون تداخل موثق للهوية أو العائلة المباشرة أو الاسم البديل أو رقم التسجيل أو شجرة الأصل داخل كل تقسيم. استُخدمت بيانات التدريب وحدها لتوحيد المقاييس. قد تخفي الأنساب الناقصة قرابة إضافية.")}</p>
      <p>{t("Random Forest is a historical synthetic benchmark only. Earlier kNN and narrow rules each found 12 of 12 previously selected cases.","الغابة العشوائية تجربة تاريخية ببيانات اصطناعية فقط. رصد النموذج السابق والقواعد المحدودة ١٢ حالة من ١٢ اختيرت مسبقًا.")}</p>
    </details>
  </section>
}
