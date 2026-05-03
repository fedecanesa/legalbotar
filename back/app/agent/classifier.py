"""Clasificador LCEL: decide intención del usuario para rutear."""
from typing import Literal

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.core.config import get_settings

settings = get_settings()


class Intencion(BaseModel):
    """Intención clasificada del mensaje del usuario."""

    tipo: Literal["saludo", "consulta_legal", "generar_documento", "fuera_de_alcance"] = Field(
        ...,
        description=(
            "saludo: hola, gracias, charla. "
            "consulta_legal: pregunta sobre derechos del consumidor. "
            "generar_documento: pide redactar reclamo / denuncia / carta documento. "
            "fuera_de_alcance: tema NO relacionado con defensa del consumidor argentina."
        ),
    )
    razonamiento: str = Field(..., description="Breve justificación (máx 1 frase).")


_classifier_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Sos un clasificador de intenciones para un asistente legal de Defensa del Consumidor de Argentina. "
            "Clasificá el mensaje del usuario en UNA de las 4 categorías. "
            "Si menciona 'redactar', 'carta', 'reclamo', 'denuncia', 'modelo de' → generar_documento. "
            "Si pide ayuda con un problema concreto de consumo → consulta_legal.",
        ),
        ("human", "{mensaje}"),
    ]
)

_llm = ChatOpenAI(model=settings.llm_fast_model, temperature=0)
classifier_chain = _classifier_prompt | _llm.with_structured_output(Intencion)
