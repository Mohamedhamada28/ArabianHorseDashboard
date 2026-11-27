import { useState } from "react";
import { Bookmark } from "lucide-react";
import { Selector, Notice } from "./Pedigree";
import { useResearch, type Horse } from "./data";
import { isGuest, request } from "./session";
import { tr } from "./locale";

export function MyStable({ ar }: { ar: boolean }) {
  const guest = isGuest();
  const [revision, refresh] = useState(0);
  const {data, error} = useResearch<Horse[]>(guest ? null : "stable?revision=" + revision);
  const [selected, pick] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const t = (en: string, arabic: string) => ar ? arabic : en;
  async function update(id: string, method: "PUT" | "DELETE") {
    setBusy(true);
    setFailure("");
    try {
      await request("/research/stable/" + encodeURIComponent(id), {method});
      refresh(n => n + 1);
    } catch (e) {
      setFailure(e instanceof Error ? e.message : t("Could not save your changes.", "تعذّر حفظ التغييرات."));
    } finally {
      setBusy(false);
    }
  }
  if (guest) return <p className="rs-note">{t("Sign in to save horses to your stable.", "سجّل الدخول لحفظ الخيول في إسطبلك.")}</p>;
  return <section className="rs-panel">
    <Selector title={t("Find a studbook horse", "اختر حصانًا من السجل")} selected={selected} onPick={pick}/>
    <button disabled={busy || !selected || !data || data.some(h => h.id === selected)} onClick={() => update(selected, "PUT")}>{t("Save to my stable", "حفظ في إسطبلي")}</button>
    {failure && <Notice error={failure}/>}
    <h2>{t("Saved horses", "الخيول المحفوظة")}{data && " · " + data.length}</h2>
    {!data ? <Notice error={error}/> : data.length ? <>
      <ul className="stable-list">{data.map(h => <li key={h.id}>
        <Bookmark size={18} aria-hidden="true"/><div><strong><bdi>{h.name}</bdi></strong><small><bdi>{h.id}</bdi> · {tr(h.sex)}</small></div>
        <button disabled={busy} aria-label={t("Remove ", "إزالة ") + h.name} onClick={() => update(h.id,"DELETE")}>{t("Remove","إزالة")}</button>
      </li>)}</ul>
      <a href="#assessment">{t("Choose saved horses for a mating assessment", "اختيار خيول محفوظة لتقييم التزاوج")}</a>
    </> : <p>{t("Your stable is empty. Select a horse above to save it.", "إسطبلك فارغ. اختر حصانًا بالأعلى لحفظه.")}</p>}
  </section>;
}
