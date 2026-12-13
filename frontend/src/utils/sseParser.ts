import type { ParsedSSEFrame } from "../types/audit";

/**
 * Parses a buffer of raw SSE text into complete frames + remaining incomplete buffer.
 */
export function parseSSEBuffer(buffer: string): {
  frames: ParsedSSEFrame[];
  remainder: string;
} {
  const normalized = buffer.replace(/\r\n/g, "\n");
  const blocks = normalized.split("\n\n");
  const remainder = blocks.pop() ?? "";
  const frames: ParsedSSEFrame[] = [];

  for (const block of blocks) {
    const trimmed = block.trim();
    if (!trimmed) continue;

    let eventName = "message";
    const dataLines: string[] = [];

    for (const line of trimmed.split("\n")) {
      if (line.startsWith("event:")) {
        eventName = line.slice("event:".length).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice("data:".length).trim());
      }
    }

    const rawData = dataLines.join("\n");
    if (!rawData) continue;

    try {
      const parsed = JSON.parse(rawData) as Record<string, unknown>;
      frames.push({ event: eventName, data: parsed });
    } catch {
      // Skip malformed partial JSON frames gracefully
    }
  }

  return { frames, remainder };
}
