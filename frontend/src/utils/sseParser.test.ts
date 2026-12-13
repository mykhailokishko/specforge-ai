import { describe, expect, it } from "vitest";
import { parseSSEBuffer } from "./sseParser";

describe("parseSSEBuffer", () => {
  it("parses multiple SSE frames and retains trailing partial frame", () => {
    const input =
      'event: node_started\ndata: {"node":"RetrieveSpec"}\n\n' +
      'event: trace_span\ndata: {"node":"RetrieveSpec","latency_ms":12}\n\n' +
      'event: final_report\ndata: {"status":"PA';

    const res = parseSSEBuffer(input);
    expect(res.frames).toHaveLength(2);
    expect(res.frames[0].event).toBe("node_started");
    expect(res.frames[0].data.node).toBe("RetrieveSpec");
    expect(res.frames[1].event).toBe("trace_span");
    expect(res.remainder).toContain("final_report");
  });

  it("ignores malformed JSON without throwing", () => {
    const res = parseSSEBuffer('event: node_started\ndata: {bad_json\n\n');
    expect(res.frames).toHaveLength(0);
  });
});
