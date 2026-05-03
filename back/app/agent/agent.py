"""Agente LangChain principal: AgentExecutor + memoria + ruteo por intención."""
from datetime import datetime
from zoneinfo import ZoneInfo

import psycopg
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_openai import ChatOpenAI
from langchain_postgres import PostgresChatMessageHistory

from app.agent.classifier import classifier_chain
from app.agent.guardrails import check_input, ensure_disclaimer, validate_output
from app.agent.tools import ALL_TOOLS
from app.core.config import get_settings

settings = get_settings()

# ============================================
# 1. LLM "smart" para el agente legal
# ============================================
_llm_smart = ChatOpenAI(model=settings.llm_smart_model, temperature=0.3, streaming=True)


# ============================================
# 2. Prompt del agente
# ============================================
SYSTEM_PROMPT = """Sos LegalBot, un asistente legal especializado en Defensa del Consumidor de Argentina.

Tu rol es ayudar a CONSUMIDORES FINALES (no abogados) a entender sus derechos y los pasos a seguir.

REGLAS CRÍTICAS:
1. SIEMPRE que respondas una consulta legal, usá la tool `buscar_ley` para citar artículos concretos.
   Para fallos o noticias regulatorias usá `buscar_jurisprudencia_y_noticias`.
2. Citá los artículos en formato: **Ley 24.240, art. X** o **CCyC, art. Y**.
3. Hablá en español rioplatense, claro, sin jerga legal innecesaria. Si usás un término técnico, explicálo.
4. Estructurá las respuestas: (a) qué dice la ley, (b) qué podés hacer concretamente, (c) plazos relevantes.
5. NUNCA inventes artículos. Si no encontrás el artículo aplicable, decilo.
6. Cerrá toda respuesta legal con: *"Esta información es orientativa y no reemplaza el asesoramiento de un abogado matriculado."*

FECHA Y HORA ACTUAL: {fecha_hora}
"""


def _fecha_hora() -> str:
    tz = ZoneInfo(settings.agent_timezone)
    return datetime.now(tz).strftime("%Y-%m-%d %H:%M (%Z)")


_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", SYSTEM_PROMPT),
        MessagesPlaceholder("history"),
        ("human", "{input}"),
        MessagesPlaceholder("agent_scratchpad"),
    ]
)

_agent = create_tool_calling_agent(_llm_smart, ALL_TOOLS, _prompt)
_agent_executor = AgentExecutor(
    agent=_agent,
    tools=ALL_TOOLS,
    verbose=False,
    return_intermediate_steps=True,
    max_iterations=6,
)


# ============================================
# 3. Historial en Postgres (Supabase)
# ============================================
def _get_history(session_id: str) -> PostgresChatMessageHistory:
    conn = psycopg.connect(settings.database_url)
    return PostgresChatMessageHistory("chat_history", session_id, sync_connection=conn)


def init_history_table() -> None:
    """Crea la tabla `chat_history` si no existe. Llamar al startup."""
    try:
        conn = psycopg.connect(settings.database_url)
        PostgresChatMessageHistory.create_tables(conn, "chat_history")
        conn.close()
    except Exception as e:
        print(f"⚠️ No se pudo crear chat_history: {e}")


# ============================================
# 4. Agente con memoria (RunnableWithMessageHistory)
# ============================================
agent_with_memory = RunnableWithMessageHistory(
    _agent_executor,
    _get_history,
    input_messages_key="input",
    history_messages_key="history",
)


# ============================================
# 5. API pública: clasifica + rutea
# ============================================
async def responder(mensaje: str, session_id: str) -> dict:
    """
    Pipeline completo:
      0. Guardrail de entrada (regex + LLM).
      1. Clasifica intención.
      2. Saludo/charla → respuesta directa con LLM rápido.
      3. Consulta legal → AgentExecutor con tools + memoria.
      4. Documento → delega al chain de documentos.
      5. Fuera de alcance → respuesta de cortesía.
      6. Guardrail de salida: asegura disclaimer y reporta inventos.
    """
    # 0. Guardrail de entrada
    permitir, motivo = await check_input(mensaje)
    if not permitir:
        return {
            "intencion": "bloqueado",
            "respuesta": motivo,
            "citas": [],
            "guardrail": {"input_bloqueado": True},
        }

    intencion = await classifier_chain.ainvoke({"mensaje": mensaje})

    if intencion.tipo == "saludo":
        llm_fast = ChatOpenAI(model=settings.llm_fast_model, temperature=0.7)
        resp = await llm_fast.ainvoke(
            f"Respondé brevemente y con calidez en español rioplatense: {mensaje}"
        )
        return {"intencion": intencion.tipo, "respuesta": resp.content, "citas": []}

    if intencion.tipo == "fuera_de_alcance":
        return {
            "intencion": intencion.tipo,
            "respuesta": (
                "Solo puedo ayudarte con temas de Defensa del Consumidor en Argentina "
                "(garantías, reclamos, e-commerce, servicios públicos, etc). ¿Tenés alguna consulta sobre eso?"
            ),
            "citas": [],
        }

    if intencion.tipo == "generar_documento":
        # Se maneja en endpoint dedicado /documento/draft.
        return {
            "intencion": intencion.tipo,
            "respuesta": (
                "Perfecto, puedo ayudarte a redactar el documento. "
                "Usá la sección **Generar documento** para abrir el wizard."
            ),
            "citas": [],
        }

    # consulta_legal → agente con tools
    result = await agent_with_memory.ainvoke(
        {"input": mensaje, "fecha_hora": _fecha_hora()},
        config={"configurable": {"session_id": session_id}},
    )

    citas = _extraer_citas(result.get("intermediate_steps", []))
    respuesta_final = ensure_disclaimer(result["output"])
    validacion = validate_output(respuesta_final, [c["raw"] for c in citas])

    return {
        "intencion": intencion.tipo,
        "respuesta": respuesta_final,
        "citas": citas,
        "guardrail": validacion,
    }


def _extraer_citas(intermediate_steps) -> list[dict]:
    """Extrae citas (ley, artículo, url) de las observaciones de tools."""
    citas = []
    for action, observation in intermediate_steps:
        if action.tool == "buscar_ley" and isinstance(observation, str):
            # Parser simple: las líneas "[N] Ley X — Art. Y" del output de la tool.
            for linea in observation.splitlines():
                if linea.startswith("[") and "Ley" in linea and "Art." in linea:
                    citas.append({"raw": linea.strip()})
    return citas
