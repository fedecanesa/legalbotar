"use client";

import { useState } from "react";
import Link from "next/link";
import { Scale, ArrowLeft, ArrowRight, Download, Loader2, FileText } from "lucide-react";
import { Markdown } from "@/components/Markdown";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type TipoDoc = "reclamo_empresa" | "denuncia_defensa_consumidor" | "carta_documento";

const TIPOS: { id: TipoDoc; titulo: string; descripcion: string }[] = [
  {
    id: "reclamo_empresa",
    titulo: "Reclamo formal a la empresa",
    descripcion: "Primer paso. Carta o email exigiendo solución antes de escalar.",
  },
  {
    id: "denuncia_defensa_consumidor",
    titulo: "Denuncia ante Defensa del Consumidor",
    descripcion: "Cuando la empresa no responde. Se presenta vía Ventanilla Única Federal.",
  },
  {
    id: "carta_documento",
    titulo: "Carta documento",
    descripcion: "Intimación formal por Correo Argentino. Mayor peso legal.",
  },
];

type Form = {
  tipo: TipoDoc;
  nombre_consumidor: string;
  dni_consumidor: string;
  domicilio_consumidor: string;
  empresa: string;
  descripcion_hechos: string;
  fecha_compra: string;
  monto_reclamado: string;
  pretension: string;
};

const EMPTY: Form = {
  tipo: "reclamo_empresa",
  nombre_consumidor: "",
  dni_consumidor: "",
  domicilio_consumidor: "",
  empresa: "",
  descripcion_hechos: "",
  fecha_compra: "",
  monto_reclamado: "",
  pretension: "",
};

export default function DocumentoPage() {
  const [step, setStep] = useState(0);
  const [form, setForm] = useState<Form>(EMPTY);
  const [loading, setLoading] = useState(false);
  const [resultado, setResultado] = useState<{
    contenido: string;
    articulos_citados: string[];
  } | null>(null);

  const update = <K extends keyof Form>(k: K, v: Form[K]) => setForm((f) => ({ ...f, [k]: v }));

  async function generar() {
    setLoading(true);
    try {
      const res = await fetch(`${API}/api/documento/draft`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...form,
          fecha_compra: form.fecha_compra || null,
          monto_reclamado: form.monto_reclamado || null,
        }),
      });
      const data = await res.json();
      setResultado(data);
      setStep(3);
    } catch (e) {
      alert("Error: " + (e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  function descargar() {
    if (!resultado) return;
    const blob = new Blob([resultado.contenido], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${form.tipo}-${Date.now()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <main className="min-h-screen">
      <header className="border-b border-slate-200 dark:border-slate-800 px-6 py-3 flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2">
          <Scale className="w-6 h-6 text-brand-600" />
          <span className="font-semibold">LegalBot AR</span>
        </Link>
        <Link href="/chat" className="text-sm text-slate-600 hover:text-brand-600">
          Volver al chat
        </Link>
      </header>

      <div className="mx-auto max-w-2xl px-6 py-10">
        <h1 className="text-3xl font-bold mb-2">Generar documento</h1>
        <p className="text-slate-600 dark:text-slate-400 mb-8">
          Te ayudo a redactar el documento citando los artículos que correspondan. Paso {step + 1} de 4.
        </p>

        {/* Progress */}
        <div className="flex gap-2 mb-10">
          {[0, 1, 2, 3].map((s) => (
            <div
              key={s}
              className={`h-1 flex-1 rounded ${s <= step ? "bg-brand-600" : "bg-slate-200 dark:bg-slate-800"}`}
            />
          ))}
        </div>

        {/* Step 0: tipo */}
        {step === 0 && (
          <div className="space-y-3">
            {TIPOS.map((t) => (
              <button
                key={t.id}
                onClick={() => {
                  update("tipo", t.id);
                  setStep(1);
                }}
                className={`w-full text-left rounded-xl border p-5 transition ${
                  form.tipo === t.id
                    ? "border-brand-500 bg-brand-50 dark:bg-brand-700/10"
                    : "border-slate-200 dark:border-slate-700 hover:border-brand-500"
                }`}
              >
                <div className="flex items-start gap-3">
                  <FileText className="w-5 h-5 text-brand-600 mt-1" />
                  <div>
                    <h3 className="font-semibold mb-1">{t.titulo}</h3>
                    <p className="text-sm text-slate-600 dark:text-slate-400">{t.descripcion}</p>
                  </div>
                </div>
              </button>
            ))}
          </div>
        )}

        {/* Step 1: tus datos */}
        {step === 1 && (
          <div className="space-y-4">
            <h2 className="font-semibold">Tus datos</h2>
            <Field label="Nombre completo" value={form.nombre_consumidor} onChange={(v) => update("nombre_consumidor", v)} />
            <Field label="DNI" value={form.dni_consumidor} onChange={(v) => update("dni_consumidor", v)} />
            <Field label="Domicilio" value={form.domicilio_consumidor} onChange={(v) => update("domicilio_consumidor", v)} />
            <Field label="Empresa o comercio" value={form.empresa} onChange={(v) => update("empresa", v)} />
            <Nav onPrev={() => setStep(0)} onNext={() => setStep(2)} canNext={form.nombre_consumidor && form.dni_consumidor && form.empresa} />
          </div>
        )}

        {/* Step 2: hechos */}
        {step === 2 && (
          <div className="space-y-4">
            <h2 className="font-semibold">El caso</h2>
            <Field
              label="Descripción de los hechos"
              value={form.descripcion_hechos}
              onChange={(v) => update("descripcion_hechos", v)}
              textarea
              placeholder="Ej: El 12/03/2026 compré un televisor por la web de XYZ por $850.000. A los 10 días dejó de andar y la empresa se niega a cambiarlo o devolver el dinero."
            />
            <div className="grid grid-cols-2 gap-4">
              <Field label="Fecha de compra (opc.)" value={form.fecha_compra} onChange={(v) => update("fecha_compra", v)} type="date" />
              <Field label="Monto reclamado (opc.)" value={form.monto_reclamado} onChange={(v) => update("monto_reclamado", v)} placeholder="$" />
            </div>
            <Field
              label="¿Qué pedís?"
              value={form.pretension}
              onChange={(v) => update("pretension", v)}
              placeholder="Devolución del importe total + daño punitivo"
            />
            <Nav onPrev={() => setStep(1)} onNext={generar} canNext={!!form.descripcion_hechos && !!form.pretension} nextLabel={loading ? "Generando…" : "Generar"} loading={loading} />
          </div>
        )}

        {/* Step 3: resultado */}
        {step === 3 && resultado && (
          <div className="space-y-6">
            <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-6">
              <Markdown>{resultado.contenido}</Markdown>
            </div>

            {resultado.articulos_citados.length > 0 && (
              <div className="rounded-lg bg-brand-50 dark:bg-brand-700/10 border border-brand-100 dark:border-brand-700/30 p-4">
                <h3 className="font-semibold text-sm mb-2">Artículos citados</h3>
                <ul className="text-sm space-y-1">
                  {resultado.articulos_citados.map((a, i) => (
                    <li key={i}>• {a}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="flex gap-3">
              <button
                onClick={descargar}
                className="flex-1 flex items-center justify-center gap-2 rounded-lg bg-brand-600 text-white py-3 font-medium hover:bg-brand-700"
              >
                <Download className="w-4 h-4" /> Descargar (.md)
              </button>
              <button
                onClick={() => {
                  setStep(0);
                  setForm(EMPTY);
                  setResultado(null);
                }}
                className="rounded-lg border border-slate-300 dark:border-slate-700 px-4"
              >
                Nuevo
              </button>
            </div>
          </div>
        )}
      </div>
    </main>
  );
}

function Field({
  label,
  value,
  onChange,
  textarea,
  type = "text",
  placeholder,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  textarea?: boolean;
  type?: string;
  placeholder?: string;
}) {
  return (
    <label className="block">
      <span className="block text-sm font-medium mb-1.5">{label}</span>
      {textarea ? (
        <textarea
          value={value}
          onChange={(e) => onChange(e.target.value)}
          rows={5}
          placeholder={placeholder}
          className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-4 py-2.5 outline-none focus:border-brand-500"
        />
      ) : (
        <input
          value={value}
          onChange={(e) => onChange(e.target.value)}
          type={type}
          placeholder={placeholder}
          className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-transparent px-4 py-2.5 outline-none focus:border-brand-500"
        />
      )}
    </label>
  );
}

function Nav({
  onPrev,
  onNext,
  canNext,
  nextLabel = "Siguiente",
  loading,
}: {
  onPrev: () => void;
  onNext: () => void;
  canNext: boolean | string;
  nextLabel?: string;
  loading?: boolean;
}) {
  return (
    <div className="flex justify-between pt-4">
      <button
        onClick={onPrev}
        className="flex items-center gap-2 rounded-lg border border-slate-300 dark:border-slate-700 px-4 py-2 text-sm"
      >
        <ArrowLeft className="w-4 h-4" /> Atrás
      </button>
      <button
        onClick={onNext}
        disabled={!canNext || loading}
        className="flex items-center gap-2 rounded-lg bg-brand-600 text-white px-5 py-2 text-sm hover:bg-brand-700 disabled:opacity-50"
      >
        {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <ArrowRight className="w-4 h-4" />}
        {nextLabel}
      </button>
    </div>
  );
}
