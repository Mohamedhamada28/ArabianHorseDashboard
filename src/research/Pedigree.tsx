import { tr, uiLanguage } from "./locale";
import { useId, useEffect, useRef, useState } from "react";
import { Search } from "lucide-react";
import { clinicalEvidenceLabel, recordStatus } from "./evidenceLabels";
import {
  percent,
  useResearch,
  type Horse,
  type COI,
  type Profile,
  type Slot,
} from "./data";

export function Notice({ error }: { error?: string }) {
  return (
    <p role={error ? "alert" : "status"} className="rs-note">
      {error || tr("Loading records…")}
    </p>
  );
}
export function horseLabel(h: Horse) {
  const arabic = h.arabic?.trim();
  return arabic && /[\u0621-\u064a]/.test(arabic)
    ? uiLanguage()==="ar" ? arabic+" · "+h.name : h.name+" · "+arabic
    : h.name;
}

export function Selector({
  title,
  selected,
  onPick,
  role = "all",
  cohort = "real",
  advanced = false,
  compact = false,
}: {
  title: string;
  selected: string;
  onPick: (id: string) => void;
  role?: string;
  cohort?: string;
  advanced?: boolean;
  compact?: boolean;
}) {
  const [q, query] = useState(""),
    [search, submit] = useState(""),
    [active, page] = useState(0),
    [open, show] = useState(false);
  const list = useId();
  useEffect(() => {
    const timer = setTimeout(() => {
      submit(q);
      page(0);
    }, 180);
    return () => clearTimeout(timer);
  }, [q]);
  const [filters, setFilters] = useState<Record<string,string>>({});
  const change = (k:string,v:string) => {setFilters(prev=>({...prev,[k]:v}));page(0);};
  const extra = new URLSearchParams(Object.entries(filters).filter(([k,v])=>k!=="role" && v.length>0));
  const { data, error } = useResearch<{ items: Horse[]; total: number }>(
    `horses?cohort=${cohort}&role=${filters.role || role}&q=${encodeURIComponent(search)}&offset=0&${extra.toString()}`,
  );
  const [chosen, setChosen] = useState<Horse | undefined>();
  const options = search===q ? data?.items ?? [] : [];
  function pick(h: Horse) {
    setChosen(h); onPick(h.id); query(""); show(false); page(0);
  }
  const selectedHorse = data?.items.find(h => h.id === selected) ?? (chosen?.id === selected ? chosen : undefined);
  return (
    <div className={compact ? "rs-selector rs-selector-compact" : "rs-selector"}>
      <strong>{title}</strong>
      <div onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget)) show(false)}}>
        <span className="rs-search">
          <Search size={16}/>
          <input role="combobox" autoComplete="off" aria-autocomplete="list"
            aria-label={tr("Search")+" "+title} aria-expanded={open} aria-controls={list}
            aria-activedescendant={open && options[active] ? list+"-"+active : undefined}
            placeholder={tr("Name, Arabic name, registration or ID")} value={q}
            onFocus={()=>show(true)} onClick={()=>show(true)}
            onChange={e=>{query(e.target.value);page(0);show(true)}}
            onKeyDown={e=>{
              if(e.key==="Escape") show(false);
              if(e.key==="Enter" && open){e.preventDefault(); if(options[active]) pick(options[active]);}
              if(e.key==="ArrowDown" || e.key==="ArrowUp"){
                e.preventDefault();show(true);
                const next=Math.max(0,Math.min(options.length-1,active+(e.key==="ArrowDown"?1:-1)));
                page(next);document.getElementById(list+"-"+next)?.scrollIntoView({block:"nearest"});
              }
            }}/>
        </span>
        <div className="horse-options" id={list} role="listbox" hidden={!open}>
          {options.map((h,i)=><button type="button" key={h.id} role="option" tabIndex={-1}
            id={list+"-"+i} aria-selected={active===i} onMouseDown={e=>e.preventDefault()} onClick={()=>pick(h)}>
            <bdi>{horseLabel(h)}</bdi> <small dir="ltr">{h.id} {h.registration || ""}</small>
          </button>)}
          {data && q===search && <small role="status">{data.total ? data.total+" "+tr("matches") : tr("No matching horses")}</small>}
        </div>
      </div>
      {advanced && <details><summary>{tr("Advanced search")}</summary><div className="rs-stats">
        <label>{tr("Sex")}<select onChange={e=>change("role",e.target.value)}><option value="all">{tr("All")}</option><option value="sire">{tr("Stallion")}</option><option value="dam">{tr("Mare")}</option></select></label>
        {[["min_coi","Minimum COI (%)"],["max_coi","Maximum COI (%)"],["min_complete","Minimum completeness (%)"]].map(([k,label])=><label key={k}>{tr(label)}<input type="number" min="0" max="100" step="any" onChange={e=>change(k,e.target.value===""?"":String(Number(e.target.value)/(k==="min_complete"?1:100)))}/></label>)}
        <label>{tr("Evidence")}<select onChange={e=>change("evidence",e.target.value)}><option value="all">{tr("All records")}</option><option value="blocked">{tr("Blocked")}</option><option value="conditional">{tr("Conditional COI")}</option><option value="reported">{tr("Reported ancestor evidence")}</option><option value="unknown_clinical">{tr("Clinical evidence required")}</option></select></label>
      </div></details>}
      {selected && <small className="rs-selected-horse">{tr("Selected:")} {selectedHorse?.name ? `${horseLabel(selectedHorse)} · ${selected}` : selected}{selectedHorse?.registration ? ` · Reg. ${selectedHorse.registration}` : ""}</small>}

      {error && <Notice error={error}/>}
    </div>
  );
}
export function Coefficient({ value }: { value: COI }) {
  return (
    <section className="rs-panel rs-coefficient">
      <div className="rs-split">
        <h2>{tr("Wright’s coefficient")}</h2>
        <strong className={value.coi == null ? "" : "rs-coi-number"}>{value.coi == null ? recordStatus(value.status, "Pedigree evidence review required") : percent(value.coi)}</strong>
      </div>
      {value.coi != null && <details><summary>{tr("Calculation precision")}</summary><p>{tr("Unrounded coefficient")} · <bdi>{String(value.coi)}</bdi></p></details>}
      {value.reason && <p>{tr(value.reason)}</p>}
      <p>{tr(value.assumptions)}</p>
      {value.coi != null && (
        <p> {tr("Independent matrix")} {percent(value.tabular, "Independent calculation required")}{value.tier && <> · {recordStatus(value.tier, "Unassigned")} {tr("illustrative COI band")}</>}
        </p>
      )}
      {value.reference != null && (
        <p>{tr("Workbook Stage 2 reference")} {percent(value.reference)}</p>
      )}
      <details>
        <summary>{tr("Independent path contributions (")}{value.paths.length})</summary>
        {value.paths.length ? (
          <div className="rs-scroll">
            <table>
              <thead>
                <tr>
                  <th>{tr("Common ancestor")}</th>
                  <th>{tr("Sire path")}</th>
                  <th>{tr("Dam path")}</th>
                  <th>{tr("Ancestor F")}</th>
                  <th>{tr("Contribution")}</th>
                </tr>
              </thead>
              <tbody>
                {value.paths.map((p, i) => (
                  <tr key={i}>
                    <td>{p.ancestor}</td>
                    <td>{p.sire_path.join(" → ")}</td>
                    <td>{p.dam_path.join(" → ")}</td>
                    <td>{percent(p.ancestral_f)}</td>
                    <td>{percent(p.contribution)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p>{tr("No reportable paths within this scope.")}</p>
        )}
      </details>
    </section>
  );
}

function Edges({ positions }: { positions: Slot[] }) {
  const lines = positions
    .filter((s) => s.position.length > 1 && s.id)
    .map((slot) => {
      const depth = slot.position.length;
      const index = parseInt(
        slot.position.replaceAll("S", "0").replaceAll("D", "1"),
        2,
      );
      const fromY = ((Math.floor(index / 2) + 0.5) * 100) / 2 ** (depth - 1);
      const toY = ((index + 0.5) * 100) / 2 ** depth;
      const x = (depth - 1) * 25;
      return (
        <path
          key={slot.position}
          d={`M ${x - 3} ${fromY} H ${x} V ${toY} H ${x + 2}`}
          data-side={slot.position[0]}
        />
      );
    });
  return (
    <svg
      aria-hidden="true"
      className="rs-edges"
      viewBox="0 0 100 100"
      preserveAspectRatio="none"
    >
      {lines}
    </svg>
  );
}

function Graph({ data }: { data: Profile }) {
  const [zoom, setZoom] = useState(1),
    [chosen, choose] = useState<Slot | null>(null);
  const pane = useRef<HTMLDivElement>(null),
    drag = useRef<{ x: number; y: number; left: number; top: number } | null>(
      null,
    );
  const section = useRef<HTMLElement>(null);
  const fallback = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const [native, setNative] = useState(false);
  const [modal, setModal] = useState(false);
  const immersive = native || modal;
  const ar = uiLanguage() === "ar";
  useEffect(() => {
    const synchronize = () => setNative(document.fullscreenElement === section.current);
    document.addEventListener("fullscreenchange", synchronize);
    return () => document.removeEventListener("fullscreenchange", synchronize);
  }, []);
  useEffect(() => {
    if (modal) fallback.current?.showModal();
  }, [modal]);
  async function toggleView() {
    if (modal) return fallback.current?.close();
    if (document.fullscreenElement === section.current) return document.exitFullscreen();
    try {
      await section.current!.requestFullscreen();
    } catch {
      setModal(true);
    }
  }
  const content = <>
      <div className="rs-split pedigree-toolbar">
        <div><h2>{tr("Four generations of ancestors")}</h2>
          {immersive && <bdi>{data.horse.name} · {data.horse.id}</bdi>}
        </div>
        <div className="rs-controls">
          <button disabled={zoom <= 0.65} onClick={() => setZoom(v => Math.max(0.65,v-0.15))} aria-label={tr("Zoom out")}>−</button>
          <output>{Math.round(zoom*100)}%</output>
          <button disabled={zoom >= 1.9} onClick={() => setZoom(v => Math.min(1.9,v+0.15))} aria-label={tr("Zoom in")}>+</button>
          <button onClick={() => {setZoom(1); pane.current?.scrollTo(0,0)}}>{tr("Reset")}</button>
          <button ref={trigger} onClick={toggleView}>{immersive ? (ar ? "إنهاء ملء الشاشة" : "Exit full screen") : (ar ? "ملء الشاشة" : "Full screen")}</button>
        </div>
      </div>
      <p>
        {data.eligible} {tr("/ 30 eligible positions · Blue marks the sire branch and gold marks the dam branch. Drag the background to pan.")} </p>
      <div
        ref={pane}
        className="rs-graph" tabIndex={0} role="region" aria-label={tr("Four generations of ancestors")}
        onPointerDown={(e) => {
          if (
            (e.target as HTMLElement).closest("button") ||
            e.pointerType === "touch"
          )
            return;
          const p = e.currentTarget;
          drag.current = {
            x: e.clientX,
            y: e.clientY,
            left: p.scrollLeft,
            top: p.scrollTop,
          };
          p.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          if (drag.current) {
            e.currentTarget.scrollLeft =
              drag.current.left + drag.current.x - e.clientX;
            e.currentTarget.scrollTop =
              drag.current.top + drag.current.y - e.clientY;
          }
        }}
        onPointerUp={() => (drag.current = null)}
        onPointerCancel={() => (drag.current = null)}
      >
        <div className="rs-tree" style={{ fontSize: zoom + "em" }}>
          <Edges positions={data.positions} />
          {[1, 2, 3, 4].map((g) => (
            <div className="rs-generation" key={g}>
              <b>
                {
                  tr(["Parents", "Grandparents", "Generation 3", "Generation 4"][ 
                    g - 1
                  ])
                }
              </b>
              {data.positions
                .filter((s) => s.position.length === g)
                .map((s) => (
                  <div key={s.position} className="rs-cell">
                    <button
                      data-side={s.position[0]}
                      title={s.name || "Ancestor not recorded"}
                      className={s.shared ? "shared" : ""}
                      aria-pressed={chosen?.position === s.position}
                      onClick={() => choose(s)}
                    >
                      <small>
                        {s.position} · {recordStatus(s.status, "Ancestor evidence required")}
                      </small>
                      <span>{s.name || tr("Unrecorded")}</span>
                    </button>
                  </div>
                ))}
            </div>
          ))}
        </div>
      </div>
      {chosen && (
        <div className="rs-detail">
          <b>
            {chosen.name || tr("Unrecorded")} · {chosen.position}
          </b>
          <p>
            {[
              chosen.source_id,
              chosen.registration,
              chosen.verification,
              chosen.edge,
              chosen.flags,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
          {chosen.issues.map((i, k) => (
            <p key={k}>
              {i.Issue_Type} · {i.Evidence}
            </p>
          ))}
          <small>{chosen.source}</small>
        </div>
      )}
  </>;
  return <section ref={section} className="rs-panel pedigree-view">
    {modal ? <dialog ref={fallback} aria-label={tr("Four generations of ancestors")} className="pedigree-modal"
      onClose={() => {setModal(false); requestAnimationFrame(() => trigger.current?.focus())}}>{content}</dialog> : content}
  </section>;
}

function Reviews() {
  const [page, set] = useState(0),
    [query, q] = useState("");
  const { data, error } = useResearch<{
    total: number;
    items: Record<string, string>[];
  }>("reviews?offset=" + page + "&q=" + encodeURIComponent(query));
  return (
    <details className="rs-panel">
      <summary>{tr("Ancestry review queue")} {data && "· " + data.total}</summary>
      <label> {tr("Find a disputed identity")} <small>{tr("Higher kNN distance means an unusual record, not a confirmed error.")}</small> <input
          value={query}
          onChange={(e) => {
            q(e.target.value);
            set(0);
          }}
        />
      </label>
      {data ? (
        <>
          <div className="rs-scroll">
            <table>
              <tbody>
                {data.items.map((r, i) => (
                  <tr key={i}>
                    <th>{r.Entity_ID}</th>
                    <td>{r.Issue ?? r.Issue_Type}</td>
                    <td>{r.Final_disposition ?? r.Decision}</td>
                    <td>{r.conflict || r.Evidence} · {r.scope} {tr("trees")} · kNN {r.anomaly ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <button disabled={!page} onClick={() => set(page - 30)}> {tr("Previous")} </button>
          <button
            disabled={page + 30 >= data.total}
            onClick={() => set(page + 30)}
          > {tr("Next")} </button>
        </>
      ) : (
        <Notice error={error} />
      )}
    </details>
  );
}
export function HorseStudy({ coi = false }: { coi?: boolean }) {
  const [id, set] = useState(""),
    [compare, setCompare] = useState("");
  const { data, error } = useResearch<Profile>(
    id
      ? "horses/" +
          encodeURIComponent(id) +
          (compare ? "?compare=" + encodeURIComponent(compare) : "")
      : null,
  );
  return (
    <>
      <div className="rs-panel rs-selectors">
        <Selector advanced title={tr("Studbook horse")} selected={id} onPick={set} />
        {!coi && (
          <Selector
            title={tr("Compare ancestry")}
            selected={compare}
            onPick={setCompare}
          />
        )}
      </div>
      {id && !data && <Notice error={error} />}
      {data && (
        <>
          <section className="rs-panel">
            <span className="rs-tag">{tr(data.horse.evidence)}</span>
            <h2>{horseLabel(data.horse)}</h2>
            <p>
              {[
                data.horse.id,

                data.horse.registration,
                tr(data.horse.sex),
                data.horse.year,
              ]
                .filter(Boolean)
                .join(" · ")}
            </p>
            <p>
              {recordStatus(data.horse.registry, "Registration source not recorded")} · {recordStatus(data.horse.verification, "Verification evidence required")}
            </p>
            {data.cross_root_status === "Conditional" && <p>{tr("Conditional")} · {data.shared.join(", ")}</p>}
            {data.cross_root_status === "Insufficient Data" && <p>{tr("Insufficient data · shared identities across these trees require documented identity evidence.")}</p>}
            <p>{tr("Four-generation completeness")} {percent(data.eligible / 30)}</p>
            {compare && !data.cross_root_status && (
              <p>
                {data.shared.length} {tr("shared identities ·")}{" "}
                {data.shared.join(", ") || "None in the eligible scope"}
              </p>
            )}
          </section>
          {coi ? (
            <><Coefficient value={data.individual} />
            {data.explanation && <details><summary>{tr("Scientific explanation")}</summary><p>{data.explanation[uiLanguage()]}</p></details>}
            {data.cross_root_status && <p>{tr("Insufficient data for cross-horse identity matching.")}</p>}
            {data.genetic_scenarios && Object.keys(data.genetic_scenarios).length>0 && <section className="rs-panel"><h2>{tr("Inherited variant scenarios")}</h2>{Object.entries(data.genetic_scenarios).map(([code,r])=><p key={code}><b>{code}</b> · {recordStatus(r.Scenario_Type, "Research assumptions required")} {tr("· Clear")} {percent(r.P_Clear, "Parental distributions required")} {tr("· Carrier")} {percent(r.P_Carrier, "Parental distributions required")} {tr("· Affected")} {percent(r.P_Affected, "Parental distributions required")} {tr("· Founder q")} {Number.isFinite(r.Founder_q) ? r.Founder_q.toPrecision(3) : "Prior assumption required"} · {clinicalEvidenceLabel(data.clinical[code as keyof typeof data.clinical])}</p>)}</section>}
            </>
          ) : (
            <Graph key={id + compare} data={data} />
          )}
        </>
      )}
      {!id && (
        <p className="rs-note"> {tr("Choose a studbook horse to explore its")}{" "}
          {coi ? tr("coefficient and reference calculation") : tr("recorded family")}.
        </p>
      )}
      {!coi && <Reviews />}
    </>
  );
}
