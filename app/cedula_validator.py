"""
Validador de Cédulas Profesionales (SEP México)

Consulta el Registro Nacional de Profesionistas de la SEP
a través de múltiples mecanismos:

1. **Solr directo** (server-side) — query al índice Solr público de la SEP
2. **Portal SEP** (browser-side) — enlace para verificación manual
3. **Verificación manual** — el admin marca como verificada

El Solr de la SEP puede no ser accesible desde todas las redes.
En ese caso, se ofrecen alternativas de verificación.

Uso:
    from app.cedula_validator import validar_cedula
    
    resultado = validar_cedula("1234567")
    if resultado["valida"]:
        print(resultado["titulo"])
"""

import json
import logging
from datetime import datetime
from typing import Optional

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

logger = logging.getLogger(__name__)

# ── Configuración ──────────────────────────────────────────────────────────
SOLR_BASE_URL = "http://search.sep.gob.mx/solr/cedulasCore/select"
SOLR_TIMEOUT = 8  # segundos

PORTAL_SEP_URL = "https://cedulaprofesional.sep.gob.mx/cedula-profesional"

# Títulos reconocidos como personal de salud
TITULOS_SALUD = [
    "MEDICO CIRUJANO", "MEDICO GENERAL", "MEDICO FAMILIAR",
    "MEDICO INTERNISTA", "MEDICO PEDIATRA", "MEDICO GINECOLOGO",
    "MEDICO CIRUJANO GENERAL", "MEDICO", "MEDICA",
    "ENFERMERIA", "ENFERMERO", "ENFERMERA",
    "LICENCIATURA EN ENFERMERIA",
    "PSICOLOGIA", "LICENCIATURA EN PSICOLOGIA",
    "NUTRICION", "LICENCIATURA EN NUTRICION",
    "ODONTOLOGIA", "CIRUJANO DENTISTA",
    "FISIOTERAPIA", "LICENCIATURA EN FISIOTERAPIA",
    "TRABAJO SOCIAL", "LICENCIATURA EN TRABAJO SOCIAL",
    "QUIMICO FARMACOBIOLOGO", "FARMACIA",
    "MEDICO VETERINARIO", "MEDICO VETERINARIO ZOOTECNISTA",
    "BIOQUIMICO", "BIOQUIMICA", "BIOMEDICA",
    "INGENIERIA BIOMEDICA", "OPTOMETRIA",
]


def _query_solr(params: dict) -> Optional[dict]:
    """Consulta el endpoint Solr de la SEP. Retorna dict o None si falla."""
    if not HAS_REQUESTS:
        logger.warning("requests library not available")
        return None
    try:
        resp = requests.get(
            SOLR_BASE_URL,
            params=params,
            timeout=SOLR_TIMEOUT,
            headers={"User-Agent": "OpenEMR-Lite/2.0"},
        )
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.Timeout:
        logger.warning("SEP Solr timeout after %ds", SOLR_TIMEOUT)
        return None
    except requests.exceptions.RequestException as e:
        logger.warning("SEP Solr request error: %s", e)
        return None
    except json.JSONDecodeError:
        logger.warning("SEP Solr invalid JSON")
        return None


def validar_cedula(num_cedula: str) -> dict:
    """
    Valida un número de cédula contra la SEP.

    Args:
        num_cedula: Número de cédula profesional

    Returns:
        dict:
            - valida: bool
            - datos: dict | None (num_cedula, nombre, paterno, materno,
                     titulo, institucion, anio_registro, es_salud)
            - error: str | None
            - modo: str ("solr" | "offline")
    """
    resultado = {
        "valida": False,
        "datos": None,
        "error": None,
        "modo": "offline",
    }

    if not num_cedula or not num_cedula.strip():
        resultado["error"] = "Número de cédula vacío"
        return resultado

    num_cedula = num_cedula.strip()

    # Intentar consulta Solr
    data = _query_solr({
        "q": f'numCedula:"{num_cedula}"',
        "fl": "*,score",
        "rows": "10",
        "wt": "json",
    })

    if data is None:
        resultado["error"] = (
            "No se pudo conectar con el registro de la SEP. "
            "Puedes verificarla manualmente."
        )
        resultado["portal_url"] = PORTAL_SEP_URL
        return resultado

    docs = data.get("response", {}).get("docs", [])
    if not docs:
        resultado["error"] = f"No se encontró la cédula {num_cedula}"
        return resultado

    doc = docs[0]
    titulo = doc.get("titulo", "")
    resultado["valida"] = True
    resultado["modo"] = "solr"
    resultado["datos"] = {
        "num_cedula": doc.get("numCedula", num_cedula),
        "nombre_completo": f'{doc.get("nombre", "")} {doc.get("paterno", "")} {(doc.get("materno", "") or "")}'.strip(),
        "nombre": doc.get("nombre", ""),
        "paterno": doc.get("paterno", ""),
        "materno": doc.get("materno", ""),
        "titulo": titulo,
        "institucion": doc.get("institucion", ""),
        "anio_registro": doc.get("anioRegistro"),
        "tipo": doc.get("tipo", ""),
        "es_salud": _es_salud(titulo),
    }

    return resultado


def _es_salud(titulo: str) -> bool:
    """Determina si un título profesional es del área de salud."""
    if not titulo:
        return False
    t = titulo.upper().strip()
    for patron in TITULOS_SALUD:
        if patron in t:
            return True
    return False


def verificar_usuario(user) -> dict:
    """
    Verifica la cédula de un usuario y actualiza sus campos en BD.
    Retorna el resultado de validar_cedula().
    """
    from app.extensions import db

    if not user or not user.cedula:
        return {"valida": False, "error": "El usuario no tiene cédula", "modo": "offline"}

    resultado = validar_cedula(user.cedula)

    if resultado["valida"] and resultado["datos"]:
        d = resultado["datos"]
        user.titulo_profesional = d["titulo"]
        user.institucion_cedula = d["institucion"]
        user.cedula_verificada = True
        user.fecha_verificacion = datetime.utcnow()
    else:
        user.cedula_verificada = False
        user.fecha_verificacion = None

    db.session.commit()
    return resultado


def enlace_verificacion_sep(num_cedula: str) -> str:
    """
    Genera un enlace directo al portal SEP para verificar una cédula.
    """
    return f"https://cedulaprofesional.sep.gob.mx/cedula-profesional"


def html_resultado_validacion(resultado: dict, nombre_usuario: str = "") -> str:
    """
    Genera HTML para mostrar el resultado de una validación de cédula.
    Útil para incluir en páginas del admin.
    """
    html = '<div style="padding:1rem;border-radius:8px;margin:0.5rem 0">'

    if resultado["valida"] and resultado["datos"]:
        d = resultado["datos"]
        html += '<div style="color:#2e7d32;font-weight:600;margin-bottom:0.5rem">✅ Cédula Verificada</div>'
        html += f'<p><strong>Titular:</strong> {d["nombre_completo"]}</p>'
        html += f'<p><strong>Título:</strong> {d["titulo"]}</p>'
        html += f'<p><strong>Institución:</strong> {d["institucion"]}</p>'
        if d.get("anio_registro"):
            html += f'<p><strong>Año registro:</strong> {d["anio_registro"]}</p>'
        if d.get("es_salud"):
            html += '<p><span class="badge badge-active">Personal de Salud</span></p>'
        html += f'<p style="font-size:0.75rem;color:#888">Verificada contra SEP ({resultado.get("modo", "solr")})</p>'

    elif nombre_usuario:
        html += '<div style="color:#e65100;font-weight:600;margin-bottom:0.5rem">⚠ Cédula no verificada</div>'
        html += f'<p><strong>Usuario:</strong> {nombre_usuario}</p>'
        if resultado.get("error"):
            html += f'<p style="color:#666">{resultado["error"]}</p>'
        html += f'<p style="margin-top:0.5rem">'
        html += f'  <a href="{PORTAL_SEP_URL}" target="_blank" class="btn btn-sm btn-outline" rel="noopener">🔍 Abrir portal SEP</a>'
        html += '</p>'

    html += '</div>'
    return html
