"use client";

import { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { Scale, Send, Square, BookOpen, Globe, Clock, FileText } from "lucide-react";
import { useLegalChat } from "@/lib/useLegalChat";
import { Markdown } from "@/components/Markdown";

const TOOL_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  buscar_ley: BookOpen,
  buscar_jurisprudencia_y_noticias: Globe,
  obtener_fecha_hora: Clock,
};

const TOOL_LABELS: Record<string, string> = {
  buscar_ley: "Buscando en la base legal",
  buscar_jurisprudencia_y_noticias: "Buscando jurisprudencia / noticias",
  obtener_fecha_hora: "Consultando fecha y hora",
};

export default function ChatPage() {
  const { messages, send, stop, loading, sessionId } = useLegalChat();
  const [input, setInput] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!input.trim()) return;
    send(input);
    setInput("");
  }

  return (
    <div className="flex flex-col h-screen">
      <header className="border-b border-slate-200 dark:border-slate-800 px-6 py-3 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2">
          <Scale className="w-6 h-6 text-brand-600" />
          <span className="font-semibold">LegalBot AR</span>
        </Link>
        <Link
          href="/documento"
          className="flex items-center gap-2 text-sm text-slate-600 hover:text-brand-600"
        >
          <FileText className="w-4 h-4" /> Generar documento
        </Link>
      </header>

      <div ref={scrollRef} className="flex-1 overflow-y-auto px-6 py-8">
        <div className="mx-auto max-w-3xl space-y-6">
          {messages.length === 0 && (
            <div className="text-center text-slate-500 mt-20">
              <p className="text-lg mb-2">¿Cuál es tu consulta?</p>
              <p className="text-sm">
                Ej: <em>"Compré online y no me llegó el producto, ¿qué puedo hacer?"</em>
              </p>
            </div>
          )}

          {messages.map((m) => (
            <div key={m.id} className={m.role === "user" ? "flex justify-end" : ""}>
              <div
                className={
                  m.role === "user"
                    ? "max-w-[80%] rounded-2xl bg-brand-600 text-white px-4 py-2.5"
                    : m.blocked
                    ? "max-w-[90%] rounded-xl border border-amber-300 bg-amber-50 dark:bg-amber-950/30 px-4 py-3 text-amber-900 dark:text-amber-200"
                    : "max-w-[90%]"
                }
              >
                {m.role === "assistant" && m.toolCalls && m.toolCalls.length > 0 && (
                  <div className="mb-3 space-y-1">
                    {m.toolCalls.map((tc, i) => {
                      const Icon = TOOL_ICONS[tc.name] || BookOpen;
                      return (
                        <div
                          key={i}
                          className="inline-flex items-center gap-2 text-xs text-slate-500 bg-slate-100 dark:bg-slate-800 rounded-full px-3 py-1 mr-2"
                        >
                          <Icon className="w-3 h-3" />
                          {TOOL_LABELS[tc.name] || tc.name}
                        </div>
                      );
                    })}
                  </div>
                )}
                {m.role === "assistant" ? (
                  m.content ? <Markdown>{m.content}</Markdown> : <span className="text-slate-400">…</span>
                ) : (
                  <p className="whitespace-pre-wrap">{m.content}</p>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      <form
        onSubmit={handleSubmit}
        className="border-t border-slate-200 dark:border-slate-800 px-6 py-4"
      >
        <div className="mx-auto max-w-3xl flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Escribí tu consulta…"
            className="flex-1 rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-4 py-3 outline-none focus:border-brand-500"
            disabled={loading}
          />
          {loading ? (
            <button
              type="button"
              onClick={stop}
              className="rounded-lg bg-slate-200 dark:bg-slate-700 px-4"
              aria-label="Detener"
            >
              <Square className="w-5 h-5" />
            </button>
          ) : (
            <button
              type="submit"
              className="rounded-lg bg-brand-600 text-white px-4 hover:bg-brand-700 disabled:opacity-50"
              disabled={!input.trim()}
              aria-label="Enviar"
            >
              <Send className="w-5 h-5" />
            </button>
          )}
        </div>
        {sessionId && (
          <p className="mx-auto max-w-3xl mt-2 text-[10px] text-slate-400 font-mono">
            session: {sessionId}
          </p>
        )}
      </form>
    </div>
  );
}
