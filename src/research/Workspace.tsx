import { RegistryPanel } from "./RegistryPanel";
import { AuditPanel } from "./AuditPanel";
import { HorseManagement } from "./HorseExplorer";
import { MyStable } from "./MyStable";
import { Account } from "./Account";
import {decimalPlaces} from "./preferences";
import { tr } from "./locale";
import { enterGuest, leaveGuest, isGuest, guestUser } from "./session";
import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowUpRight,
  BookOpen,
  ChartNoAxesCombined,
  Dna,
  GitFork,
  Home,
  LogOut, Moon, Sun, Languages,
  Menu,
  Scale, Search as SearchIcon,
} from "lucide-react";
import { request, backendApi, clearSession, type ApiUser } from "./session";
import { useResearch, type Summary } from "./data";
import { AdminReview, PartnerDiscovery } from "./DecisionTools";
import { Genetics, PairStudy } from "./Assessment";
import { HorseStudy, Notice } from "./Pedigree";
import { recordStatus } from "./evidenceLabels";
import "./workspace.css";

function HorseMark() {
  return <svg viewBox="0 0 64 64" aria-hidden="true" className="horse-emblem">
    <path fill="currentColor" d="M8 57c8-6 11-13 13-21l-8 6c2-7 5-12 10-17l-9 4c5-9 12-14 21-17l3-9 4 8 7-7-1 12c4 3 5 7 5 10 0 5 3 9 6 14 1 3-1 6-4 7-3 1-5-1-7-4l-10-5c-3-1-5-4-6-7 0 8 6 14 5 23-7-4-18 0-29 3Z"/>
    <path d="M19 50c7-9 7-20 15-28" fill="none" stroke="var(--mane-cut,#fff)" strokeWidth="1.8" strokeLinecap="round"/>
    <circle cx="46" cy="23" r="1.6" fill="var(--mane-cut,#fff)"/>
  </svg>;
}

const modules = [
  {
    id: "pedigree",
    name: "Pedigree Engine",
    icon: GitFork,
    desc: "Trace four generations and compare shared ancestors.",
  },
  {
    id: "coi",
    name: "COI Engine",
    icon: Scale,
    desc: "Inspect Wright paths and calculate parental kinship.",
  },
  {
    id: "genetics",
    name: "Genetic Risk Engine",
    icon: Dna,
    desc: "Explore four tested variants and simulate inheritance.",
  },
  {
    id: "assessment",
    name: "AI Breeding Risk Assessment",
    icon: ChartNoAxesCombined,
    desc: "Review parental kinship, offspring COI and disease evidence. Random Forest is limited to historical simulation.",
  },
];
const tools = [...modules,{id:"management",name:"Horse Management",icon:SearchIcon,desc:"Browse horse profiles"},{id:"stable",name:"My Stable",icon:BookOpen,desc:"Saved horses"},{id:"partners",name:"Partner discovery",icon:SearchIcon,desc:"Compare potential partners by available evidence."}];
const arabicDescriptions: Record<string,string> = {
  pedigree: "تتبّع النسب عبر أربعة أجيال وقارن الأسلاف المشتركة.",
  coi: "استعرض مسارات رايت واحسب معامل القرابة بين الأبوين.",
  genetics: "استكشف أربعة متغيرات وراثية وحاكِ انتقالها إلى النسل.",
  assessment: "راجع القرابة ومعامل النسل وأدلة الأمراض. الغابة العشوائية مخصصة للمحاكاة التاريخية فقط.",
};
const arabicNames:Record<string,string>={management:"إدارة الخيول",stable:"إسطبلي",overview:"نظرة عامة",pedigree:"شجرة النسب",coi:"معامل زواج الأقارب",genetics:"الأمراض الوراثية",assessment:"تقييم التزاوج",partners:"مقارنة شركاء التزاوج"};
function currentPage(superAdmin: boolean) {
  const hash = location.hash.slice(1);
  const id = hash === "explorer" ? "management" : hash;
  if(id === "management" && !superAdmin) return "overview";
  return tools.some((m) => m.id === id) ? id : "overview";
}

function Shell({ user, exit }: { user: ApiUser; exit: () => void }) {
  const superAdmin = user.roles.includes("super_admin");
  const [page, set] = useState(() => currentPage(superAdmin)),
    [mobile, menu] = useState(false),
    [tab, coiTab] = useState("individual");
  const { data, error } = useResearch<Summary>("summary");
  useEffect(() => {
    const change = () => {
      set(currentPage(superAdmin));
      menu(false);
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, [superAdmin]);
  const [ar,language]=useState(()=>localStorage.getItem("research-language")==="ar");
  useEffect(()=>{document.documentElement.lang=ar?"ar":"en";document.documentElement.dir=ar?"rtl":"ltr";localStorage.setItem("research-language",ar?"ar":"en")},[ar]);
  const [dark,setDark]=useState(()=>localStorage.getItem("research-theme")==="dark");
  useEffect(()=>{localStorage.setItem("research-theme",dark?"dark":"light")},[dark]);
  const [digits,precision]=useState(decimalPlaces),[compact,density]=useState(()=>localStorage.getItem("research-density")==="compact"),[focus,setFocus]=useState(false);
  const canFocus=["pedigree","assessment","coi"].includes(page);
  useEffect(()=>{setFocus(false)},[page]);
  useEffect(()=>{const escape=(e:KeyboardEvent)=>{if(e.key==="Escape"&&!document.querySelector("dialog[open]"))setFocus(false)};window.addEventListener("keydown",escape);return()=>window.removeEventListener("keydown",escape)},[]);
  const changeLanguage=(v:boolean)=>{localStorage.setItem("research-language",v?"ar":"en");language(v)};
  const title = tools.find((m) => m.id === page);
  return (
    <div className="rs-shell" data-focus={canFocus&&focus} data-density={compact?"compact":"comfortable"} data-theme={dark?"dark":"light"}>
      <aside className={"sidebar rs-sidebar " + (mobile ? "open" : "")}>
        <div className="brand">
          <div className="brand-mark">
            <HorseMark />
          </div>
          <div>
            <b>
              Arabian<span>Horse</span>
            </b>
            <small>{tr("Breeding decision support")}</small>
          </div>
        </div>
        <nav>
          {[
            { id: "overview", name: "Research overview", icon: Home },
            ...tools.filter(tool => tool.id !== "management" || superAdmin),
          ].map(({ id, name, icon: Icon }) => (
            <a
              key={id}
              className={"nav-item " + (page === id ? "active" : "")}
              href={"#" + id}
              onClick={() => menu(false)}
            >
              <Icon size={19} />
              {ar?arabicNames[id]:name}
            </a>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="horse-panel" />
          <button className="nav-item" onClick={exit}>
            <LogOut size={17} /> {tr("Sign out")} </button>
        </div>
      </aside>
      <main className="rs-main">
        <header className="registry-bar">
          <button className="registry-menu" aria-label="Toggle navigation" aria-expanded={mobile} onClick={()=>menu(!mobile)}><Menu size={19}/></button>
          <div className="registry-location"><small>{ar?"سجل الخيل العربية":"Arabian Horse Registry"}</small><strong>{ar?arabicNames[page]:title?.name || "Research overview"}</strong></div>
          <div className="registry-actions">
            <button onClick={()=>{localStorage.setItem("research-language",ar?"en":"ar");language(!ar)}}><Languages size={16}/>{ar?"English":"العربية"}</button>
            <button aria-label={ar?"المظهر الداكن":"Dark theme"} aria-pressed={dark} onClick={()=>setDark(!dark)}>{dark?<Sun size={18}/>:<Moon size={18}/>}</button>
            <Account user={user} ar={ar} dark={dark} digits={digits} compact={compact} language={changeLanguage} theme={setDark} precision={n=>{localStorage.setItem("research-decimals",String(n));precision(n)}} density={v=>{localStorage.setItem("research-density",v?"compact":"comfortable");density(v)}} exit={exit}/>
          </div>
        </header>
        <div className="rs-content">
          {page === "overview" ? (
            <>
              <section className="rs-hero">
                <div>
                  <small>{ar ? "سجل الخيل العربية" : "Arabian Horse Registry"}</small>
                  <h1>{ar?"أبحاث تربية الخيل":tr("Breeding research")}</h1>
                  <p>
                    {ar ? "استكشف نسب الخيل، وقارن بين الآباء والأمهات المحتملين، وراجع الأدلة التي يستند إليها كل تقييم." : "Explore a horse’s ancestry, compare prospective parents and examine the evidence behind each assessment."}
                  </p>
                </div>
              </section>
              <div className="rs-cards">
                {modules.map((m) => (
                  <a href={"#" + m.id} key={m.id}>
                    <div>
                      <m.icon size={24} />
                      <ArrowUpRight size={16} />
                    </div>
                    <h2>{ar ? arabicNames[m.id] : m.name}</h2>
                    <p>{ar ? arabicDescriptions[m.id] : m.desc}</p>
                  </a>
                ))}
              </div>
              {data && (
                <section className="rs-panel">
                  <h2>{ar ? "تغطية البيانات" : "Dataset coverage"} · {data.release}</h2>
                  <div className="rs-stats">
                    {[
                      [data.counts.Horses_Import ?? data.counts.Horses, ar ? "الخيول المسجلة" : "Studbook horses"],
                      [data.counts.Pedigree_Import ?? data.counts.Pedigree, ar ? "مواضع النسب" : "Pedigree positions"],
                      [data.clinical, ar ? "سجلات الحالة السريرية" : "Clinical status records"],
                      [data.verified_genotypes, ar ? "نتائج الفحوص الجينية الموثقة" : "Verified DNA results"],
                      [data.counts.Synthetic_Horses ?? data.counts.P5_Sim_Horses, ar ? "خيول المحاكاة" : "Fictional horses"],
                      [
                        data.counts.Synthetic_ML_Benchmark ?? data.counts.P5_Mating_Benchmark,
                        ar ? "سيناريوهات التزاوج الاصطناعية" : "Synthetic mating scenarios",
                      ],
                    ].map(([v, k]) => (
                      <div key={k}>
                        <b>{v.toLocaleString()}</b>
                        <small>{k}</small>
                      </div>
                    ))}
                  </div>
                  {data.identity_registry && <RegistryPanel m={data.identity_registry} ar={ar}/>}
                  {data.identity_evaluation?.reviewed ? <AuditPanel m={data.identity_evaluation} ar={ar}/> : null}
                  {data.statistics && <details><summary>{tr("Evidence coverage and registry distribution")}</summary>{Object.entries(data.statistics).map(([k,v])=><section key={k}><h3>{k.replaceAll("_"," ")}</h3>{typeof v==="number"?v.toFixed(digits)+"%":Object.entries(v).map(([name,n])=><p key={name}>{recordStatus(name, "Evidence not recorded")} · {n.toLocaleString()}</p>)}</section>)}</details>}
                  <details>
                    <summary>{tr("Workbook provenance & open evidence")}</summary>
                    <p>{data.filename}</p>
                    <small>SHA-256 {data.version}</small>
                    <p>
                      {data.counts.Review_Disposition ?? data.counts.Review_Queue ?? data.counts.P1_Review_Queue} {tr("ancestry review entries. Individual COI withheld for")}{" "}
                      {data.disputed_horses.join(", ")}{data.issues.length>0 && <>{tr(". Mating records under review include")} {data.issues.join(", ")}</>}.
                    </p>
                    <details>
                      <summary>{tr("Disputed mating records")}</summary>
                      <ul>
                        {data.scenario_reviews.map((r) => (
                          <li key={r.scenario}>
                            {r.scenario} · {r.sire} × {r.dam} · {recordStatus(r.status)} ·{" "}
                            {r.basis}
                          </li>
                        ))}
                      </ul>
                    </details>
                    <details>
                      <summary>{tr("Workbook quality gates")}</summary>
                      <ul>
                        {data.quality_gates.map((g) => (
                          <li key={g.QUALITY_GATE}>
                            {g.QUALITY_GATE} · {recordStatus(g.STATUS)} ·{" "}
                            {g.METHOD_OR_EVIDENCE}
                          </li>
                        ))}
                      </ul>
                    </details>
                    <ul>
                      {Object.entries(data.counts).map(([sheet, n]) => (
                        <li key={sheet}>
                          {sheet} · {n.toLocaleString()}
                        </li>
                      ))}
                    </ul>
                  </details>
                </section>
              )}
            </>
          ) : (
            <>
              <span className="rs-eyebrow">{tr("Breeding research")}</span>
              <h1>{ar?arabicNames[page]:title?.name}</h1>
            </>
          )}
          {canFocus&&<button className="rs-focus-toggle" aria-pressed={focus} onClick={()=>{menu(false);setFocus(!focus)}}>{focus?(ar?"إنهاء وضع التركيز":"Exit focus mode"):(ar?"وضع التركيز":"Focus mode")}</button>}
          {page === "management" && superAdmin ? <HorseManagement/> : !data ? (
            <Notice error={error} />
          ) : page === "stable" ? <MyStable ar={ar}/> : page === "pedigree" ? (
            <HorseStudy />
          ) : page === "coi" ? (
            <>
              <div className="rs-tabs">
                {["individual", "mating"].map((t) => (
                  <button
                    key={t}
                    aria-pressed={tab === t}
                    onClick={() => coiTab(t)}
                  >
                    {t === "individual"
                      ? tr("Individual COI")
                      : tr("Prospective offspring")}
                  </button>
                ))}
              </div>
              {tab === "individual" ? (
                <HorseStudy coi />
              ) : (
                <PairStudy ai={false} />
              )}
            </>
          ) : page === "genetics" ? (
            <Genetics summary={data} />
          ) : page === "partners" ? (<PartnerDiscovery />) : page === "assessment" ? (
            <PairStudy />
          ) : null}
          {page==="overview" && user.roles.some(r=>["admin","super_admin"].includes(r)) && <AdminReview/>}
          <footer>
            <BookOpen size={15} /> {tr("Academic research prototype · Clinical use requires independent veterinary and laboratory evidence.")} </footer>
        </div>
      </main>
    </div>
  );
}
export default function Workspace() {
  const [user, set] = useState<ApiUser | null>(() =>
      isGuest() ? guestUser : null,
    ),
    [ready, setReady] = useState(
      () => !sessionStorage.getItem("arabianhorse.access"),
    ),
    [error, err] = useState(""),
    [busy, wait] = useState(false);
  useEffect(() => {
    let live = true;
    const expire = () => set(null);
    window.addEventListener("arabianhorse:unauthorized", expire);
    if (sessionStorage.getItem("arabianhorse.access"))
      backendApi
        .me()
        .then((u) => {
          if (live) set(u);
        })
        .catch((e) => {
          if (live) err(e.message);
        })
        .finally(() => {
          if (live) setReady(true);
        });
    return () => {
      live = false;
      window.removeEventListener("arabianhorse:unauthorized", expire);
    };
  }, []);
  const [invited, invitation] = useState(false), [registered, registration] = useState(false);
  async function login(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const element = e.currentTarget;
    const form = new FormData(element);
    wait(true);
    err("");
    try {
      if (invited) {
        await request("/auth/register", {method:"POST", body:JSON.stringify(Object.fromEntries(form))});
        element.reset();
        invitation(false);
        registration(true);
        return;
      }
      set(
        await backendApi.login(
          String(form.get("email")),
          String(form.get("password")),
        ),
      );
    } catch (e) {
      err(e instanceof Error ? e.message : "Sign-in failed");
    } finally {
      wait(false);
    }
  }
  if (!ready) return <Notice />;
  if (!user)
    return (
      <div className="backend-login">
        <form className="card login-card" onSubmit={login}>
          <div className="brand-mark login-mark">
            <HorseMark />
          </div>
          <span className="eyebrow">Arabian Horse Registry</span>
          <h1>{invited ? "Accept team invitation" : "Sign in"}</h1>
          <p>{invited ? "Use the email address that received your invitation." : registered ? "Your team account is ready. Sign in to continue." : "Open your breeding research workspace."}</p>
          {invited && <><label>Display name<input name="display_name" maxLength={200} required/></label>
          <label>Invitation code<input type="password" name="invitation_code" autoComplete="off" minLength={43} maxLength={43} required/></label></>}
          <label>
            Email
            <input name="email" autoComplete="username" type="email" required />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              autoComplete={invited ? "new-password" : "current-password"} minLength={invited ? 12 : undefined}
              required
            />
          </label>
          {error && <Notice error={error} />}
          <button className="gold full" disabled={busy}>
            {invited ? "Create team account" : busy ? "Signing in…" : "Sign in"}
          </button>
          <button
            type="button"
            className="guest-entry"
            disabled={busy}
            onClick={() => {
              enterGuest();
              err("");
              set(guestUser);
            }}
          >
            Continue as guest
          </button>
          <button type="button" disabled={busy} onClick={e=>{e.currentTarget.form?.reset();invitation(!invited);registration(false);err("")}}>
            {invited ? "Back to sign in" : "Accept team invitation"}
          </button>
        </form>
      </div>
    );
  return (
    <Shell
      user={user}
      exit={async () => {
        try {
          if (isGuest()) leaveGuest();
          else await backendApi.logout();
        } finally {
          clearSession();
          set(null);
        }
      }}
    />
  );
}
