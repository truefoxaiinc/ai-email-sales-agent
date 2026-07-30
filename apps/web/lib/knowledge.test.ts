import {describe,expect,it} from "vitest";
import {sourceReference,validateKnowledgeFile} from "./knowledge";

describe("knowledge UI safety",()=>{
  it("rejects unsupported, empty, and oversized uploads",()=>{
    expect(validateKnowledgeFile("payload.html",10)).toContain("PDF");
    expect(validateKnowledgeFile("policy.txt",0)).toContain("empty");
    expect(validateKnowledgeFile("manual.pdf",25_000_001)).toContain("25 MB");
    expect(validateKnowledgeFile("policy.md",100)).toBeNull();
  });
  it("does not fabricate page or row references",()=>{
    expect(sourceReference(null,null,null)).toBe("Document section");
    expect(sourceReference(4,null,"Warranty")).toBe("Page 4 • Warranty");
    expect(sourceReference(null,8,null)).toBe("Row 8");
  });
});
