import { useEffect, useState, type FormEvent } from "react";
import { Notice, Selector } from "./Pedigree";
import { request } from "./session";
import { tr, uiLanguage } from "./locale";

type Item = {id: string; name: string};
type Profile = Item & {sex: string; dob: string; photo: string | null; parents: Partial<Record<"Sire"|"Dam", Item>>};
const label = (en: string, ar: string) => uiLanguage() === "ar" ? ar : en;

function useTeam<T>(path: string | null) {
  const [result, set] = useState<{path: string; data?: T; error?: string}>();
  useEffect(() => {
    if (!path) return;
    const abort = new AbortController();
    request<T>(path, {signal: abort.signal}).then(data => {
      if (!abort.signal.aborted) set({path, data});
    }).catch(() => {
      if (!abort.signal.aborted) set({path, error: label("Could not load profiles.", "تعذّر تحميل الملفات.")});
    });
    return () => abort.abort();
  }, [path]);
  return result?.path === path ? result : undefined;
}

function TeamPicker({title, value, pick, role="all"}: {title:string; value:string; pick:(id:string)=>void; role?:string}) {
  const [q, search] = useState(""), [offset, page] = useState(0);
  const result = useTeam<{items:Item[]; more:boolean}>(`/team-horses?q=${encodeURIComponent(q)}&role=${role}&offset=${offset}`);
  return <div className="rs-selector"><label>{title}<select aria-label={title} value={value} onChange={e=>pick(e.target.value)}>
    <option value="">{tr("Choose a horse")}</option>
    {value && !result?.data?.items.some(h=>h.id===value) && <option>{value}</option>}
    {result?.data?.items.map(h=><option key={h.id} value={h.id}>{h.name} · {h.id}</option>)}
  </select></label><label>{tr("Optional search")}<input maxLength={160} value={q} onChange={e=>{search(e.target.value);page(0)}}/></label>
  {!result?.data ? <Notice error={result?.error}/> : !result.data.items.length ? <small>{tr("No matching horses")}</small> : null}
  {(offset>0 || result?.data?.more) && <div><button type="button" disabled={!offset} onClick={()=>page(offset-40)}>{tr("Previous")}</button>
    <button type="button" disabled={!result?.data?.more} onClick={()=>page(offset+40)}>{tr("Next")}</button></div>}</div>;
}

function ParentField({role}: {role:"sire"|"dam"}) {
  const [mode, change] = useState("unknown"), [id,pick] = useState("");
  const title = role==="sire" ? label("Sire (Father)","الأب") : label("Dam (Mother)","الأم");
  return <fieldset><legend>{title}</legend><select aria-label={title} value={mode} onChange={e=>{change(e.target.value);pick("")}}>
    <option value="unknown">{label("Unknown","غير معروف")}</option><option value="stud">{label("Select from studbook","اختيار من سجل الخيل")}</option>
    <option value="team">{label("Select a team profile","اختيار من خيول الفريق")}</option><option value="name">{label("Enter a name","إدخال الاسم")}</option>
  </select>{mode==="name" && <label>{label("Unverified parent name","اسم غير موثّق")}<input name={role+"_name"} maxLength={300} required pattern=".*\S.*"/></label>}
  {mode==="stud" && <Selector title={title+" · "+label("Studbook","السجل")} role={role} selected={id} onPick={pick}/>}
  {mode==="team" && <TeamPicker title={title+" · "+label("Team profiles","ملفات الفريق")} role={role} value={id} pick={pick}/>}
  {(mode==="team" || mode==="stud") && <input type="hidden" name={role+"_id"} value={id}/>}</fieldset>;
}

function AddHorse({open}: {open:(id:string)=>void}) {
  const [busy,wait]=useState(false), [error,fail]=useState("");
  async function submit(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const body=new FormData(e.currentTarget);
    fail("");
    for(const key of ["sire_id","dam_id"]) if(body.has(key) && !body.get(key)){
      fail(label("Select the parent or choose Unknown.","اختر أحد الخيول أو حدّد «غير معروف»."));return;
    }
    const photo=body.get("photo") as File;
    if(!photo.name) body.delete("photo");
    else if(photo.size>5*1024*1024){fail(label("Maximum photo size is 5 MB.","أقصى حجم للصورة ٥ ميجابايت."));return}
    wait(true);
    try {const saved=await request<Profile>("/team-horses",{method:"POST",body});open(saved.id)}
    catch(e){const msg=e instanceof Error?e.message:"";fail(uiLanguage()==="en" ? msg : "تعذّر إنشاء الملف. راجع الاسم والتاريخ وعمر الأبوين وصيغة الصورة وصلاحية الحساب.")}
    finally {wait(false)}
  }
  return <form className="rs-panel team-form" onSubmit={submit}><fieldset disabled={busy}><legend>{label("Horse details","بيانات الحصان")}</legend>
    <div className="rs-selectors"><label>{label("Horse name","اسم الحصان")}<input name="name" required maxLength={300} pattern=".*\S.*"/></label>
    <label>{label("Gender","الجنس")}<select aria-label={label("Gender","الجنس")} name="gender" required defaultValue=""><option value="">{label("Choose","اختر")}</option>
    <option value="Stallion">{tr("Stallion")}</option><option value="Mare">{tr("Mare")}</option></select></label>
    <label>{label("Date of birth","تاريخ الميلاد")}<input name="dob" type="date" required max={new Date().toLocaleDateString("sv-SE")}/></label>
    <label>{label("Horse photo (optional)","صورة الحصان (اختياري)")}<input type="file" name="photo" accept="image/jpeg,image/png"/><small>JPEG / PNG · 5 MB</small></label></div>
    <div className="rs-selectors"><ParentField role="sire"/><ParentField role="dam"/></div>
    {error && <Notice error={error}/>}<button className="gold" disabled={busy}>{label("Create Horse Profile","إنشاء ملف الحصان")}</button>
  </fieldset></form>;
}

function TeamProfile({id}:{id:string}){
  const result=useTeam<Profile>(id?"/team-horses/"+encodeURIComponent(id):null);
  if(!id)return null;
  if(!result?.data)return <Notice error={result?.error}/>;
  const h=result.data;
  return <article className="rs-panel team-profile"><span className="rs-tag">{label("Team submission · Unverified","إدخال الفريق · غير موثّق")}</span><h2><bdi>{h.name}</bdi></h2>
    {h.photo && <img src={"data:image/jpeg;base64,"+h.photo} alt={h.name}/>}
    <p><bdi>{h.id}</bdi> · {tr(h.sex)} · <time>{h.dob}</time></p>
    {(["Sire","Dam"] as const).map(role=><p key={role}><strong>{tr(role)}</strong> · {h.parents[role] ?
      <><bdi>{h.parents[role]?.name}</bdi> <bdi>{h.parents[role]?.id}</bdi> · {label("Unverified reference","مرجع غير موثّق")}</> : label("Unknown","غير معروف")}</p>)}</article>;
}

function AddedHorses({id,pick}:{id:string;pick:(id:string)=>void}) {
  const [query,search]=useState(""), [offset,page]=useState(0);
  const result=useTeam<{items:Item[];more:boolean}>(`/team-horses?q=${encodeURIComponent(query)}&offset=${offset}`);
  return <><section className="rs-panel">
    <h2>{label("Added Horses","الخيول المضافة بواسطة الفريق")}</h2>
    <label>{label("Search by name or internal ID","ابحث بالاسم أو الرقم الداخلي")}<input maxLength={160} value={query}
      onChange={e=>{search(e.target.value);page(0);pick("")}}/></label>
    {!result?.data ? <Notice error={result?.error}/> : <>
      {result.data.items.length ? <ul className="stable-list">{result.data.items.map(h=><li key={h.id}>
        <button aria-pressed={id===h.id} onClick={()=>pick(h.id)}><bdi>{h.name}</bdi> · <bdi>{h.id}</bdi></button>
      </li>)}</ul> : <p>{query ? tr("No matching horses") : label("No team submissions yet.","لم يضف الفريق أي خيول بعد.")}</p>}
      {(offset>0 || result.data.more) && <div><button disabled={!offset} onClick={()=>{page(offset-40);pick("")}}>{tr("Previous")}</button>
        <button disabled={!result.data.more} onClick={()=>{page(offset+40);pick("")}}>{tr("Next")}</button></div>}
    </>}
  </section><TeamProfile id={id}/></>;
}

export function HorseManagement(){
  const [adding,setAdding]=useState(false),[id,pick]=useState("");
  return <><div className="rs-tabs">
    <button aria-pressed={!adding} onClick={()=>setAdding(false)}>{label("Added Horses","الخيول المضافة بواسطة الفريق")}</button>
    <button aria-pressed={adding} onClick={()=>setAdding(true)}>{label("Add Your Horse","إضافة حصان جديد")}</button>
  </div>{adding ? <AddHorse open={uid=>{pick(uid);setAdding(false)}}/> : <AddedHorses id={id} pick={pick}/>}</>;
}
