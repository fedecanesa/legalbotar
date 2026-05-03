"""Tools del agente: RAG sobre leyes (Supabase pgvector), búsqueda web, fecha/hora."""
from datetime import datetime
from zoneinfo import ZoneInfo

from langchain_community.vectorstores import SupabaseVectorStore
from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings
from supabase.client import create_client

from app.core.config import get_settings

settings = get_settings()

# ============================================
# Vectorstore (Supabase pgvector) — singleton de módulo
# ============================================
_supabase = create_client(settings.supabase_url, settings.supabase_service_key)
_embeddings = OpenAIEmbeddings(model=settings.embedding_model)
_vectorstore = SupabaseVectorStore(
    client=_supabase,
    embedding=_embeddings,
    table_name="documents",
    query_name="match_documents",
)


@tool
def buscar_ley(consulta: str) -> str:
    """
    Busca artículos en la base de leyes de Defensa del Consumidor argentina.
    Cubre: Ley 24.240, Ley 26.993, y arts. 1092-1122 del Código Civil y Comercial.

    Usar SIEMPRE que el usuario haga una pregunta legal concreta sobre:
    - garantías, devoluciones, cambios
    - publicidad engañosa
    - servicios públicos domiciliarios
    - venta a distancia / e-commerce
    - intereses, mora, daño punitivo
    - procedimiento de reclamo (COPREC, ventanilla única)

    Args:
        consulta: pregunta en lenguaje natural (ej. "¿cuántos días tengo para devolver una compra online?")
    """
    docs = _vectorstore.similarity_search(consulta, k=5)
    if not docs:
        return "No encontré artículos relevantes en la base legal."

    out = "Artículos encontrados:\n\n"
    for i, d in enumerate(docs, 1):
        meta = d.metadata or {}
        ley = meta.get("ley", "?")
        art = meta.get("articulo", "?")
        out += f"[{i}] Ley {ley} — Art. {art}\n{d.page_content}\n\n"
    return out


@tool
def buscar_jurisprudencia_y_noticias(consulta: str) -> str:
    """
    Busca jurisprudencia reciente, fallos relevantes, o noticias regulatorias en internet.
    Usar cuando la consulta requiera información actualizada que no está en la base legal
    (ej: "fallos recientes sobre Mercado Libre", "nueva resolución de Defensa del Consumidor").

    NO usar para preguntas sobre artículos de ley puntuales (usar buscar_ley).
    """
    try:
        from langchain_tavily import TavilySearch
        tavily = TavilySearch(max_results=5)
    except ImportError:
        from langchain_community.tools.tavily_search import TavilySearchResults
        tavily = TavilySearchResults(max_results=5)

    consulta_focalizada = f"{consulta} sitio:argentina.gob.ar OR sitio:saij.gob.ar OR derecho consumidor Argentina"
    resultados = tavily.invoke(consulta_focalizada)

    if isinstance(resultados, list):
        out = "Resultados web:\n\n"
        for i, r in enumerate(resultados, 1):
            if isinstance(r, dict):
                out += f"[{i}] {r.get('title', '')}\n{r.get('content', '')[:500]}\nFuente: {r.get('url', '')}\n\n"
            else:
                out += f"[{i}] {r}\n\n"
        return out
    return str(resultados)


@tool
def obtener_fecha_hora(zona: str = "") -> str:
    """
    Devuelve la fecha y hora actual en Argentina (o zona indicada).
    Útil para calcular plazos legales (ej: "tengo 10 días desde la compra").
    """
    z = zona.strip() or settings.agent_timezone
    try:
        tz = ZoneInfo(z)
    except Exception:
        tz = ZoneInfo(settings.agent_timezone)
        z = settings.agent_timezone
    now = datetime.now(tz)
    return f"Zona: {z}\nFecha: {now.strftime('%Y-%m-%d')}\nHora: {now.strftime('%H:%M:%S')}"


ALL_TOOLS = [buscar_ley, buscar_jurisprudencia_y_noticias, obtener_fecha_hora]
