import {useEffect,useRef,useState,type FormEvent} from "react";
import {ChevronDown,X} from "lucide-react";
import {clearSession,request,type ApiUser} from "./session";

function TeamInvite({ar}:{ar:boolean}) {
 const t=(en:string,arabic:string)=>ar?arabic:en;
 const [code,setCode]=useState(""), [message,notify]=useState(""), [busy,wait]=useState(false);
 async function create(e:FormEvent<HTMLFormElement>) {
   e.preventDefault();
   const email=new FormData(e.currentTarget).get("email");
   wait(true);notify("");
   try {
     const result=await request<{code:string}>("/auth/invitations",{method:"POST",body:JSON.stringify({email})});
     setCode(result.code);
   } catch(err){notify(err instanceof Error?err.message:t("Could not create invitation.","تعذّر إنشاء الدعوة."))}
   finally{wait(false)}
 }
 return <form onSubmit={create}>
   <p>{t("This invitation grants Super Admin access and expires in seven days.","الدعوة بتمنح صلاحية سوبر أدمن وصالحة لمدة ٧ أيام.")}</p>
   <label>{t("Teammate email","بريد الزميل")}<input required type="email" name="email" readOnly={!!code || busy}/></label>
   {code ? <><label>{t("Invitation code","كود الدعوة")}<input readOnly value={code} dir="ltr" onFocus={e=>e.target.select()}/></label>
   <button type="button" onClick={async()=>{try{await navigator.clipboard.writeText(code);notify(t("Copied","تم النسخ"))}catch{notify(t("Select the code and copy it manually.","حدّد الكود وانسخه يدويًا."))}}}>{t("Copy code","نسخ الكود")}</button></> :
   <button disabled={busy}>{t("Create invitation","إنشاء الدعوة")}</button>}
   <p role="status">{message}</p></form>;
}

type Props={user:ApiUser;ar:boolean;dark:boolean;digits:number;compact:boolean;language:(ar:boolean)=>void;theme:(dark:boolean)=>void;precision:(digits:number)=>void;density:(compact:boolean)=>void;exit:()=>void};
export function Account({user,ar,dark,digits,compact,language,theme,precision,density,exit}:Props){
 const [menu,open]=useState(false),[panel,show]=useState<"profile"|"settings"|"invite"|null>(null),[message,notify]=useState(""),[busy,wait]=useState(false);
 const root=useRef<HTMLDivElement>(null),dialog=useRef<HTMLDialogElement>(null),trigger=useRef<HTMLButtonElement>(null);
 const t=(en:string,arabic:string)=>ar?arabic:en;
 useEffect(()=>{if(panel)dialog.current?.showModal()},[panel]);
 useEffect(()=>{if(!menu)return;const outside=(e:PointerEvent)=>{if(!root.current?.contains(e.target as Node))open(false)};
 const escape=(e:KeyboardEvent)=>{if(e.key==="Escape"){open(false);trigger.current?.focus()}};
 document.addEventListener("pointerdown",outside);document.addEventListener("keydown",escape);return()=>{document.removeEventListener("pointerdown",outside);document.removeEventListener("keydown",escape)}},[menu]);
 const select=(p:"profile"|"settings"|"invite")=>{open(false);notify("");show(p)};
 async function change(e:FormEvent<HTMLFormElement>){
 e.preventDefault();const form=e.currentTarget,fields=new FormData(form);
 if(fields.get("new_password")!==fields.get("confirm")){notify(t("Passwords do not match.","كلمتا المرور غير متطابقتين."));return}
 wait(true);try{await request("/auth/password",{method:"POST",body:JSON.stringify({current_password:fields.get("current_password"),new_password:fields.get("new_password")})});form.reset();clearSession();window.dispatchEvent(new Event("arabianhorse:unauthorized"))}
 catch(err){notify(err instanceof Error?err.message:t("Change failed","تعذّر التغيير"))}finally{wait(false)}
 }
 return <div className="account-control" ref={root}><button ref={trigger} className="registry-account" aria-label={t("Account menu","قائمة الحساب")} aria-expanded={menu} onClick={()=>open(!menu)}><span>{user.id==="guest"?t("G","ز"):user.display_name.trim().split(/\s+/).slice(0,2).map(n=>n[0]).join("").toUpperCase()}</span><b>{user.id==="guest"?t("Guest","زائر"):user.display_name}</b><ChevronDown size={14}/></button>
 {menu&&<div className="account-dropdown">{user.roles.includes("super_admin") && <><strong className="rs-tag">SUPER_ADMIN</strong><button onClick={()=>select("invite")}>{t("Invite teammate","دعوة زميل")}</button></>}{user.id!=="guest"&&<button onClick={()=>select("profile")}>{t("My Profile","ملفي الشخصي")}</button>}<button onClick={()=>select("settings")}>{t("Settings","الإعدادات")}</button><button onClick={exit}>{t("Sign out","تسجيل الخروج")}</button></div>}
 {panel&&<dialog ref={dialog} className="account-dialog" aria-labelledby="account-heading" onClose={()=>{show(null);trigger.current?.focus()}}>
 <button className="account-close" aria-label={t("Close","إغلاق")} onClick={()=>dialog.current?.close()}><X size={18}/></button>
 <h2 id="account-heading">{panel==="invite"?t("Invite teammate","دعوة زميل"):panel==="settings"?t("Settings","الإعدادات"):t("My Profile","ملفي الشخصي")}</h2>
 {panel==="invite"?<TeamInvite ar={ar}/>:panel==="profile"?<><p>{t("Account information and security","معلومات الحساب والأمان")}</p><h3>{t("Profile information","بيانات الحساب")}</h3><p>{user.display_name}<br/><bdi>{user.email}</bdi></p>
 <details><summary>{t("Change password","تغيير كلمة المرور")}</summary><form onSubmit={change}>{[["current_password",t("Current password","كلمة المرور الحالية")],["new_password",t("New password (12 characters minimum)","كلمة المرور الجديدة (12 حرفًا على الأقل)")],["confirm",t("Confirm new password","تأكيد كلمة المرور الجديدة")]].map(([name,label])=><label key={name}>{label}<input required type="password" name={name} minLength={name==="current_password"?1:12} maxLength={256} autoComplete={name==="current_password"?"current-password":"new-password"}/></label>)}<button disabled={busy}>{t("Save and sign in again","حفظ ثم تسجيل الدخول مجددًا")}</button><p role="status">{message}</p></form></details><button onClick={()=>select("settings")}>{t("Settings","الإعدادات")}</button></>:<>
 <p>{t("Personalize your research workspace","خصّص مساحة العمل البحثية")}</p><h3>{t("Appearance","المظهر")}</h3>
 <label>{t("Theme","الثيم")}<select value={dark?"dark":"light"} onChange={e=>theme(e.target.value==="dark")}><option value="light">{t("Light","فاتح")}</option><option value="dark">{t("Dark","داكن")}</option></select></label>
 <label>{t("Interface language","لغة الواجهة")}<select value={ar?"ar":"en"} onChange={e=>language(e.target.value==="ar")}><option value="en">English</option><option value="ar">العربية</option></select></label>
 <h3>{t("Research preferences","تفضيلات البحث")}</h3><label>{t("Displayed decimal places","المنازل العشرية المعروضة")}<select value={digits} onChange={e=>precision(Number(e.target.value))}>{[2,4,6].map(n=><option key={n}>{n}</option>)}</select></label>
 <label>{t("Display density","كثافة العرض")}<select value={compact?"compact":"comfortable"} onChange={e=>density(e.target.value==="compact")}><option value="comfortable">{t("Comfortable","مريح")}</option><option value="compact">{t("Compact","مضغوط")}</option></select></label></>}
 </dialog>}</div>
}
