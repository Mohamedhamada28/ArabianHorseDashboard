"""Immutable release-specific identity register. Local coordinates remain in SQLite."""
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path

import openpyxl

from app.research.ancestor_evidence import archive, ARCHIVE
from app.research.global_identity import norm
from app.services.pedigree import _check_graph

SOURCES = Path(__file__).with_name("registry_sources.json")
# Reviewed pairs only. IDs are never joined by string distance.
DUPLICATES = {
    "01307":"00083", "01847":"00208", "01318":"00429", "01646":"00430",
    "01949":"00893", "02006":"01403", "01521":"04151", "01612":"03326",
    "01902":"03917",
}
REG = dict(zip(("00086","00114","00252","00319","01413","01077"),
               ("20628","5170","531","502","8312","13239")))
POSITIONS = [""] + ["".join(p) for k in range(1,5) for p in product("SD",repeat=k)]


def compact(value):
    return re.sub("[^A-Z0-9]", "", str(value).upper())


def cycles(edges):
    seen, bad = set(), set()
    def dfs(u, path):
        if u in path:
            bad.update(path[path.index(u):])
        elif u and u not in seen:
            for v in edges.get(u, ()):
                dfs(v, path+[u])
            seen.add(u)
    for u in edges:
        dfs(u, [])
    return bad


def build(d, rows, old):
    source = json.loads(SOURCES.read_text(encoding="utf8"))
    book = openpyxl.load_workbook(old, read_only=True, data_only=True)
    def sheet(name):
        return book[name].iter_rows(min_row=2, values_only=True)
    groups = {r[0]:r for r in sheet("P1_Ancestor_Registry")}
    edge = {(r[0],r[2]):r for r in sheet("P1_Parent_Edges")}
    raw = {(r[0],r[6]):r for r in sheet("Pedigree")}
    book.close()
    patches = {(r["Ancestor_ID"],r["Role"]):r for r in rows("P7_Applied_Patches")}
    audits = rows("Review_Disposition")
    certs = rows("Certificate_Final_Audit")
    by_root = defaultdict(list)
    for r in certs:
        by_root[r["Candidate_ID"]].append(r["Page"])
    candidates = defaultdict(list)
    occurrences = defaultdict(list)
    links = defaultdict(set)
    for (h,pos),r in raw.items():
        occurrences[r[5]].append((h,pos))
        if str(r[9]).startswith("https://"):
            links[r[5]].add(r[9])
    for u,r in groups.items():
        if r[8]:
            candidates[r[8]].append(u)
    remap = {}
    for a,b in DUPLICATES.items():
        x,y = "ANC-"+a,"ANC-"+b
        number = groups[y][8]
        if (number and set(candidates[number])=={x,y} and groups[x][4]==groups[y][4] in ("S","D")
            and all(edge[x,s][3] and edge[x,s][3]==edge[y,s][3] for s in "SD")
            and all(any(str(raw[h,pos][7])==number and "EAHS" in str(raw[h,pos][8])
                        and "Propagated" not in str(raw[h,pos][8]) for h,pos in occurrences[z])
                    for z in (x,y))):
            remap[x] = y
            links[y].update(links[x])
    # Manual source decisions are subject to exact release and both-parent checks.
    for x,(y,url) in source["aliases"].items():
        if (compact(groups[x][1])==compact(groups[y][1]) and groups[x][4]==groups[y][4] in ("S","D")
            and not (groups[x][8] and groups[y][8] and groups[x][8]!=groups[y][8])
            and all(edge[x,s][3] and edge[x,s][3]==edge[y,s][3] for s in "SD")):
            remap[x]=y
            links[y].update(links[x])
            links[y].add(url)
    if remap.get("ANC-01855")=="ANC-04078" and groups["ANC-01854"][8]==groups["ANC-04077"][8]=="6586":
        remap["ANC-01854"]="ANC-04077"
        links["ANC-04077"].add("https://kaahc.gov.sa/sites/default/files/2024-04/VOL.%2098_compressed.pdf#page=150")
    def canon(u):
        return remap.get(u,u)
    approved = {}
    corrected = {}
    verified = set()
    for u,r in groups.items():
        number = REG.get(u[4:], r[8])
        record = source["registry"].get(number)
        if not record or record[0]!=compact(r[1]) or r[4] not in ("S","D"):
            continue
        if record[2] and record[2]!=r[4]:
            continue
        if not all(edge[u,s][4] and compact(edge[u,s][4])==record[3+i] for i,s in enumerate("SD")):
            continue
        if not any(str(raw[h,p][7])==number and "EAHS" in str(raw[h,p][8]) for h,p in occurrences[u]):
            continue
        verified.add(canon(u))
        approved[canon(u)] = number
        links[canon(u)].add(record[1])
    decisions = []
    pending = defaultdict(list)
    for index,r in enumerate(audits,1):
        u,issue,claim = r["Entity_ID"],r["Issue"],r["Evidence"]
        status,reason,refs = "Unresolved","",[]
        if issue=="PARENT_CONFLICT":
            side = claim[0]
            patch = patches.get((u,side))
            selection = source["parents"].get(u+side)
            if patch:
                selection = [patch["Selected_ID"],patch["Source_URL"],patch["Corroboration_URL"]]
            options = re.findall(r"ANC-\d+", claim)
            if selection and selection[0] in options and selection[0] in groups:
                chosen,*refs = selection
                current = {g[u][int(side=="D")] for g in d.graphs.values() if u in g} - {None}
                if current - {chosen} and any(canon(p)!=canon(chosen) for p in current):
                    reason = f"Published {chosen} conflicts with retained local links {sorted(current)}. Isolate these branches."
                elif groups[chosen][4] != side:
                    reason = f"{chosen} is reported but the parental role remains disputed."
                else:
                    corrected[u,side] = chosen
                    status = "Corrected with supporting evidence"
                    reason = f"Use {chosen} ({groups[chosen][1]}) as {side} for the supported identity only. Other claims remain local."
                    links[u].update(refs)
            elif options and len({canon(x) for x in options})==1 and len(set(options))>1:
                status = "Duplicate confirmed"
                reason = "Candidates share registration, role and both recorded parents: "+canon(options[0])
                refs = sorted(links[canon(options[0])])[:2]
                corrected[u,side] = canon(options[0])
            else:
                reason = f"No unique supported {side} for {r['Name']}. Candidate IDs {', '.join(options)} require a parent-linked certificate."
        elif issue=="REGISTRATION_NUMBER_CONFLICT":
            if u in verified:
                status = "Verified and resolved"
                reason = "EAHS "+approved[u]+" agrees on name, role where listed and both parents. Other numbers excluded."
                refs = [source["registry"][approved[u]][1]]
            else:
                reason = "Competing registrations "+claim+" lack a unique EAHS match on both parents."
        elif issue=="ROLE_IDENTITY_CONFLICT":
            if u=="ANC-00343":
                status = "Corrected with supporting evidence"
                reason = "EAHS places Anthea Moniscione as dam of Ajman Moniscione. Do not link the sire occurrence."
                refs = [source["links"][u]]
                links[u].update(refs)
            else:
                reason = f"{r['Name']}: {claim}. No common authority ID to distinguish a homonym from reversed roles."
        elif issue=="MISSING_PARENT_POSITION":
            status = "Original claim retained"
            refs = [source["direct"]["27486"][0]]
            reason = f"{claim}. EAHS includes OA placeholders. Retain the original text without attaching orphan descendants."
        elif (u=="AHF-00326" and issue=="ANCESTRAL_SELF_CYCLE"
              and str(d.horses[u]["Registration"])=="E98-10230"
              and by_root[u]==[1] and raw[u,"SS"][5]==raw[u,"SSSS"][5]=="ANC-02113"
              and all(d.slots[u][p]["Ancestor_ID"] in ("UNKNOWN",None) for p in ("SS","SSS","SSSS"))):
            status = "Corrected with supporting evidence"
            reason = ("El Zahraa 1, E98-10230, male, 2011-01-10. Lower branch is sire. "
                      "SSS Ansata Hejazi and SSSS Ansata Halim Shah disprove the repeated Salah El Din. "
                      "Confirm P10 exclusion of the erroneous chain. No ancestor ID inferred.")
            refs = ["El Zahraa p.1 / E98-10230"]
        elif u=="AHF-00328":
            status = "Original claim retained"
            reason = "El Zahraa p.3 E345-22993 supports the local repeated sire at S and DS. Old cyclic IDs excluded. No global certificate merge."
            refs = ["El Zahraa p.3 / Certificate_P03_Evidence"]
        else:
            reason = claim+". "+("Recheck El Zahraa pages "+str(by_root[u]) if by_root[u] else "No confirmed certificate page for "+u)+". Keep affected path isolated."
        if status=="Unresolved":
            pending[u].append(issue)
        decisions.append(dict(audit=index,uid=u,name=r["Name"],issue=issue,claim=claim,
                              disposition=status,reason=reason,sources=refs,
                              pages=sorted({page for h,_ in occurrences[u] for page in by_root[h]})))

    # Build evidence-qualified global nodes separately from the scoped trees.
    certified = dict(d.identities.documented)
    valid = {}

    for u,r in groups.items():
        if r[8] and len(candidates[r[8]])==1 and not pending[u]:
            approved.setdefault(u,r[8])
    for u in source["birth"]:
        links[u].add(source["birth"][u][-1])
    for h,slots in d.slots.items():
        horse = d.horses[h]
        reg = str(horse["Registration"])
        direct = source["direct"].get(reg)
        if direct and (direct[1][0]!=compact(horse["Name_English"]) or "EAHS" not in horse["Registry"]):
            direct = None
        for pos,row in slots.items():
            orig = raw.get((h,pos))
            if not orig or orig[5] not in groups:
                continue
            u = orig[5]
            k = canon(u)
            # Restore the omitted sire only at the exact published coordinate.
            if h=="AHF-00004" and pos=="DSSS" and direct and not row["Ancestor_ID"] and u=="ANC-00103" and corrected.get(("ANC-00093","S"))==u and direct[1][POSITIONS.index(pos)]=="MOHEEB" and slots["DSS"]["Ancestor_ID"]=="ANC-00093":
                row.update(Ancestor_ID=u,P1_Analysis_Ancestor_ID=u,Ancestor_Name=groups[u][1],
                           Verification_Status="EAHS position corroborated",Source=direct[0])
                d.graphs[h][u]=[None,None]
                d.graphs[h]["ANC-00093"][0]=u
            if row["Ancestor_ID"]!=u or norm(row["Ancestor_Name"])!=norm(orig[2]):
                continue
            if pending[k] or groups[k][4]!=pos[-1] and not (k=="ANC-00343" and pos.endswith("D")):
                continue
            if direct and reg in ("23017","15439") and k in source["birth"] and direct[1][POSITIONS.index(pos)]==compact(groups[k][1]):
                valid[h,pos] = "EAHS position and published pedigree"
                links[k].add(direct[0])
            elif k in approved and str(orig[7])==approved[k] and "EAHS" in str(orig[8]) and "Propagated" not in str(orig[8]) and (k in verified or k in remap.values() or (h,u) in certified):
                valid[h,pos] = "EAHS "+approved[k]
            elif (h,u) in certified:
                valid[h,pos] = certified[h,u]
    # Require a unique, complete family signature in independent EAHS records.
    family = defaultdict(set)
    signatures = {}
    for (h,pos),orig in raw.items():
        u = orig[5]
        if u not in groups or len(pos)>3 or not str(orig[8]).startswith("Verified - EAHS") or not str(orig[9]).startswith("https://eahs.ae/"):
            continue
        if any((h,pos+s) not in raw or not str(raw[h,pos+s][8]).startswith("Verified - EAHS") for s in "SD"):
            continue
        k=canon(u)
        pp=tuple(canon(raw[h,pos+s][5]) for s in "SD")
        if not all(p in groups and groups[p][4]==s and canon(edge[k,s][3])==p for p,s in zip(pp,"SD")):
            continue
        if tuple(map(canon,d.graphs[h].get(u,())))!=pp or groups[k][4]!=pos[-1]:
            continue
        sig=(k,pp)
        family[sig].add(orig[9].split("&")[0].lower())
        signatures[h,pos]=sig
    for key,sig in signatures.items():
        if len(family[sig])>=2 and not pending[sig[0]] and sig[0] not in approved:
            valid.setdefault(key,"Repeated EAHS parent pair")
    # Never collapse two distinct nodes within a root without a consistent DAG.
    transformed = {}
    mappings = {}
    supports = {}
    for h,g in d.graphs.items():
        graph = {}
        for u,pair in g.items():
            k = canon(u)
            pp = [canon(p) for p in pair]
            if k in graph and graph[k]!=pp:
                graph = {}
                break
            graph[k] = pp
        if not graph or _check_graph(h,graph):
            continue
        transformed[h] = graph
        occurrences_here = defaultdict(list)
        for pos,row in d.slots[h].items():
            u = row["Ancestor_ID"]
            k = canon(u)
            if k not in groups or k not in graph:
                continue
            occurrences_here[k].append(pos)
            row["original_id"] = u
            if k!=u:
                row.update(Ancestor_ID=k,P1_Analysis_Ancestor_ID=k,Ancestor_Name=groups[k][1])
            row["canonical_id"] = "AH:"+k if (h,pos) in valid else None
            row["identity_basis"] = valid.get((h,pos))
        for k,positions in occurrences_here.items():
            if all((h,pos) in valid for pos in positions):
                supports[h,k] = ("EAHS "+approved[k] if k in approved else "Documented pedigree")
            if pending[k]:
                continue
            if k in approved and k in verified:
                if any(str(raw.get((h,p),[None]*8)[7]).isdigit() and str(raw[h,p][7])!=approved[k] for p in positions):
                    continue
            if k in d.identities.conflicts and d.identities.conflicts[k]!="open audit":
                continue
            if any(corrected.get((k,side),parent) and parent and canon(corrected.get((k,side),parent))!=parent for side,parent in zip("SD", graph[k])):
                continue
            if k in d.identities.graph or (h,k) in supports or k in links and not pending[k] and any(x[0]==k for x in corrected):
                mappings[h,k]=k
    # Restrict global edges to qualified endpoints. Do not guess missing parents.
    claims = defaultdict(set)
    for (h,k),basis in supports.items():
        if (h,k) in mappings:
            for side,p in zip("SD",transformed[h][k]):
                if p and (h,p) in supports and (h,p) in mappings:
                    claims[k,side].add(p)
    active = {k for h,k in supports if (h,k) in mappings}
    graph = {k:[next(iter(claims[k,s])) if len(claims[k,s])==1 else None for s in "SD"] for k in active}
    bad = cycles(graph) | {k for (k,s),v in claims.items() if len(v)>1}
    for k in bad:
        graph.pop(k,None)
    for k in graph:
        graph[k]=[p if p in graph else None for p in graph[k]]
    for key in list(mappings):
        if key[1] in bad:
            del mappings[key]
    idx = d.identities
    idx.mapping=mappings
    idx.documented={key:v for key,v in supports.items() if key in mappings}
    idx.graph=graph
    idx.remap=remap
    idx.decisions=decisions
    idx.sources={}
    idx.records={}
    idx.original_graphs=d.graphs
    d.graphs={**d.graphs,**transformed}
    idx.pair.cache_clear()
    freq=Counter(u for h,u in idx.documented)
    for u,r in groups.items():
        k=canon(u)
        alias=[a for a,b in remap.items() if b==k]
        birth=source["birth"].get(k)
        name=groups[k][1]
        arabic=bool(re.search("[\u0600-\u06ff]",name))
        number=approved.get(k)
        if number and not any(str(raw[h,pos][7])==number and "EAHS" in str(raw[h,pos][8]) for h,pos in occurrences[k]):
            number=None
        sources=sorted(links[k])
        if k in verified:
            sources.insert(0,source["registry"][approved[k]][1])
        if birth:
            sources.insert(0,birth[-1])
        for (v,s),p in corrected.items():
            if v==k and v+s in source["parents"]:
                sources.insert(0,source["parents"][v+s][1])
        for a in alias:
            if a in source["aliases"]:
                sources.insert(0,source["aliases"][a][1])
            elif links[a]:
                sources.insert(0,sorted(links[a])[0])
        if birth:
            sources[:0]=[data[0] for data in source["direct"].values() if compact(name) in data[1]]
        idx.sources[k]=list(dict.fromkeys(sources))
        status=("Quarantined" if pending[k] or k in bad else "EAHS verified" if k in verified and k in active
                else "Documented" if k in graph else "Local only")
        idx.records[u]=dict(local=u,canonical="AH:"+k,english=None if arabic else name,
            arabic=name if arabic else None,aliases=[groups[a][1] for a in alias],
            authority="EAHS" if number else birth[0] if birth else None,
            registration=number or (birth[1] if birth else None),birth_year=birth[2] if birth else None,
            role=groups[k][4],status=status,roots=freq[k],sources=idx.sources[k][:4],
            parents=["AH:"+p if p else None for p in graph.get(k,[None,None])])
    idx.stats=dict(groups=len(groups),audits=len(decisions),verified=len(verified & set(graph)),
                   supported=sum(n>=2 for n in freq.values()),mappings=sum(n for n in freq.values() if n>=2),
                   edges=sum(bool(p) for pair in graph.values() for p in pair),
                   duplicates=len(remap),quarantined=len(bad),
                   corrected=len(corrected),dispositions=dict(Counter(x["disposition"] for x in decisions)))
    published_edges(idx,groups,edge,corrected)
    split_families(d,raw,groups,occurrences)
    review_context(decisions,raw,occurrences,by_root,d)
    idx.stats["parent_corrections"]=sum(r["issue"]=="PARENT_CONFLICT" and r["disposition"]=="Corrected with supporting evidence" for r in decisions)
    idx.evaluation.update(documented=idx.stats["supported"],gazal=freq["ANC-00039"],psyche=freq["ANC-00048"])
    return raw,certs,claims


# Published family selections are scoped to the named family. They do not license
# projecting a correction into a truncated branch or joining similar local IDs.
FAMILIES = {
    "00318S": ("00322","00323","NASLEDNIK","PANAGIA","https://rahba.org/en/horse/1403"),
    "00443S": ("04445","01267","ANSATA IBN HALIMA","ANSATA ROSETTA","https://storage.googleapis.com/bkt-qrec-qa-dev-web-mob-app/Stub-books/PDF/Qatar-Studbook-Vol-3-EN.pdf#page=117"),
    "00621D": ("00625","00624","MANGALIE D'ALBRET","WAY TO GO","https://emiratesracing.com/horses/2000444"),
    "04837D": ("00625","00858","MANGALIE D'ALBRET","CHERI BIBI","https://www.racingandsports.co.uk/thoroughbred/stallion/sire-dalbret/28151"),
    "01211S": ("01212","01213","LA KARAT","FOCUS VEJORA","https://www.arabianessence.tv/events/dubai-international-arabian-horse-championship-2022/423/horses/dalila-al-hawajer/3157/"),
    "01583D": ("04419","00141","GAI DREAM","BEY SHAH","https://www.arabianessence.tv/horses/gaishea/404/"),
    "03228D": ("03231","00334","NATALIA","AJMAN MONISCIONE","https://www.arabianessence.tv/horses/inspired-najla/118/"),
}
DETAILS = {
    "ANC-00318": ("RASB","219","1981",FAMILIES["00318S"][-1]),
    "ANC-00443": ("AHRA","219546","1980",FAMILIES["00443S"][-1]),
    "ANC-00625": ("SIRE","75001822","1983","https://fnarc.tn/chevaux?id=26359&view=cheval"),
}


def published_edges(idx,groups,edge,corrected):
    graph={k:list(pair) for k,pair in idx.graph.items()}
    for row in idx.decisions:
        if row["issue"]!="PARENT_CONFLICT":
            continue
        u,s=row["uid"],row["claim"][0]
        uid=idx.remap.get(u,u)
        choice=corrected.get((u,s))
        record=FAMILIES.get(u[4:]+s)
        if record and row["disposition"]=="Unresolved":
            p,other,pn,on,url=record
            p,other="ANC-"+p,"ANC-"+other
            if (p not in row["claim"] or groups[p][1]!=pn or groups[p][4]!=s
                or groups[other][1]!=on or edge[u,"D" if s=="S" else "S"][3]!=other):
                continue
            choice=p
            row.update(disposition="Corrected with supporting evidence",sources=[url],
                       reason=f"Published parent {pn} ({p}), other parent {on} ({other}). Use for this family only. Ambiguous local occurrences remain excluded.")
            if p=="ANC-00625":
                row["sources"].append(DETAILS[p][-1])
            idx.sources[uid][:0]=row["sources"]
            info=idx.records[uid]
            info.update(status="Published family only",sources=idx.sources[uid][:4])
        if not choice:
            if u=="ANC-01465":
                row.update(reason="Published pedigree of Jamil out of Hanan lists Madkour I by Hadban Henzahi. Local ANC-04843 instead records Kamel as sire. Resolve this mismatch before linking.",
                           sources=["https://www.tuttoarabi.com/articoli/bloodline/jamil.pdf#page=3"])
            continue
        p=idx.remap.get(choice,choice)
        side=int(s=="D")
        if graph.setdefault(uid,[None,None])[side] not in (None,p):
            raise ValueError("Inconsistent published family "+uid)
        graph[uid][side]=p
        graph.setdefault(p,[None,None])
        row["approved_parent"]="AH:"+p
        row["role"]=s
    if cycles(graph):
        raise ValueError("Cycle in published families")
    idx.graph=graph
    for u,info in idx.records.items():
        k=idx.remap.get(u,u)
        if k in graph:
            info["parents"]=["AH:"+p if p else None for p in graph[k]]
        if k in DETAILS:
            authority,number,year,url=DETAILS[k]
            info.update(birth_year=year,published_id=authority+" "+number)
            if not info["registration"]:
                info.update(registration=number,authority=authority)
            idx.sources[k].insert(0,url)
            info["sources"]=list(dict.fromkeys(idx.sources[k]))[:4]
    idx.stats.update(edges=sum(bool(p) for pair in graph.values() for p in pair),
                     dispositions=dict(Counter(x["disposition"] for x in idx.decisions)),
                     corrected=sum("approved_parent" in x for x in idx.decisions))


# Each row describes a distinct horse, not an alias. The suffix is a local
# disambiguator, never a studbook number.
# These profiles identify only one branch of a disputed group. Other
# occurrences require independent evidence, including the other child lines.
ANCHORS = {
    "ANC-01465": ("ZTJAMARA", "https://www.tuttoarabi.com/articoli/bloodline/jamil.pdf#page=3",
                  "ANICA VI lists Hadban Enzahi / Kamel and Moheba II behind Madkour I. Exclude Madkour by Morafic."),
    "ANC-02568": ("TAMIMAALBADEIA", "https://www.arabianessence.tv/horses/bar-sama-halim/10843/",
                  "El Zahraa 29 places Naderat beside Bar Sama Halim, not above him. Exclude the Bareeq transcription."),
    "ANC-04300": ("TALALELTHANI", "https://www.arabianessence.tv/horses/mabrouka-1984/39799/",
                  "QASB II 309 identifies his dam as EAO VI p.146 E 599. Do not assign this number to Azeezah Kareem's dam."),
}
SPLITS={
    "ANC-01465":[("04843","00685","JAMIL","1975","https://anicahorse.org/wp-content/uploads/ANICA-StudBook-Volume-VI-Birth-year-1978-98-N.IT-5.501-7.000.pdf#page=106")],
    "ANC-02568":[("01266","05293","BAR SAMA HALIM",None,"https://www.arabianessence.tv/horses/tamima-albadeia/11102/")],
    "ANC-04300":[("04309","04757","MABROUKA","1984","https://storage.googleapis.com/bkt-qrec-qa-dev-web-mob-app/Stub-books/PDF/Qatar-Studbook-Vol-2-EN.pdf#page=192")],
    "ANC-00156":[
        ("04983","04437","MONA LISA (FR)",None,"https://emiratesracing.com/horses/2027568"),
        ("00163","00167","MONA LISA (DE)","1997","https://www.arabianessence.tv/horses/mona-lisa-de/25512/")],
    "ANC-00275":[
        ("00071","00278","MARQUIS CAHR","2004","https://ahdb.eu/public/horse/Marquis%2BCAHR"),
        ("00125","06103","MARQUIS I","1993","https://www.kehilan.com/hadban-enzahi-bint-samiha-reference-page")],
    "ANC-04031":[
        ("04033","04034","GABRA (QASB)","2001","https://storage.googleapis.com/bkt-qrec-qa-dev-web-mob-app/Stub-books/PDF/Qatar-Studbook-Vol-5.pdf#page=50"),
        ("00007","04434","GABRA (FR)",None,"https://emiratesracing.com/horses/2055663")]
}


def split_families(d,raw,groups,occurrences):
    idx=d.identities
    idx.split_origins={}
    for u,profiles in SPLITS.items():
        keys={}
        for n,(s,t,name,year,url) in enumerate(profiles,1):
            v=u+"@"+str(n)
            parents=tuple(idx.remap.get("ANC-"+p,"ANC-"+p) for p in (s,t))
            if any(groups[p][4]!=role for p,role in zip(parents,"SD")):
                raise ValueError(v)
            keys[parents]=v
            idx.split_origins[v]=u
            idx.graph[v]=list(parents)
            for p in parents:
                idx.graph.setdefault(p,[None,None])
            idx.sources[v]=[url]
            qatar=v=="ANC-04031@1"
            idx.records[v]=dict(local=v,canonical="AH:"+v,english=name,arabic=None,
                aliases=[groups[u][1]],authority="QASB" if qatar else None,registration="2669" if qatar else None,
                birth_year=year,role=groups[u][4],status="Published family",roots=0,
                sources=idx.sources[v],parents=["AH:"+p for p in parents])
            if u in ANCHORS:
                idx.sources[v].append(ANCHORS[u][1])
                idx.records[v]["sources"]=list(idx.sources[v])
                if u=="ANC-04300":
                    idx.records[v].update(authority="EAO VI p.146",registration="E 599")
        idx.records[u].update(status="Split · unassigned occurrences isolated",canonical=None,registration=None,authority=None)
        eligible=defaultdict(list)
        for h,pos in occurrences[u]:
            eligible[h].append(pos)
        for h,paths in eligible.items():
            graph=d.graphs[h]
            if u not in graph:
                continue
            matches=set()
            for pos in paths:
                if u in ANCHORS:
                    child=raw.get((h,pos[:-1]))
                    if not child or compact(child[2])!=ANCHORS[u][0]:
                        break
                    if u=="ANC-04300" and (str(child[7])!="873" or compact(raw[h,pos[:-1]+"S"][2])!="IBNAKHTAL"):
                        break
                trio=[raw.get((h,pos+s)) for s in ("","S","D")]
                if (not all(x and str(x[8]).startswith("Verified - EAHS") for x in trio)
                    or pos[-1]!=groups[u][4] or d.slots[h][pos]["Ancestor_ID"]!=u):
                    break
                pp=tuple(idx.remap.get(r[5],r[5]) for r in trio[1:])
                if pp not in keys or any(p and p!=q for p,q in zip(graph[u],pp)):
                    break
                matches.add(keys[pp])
            else:
                if len(matches)!=1:
                    continue
                v=next(iter(matches))
                graph={v if k==u else k:[v if p==u else p for p in pair] for k,pair in graph.items()}
                if _check_graph(h,graph):
                    continue
                d.graphs[h]=graph
                idx.mapping[h,v]=v
                idx.documented[h,v]="EAHS family + published pedigree"
                idx.records[v]["roots"]+=1
                for pos in paths:
                    if raw[h,pos][9] not in idx.sources[v]:
                        idx.sources[v].append(raw[h,pos][9])
                    d.slots[h][pos].update(Ancestor_ID=v,P1_Analysis_Ancestor_ID=v,
                        original_id=u,canonical_id="AH:"+v,identity_basis=idx.documented[h,v])
        if u in ANCHORS and not any(idx.records[v]["roots"] for v in keys.values()):
            raise ValueError("Missing anchored family "+u)
        for row in idx.decisions:
            if row["uid"]==u and row["issue"]=="PARENT_CONFLICT":
                row.update(disposition="Corrected with supporting evidence",
                    reason="Separate documented families. Name alone stays unassigned. "+" / ".join(
                        v+" "+idx.records[v]["english"]+" = "+groups[a][1]+" x "+groups[b][1] for (a,b),v in keys.items()),
                    sources=[p[-1] for p in profiles],families=list(keys.values()))
                if u in ANCHORS:
                    row["reason"]+=". "+ANCHORS[u][2]
                    row["sources"].append(ANCHORS[u][1])
    if cycles(idx.graph):
        raise ValueError("Cycle in split families")
    freq=Counter(u for h,u in idx.documented)
    idx.stats.update(split_groups=len(SPLITS),split_mappings=sum(freq[v] for v in idx.split_origins),
        supported=sum(n>=2 for n in freq.values()),mappings=sum(n for n in freq.values() if n>=2),
        edges=sum(bool(p) for pair in idx.graph.values() for p in pair),
        dispositions=dict(Counter(x["disposition"] for x in idx.decisions)))



def review_context(decisions,raw,occurrences,by_root,d):
    """Keep the original claims and allow tracing each finding to a page or path."""
    notes={
        "ANC-01078":("12784 appears under Ajwan, 14686 under Enor and Muhran. The 2004 Polish mare by Gazal Al Shaqab out of Palmira fits both. No EAHS crosswalk.",
                     "https://www.allbreedpedigree.com/pistoria2"),
        "ANC-01903":("ANICA X p.112 IT-12047, AVS A 11695, Khidar x Esta-Passada. Both paths pass AJ Methael. Possible extra digit 3 in 53178 versus 5178. Neither is confirmed by EAHS.",
                     "https://www.arabianessence.tv/horses/ghajariy/3441/"),
        "ANC-02568":("Published family is Ansata Ibn Halima and Bint Albadeia. The Egyptian transcription gives a different sire. No certificate ID binds the two.",
                     "https://www.arabianessence.tv/horses/bar-sama-halim/10843/"),
        "ANC-04144":("Six EAHS 576 occurrences have Daweish and Mouna El Masan. The Yamama branch names Adawy and Bansaih without a matching number. Do not transfer 576.",
                     "https://eahs.ae/horseDetails?horseId=008ceb2b-3f13-4809-9d84-7f116731e832"),
        "ANC-04300":("Published 1984 profile gives Ikhnatoon and Lamia. The Adawy and Akeela branch requires its own studbook key. Do not join by name.",
                     "https://www.arabianessence.tv/horses/mabrouka-1984/39799/"),
        "ANC-05168":("Two Al Shahama dam positions supply 1664. Two Al Hawajer sire positions lack that number. Isolate the two roles.",
                     "https://eahs.ae/horseDetails?horseId=872eb4b7-0606-4248-830b-29d940e2751a"),
        "ANC-01479":("Five EAHS SDDD dam claims conflict with the AJ Lafet SDSS screenshot transcription. Neither side gives a unique registration.",
                     "https://eahs.ae/horseDetails?horseId=958244b9-e63d-4514-bc2f-53f41779ba64"),
    }
    for row in decisions:
        u=row["uid"]
        row["pages"]=sorted(set(row["pages"])|set(by_root[u]))
        if u in notes and row["disposition"]=="Unresolved":
            row["reason"],url=notes[u]
            row["sources"]=[url]
            if u=="ANC-01903":
                row["sources"].append("https://anicahorse.org/wp-content/uploads/ANICA-StudBook-Volume-X-Birth-year-1983-2008-N.It-11.501-13.000.pdf#page=112")
            if u=="ANC-01078":
                row["sources"].append("https://www.ecaho.org/shows-and-results/detail/polish-national-championships-pl-08-43")
        paths=occurrences[u]
        if u in d.horses:
            paths=[(u,p) for p in d.slots[u] if (u,p) in raw]
        row["occurrences"]=len(paths)
        examples={}
        for h,p in paths:
            obs=raw[h,p]
            flag=row["issue"]
            value=p[-1]
            if flag=="PARENT_CONFLICT":
                side=row["claim"][0]
                if (h,p+side) not in raw:
                    continue
                value=raw[h,p+side][5]
            if flag=="REGISTRATION_NUMBER_CONFLICT":
                value=obs[7]
            if value not in examples:
                examples[value]=h+"/"+p+" → "+str(value)
                if str(obs[9]).startswith("https://") and obs[9] not in row["sources"]:
                    row["sources"].append(obs[9])
        row["sample"]=list(examples.values())


def connect_roots(d):
    """Join EAHS roots to ancestors only under a unique number and a complete family match."""
    idx=d.identities
    by_number=defaultdict(list)
    for u in idx.graph:
        record=idx.records[u]
        if record["authority"]=="EAHS" and record["registration"] and record["status"] in ("Documented","EAHS verified"):
            by_number[str(record["registration"])].append(u)
    idx.root_links={}
    for h,r in d.horses.items():
        if h in idx.blocked or not str(r["Registry"]).startswith("EAHS"):
            continue
        candidates=by_number[str(r["Registration"])]
        if len(candidates)!=1:
            continue
        u=candidates[0]
        info=idx.records[u]
        parents=idx.graph[u]
        if (u in d.graphs[h] or not all(parents) or list(d.graphs[h][h])!=parents
                or compact(r["Name_English"])!=compact(info["english"])
                or {"Stallion":"S","Mare":"D"}.get(r["Sex"])!=info["role"]
                or any((h,p) not in idx.documented for p in parents)):
            continue
        if info["birth_year"] and str(r["DOB"])[:4]!=info["birth_year"]:
            continue
        idx.root_links[h]=u
        info.update(root_id=h,sex=r["Sex"],dob=r["DOB"])
        if re.search("[\u0600-\u06ff]",str(r["Name_Arabic"])):
            info["arabic"]=r["Name_Arabic"]
        for alias,target in idx.remap.items():
            if target==u:
                idx.records[alias]={**info,"local":alias}
    idx.stats["root_links"]=len(idx.root_links)


def persist(d, raw, certs, claims, original, history, target):
    idx=d.identities
    def dump(x):
        return json.dumps(x, ensure_ascii=False, default=str)
    target.parent.mkdir(exist_ok=True,parents=True)
    fd,name=tempfile.mkstemp(dir=target.parent,suffix=".sqlite")
    os.close(fd)
    try:
        db=sqlite3.connect(name)
        try:
            db.executescript("""
            CREATE TABLE horse(canonical TEXT PRIMARY KEY,authority TEXT,registration TEXT,
                english TEXT,arabic TEXT,birth_year TEXT,role TEXT,sire TEXT,dam TEXT,status TEXT,aliases TEXT);
            CREATE TABLE local_id(local TEXT PRIMARY KEY,canonical TEXT,decision TEXT);
            CREATE TABLE root(root TEXT PRIMARY KEY,record TEXT,canonical TEXT);
            CREATE TABLE evidence(canonical TEXT,source TEXT);
            CREATE INDEX evidence_id ON evidence(canonical);
            CREATE TABLE occurrence(root TEXT,path TEXT,p5 TEXT,p10 TEXT,analysis TEXT,PRIMARY KEY(root,path));
            CREATE TABLE mapping(root TEXT,canonical TEXT,basis TEXT,PRIMARY KEY(root,canonical));
            CREATE TABLE edge(child TEXT,role TEXT,parent TEXT,root TEXT,PRIMARY KEY(child,role,root));
            CREATE TABLE audit(id INTEGER PRIMARY KEY,entity TEXT,disposition TEXT,original TEXT,decision TEXT);
            CREATE TABLE certificate(record TEXT);
            CREATE TABLE release(p5 TEXT,p10 TEXT,sources TEXT,stats TEXT);
            """)
            from app.research.p10_dataset import VERSION
            db.execute("INSERT INTO release VALUES(?,?,?,?)",(ARCHIVE,VERSION,sha256(SOURCES.read_text(encoding="utf8").encode()).hexdigest(),dump(idx.stats)))
            db.executemany("INSERT INTO root VALUES(?,?,?)",((h,dump(r),"AH:"+idx.root_links[h] if h in getattr(idx,"root_links",{}) else None) for h,r in d.horses.items()))
            db.executemany("INSERT INTO certificate VALUES(?)",((dump(r),) for r in certs))
            for u,r in idx.records.items():
                key=r["canonical"]
                db.execute("INSERT INTO local_id VALUES(?,?,?)",(u,key,dump(r)))
                if u in idx.remap or key is None:
                    continue
                db.execute("INSERT INTO horse VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (key,r["authority"],r["registration"],r["english"],r["arabic"],r["birth_year"],
                     r["role"],*r["parents"],r["status"],dump(r["aliases"])))
                db.executemany("INSERT INTO evidence VALUES(?,?)",((key,url) for url in idx.sources[u]))
            db.executemany("INSERT INTO occurrence VALUES(?,?,?,?,?)",
                ((h,p,dump(raw.get((h,p))),dump(original[h,p]),dump(r)) for h,x in d.slots.items() for p,r in x.items()))
            for (h,u),basis in idx.documented.items():
                db.execute("INSERT INTO mapping VALUES(?,?,?)",(h,"AH:"+u,basis))
                for s,p,q in zip("SD",idx.graph[u],d.graphs[h][u]):
                    if p and p==q and (h,p) in idx.documented:
                        db.execute("INSERT INTO edge VALUES(?,?,?,?)",("AH:"+u,s,"AH:"+p,h))
            for decision in idx.decisions:
                for v in decision.get("families",[]):
                    s=decision["claim"][0]
                    db.execute("INSERT INTO edge VALUES(?,?,?,?)",
                        ("AH:"+v,s,"AH:"+idx.graph[v][int(s=="D")],"audit:"+str(decision["audit"])))
                if "approved_parent" in decision:
                    db.execute("INSERT INTO edge VALUES(?,?,?,?)",
                        ("AH:"+idx.remap.get(decision["uid"],decision["uid"]),decision["role"],
                         decision["approved_parent"],"audit:"+str(decision["audit"])))
            db.executemany("INSERT INTO audit VALUES(?,?,?,?,?)",
                ((r["audit"],r["uid"],r["disposition"],dump(old),dump(r)) for r,old in zip(idx.decisions,history,strict=True)))
            db.commit()
        finally:
            db.close()
        os.replace(name,target)
    finally:
        Path(name).unlink(missing_ok=True)


def census(d):
    stallions=[u for u,r in d.horses.items() if r["Sex"]=="Stallion"]
    mares=[u for u,r in d.horses.items() if r["Sex"]=="Mare"]
    totals=Counter()
    for a,b in product(stallions,mares):
        if d.graphs[a].keys() & d.graphs[b].keys() or d.identities.direct(a,b):
            pair=d.identities._pair(a,b)
            if pair["coi"] is not None:
                totals["calculable"]+=1
                totals["documented"]+=int(set(pair["shared"])==set(pair["documented_ids"]))
    return dict(totals,total=len(stallions)*len(mares))


def install(d,rows):
    old=archive()
    if not old:
        return
    original={(h,p):dict(r) for h,x in d.slots.items() for p,r in x.items()}
    history=list(rows("Review_Disposition"))
    recount=os.getenv("HORSE_RECOUNT")=="1"
    if recount:
        before=census(d)
    raw,certs,claims=build(d,rows,old)
    idx=d.identities
    connect_roots(d)
    for h,x in d.slots.items():
        for r in x.values():
            if (h,r["Ancestor_ID"]) not in idx.documented:
                r["canonical_id"]=r["identity_basis"]=None
    ref=d.reference["AHF-00004"]
    if all(r["Ancestor_ID"] for r in d.slots["AHF-00004"].values()):
        ref.update(Known_Positions=30,Completeness_fraction=1,Pedigree_Completeness=100,
                   archive_status=ref["Status"],Status="PROVISIONAL_4GEN")
        d.statistics["mean_completeness_percent"]=sum(x["Pedigree_Completeness"] for x in d.reference.values())/len(d.reference)
        d.statistics["coi_status"]=dict(Counter(x["Status"] for x in d.reference.values()))
    counters=Counter()
    for item in idx.decisions:
        u=item["uid"]
        review=d.reviews[u][counters[u]]
        counters[u]+=1
        review.update(Status=item["disposition"],Final_disposition=item["reason"])
    idx.stats["resolved"]=sum(r["disposition"] not in ("Unresolved","Original claim retained") for r in idx.decisions)
    idx.stats["canonical"]=len(idx.records)-len(idx.remap)-len(SPLITS)
    path=SOURCES.with_name("registry_counts.json")
    from app.research.p10_dataset import VERSION
    fingerprint=[ARCHIVE,VERSION,sha256(SOURCES.read_text(encoding="utf8").encode()).hexdigest()]
    if recount:
        counts=dict(fingerprint=fingerprint,before=before,after=census(d))
        path.write_text(json.dumps(counts,indent=2),encoding="utf8")
    if path.exists():
        counts=json.loads(path.read_text(encoding="utf8"))
        if counts["fingerprint"]==fingerprint:
            idx.stats["pairs"]=counts
    target=Path(os.getenv("HORSE_IDENTITY_DB",str(old.parent/"global-registry.sqlite")))
    try:
        persist(d,raw,certs,claims,original,history,target)
    except PermissionError:
        persist(d,raw,certs,claims,original,history,Path(tempfile.gettempdir())/"horse-registry.sqlite")
