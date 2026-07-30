import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ProductKnowledgeSection } from "./product-knowledge-section";
import type { KnowledgeSource } from "@/types/api";

describe("ProductKnowledgeSection", () => {
  it("shows linked approved knowledge without presenting it as authoritative pricing", () => {
    const html = renderToStaticMarkup(
      <ProductKnowledgeSection
        sources={[{
          id: "source-1",
          title: "Atlas AP-200 Approved Knowledge",
          original_filename: "atlas.docx",
          source_type: "docx",
          status: "indexed",
          version: 1,
          created_at: "2026-07-29T00:00:00Z",
        } as KnowledgeSource]}
      />,
    );

    expect(html).toContain("Atlas AP-200 Approved Knowledge");
    expect(html).toContain("/knowledge/source-1");
    expect(html).toContain("prices remain controlled by the structured pricing system");
  });
});
