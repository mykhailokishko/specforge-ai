import { MessageSquare, Send } from "lucide-react";
import { useState } from "react";
import type { ChatTurn } from "../types/audit";

interface FollowUpChatProps {
  sessionId: string;
  turns: ChatTurn[];
  onSend: (message: string) => Promise<void>;
}

export function FollowUpChat({ sessionId, turns, onSend }: FollowUpChatProps) {
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = input.trim();
    if (!q || sending) return;
    setSending(true);
    setInput("");
    try {
      await onSend(q);
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-400">
        <span className="inline-flex items-center gap-1.5">
          <MessageSquare className="h-4 w-4 text-indigo-400" />
          Checkpoint Follow-Up Chat
        </span>
        <span className="font-mono text-[11px] text-slate-500">session: {sessionId.slice(0, 8)}</span>
      </div>

      {turns.length > 0 && (
        <div className="flex max-h-56 flex-col gap-2 overflow-y-auto rounded-lg border border-slate-800 bg-slate-950 p-3">
          {turns.map((t, i) => (
            <div key={i} className={`text-xs ${t.role === "user" ? "text-indigo-300" : "text-slate-200"}`}>
              <span className="font-semibold">{t.role === "user" ? "You: " : "Agent: "}</span>
              {t.content}
            </div>
          ))}
          {sending && (
            <div className="text-xs italic text-slate-400">Agent: Thinking...</div>
          )}
        </div>
      )}

      <form onSubmit={(e) => void handleSubmit(e)} className="flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about a violation or request a rewrite..."
          className="flex-1 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending || !input.trim()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" />
          Ask
        </button>
      </form>
    </div>
  );
}
