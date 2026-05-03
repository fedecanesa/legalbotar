import Link from "next/link";
import { Scale, MessageSquare, FileText } from "lucide-react";

export default function Home() {
  return (
    <main className="mx-auto max-w-3xl px-6 py-20">
      <div className="flex items-center gap-3 mb-6">
        <Scale className="w-10 h-10 text-brand-600" />
        <h1 className="text-4xl font-bold tracking-tight">LegalBot AR</h1>
      </div>

      <p className="text-lg text-slate-600 dark:text-slate-300 mb-10 leading-relaxed">
        Asistente legal de <strong>Defensa del Consumidor</strong> en Argentina. Te explica tus
        derechos citando artículos de la <em>Ley 24.240</em>, <em>Ley 26.993</em> y el{" "}
        <em>Código Civil y Comercial</em>, y te ayuda a redactar reclamos, denuncias y cartas documento.
      </p>

      <div className="grid sm:grid-cols-2 gap-4">
        <Link
          href="/chat"
          className="group rounded-xl border border-slate-200 dark:border-slate-700 p-6 hover:border-brand-500 transition"
        >
          <MessageSquare className="w-8 h-8 text-brand-600 mb-3" />
          <h2 className="text-xl font-semibold mb-1">Consultar</h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Hacé tu pregunta y recibí una respuesta con citas legales verificables.
          </p>
        </Link>

        <Link
          href="/documento"
          className="group rounded-xl border border-slate-200 dark:border-slate-700 p-6 hover:border-brand-500 transition"
        >
          <FileText className="w-8 h-8 text-brand-600 mb-3" />
          <h2 className="text-xl font-semibold mb-1">Generar documento</h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Reclamo formal, denuncia ante Defensa del Consumidor o carta documento.
          </p>
        </Link>
      </div>

      <p className="mt-12 text-xs text-slate-500">
        Información orientativa, no reemplaza el asesoramiento de un abogado/a matriculado/a.
      </p>
    </main>
  );
}
