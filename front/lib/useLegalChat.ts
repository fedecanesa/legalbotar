"use client";

import { useCallback, useRef, useState } from "react";

export type ToolEvent = { name: string; input?: unknown };

export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
  toolCalls?: ToolEvent[];
  blocked?: boolean;
};

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function useLegalChat(initialSessionId?: string) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(initialSessionId ?? null);
  const [loading, setLoading] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  const send = useCallback(
    async (text: string) => {
      if (!text.trim() || loading) return;

      const userMsg: ChatMessage = {
        id: crypto.randomUUID(),
        role: "user",
        content: text,
      };
      const assistantMsg: ChatMessage = {
        id: crypto.randomUUID(),
        role: "assistant",
        content: "",
        toolCalls: [],
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setLoading(true);

      const ctrl = new AbortController();
      abortRef.current = ctrl;

      try {
        const res = await fetch(`${API}/api/chat/stream`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ message: text, session_id: sessionId }),
          signal: ctrl.signal,
        });

        if (!res.body) throw new Error("Sin response.body");

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });

          const events = buffer.split("\n\n");
          buffer = events.pop() ?? "";

          for (const evRaw of events) {
            const line = evRaw.trim();
            if (!line.startsWith("data:")) continue;
            const json = line.slice(5).trim();
            if (!json) continue;
            try {
              const ev = JSON.parse(json);
              if (ev.event === "session" && ev.session_id) {
                setSessionId(ev.session_id);
              } else if (ev.event === "token") {
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantMsg.id ? { ...m, content: m.content + ev.data } : m
                  )
                );
              } else if (ev.event === "blocked") {
                setMessages((prev) =>
                  prev.map((m) => (m.id === assistantMsg.id ? { ...m, blocked: true } : m))
                );
              } else if (ev.event === "tool_start") {
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantMsg.id
                      ? { ...m, toolCalls: [...(m.toolCalls ?? []), { name: ev.name, input: ev.input }] }
                      : m
                  )
                );
              }
            } catch {
              /* ignorar parse errors */
            }
          }
        }
      } catch (e) {
        if ((e as Error).name !== "AbortError") {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantMsg.id
                ? { ...m, content: `Error: ${(e as Error).message}` }
                : m
            )
          );
        }
      } finally {
        setLoading(false);
        abortRef.current = null;
      }
    },
    [loading, sessionId]
  );

  const stop = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  return { messages, send, stop, loading, sessionId };
}
