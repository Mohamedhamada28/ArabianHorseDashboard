import {displayPercent} from "./preferences";
import { useEffect, useState } from "react";
import { request } from "./session";

export const codes = ["CA", "LFS", "SCID", "OAAM1"] as const;
export type Code = (typeof codes)[number];
export type Horse = {
  id: string;
  name: string;
  arabic: string;
  sex: string;
  registration: string | null;
  year: number | null;
  registry?: string;
  verification?: string;
  evidence: string;
};
export type Path = {
  ancestor: string;
  sire_path: string[];
  dam_path: string[];
  contribution: number;
  ancestral_f: number;
};
export type COI = {
  status: string;
  coi: number | null;
  tabular?: number;
  reference?: number | null;
  reference_status?: string;
  paths: Path[];
  tier?: string;
  assumptions: string;
  reason?: string;
};
export type Slot = {
  position: string;
  id: string | null;
  canonical_id?: string;
  identity_basis?: string;
  source_id: string | null;
  name: string | null;
  registration: string | null;
  status: string;
  verification: string | null;
  shared: boolean;
  edge: string | null;
  flags: string | null;
  source: string | null;
  issues: Record<string, string>[];
};
export type Profile = {
  horse: Horse;
  positions: Slot[];
  individual: COI;
  clinical: Record<Code, string>;
  cross_root_status?: string;
  explanation?: {en:string;ar:string};
  genetic_scenarios?: Record<string,{P_Clear:number;P_Carrier:number;P_Affected:number;Scenario_Type:string;Founder_q:number}>;
  shared: string[];
  eligible: number;
  total: number;
};
export type Summary = {
  identity_registry?: import("./RegistryPanel").Registry;
  identity_evaluation?: Record<string,number>;
  release?: string;
  statistics?: Record<string,number|Record<string,number>>;
  counts: Record<string, number>;
  clinical: number;
  verified_genotypes: number;
  version: string;
  filename: string;
  conditions: Record<Code, Record<string, string>>;
  disputed_horses: string[];
  scenario_reviews: {
    scenario: string;
    sire: string;
    dam: string;
    status: string;
    basis: string;
  }[];
  quality_gates: {
    QUALITY_GATE: string;
    STATUS: string;
    METHOD_OR_EVIDENCE: string;
  }[];
  issues: string[];
};
export type Distribution = {
  clear: number | null;
  carrier: number | null;
  affected: number | null;
  status: string;
  square: number[][] | null;
};
export type ResearchScenario = {
  status: string;
  clear: number | null;
  carrier: number | null;
  affected: number | null;
  bounds?: Record<"clear" | "carrier" | "affected", [number, number]>;
  bounds_scope?: string;
  assumption?: string;
  parent_evidence?: Record<"sire" | "dam", {
    scenario_type: string;
    founder_q: number;
    graph_status: string;
    clinical_status: string;
  }>;
};
export type IdentityCandidate = {
  candidate_id: string;
  names: string[];
  sire_positions: string[];
  dam_positions: string[];
  status: string;
};
export type Assessment = {
  dataset_sha256: string;
  evidence: string;
  clinical_risk: string;
  pedigree: COI & {
    sire: Horse;
    dam: Horse;
    kinship: number | null;
    additive: number | null;
    shared: string[];
    identity_scope?: string;
    identity_evidence?: Record<string,{basis:string|null;source:string|null}>;
    identity_candidates?: IdentityCandidate[];
    identity_scenario?: {status: string; reason?: string; assumptions: string; coi?: number; tabular?: number; kinship?: number; additive?: number; matched_ids?: string[]; review_ids?: string[]; path_count?: number};
    completeness: (number | null)[];
  };
  diseases: Record<Code, Distribution>;
  population_scenarios?: Partial<Record<Code, ResearchScenario>>;
  screening: string | null;
  model: {
    label?: string;
    explanation?: {class:string;contributions:Record<string,number>};
    agreement?: boolean;
    inputs?: Record<string, number>;
    status: string;
    reason?: string;
  };
  next_step: string;
};
type Metrics = {
  accuracy: number;
  balanced_accuracy: number;
  macro_f1: number;
  high_recall: number;
  classes: Record<string, { precision: number; recall: number }>;
  confusion_matrix: number[][];
};
export type Evaluation = {
  evaluation: {
    rule_baseline?:Metrics;
    samples: number;
    families: number;
    features: string[];
    validation: string;
    metrics: Record<string, Metrics>;
    folds: {
      fold: number;
      train: number;
      validation: number;
      family_overlap: number;
    }[];
    feature_importance: Record<string, number>;
  } | null;
  historical_p4: Record<string, string>[];
  historical_p5: Record<string, unknown>[];
};
export const percent = (n: number | null | undefined, missing = "Calculation inputs required") =>
  n == null || !Number.isFinite(n)
    ? missing
    : displayPercent(n);
export function useResearch<T>(path: string | null, body?: string) {
  const [state, set] = useState<{ key: string; data?: T; error?: string }>({
    key: "",
  });
  const key = JSON.stringify([path, body]);
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    request<T>("/research/" + path, {
      signal: controller.signal,
      ...(body ? { method: "POST", body } : {}),
    })
      .then((data) => {
        if (!controller.signal.aborted) set({ key, data });
      })
      .catch((e) => {
        if (!controller.signal.aborted)
          set({ key, error: String(e.message || e) });
      });
    return () => controller.abort();
  }, [path, body, key]);
  return state.key === key ? state : { key };
}
