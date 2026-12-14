import {decimalPlaces} from "./preferences";
import { tr, uiLanguage } from "./locale";
import {useState} from "react";
import {Selector, Notice, horseLabel} from "./Pedigree";
import {useResearch, percent, type Profile,type Horse} from "./data";
import {request} from "./session";
import {clinicalEvidenceLabel, recordStatus} from "./evidenceLabels";

export function PartnerDiscovery(){
  const [uid,choose]=useState(""),[query,search]=useState(""),[page,offset]=useState(0),[second,compare]=useState("");
  const list=useResearch<{total:number;basis:string;items:(Horse&{completeness:number;offspring_coi:number|null;pair_status:string;identity_scope?:string;documented_count:number;clinical_count:number;reported_count:number})[]}>(uid?"partners/"+encodeURIComponent(uid)+"?q="+encodeURIComponent(query)+"&offset="+page:null);
  const left=useResearch<Profile>(uid?"horses/"+encodeURIComponent(uid):null);
  const right=useResearch<Profile>(second?"horses/"+encodeURIComponent(second):null);
  return <section className="rs-panel"><Selector title={tr("Partner discovery")} selected={uid} onPick={id=>{choose(id);offset(0);compare("")}}/>
    {uid&&<><label>{tr("Search candidates")}<input value={query} onChange={e=>{search(e.target.value);offset(0)}}/></label>
    {!list.data?<Notice error={list.error}/>:<><p>{tr(list.data.basis)}</p>
    {list.data.items.length===0&&<p>{tr("No matching candidates.")}</p>}
    {list.data.items.map(h=><div className="rs-candidate" key={h.id}><button onClick={()=>compare(h.id)}>{horseLabel(h)} · {h.id}</button><span>{tr("Pedigree completeness")} <bdi>{h.completeness.toFixed(decimalPlaces())}%</bdi></span><span>{tr("Expected offspring COI")} · {tr(h.pair_status)} {h.identity_scope==="Documented"&&(uiLanguage()==="ar"?"· هويات موثقة":"· Documented identities")} <bdi>{h.offspring_coi==null?"—":Number((100*h.offspring_coi).toFixed(7))+"%"}</bdi><small> · {tr("Documented matches")} {h.documented_count} · {tr("Clinical")} {h.clinical_count}/4 · {tr("Ancestor reports")} {h.reported_count}/4</small></span></div>)}
    <button disabled={!page} onClick={()=>offset(page-20)}>{tr("Previous")}</button><button disabled={page+20>=list.data.total} onClick={()=>offset(page+20)}>{tr("Next")}</button></>}
    {left.data&&right.data&&<><h2>{tr("Horse comparison")}</h2><div className="rs-stats">{[left.data,right.data].map(p=><section key={p.horse.id}><h3>{horseLabel(p.horse)}</h3><p>{recordStatus(p.horse.registration, "Registration number not recorded")} · {recordStatus(p.horse.registry, "Registration source not recorded")}</p><p>{p.eligible} / {p.total} {tr("pedigree positions · F")} {percent(p.individual.coi, "Pedigree evidence review required")}</p><p>{recordStatus(p.individual.status, "Review the pedigree evidence")}</p>{Object.entries(p.clinical).map(([c,s])=><p key={c}>{c} · {clinicalEvidenceLabel(s)} {tr("· Scenario P(affected)")} {percent(p.genetic_scenarios?.[c]?.P_Affected, "Research distribution required")}</p>)}</section>)}</div><p>{tr("Cross-horse kinship requires documented common identity evidence.")}</p></>}
    </>}
  </section>
}

export function PdfButtons({body}:{body:string}){
  const [error,setError]=useState(""),[busy,setBusy]=useState(false);
  async function download(lang:string){
    setBusy(true);setError("");
    try{
      const data=await request<{base64:string;filename:string}>("/research/reports/breeding?language="+lang,{method:"POST",body});
      const bytes=Uint8Array.from(atob(data.base64),c=>c.charCodeAt(0));
      const url=URL.createObjectURL(new Blob([bytes],{type:"application/pdf"}));const a=document.createElement("a");a.href=url;a.download=data.filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
    }catch(e){setError(e instanceof Error?e.message:tr("Report unavailable"))}finally{setBusy(false)}
  }
  return <div className="rs-report-actions"><button disabled={busy} onClick={()=>download("en")}>{tr("Download PDF · English")}</button> <button disabled={busy} onClick={()=>download("ar")}>تحميل التقرير بالعربية</button>{error&&<Notice error={error}/>}</div>
}

export function AdminReview(){
 const [uid,select]=useState(""),[category,choose]=useState("pedigree"),[proposal,edit]=useState(""),[reference,cite]=useState(""),[message,status]=useState(""),[revision,refresh]=useState(0);
 const history=useResearch<{id:string;horse_id:string;record:{proposal:string;status:string}}[]>("admin/review?refresh="+revision);
 return <section className="rs-panel"><h2>{tr("Administrative evidence review")}</h2><Selector title={tr("Record under review")} selected={uid} onPick={select}/>
 <form onSubmit={async e=>{e.preventDefault();try{await request("/research/admin/review",{method:"POST",body:JSON.stringify({horse_id:uid,category,proposal,evidence_reference:reference})});status("Submitted for review");edit("");refresh(v=>v+1)}catch(e){status(String(e))}}}>
 <label>{tr("Review type")}<select value={category} onChange={e=>choose(e.target.value)}>{["pedigree","identity","genetic_test","horse_record"].map(k=><option value={k} key={k}>{tr(k)}</option>)}</select></label>
 <label>{tr("Proposed correction")}<textarea required minLength={4} maxLength={1500} value={proposal} onChange={e=>edit(e.target.value)}/></label>
 <label>{tr("Evidence reference")}<input required minLength={2} maxLength={300} value={reference} onChange={e=>cite(e.target.value)}/></label><button disabled={!uid}>{tr("Submit review")}</button><p role="status">{tr(message)}</p></form>
 <h3>{tr("Review history")}</h3>{history.data?.map(r=><p key={r.id}>{r.horse_id} · {recordStatus(r.record.status)} · {r.record.proposal}</p>)}{history.error&&<Notice error={history.error}/>}</section>
}
