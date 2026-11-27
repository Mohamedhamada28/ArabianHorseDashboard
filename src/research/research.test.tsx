import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { Coefficient, Notice } from "./Pedigree";
import { codes, percent } from "./data";

describe("published research evidence", () => {
  it("distinguishes missing coefficients, measured zero and threshold values", () => {
    expect([null, undefined, Number.NaN, Number.POSITIVE_INFINITY, 0, 0.03125, 0.125].map(n => percent(n))).toEqual([
      "Calculation inputs required",
      "Calculation inputs required",
      "Calculation inputs required",
      "Calculation inputs required",
      "0.00%",
      "3.13%",
      "12.50%",
    ]);
  });
  it("limits variant selection to the four assayed conditions", () => {
    expect(codes).toEqual(["CA", "LFS", "SCID", "OAAM1"]);
  });
  it("renders uncertainty and its source limitation without a fabricated percentage", () => {
    const html = renderToStaticMarkup(
      <Coefficient
        value={{
          coi: null,
          status: "NOT CALCULABLE",
          reason: "Unresolved parental identity",
          paths: [],
          assumptions: "Four generations",
        }}
      />,
    );
    expect(html).toContain("Unresolved parental identity");
    expect(html).not.toContain("0.00%");
  });
  it("shows a reportable zero with its independent check", () => {
    const html = renderToStaticMarkup(
      <Coefficient
        value={{
          coi: 0,
          tabular: 0,
          tier: "LOW",
          status: "CALCULATED",
          paths: [],
          assumptions: "Unrelated non-inbred founders",
        }}
      />,
    );
    expect(html).toContain("Independent matrix 0.00%");
    expect(html).toContain("Unrelated non-inbred founders");
  });
  it("announces errors and loading with distinct accessible roles", () => {
    expect(renderToStaticMarkup(<Notice error="Unavailable" />)).toContain(
      'role="alert"',
    );
    expect(renderToStaticMarkup(<Notice />)).toContain('role="status"');
  });
});
