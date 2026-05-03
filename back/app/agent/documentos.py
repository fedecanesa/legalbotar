"""Chain LCEL para generar documentos legales (reclamo, denuncia, carta documento).

Flujo: datos del wizard → buscar artículos aplicables → with_structured_output → render plantilla.
"""
from pathlib import Path
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.agent.tools import buscar_ley
from app.core.config import get_settings

settings = get_settings()

TipoDocumento = Literal["reclamo_empresa", "denuncia_defensa_consumidor", "carta_documento"]

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


# ============================================
# Schemas
# ============================================
class DatosCaso(BaseModel):
    """Inputs que viene del wizard del front."""

    tipo: TipoDocumento
    nombre_consumidor: str
    dni_consumidor: str
    domicilio_consumidor: str
    empresa: str
    descripcion_hechos: str
    fecha_compra: str | None = None
    monto_reclamado: str | None = None
    pretension: str  # qué pide el consumidor (devolución, cambio, etc.)


class DocumentoRedactado(BaseModel):
    """Salida estructurada del LLM."""

    encabezado: str = Field(..., description="Lugar y fecha")
    destinatario: str
    cuerpo: str = Field(..., description="Cuerpo principal del documento, en estilo formal pero claro.")
    fundamentos_legales: str = Field(
        ..., description="Párrafo invocando los artículos aplicables (Ley 24.240, CCyC, etc)."
    )
    petitorio: str
    cierre: str
    articulos_citados: list[str] = Field(
        default_factory=list, description="Lista 'Ley X art. Y' de artículos invocados."
    )


# ============================================
# Chain de redacción
# ============================================
_llm_smart = ChatOpenAI(model=settings.llm_smart_model, temperature=0.4)

_redactor_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Sos un redactor legal especializado en Defensa del Consumidor argentina. "
            "Redactás documentos formales pero comprensibles, citando artículos concretos.\n\n"
            "TIPO DE DOCUMENTO: {tipo}\n\n"
            "ARTÍCULOS APLICABLES (recuperados por RAG):\n{articulos}\n\n"
            "Usá EXCLUSIVAMENTE artículos de los recuperados arriba. "
            "Si ninguno aplica, dejá `articulos_citados` vacío y mencionalo en el cuerpo.",
        ),
        (
            "human",
            "Datos del caso:\n"
            "Consumidor: {nombre_consumidor}, DNI {dni_consumidor}, domicilio: {domicilio_consumidor}\n"
            "Empresa: {empresa}\n"
            "Hechos: {descripcion_hechos}\n"
            "Fecha de compra: {fecha_compra}\n"
            "Monto reclamado: {monto_reclamado}\n"
            "Pretensión: {pretension}\n\n"
            "Redactá el documento.",
        ),
    ]
)

redactor_chain = _redactor_prompt | _llm_smart.with_structured_output(DocumentoRedactado)


# ============================================
# Pipeline completo
# ============================================
async def generar_documento(datos: DatosCaso) -> dict:
    # 1. RAG: buscar artículos aplicables al caso
    consulta_rag = f"{datos.descripcion_hechos}. Pretensión: {datos.pretension}"
    articulos = buscar_ley.invoke({"consulta": consulta_rag})

    # 2. Redactar con structured output
    redactado = await redactor_chain.ainvoke(
        {
            "tipo": datos.tipo,
            "articulos": articulos,
            **datos.model_dump(),
        }
    )

    # 3. Renderizar plantilla
    template_path = TEMPLATES_DIR / f"{datos.tipo}.md"
    template = template_path.read_text(encoding="utf-8") if template_path.exists() else _DEFAULT_TEMPLATE

    contenido = template.format(
        encabezado=redactado.encabezado,
        destinatario=redactado.destinatario,
        cuerpo=redactado.cuerpo,
        fundamentos=redactado.fundamentos_legales,
        petitorio=redactado.petitorio,
        cierre=redactado.cierre,
        nombre_consumidor=datos.nombre_consumidor,
        dni_consumidor=datos.dni_consumidor,
    )

    return {
        "contenido": contenido,
        "articulos_citados": redactado.articulos_citados,
        "datos_caso": datos.model_dump(),
    }


_DEFAULT_TEMPLATE = """{encabezado}

{destinatario}

{cuerpo}

**Fundamentos legales:**
{fundamentos}

**Petitorio:**
{petitorio}

{cierre}

{nombre_consumidor}
DNI: {dni_consumidor}
"""
