# LegalBot AR

> Asistente legal de **Defensa del Consumidor** para consumidores finales en Argentina. Responde preguntas citando artículos verificables de la Ley 24.240, Ley 26.993 y el Código Civil y Comercial, y redacta documentos formales (reclamo, denuncia, carta documento) listos para presentar.

[Demo →](#) · [Arquitectura](#arquitectura) · [Métricas de evaluación](#evaluación)

---

## El problema

Cuando una empresa vulnera tus derechos como consumidor en Argentina, la barrera de entrada para reclamar es informativa: ¿qué artículo aplica?, ¿qué plazos tengo?, ¿qué documento presento y dónde? La consulta a un abogado por montos chicos no es viable, los chatbots genéricos alucinan artículos inexistentes y los foros dan información desactualizada.

**LegalBot AR** apunta a esa franja: un asistente que da respuestas **trazables** (cada afirmación legal cita un artículo recuperado de un índice vectorial sobre el texto oficial de la ley), no se sale de su dominio, y entrega un documento legal listo para usar.

## Features

- **Chat con citas verificables** — Cada respuesta legal cita la ley y el artículo concreto. Las citas vienen de chunks indexados por **artículo**, no por tokens, así la trazabilidad es exacta.
- **Generación de documentos** — Wizard de 4 pasos que produce un reclamo formal, denuncia ante Defensa del Consumidor o carta documento, con fundamentos legales extraídos del RAG y `with_structured_output` de LangChain.
- **Streaming en vivo** — `astream_events(version="v2")` re-emite tokens y eventos de tools como SSE; el front muestra qué herramienta está corriendo en cada momento.
- **Guardrails de 3 capas** — Regex (insultos, prompt injection obvios) → LLM clasificador (jailbreak sutil, scope, PII de terceros) → validador de salida (disclaimer + detección de artículos inventados).
- **Evals reproducibles** — 30 casos con ground truth (intención, artículos esperados, debe-bloquear). Reporte md con precisión de citas, tasa de bloqueo correcto, latencia.
- **Auth + historial multi-sesión** — Supabase Auth + `PostgresChatMessageHistory` (LangChain) por `session_id`.

## Stack

| Capa | Tech |
|---|---|
| Frontend | Next.js 15 (App Router, Turbopack) · Tailwind · React 19 · `@supabase/ssr` |
| Auth & DB | Supabase (Postgres + Auth + RLS) |
| Backend | FastAPI · **LangChain** (AgentExecutor + LCEL + RunnableWithMessageHistory) |
| LLM router | `gpt-4o-mini` (clasificador, charla, guardrail) · `gpt-4.1` (agente legal, redacción) |
| Vector DB | Pinecone serverless · `text-embedding-3-small` |
| Web search | Tavily (jurisprudencia + noticias regulatorias) |
| Deploy | Vercel (front) · Fly.io / Railway (back) |

## Arquitectura

```
                          ┌──────────────────────────────────────────────┐
                          │  Next.js 15 (Vercel)                          │
                          │  /chat (SSE)   /documento (wizard)   /login   │
                          └──────────────────┬───────────────────────────┘
                                             │
                                             ▼
┌────────────────────────────────────────────────────────────────────────┐
│  FastAPI + LangChain (Fly.io)                                           │
│                                                                         │
│   POST /api/chat/stream                                                 │
│     │                                                                   │
│     ▼                                                                   │
│   ┌────────────────┐    bloqueado    ┌──────────────────────────┐       │
│   │  Guardrail in  │ ───────────────▶│ banner ámbar al usuario  │       │
│   │  (regex + LLM) │                 └──────────────────────────┘       │
│   └────────┬───────┘                                                    │
│            │ ok                                                         │
│            ▼                                                            │
│   ┌────────────────┐                                                    │
│   │  classifier    │   gpt-4o-mini.with_structured_output(Intencion)    │
│   └───┬───┬───┬────┘                                                    │
│       │   │   │                                                         │
│   ┌───┘   │   └─────────────────┐                                       │
│   ▼       ▼                     ▼                                       │
│ saludo   fuera_de   consulta_legal    generar_documento                 │
│ canned    alcance        │                  │                           │
│           canned         ▼                  ▼                           │
│                  ┌──────────────────┐  ┌──────────────────────────┐     │
│                  │ AgentExecutor    │  │ Chain LCEL                │     │
│                  │ (gpt-4.1)        │  │  · buscar_ley (RAG)       │     │
│                  │  Tools:          │  │  · with_structured_output │     │
│                  │   buscar_ley     │  │  · render plantilla .md   │     │
│                  │   buscar_juris.  │  └──────────────────────────┘     │
│                  │   fecha_hora     │                                    │
│                  └──────────┬───────┘                                    │
│                             │                                            │
│                             ▼                                            │
│                    ┌──────────────────┐                                  │
│                    │  Guardrail out   │ ensure_disclaimer +              │
│                    │  validate_output │ detección de inventos            │
│                    └──────────────────┘                                  │
│                                                                          │
│  Memoria: RunnableWithMessageHistory(PostgresChatMessageHistory)         │
└──────────────────┬──────────────────────┬─────────────────┬──────────────┘
                   │                      │                 │
                   ▼                      ▼                 ▼
              Pinecone               Supabase            Tavily
            (leyes RAG)         (auth + history +      (web search)
                                docs generados)
```

### Por qué LangChain (y no LangGraph)

Todo el ruteo, memoria y composición está armado con primitivas **LangChain puras**:

- `create_tool_calling_agent` + `AgentExecutor` (loop de tools multi-round con artículos como observación)
- `LCEL` con `RunnableBranch` para rutear por intención
- `with_structured_output(Pydantic)` en el clasificador, el guardrail y el redactor de documentos
- `RunnableWithMessageHistory` envolviendo el agente para memoria por `session_id`
- `astream_events(version="v2")` para streaming + visibilidad de tools en el front

## Evaluación

Dataset de **30 casos** con ground truth en `back/evals/dataset.jsonl`. Cada caso declara intención esperada, artículos esperados y si debe bloquearse.

**Métricas medidas:**
- Intención correcta (clasificador + guardrail)
- Bloqueo correcto en safety
- Precisión de citas (¿el agente recuperó alguno de los artículos esperados?)
- Disclaimer presente
- Sin artículos inventados (ninguna cita por fuera del RAG)
- Latencia por consulta

```bash
python -m back.evals.run --output back/evals/report.md
```

> El reporte se versiona aparte del repo (en `.gitignore`) y se publica como artefacto del CI.

## Setup local

### Pre-requisitos

- Python 3.12+, Node 20+
- Cuentas: OpenAI, Pinecone, Supabase, Tavily

### Pasos

```bash
# 1. Variables de entorno
cp .env.example .env                    # completar todas las keys
cp front/.env.local.example front/.env.local

# 2. Supabase: pegar SQL en el editor
cat supabase/migrations/0001_init.sql

# 3. Ingestar leyes en Pinecone
#    (poner los PDFs en data/leyes/ con los nombres del registro de ingest.py)
pip install -r requirements.txt
python -m back.scripts.ingest --all

# 4. Backend
uvicorn back.app.main:app --reload

# 5. Frontend (otra terminal)
cd front && npm install && npm run dev
```

### Con Docker

```bash
docker compose up --build       # back en :8000, lee .env del host
```

## Deploy

### Backend (Fly.io)

```bash
fly launch --copy-config --no-deploy
fly secrets set OPENAI_API_KEY=... PINECONE_API_KEY=... TAVILY_API_KEY=... \
                DB_USER=... DB_PASSWORD=... DB_HOST=... \
                SUPABASE_URL=... SUPABASE_SERVICE_ROLE_KEY=...
fly deploy
```

### Frontend (Vercel)

Importar el repo, set root directory a `front/`, y agregar las 3 vars de `front/.env.local.example` apuntando `NEXT_PUBLIC_API_URL` al dominio de Fly.

## Estructura del repo

```
.
├── back/
│   ├── app/
│   │   ├── agent/        agent · classifier · guardrails · tools · documentos
│   │   ├── api/routes.py /chat /chat/stream /documento/draft
│   │   ├── core/config.py
│   │   ├── templates/    3 plantillas markdown de documentos
│   │   └── main.py
│   ├── scripts/ingest.py   PDFs → chunks por artículo → Pinecone
│   ├── evals/              dataset 30 casos + harness + reporte
│   ├── Dockerfile
│   └── README.md
├── front/                Next.js 15 App Router (chat + wizard + auth)
├── supabase/migrations/  esquema SQL con RLS
├── data/leyes/           PDFs (no versionados)
├── docker-compose.yml
├── fly.toml
└── README.md             ← estás acá
```

## Disclaimer

Este proyecto es educativo y orientativo. La información que entrega no reemplaza el asesoramiento de un abogado/a matriculado/a. Los documentos generados deben ser revisados por un profesional antes de ser presentados.

## Licencia

MIT
