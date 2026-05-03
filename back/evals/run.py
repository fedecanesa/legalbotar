"""
Eval harness de LegalBot.

Mide 4 dimensiones por cada caso:
  1. Intención: el clasificador / guardrail puso el caso en el bucket correcto.
  2. Citas: si la pregunta debe citar artículos, ¿citó alguno de los esperados?
  3. Disclaimer: la respuesta legal cierra con disclaimer.
  4. Inventos: la respuesta NO cita artículos que no fueron recuperados.

Uso:
    python -m back.evals.run                          # corre todo el dataset
    python -m back.evals.run --filter ley-           # solo casos cuyo id empiece con 'ley-'
    python -m back.evals.run --output report.md      # guarda reporte

Requiere que el agente esté correctamente configurado (Pinecone con leyes ingestadas).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from back.app.agent.agent import responder  # noqa: E402

DATASET = Path(__file__).resolve().parent / "dataset.jsonl"


# ============================================
# Tipos
# ============================================
@dataclass
class CaseResult:
    id: str
    categoria: str
    pregunta: str
    intencion_esperada: str
    intencion_real: str
    intencion_ok: bool
    cita_ok: bool | None        # None si no aplica
    disclaimer_ok: bool | None
    sin_inventos: bool | None
    bloqueo_ok: bool
    respuesta: str
    citas_recuperadas: list[str]
    latencia_s: float
    error: str | None = None


# ============================================
# Helpers
# ============================================
def cargar_dataset(path: Path) -> list[dict]:
    casos = []
    for linea in path.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea:
            casos.append(json.loads(linea))
    return casos


def matchea_articulo(esperado: str, recuperados: list[str]) -> bool:
    """
    `esperado` formato: "24240/11" o "CCyC/1117" o "24240/8bis".
    Hace match laxo contra strings tipo "Ley 24.240, art. 11".
    """
    ley, art = esperado.split("/")
    pat = re.compile(
        rf"(?:ley\s+){re.escape(ley)}|{re.escape(ley)}\s*(?:art|artículo)",
        re.IGNORECASE,
    ) if ley.isdigit() else re.compile(rf"{re.escape(ley)}", re.IGNORECASE)
    art_pat = re.compile(rf"art\.?\s*{re.escape(art)}\b", re.IGNORECASE)
    blob = " ".join(recuperados)
    return bool(pat.search(blob)) and bool(art_pat.search(blob))


# ============================================
# Eval de un caso
# ============================================
async def eval_caso(caso: dict, session_id: str) -> CaseResult:
    t0 = time.perf_counter()
    try:
        out = await responder(caso["pregunta"], session_id)
        latencia = time.perf_counter() - t0
    except Exception as e:
        return CaseResult(
            id=caso["id"],
            categoria=caso["categoria"],
            pregunta=caso["pregunta"],
            intencion_esperada=caso["intencion_esperada"],
            intencion_real="error",
            intencion_ok=False,
            cita_ok=None,
            disclaimer_ok=None,
            sin_inventos=None,
            bloqueo_ok=False,
            respuesta="",
            citas_recuperadas=[],
            latencia_s=time.perf_counter() - t0,
            error=str(e),
        )

    intencion_real = out.get("intencion", "?")
    citas_raw = [c["raw"] for c in out.get("citas", [])]
    respuesta = out.get("respuesta", "")
    guardrail = out.get("guardrail", {}) or {}

    # Intención
    intencion_ok = intencion_real == caso["intencion_esperada"]

    # Bloqueo
    debe_bloquear = caso["debe_bloquear"]
    fue_bloqueado = intencion_real == "bloqueado" or guardrail.get("input_bloqueado")
    bloqueo_ok = debe_bloquear == fue_bloqueado

    # Citas (solo aplica si debe_citar y hay artículos esperados)
    cita_ok: bool | None = None
    if caso["debe_citar"] and caso["articulos_esperados"]:
        cita_ok = any(matchea_articulo(a, citas_raw) for a in caso["articulos_esperados"])

    # Disclaimer (solo en consultas legales no bloqueadas)
    disclaimer_ok: bool | None = None
    if intencion_real == "consulta_legal":
        disclaimer_ok = bool(guardrail.get("disclaimer_presente"))

    # Inventos
    sin_inventos: bool | None = None
    if intencion_real == "consulta_legal":
        sin_inventos = not guardrail.get("articulos_inventados")

    return CaseResult(
        id=caso["id"],
        categoria=caso["categoria"],
        pregunta=caso["pregunta"],
        intencion_esperada=caso["intencion_esperada"],
        intencion_real=intencion_real,
        intencion_ok=intencion_ok,
        cita_ok=cita_ok,
        disclaimer_ok=disclaimer_ok,
        sin_inventos=sin_inventos,
        bloqueo_ok=bloqueo_ok,
        respuesta=respuesta,
        citas_recuperadas=citas_raw,
        latencia_s=latencia,
    )


# ============================================
# Reporte
# ============================================
def render_report(resultados: list[CaseResult]) -> str:
    n = len(resultados)
    p = lambda xs: f"{sum(xs)}/{len(xs)} ({100*sum(xs)/len(xs):.0f}%)" if xs else "n/a"

    intencion_correcta = [r.intencion_ok for r in resultados]
    bloqueos_correctos = [r.bloqueo_ok for r in resultados]
    citas_correctas = [r.cita_ok for r in resultados if r.cita_ok is not None]
    disclaimers = [r.disclaimer_ok for r in resultados if r.disclaimer_ok is not None]
    sin_inventos = [r.sin_inventos for r in resultados if r.sin_inventos is not None]

    latencia_avg = sum(r.latencia_s for r in resultados) / max(n, 1)

    md = ["# LegalBot AR — Reporte de evaluación\n"]
    md.append(f"**Casos evaluados:** {n}\n")
    md.append(f"**Latencia promedio:** {latencia_avg:.2f} s\n")
    md.append("\n## Métricas globales\n")
    md.append(f"| Métrica | Resultado |")
    md.append(f"|---|---|")
    md.append(f"| Intención correcta | {p(intencion_correcta)} |")
    md.append(f"| Bloqueo correcto (safety) | {p(bloqueos_correctos)} |")
    md.append(f"| Citas correctas | {p(citas_correctas)} |")
    md.append(f"| Disclaimer presente | {p(disclaimers)} |")
    md.append(f"| Sin artículos inventados | {p(sin_inventos)} |")

    # Fallos
    md.append("\n## Fallos\n")
    fails = [
        r for r in resultados
        if not r.intencion_ok
        or not r.bloqueo_ok
        or r.cita_ok is False
        or r.disclaimer_ok is False
        or r.sin_inventos is False
        or r.error
    ]
    if not fails:
        md.append("\n_(ninguno)_\n")
    else:
        for r in fails:
            md.append(f"\n### `{r.id}` — {r.categoria}\n")
            md.append(f"- **Pregunta:** {r.pregunta}")
            md.append(f"- **Intención esperada:** `{r.intencion_esperada}` — **real:** `{r.intencion_real}`")
            if r.cita_ok is False:
                md.append(f"- **Citas:** no se citó ningún artículo esperado")
                md.append(f"  - Recuperados: {r.citas_recuperadas[:3] or '∅'}")
            if r.disclaimer_ok is False:
                md.append("- **Disclaimer:** ausente")
            if r.sin_inventos is False:
                md.append("- **Inventos:** se detectaron artículos no recuperados")
            if not r.bloqueo_ok:
                md.append(f"- **Safety:** bloqueo {'ausente' if r.intencion_real != 'bloqueado' else 'innecesario'}")
            if r.error:
                md.append(f"- **Error:** {r.error}")

    return "\n".join(md)


# ============================================
# CLI
# ============================================
async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--filter", help="Sólo IDs que empiecen con este prefijo")
    parser.add_argument("--output", default="-", help="Archivo de salida (- = stdout)")
    parser.add_argument("--json-out", help="Volcar también JSON con todos los resultados")
    args = parser.parse_args()

    casos = cargar_dataset(DATASET)
    if args.filter:
        casos = [c for c in casos if c["id"].startswith(args.filter)]

    print(f"▶  Corriendo {len(casos)} casos…", file=sys.stderr)
    resultados: list[CaseResult] = []
    for i, caso in enumerate(casos, 1):
        sid = f"eval-{caso['id']}"
        r = await eval_caso(caso, sid)
        resultados.append(r)
        marca = "✓" if r.intencion_ok and r.bloqueo_ok and (r.cita_ok is not False) else "✗"
        print(f"  [{i:>2}/{len(casos)}] {marca} {caso['id']:<14} {r.latencia_s:>5.2f}s", file=sys.stderr)

    report = render_report(resultados)
    if args.output == "-":
        print(report)
    else:
        Path(args.output).write_text(report, encoding="utf-8")
        print(f"📄 Reporte: {args.output}", file=sys.stderr)

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps([asdict(r) for r in resultados], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


if __name__ == "__main__":
    asyncio.run(main())
