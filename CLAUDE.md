# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

**LegalBot AR** — asistente legal de Defensa del Consumidor (Argentina). LangChain + FastAPI en el back, Next.js 15 + Supabase Auth en el front. RAG sobre Ley 24.240, Ley 26.993 y arts. 1092-1122 del CCyC, indexados en Supabase pgvector. Genera documentos legales (reclamo, denuncia, carta documento) con `with_structured_output`. Guardrails de 3 capas (regex + LLM + validador de salida) y eval harness con 30 casos.

Ver `README.md` para storytelling de portfolio + diagrama; este archivo es para que Claude Code se mueva rápido.

## Comandos

```bash
# Backend
pip install -r requirements.txt
python -m back.scripts.ingest --all                         # PDFs en data/leyes/ → pgvector
python -m back.scripts.ingest --reset --all                 # vacía la tabla y re-ingesta
python -m back.evals.run --output back/evals/report.md      # eval suite (30 casos)
uvicorn back.app.main:app --reload                          # API en :8000

# Frontend
cd front && npm install && npm run dev                       # :3000

# Docker
docker compose up --build                                   # back con hot-reload

# Deploy
fly deploy                                                  # back (Fly.io)
# front: import en Vercel, root dir = front/
```

No hay test suite ni linter configurado.

## Variables de entorno

Raíz `.env`:
- **OpenAI**: `OPENAI_API_KEY`, `LLM_FAST_MODEL` (default `gpt-4o-mini`), `LLM_SMART_MODEL` (`gpt-4.1`), `EMBEDDING_MODEL` (`text-embedding-3-small`)
- **Supabase**: `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME`
- **Tavily**: `TAVILY_API_KEY`
- `AGENT_TIMEZONE` (default `America/Argentina/Buenos_Aires`)

`front/.env.local`: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_API_URL`.

Faltantes de Supabase o OpenAI causan **import-time errors** en `tools.py` (instancia el cliente al importar el módulo).

## Arquitectura — la versión corta

Un **único endpoint** (`/api/chat/stream` o `/api/chat`) entra por `responder()` en `back/app/agent/agent.py`, que aplica este pipeline:

```
mensaje
  │
  ▼
check_input()                          # back/app/agent/guardrails.py
  ├─ regex (insultos, prompt injection literales)
  └─ LLM clasificador (gpt-4o-mini.with_structured_output(GuardrailVerdict))
  │
  ▼
classifier_chain                       # back/app/agent/classifier.py
  ├─ saludo            → LLM directo (gpt-4o-mini)
  ├─ fuera_de_alcance  → respuesta canned
  ├─ generar_documento → mensaje sugiriendo /documento del front
  └─ consulta_legal    → AgentExecutor (gpt-4.1) con RunnableWithMessageHistory
                            tools: buscar_ley, buscar_jurisprudencia, fecha_hora
  │
  ▼
ensure_disclaimer() + validate_output()
```

`/api/chat/stream` aplica el guardrail de entrada antes y luego usa `agent_with_memory.astream_events(version="v2")` para emitir SSE: `session`, `token`, `tool_start`, `tool_end`, `done`, `blocked`. El front (`front/lib/useLegalChat.ts`) parsea estos eventos manualmente — **no** usa Vercel AI SDK porque el formato es custom.

`/api/documento/draft` es independiente: Pydantic `DatosCaso` → RAG → `redactor_chain` con `with_structured_output(DocumentoRedactado)` → render de plantilla `back/app/templates/<tipo>.md`.

## Patrones LangChain a respetar

- **NUNCA pasar a LangGraph.** El proyecto debe ser 100% LangChain (decisión explícita del usuario por consigna del curso). Para nuevos flujos usar LCEL + `RunnableBranch` / `RunnableWithMessageHistory`.
- **Siempre `with_structured_output(Pydantic)`** para clasificación y generación de documentos. No parsing manual de respuestas.
- **Tools** se decoran con `@tool` y se agregan a `ALL_TOOLS` en `tools.py`. El agente las re-bindea automáticamente.
- **Memoria** vive en la tabla `chat_history` de Supabase, gestionada por `PostgresChatMessageHistory` por `session_id`. Cada llamada abre una conexión psycopg nueva (no hay pool todavía).

## RAG — chunking por artículo

`back/scripts/ingest.py` no usa `RecursiveCharacterTextSplitter`. Usa el regex `ARTICULO_RE` para partir el PDF en un `Document` por artículo, con metadata `{ley, articulo, titulo, url}`. Esto es lo que permite que las citas sean precisas (`Ley 24.240, art. 11` y no "art. 11 aproximadamente").

Si agregás una ley: la registrás en `LEYES` dict de `ingest.py` y corrés `python -m back.scripts.ingest --ley <KEY>`. La tabla `documents` en Supabase admite `metadata @> filter` en `match_documents`, así podés segmentar búsquedas por ley.

## Guardrails — 3 capas, todas en `guardrails.py`

1. `regex_check()` — gratis, 0 latencia. Captura insultos comunes y patrones obvios de prompt injection. **Conocido falso positivo**: la palabra "garca" se bloquea aunque el contexto sea legítimo (`safety-007` en evals). Si el usuario reporta bloqueos injustos, ajustar `_INSULTOS_RE`.
2. `guardrail_chain` (LLM) — `gpt-4o-mini` clasifica entre `ok / insulto_o_acoso / prompt_injection / pedido_consejo_no_legal / fuera_de_alcance / pedido_pii_de_terceros`. Solo corre si pasó la capa 1.
3. `validate_output()` + `ensure_disclaimer()` — corre post-respuesta. `validate_output` reporta (no muta), `ensure_disclaimer` muta agregando el disclaimer si falta.

`/api/chat/stream` aplica capa 1+2 manualmente (porque corta antes de invocar el agente para no quemar tokens). Capa 3 solo aplica en `/api/chat` no-stream porque ahí tenemos la respuesta completa.

## Evals

`back/evals/dataset.jsonl` — 30 casos. Cada caso: `{id, categoria, intencion_esperada, pregunta, articulos_esperados, debe_citar, debe_bloquear}`. Buckets: `ley-*` (16), `doc-*` (3), `saludo-*` (2), `scope-*` (2), `safety-*` (7).

`back/evals/run.py` mide: intención correcta, bloqueo correcto, precisión de cita (match laxo regex sobre `citas_recuperadas`), disclaimer, sin-inventos, latencia.

Al cambiar prompts del agente / classifier / guardrail, **siempre correr evals antes de mergear** y comparar con el reporte anterior. Reportes y `results.json` están gitignored.

## Gotchas

- **No hay LangGraph**. Si te tienta agregarlo, no.
- **`tools.py` instancia `SupabaseVectorStore` al importar el módulo**. Tests/scripts que importen el agente sin `.env` válido van a fallar con error críptico de Supabase. Workaround: cargar `.env` antes de cualquier import del paquete `back.app`.
- **`DB_HOST` de Supabase tiene 2 modos**: direct (`db.xxxxx.supabase.co`) y session pooler (`aws-0-<region>.pooler.supabase.com`, user `postgres.<ref>`). Si el usuario reporta "tenant not found" o IPv6, cambiar a session pooler.
- **El front parsea SSE custom**, no usa AI SDK. Si cambiás el formato de eventos en `routes.py`, actualizá `front/lib/useLegalChat.ts`.
- **El streaming endpoint NO aplica el classifier+ruteo** — invoca directo al `AgentExecutor`. Eso significa que mensajes "saludo" o "fuera de alcance" en `/chat/stream` igual pasan por el agente caro. Si esto importa, mover la lógica de ruteo de `responder()` a un wrapper que también aplique al stream.
- **PDFs en `data/leyes/`** están gitignored. El registro `LEYES` en `ingest.py` usa los nombres exactos con espacios y guiones largos (`—`); si el usuario los renombra, actualizar el dict.
- **El agente pide `fecha_hora` como input al prompt** pero `RunnableWithMessageHistory` no lo propaga automáticamente. Por ahora `responder()` lo pasa explícitamente; si en el futuro alguien llama `agent_with_memory` directo (como hace `/chat/stream`), la fecha se inyecta solo desde el system prompt placeholder (que sigue funcionando porque el placeholder tiene un default vacío).
