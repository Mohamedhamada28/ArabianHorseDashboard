import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";
import { AuditPanel } from "./AuditPanel";

it("shows read-only review results for the pinned population", () => {
  const markup = renderToStaticMarkup(<AuditPanel m={{total:6031}} ar={false} />);
  expect(markup).toContain("244 flagged");
  expect(markup).toContain("267 unresolved");
  expect(markup).toContain("16% – 88%");
  expect(markup).toContain("One-Class SVM");
  expect(markup).toContain("ANC-01521");
  expect(markup).toContain("eahs.ae");
  expect(markup).not.toMatch(/<button|<form/);
});
it("localizes the panel and does not present it for other populations", () => {
  expect(renderToStaticMarkup(<AuditPanel m={{total:6031}} ar />)).toContain("قواعد السجل");
  expect(renderToStaticMarkup(<AuditPanel m={{total:42}} ar />)).toBe("");
});
