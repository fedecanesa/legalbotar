"""
Ingesta de leyes a Supabase pgvector.

Estrategia: chunking por ARTÍCULO (no por tokens). En textos legales, el artículo
es la unidad semántica natural y permite citas precisas.

Uso:
    python -m back.scripts.ingest --ley 24240
    python -m back.scripts.ingest --all
    python -m back.scripts.ingest --reset      # vacía la tabla antes de re-ingestar

Requiere SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY y OPENAI_API_KEY en .env.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from langchain_community.vectorstores import SupabaseVectorStore
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from pypdf import PdfReader
from supabase.client import create_client

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from back.app.core.config import get_settings  # noqa: E402

settings = get_settings()

LEYES = {
    "24240": {
        "pdf": "data/leyes/Ley 24.240 — Defensa del Consumidor.pdf",
        "titulo": "Ley 24.240 - Defensa del Consumidor",
        "url": "https://servicios.infoleg.gob.ar/infolegInternet/anexos/0-4999/638/texact.htm",
    },
    "26993": {
        "pdf": "data/leyes/Ley 26.993 — Sistema de Resolución de Conflictos en Relaciones de Consumo (COPREC).pdf",
        "titulo": "Ley 26.993 - Sistema de Resolución de Conflictos en Relaciones de Consumo",
        "url": "https://servicios.infoleg.gob.ar/infolegInternet/anexos/235000-239999/235082/norma.htm",
    },
    "CCyC": {
        "pdf": "data/leyes/Código Civil y Comercial — arts. 1092 a 1122.pdf",
        "titulo": "Código Civil y Comercial - Contratos de consumo (arts. 1092-1122)",
        "url": "https://servicios.infoleg.gob.ar/infolegInternet/anexos/235000-239999/235975/norma.htm",
        "rango_arts": (1092, 1122),
    },
}

ARTICULO_RE = re.compile(
    r"(?:^|\n)\s*(?:ART[ÍI]CULO|Art\.?)\s*(\d+(?:\s*bis|\s*ter|\s*quater)?)\s*[\.\-—:°º]?\s*",
    re.IGNORECASE,
)


def extraer_texto_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(p.extract_text() or "" for p in reader.pages)


def chunk_por_articulo(texto: str, ley: str, meta_base: dict) -> list[Document]:
    splits = ARTICULO_RE.split(texto)
    docs: list[Document] = []
    if len(splits) <= 1:
        return [Document(page_content=texto, metadata={**meta_base, "ley": ley, "articulo": "?"})]

    rango = meta_base.get("rango_arts")
    for i in range(1, len(splits) - 1, 2):
        num_raw = splits[i].strip()
        body = splits[i + 1].strip()
        if not body:
            continue
        m = re.match(r"(\d+)", num_raw)
        if not m:
            continue
        if rango and not (rango[0] <= int(m.group(1)) <= rango[1]):
            continue
        docs.append(
            Document(
                page_content=f"Artículo {num_raw}: {body[:2000]}",
                metadata={
                    **{k: v for k, v in meta_base.items() if k != "rango_arts"},
                    "ley": ley,
                    "articulo": num_raw,
                },
            )
        )
    return docs


def get_client():
    return create_client(settings.supabase_url, settings.supabase_service_key)


def reset_tabla():
    client = get_client()
    client.table("documents").delete().neq("id", 0).execute()
    print("🧹 Tabla documents vaciada")


def ingest_ley(ley_key: str):
    info = LEYES[ley_key]
    pdf_path = Path(info["pdf"])
    if not pdf_path.exists():
        print(f"⚠️  Falta PDF: {pdf_path} — saltando.")
        return

    print(f"\n📖 Procesando {info['titulo']}")
    texto = extraer_texto_pdf(pdf_path)
    docs = chunk_por_articulo(
        texto,
        ley=ley_key,
        meta_base={
            "titulo": info["titulo"],
            "url": info["url"],
            "rango_arts": info.get("rango_arts"),
        },
    )
    print(f"   → {len(docs)} artículos extraídos")
    if not docs:
        return

    embeddings = OpenAIEmbeddings(model=settings.embedding_model)
    client = get_client()

    SupabaseVectorStore.from_documents(
        documents=docs,
        embedding=embeddings,
        client=client,
        table_name="documents",
        query_name="match_documents",
        chunk_size=200,
    )
    print(f"   ✅ {len(docs)} chunks subidos a Supabase pgvector")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ley", help="Clave de ley (24240, 26993, CCyC)")
    parser.add_argument("--all", action="store_true", help="Procesar todas")
    parser.add_argument("--reset", action="store_true", help="Vaciar la tabla antes de ingestar")
    args = parser.parse_args()

    if args.reset:
        reset_tabla()

    if args.all:
        for k in LEYES:
            ingest_ley(k)
    elif args.ley:
        ingest_ley(args.ley)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
