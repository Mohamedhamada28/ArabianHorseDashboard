import {useState} from "react";
import {useResearch} from "./data";

type Census = {total:number;calculable:number;documented:number};
export type Registry = {
  split_groups:number;split_mappings:number;root_links:number;parent_corrections:number;
  groups:number;canonical:number;verified:number;resolved:number;audits:number;
  supported:number;mappings:number;edges:number;corrected:number;duplicates:number;
  dispositions:Record<string,number>;pairs?:{before:Census;after:Census}
};
type Entry = {
  root_id?:string;dob?:string;published_id?:string;occurrences?:number;sample?:string[];
  audit?:number;uid?:string;local?:string;name?:string;english?:string;arabic?:string;
  canonical?:string;authority?:string;registration?:string;birth_year?:string;role?:string;
  aliases?:string[];parents?:Array<string|null>;roots?:number;status?:string;
  claim?:string;issue?:string;disposition?:string;reason?:string;sources:string[];pages?:number[]
};

export function RegistryPanel({m,ar}:{m:Registry;ar:boolean}){
  const t=(en:string,arabic:string)=>ar?arabic:en;
  const [audit,setAudit]=useState(false),[q,search]=useState(""),[offset,page]=useState(0);
  const {data,error}=useResearch<{items:Entry[];total:number}>(
    "registry?audit="+audit+"&offset="+offset+"&q="+encodeURIComponent(q));
  const metrics=[
    [t("Groups screened","المجموعات المفحوصة"),m.groups],
    [t("Distinct records after merges","سجلات بعد الدمج"),m.canonical],
    [t("EAHS verified","موثقة من الجمعية الإماراتية"),m.verified],
    [t("Resolved audits","حالات حُسمت"),m.resolved+" / "+m.audits],
    [t("Unresolved","غير محسومة"),m.dispositions.Unresolved],
    [t("Original retained","احتُفظ بالأصل"),m.dispositions["Original claim retained"]],
    [t("Cross-tree identities","هويات مشتركة"),m.supported],
    [t("Tree mappings","روابط عبر الأشجار"),m.mappings],
    [t("Parent conflicts corrected","تعارضات الأبوة المصححة"),m.parent_corrections],
    [t("Root identities linked","خيول مرتبطة بهويات أجداد"),m.root_links],
    [t("Homonym groups split","مجموعات فُصلت لتشابه الأسماء"),m.split_groups],
    [t("Occurrences assigned after splitting","مواضع محددة بعد الفصل"),m.split_mappings],
    [t("Merged ID pairs","أزواج معرّفات دُمجت"),m.duplicates],
    [t("Supported edges","علاقات موثقة"),m.edges]
  ];
  return <section className="rs-panel" style={{overflowWrap:"anywhere",minWidth:0}}>
    <h2>{t("Global identity registry","سجل الهويات الموحّد")}</h2>
    <div className="rs-stats">{metrics.map(([label,n])=><section key={label}><small>{label}</small><h3>{n}</h3></section>)}</div>
    {m.pairs&&<>
      <h3>{t("Real matings","التزاوجات الحقيقية")} · {m.pairs.after.total.toLocaleString("en-US")}</h3>
      {(["before","after"] as const).map(k=><p key={k}>
        <strong>{k==="before"?t("Before","قبل"):t("After","بعد")}</strong> · {t("Calculable including provisional matches","قابلة للحساب بما فيها المطابقات الافتراضية")} {m.pairs![k].calculable}
        {" · "}{t("All matches documented","كل المطابقات موثقة")} {m.pairs![k].documented}</p>)}
      <p>{t("COI is limited to the recorded four generations. Unrecorded founders are assumed unrelated and non-inbred.","الحساب محدود بأربعة أجيال ويفترض عدم القرابة أو التزاوج الداخلي لدى المؤسسين مجهولي النسب.")}</p>
    </>}
    <p>{t("Verified means EAHS number, normalized name and both parents agree. Family-only decisions never fill missing local positions automatically.","التوثيق من الجمعية يتطلب تطابق الرقم والاسم بعد توحيد الكتابة والأبوين. قرارات العائلة وحدها لا تملأ المواضع المحلية الناقصة تلقائيًا.")}</p>
    <p>{t("Only documented occurrences enter the shared graph. Local IDs and rejected claims remain searchable.","الرسم الموحّد يشمل المواضع المدعومة فقط. يمكن البحث في المعرّفات المحلية والادعاءات المستبعدة.")}</p>
    <label><input type="checkbox" checked={audit} onChange={e=>{setAudit(e.target.checked);page(0);search("")}}/> {t("Browse audit decisions","عرض قرارات التدقيق")}</label>
    <p><input type="search" value={q} style={{width:"100%",maxWidth:"36rem"}} placeholder={t("Name, ID, number or status","الاسم أو المعرّف أو الرقم أو الحالة")} onChange={e=>{search(e.target.value);page(0)}}/></p>
    {error&&<p>{String(error)}</p>}
    {data&&<>
      {data.items.map(r=><details key={r.audit??r.local}>
        <summary><bdi>{r.audit?"#"+r.audit+" · "+r.uid:r.local} · {(ar&&r.arabic)||r.name||r.english||r.arabic} · {r.disposition||r.status}</bdi></summary>
        {r.audit?<><p>{r.issue} · {r.claim}</p><p>{r.reason}</p>{!!r.occurrences&&<p>{t("Archive positions","مواضع الأرشيف")} · {r.occurrences} · <bdi>{r.sample?.join(" · ")}</bdi></p>}{!!r.pages?.length&&<p>{t("El Zahraa · candidate pages","الزهراء · صفحات مرشحة")} · {r.pages.join(", ")}</p>}</>:
        <><p><bdi>{[r.canonical,r.authority,r.registration,r.published_id,r.dob||r.birth_year,r.role,r.root_id,...(r.aliases||[])].filter(Boolean).join(" · ")}</bdi></p>
        <p>{t("Supported trees","أشجار مدعومة")} {r.roots} · {t("Sire","الأب")} {r.parents?.[0]||"—"} · {t("Dam","الأم")} {r.parents?.[1]||"—"}</p></>}
        {r.sources.filter(Boolean).map((s,i)=><p key={i}>{s.startsWith("https://")?<a style={{color:"inherit",textDecoration:"underline"}} href={s} target="_blank" rel="noreferrer">{t("Source","المصدر")} {i+1} · {s.split("/")[2]}</a>:s}</p>)}
      </details>)}
      <p><button disabled={!offset} onClick={()=>page(offset-10)}>{t("Previous","السابق")}</button> <bdi>{data.total?offset+1:0}–{offset+data.items.length} / {data.total}</bdi> <button disabled={offset+10>=data.total} onClick={()=>page(offset+10)}>{t("Next","التالي")}</button></p>
    </>}
  </section>
}
