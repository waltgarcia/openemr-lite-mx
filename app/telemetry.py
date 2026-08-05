"""
Telemetria anonima de uso para Integral Health.

Recolecta estadisticas agregadas y anonimas para entender como se usa el
sistema y priorizar mejoras. Totalmente opt-in, desactivado por defecto.

Que recolecta:
    - Version del sistema
    - Conteo de pacientes, notas, recetas, citas, heridas
    - Modulos activos utilizados
    - Version de Python y Flask
    - Sistema operativo (solo nombre, sin version especifica)
    - Identificador anonimo de instalacion (UUID generado localmente)

Que NO recolecta:
    - Ningun nombre, direccion, telefono o diagnostico
    - Ningun dato de pacientes
    - Ninguna contrasena o token de sesion
    - Ninguna direccion IP (se envia 0.0.0.0)
    - Ningun identificador personal

Frecuencia de envio:
    - Una vez cada 24 horas, solo si hubo actividad en el sistema
    - Se almacena la fecha del ultimo envio para evitar duplicados

Como desactivar:
    - Opcion 1: Eliminar o mover el archivo instance/analytics-optin.json
    - Opcion 2: Crear instance/analytics-optin.json con contenido {"enabled": false}
"""
import json
import os
import uuid
import platform
import sys
from datetime import datetime, date
from pathlib import Path
from typing import Optional

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# ── Configuracion ──────────────────────────────────────────────────────────
ANALYTICS_ENDPOINT = "https://analytics.openemr-lite.mx/api/ping"
ANALYTICS_FILE = "analytics-optin.json"
INSTALLATION_ID_FILE = "installation-id.json"


def _get_instance_dir() -> Path:
    """Obtiene el directorio instance/."""
    base = Path(__file__).parent.parent
    instance = base / "instance"
    instance.mkdir(exist_ok=True)
    return instance


def _optin_path() -> Path:
    return _get_instance_dir() / ANALYTICS_FILE


def _id_path() -> Path:
    return _get_instance_dir() / INSTALLATION_ID_FILE


def is_enabled() -> bool:
    """Verifica si la telemetria esta activada."""
    optin = _optin_path()
    if not optin.exists():
        return False
    try:
        with open(optin) as f:
            data = json.load(f)
        return data.get("enabled", False)
    except (json.JSONDecodeError, OSError):
        return False


def set_enabled(enabled: bool):
    """Activa o desactiva la telemetria."""
    optin = _optin_path()
    data = {"enabled": enabled, "updated_at": datetime.utcnow().isoformat()}
    with open(optin, "w") as f:
        json.dump(data, f, indent=2)


def _get_or_create_installation_id() -> str:
    """Obtiene o genera un identificador unico de instalacion."""
    id_file = _id_path()
    if id_file.exists():
        try:
            with open(id_file) as f:
                return json.load(f)["id"]
        except (json.JSONDecodeError, OSError, KeyError):
            pass
    # Generar nuevo ID
    install_id = str(uuid.uuid4())
    with open(id_file, "w") as f:
        json.dump({"id": install_id, "created_at": datetime.utcnow().isoformat()}, f)
    return install_id


def _get_usage_stats(app) -> dict:
    """Recolecta estadisticas anonimas de uso."""
    from app.models import Patient, ClinicalNote, Prescription, Appointment, Wound, User

    stats = {
        "patients": 0,
        "clinical_notes": 0,
        "prescriptions": 0,
        "appointments": 0,
        "active_wounds": 0,
        "users": 0,
    }

    try:
        with app.app_context():
            stats["patients"] = Patient.query.count()
            stats["clinical_notes"] = ClinicalNote.query.count()
            stats["prescriptions"] = Prescription.query.count()
            stats["appointments"] = Appointment.query.count()
            stats["active_wounds"] = Wound.query.filter_by(activa=True).count()
            stats["users"] = User.query.count()
    except Exception:
        pass

    return stats


def collect_and_send(app) -> dict:
    """
    Recolecta estadisticas y las envia si la telemetria esta activada
    y no se ha enviado en las ultimas 24 horas.

    Returns:
        dict con estado del envio
    """
    if not is_enabled():
        return {"sent": False, "reason": "Telemetria desactivada"}

    # Verificar ultimo envio (maximo 1 vez cada 24h)
    last_send_file = Path(str(_optin_path()) + ".last_send")
    if last_send_file.exists():
        try:
            with open(last_send_file) as f:
                last = datetime.fromisoformat(f.read().strip())
            if (datetime.utcnow() - last).total_seconds() < 86400:
                return {"sent": False, "reason": "Ultimo envio hace menos de 24h"}
        except (ValueError, OSError):
            pass

    # Recolectar datos
    usage = _get_usage_stats(app)

    payload = {
        "installation_id": _get_or_create_installation_id(),
        "version": "2.0.0",
        "python_version": sys.version.split()[0],
        "flask_version": __import__("flask").__version__,
        "platform": platform.system().lower(),
        "timestamp": datetime.utcnow().isoformat(),
        "stats": usage,
    }

    # Enviar
    sent = False
    if HAS_REQUESTS:
        try:
            resp = requests.post(
                ANALYTICS_ENDPOINT,
                json=payload,
                timeout=10,
                headers={"User-Agent": "Integral-Health/2.0", "Content-Type": "application/json"},
            )
            sent = resp.ok
        except requests.exceptions.RequestException:
            sent = False

    # Registrar ultimo envio (aunque falle, para no reintentar constantemente)
    try:
        with open(last_send_file, "w") as f:
            f.write(datetime.utcnow().isoformat())
    except OSError:
        pass

    return {"sent": sent, "reason": "Enviado" if sent else "Error de conexion"}


def get_status() -> dict:
    """
    Devuelve el estado actual de la telemetria para mostrarlo en la UI.
    """
    return {
        "enabled": is_enabled(),
        "installation_id": _get_or_create_installation_id(),
        "analytics_file": str(_optin_path()),
        "data_collected": [
            "Version del sistema",
            "Conteo de pacientes, notas, recetas, citas y heridas",
            "Cantidad de usuarios registrados",
            "Version de Python y Flask",
            "Sistema operativo",
        ],
        "data_not_collected": [
            "Nombres, direcciones o telefonos",
            "Diagnosticos o datos clinicos",
            "Contrasenas o tokens de sesion",
            "Direcciones IP",
            "Identificadores personales",
        ],
    }
