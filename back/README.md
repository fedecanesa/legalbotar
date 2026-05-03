# LegalBot AR — Backend

FastAPI + LangChain. Asistente legal de Defensa del Consumidor (Argentina).

## Estructura

```
back/
├── app/
│   ├── main.py              # Entrypoint FastAPI
│   ├── api/routes.py        # /api/chat, /api/chat/stream, /api/documento/draft
│   ├── agent/
│   │   ├── classifier.py    # LCEL: clasificador de intención (with_structured_output)
│   │   ├── tools.py         # buscar_ley, buscar_jurisprudencia, obtener_fecha_hora
│   │   ├── agent.py         # AgentExecutor + RunnableWithMessageHistory + ruteo
│   │   └── documentos.py    # Chain LCEL para generar documentos
│   ├── core/config.py       # Settings desde .env
│   └── templates/           # Plantillas markdown de los 3 documentos
└── scripts/
    └── ingest.py            # PDF leyes → Pinecone (chunk por artículo)
```

## Arquitectura LangChain

```
Mensaje del usuario
        │
        ▼
[classifier_chain]  (LCEL: prompt | gpt-4o-mini.with_structured_output(Intencion))
        │
        ├─ saludo            → LLM directo (gpt-4o-mini)
        ├─ fuera_de_alcance  → respuesta canned
        ├─ generar_documento → wizard del front (endpoint /documento/draft)
        └─ consulta_legal    → AgentExecutor (gpt-4.1)
                                  ├─ create_tool_calling_agent
                                  ├─ Tools: buscar_ley, buscar_jurisprudencia, fecha_hora
                                  └─ envuelto en RunnableWithMessageHistory
                                       (PostgresChatMessageHistory de Supabase)
```

Streaming SSE: `agent_with_memory.astream_events(version="v2")` re-emite `on_chat_model_stream` y `on_tool_*` al front.

## Correr local

```bash
# 1. Variables de entorno
cp .env.example .env  # y completar

# 2. Instalar deps
pip install -r ../requirements.txt

# 3. Crear esquema en Supabase (SQL editor)
#    Pegar supabase/migrations/0001_init.sql

# 4. Indexar leyes (cuando tengas los PDFs en data/leyes/)
python -m back.scripts.ingest --all

# 5. Levantar API
cd back && uvicorn app.main:app --reload --port 8000
```

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/chat` | Chat sincrónico, devuelve `{respuesta, citas, intencion}` |
| POST | `/api/chat/stream` | Igual pero streaming SSE (para Vercel AI SDK) |
| POST | `/api/documento/draft` | Genera documento estructurado a partir de `DatosCaso` |
| GET | `/api/health` | Healthcheck |

## Notas

- **Chunking por artículo**: `ingest.py` corta el texto en el regex de `ARTÍCULO N`, no por tokens. Esto permite citar `Ley 24.240, art. 10 bis` con precisión.
- **Router de modelos**: `gpt-4o-mini` para clasificar y charla; `gpt-4.1` para el agente legal y la redacción de documentos.
- **Memoria**: cada `session_id` tiene su historial en la tabla `chat_history` de Supabase. El front mapea `conversation_id` ↔ `session_id`.
