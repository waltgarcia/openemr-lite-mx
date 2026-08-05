"""
Module loader for Integral Health.
Carga condicional de modulos segun modules_config.json.
Cada modulo puede tener: blueprints, modelos, seed data.
"""

import os
import json
import logging

logger = logging.getLogger(__name__)

_CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'modules_config.json')
_ACTIVE_CACHE = None


def load_config():
    """Lee modules_config.json y retorna dict con todos los modulos."""
    global _ACTIVE_CACHE
    if not os.path.exists(_CONFIG_PATH):
        logger.warning("modules_config.json no encontrado. Usando config por defecto (solo core).")
        return _default_config()
    try:
        with open(_CONFIG_PATH) as f:
            cfg = json.load(f)
        _ACTIVE_CACHE = cfg
        return cfg
    except Exception as e:
        logger.error(f"Error leyendo modules_config.json: {e}")
        return _default_config()


def _default_config():
    return {
        "modules": {
            "core": {
                "enabled": True, "required": True,
                "blueprints": [], "models": []
            }
        }
    }


def get_enabled_modules():
    """Retorna lista de nombres de modulos habilitados."""
    cfg = load_config()
    return [k for k, v in cfg.get('modules', {}).items() if v.get('enabled')]


def is_module_enabled(name):
    """Verifica si un modulo especifico esta habilitado."""
    cfg = load_config()
    mod = cfg.get('modules', {}).get(name)
    return mod is not None and mod.get('enabled', False)


def get_module(name):
    """Retorna la config de un modulo por nombre."""
    cfg = load_config()
    return cfg.get('modules', {}).get(name)


def get_blueprints_for_module(name):
    """Retorna lista de nombres de blueprints para un modulo."""
    mod = get_module(name)
    if mod and mod.get('enabled'):
        return mod.get('blueprints', [])
    return []


def get_all_enabled_blueprints():
    """Retorna todos los blueprints habilitados (aplanado)."""
    bps = []
    cfg = load_config()
    for name, mod in cfg.get('modules', {}).items():
        if mod.get('enabled'):
            bps.extend(mod.get('blueprints', []))
    return bps


def get_models_for_module(name):
    """Retorna lista de nombres de modelos para un modulo."""
    mod = get_module(name)
    if mod and mod.get('enabled'):
        return mod.get('models', [])
    return []


def validate_config():
    """Valida que no haya dependencias rotas."""
    cfg = load_config()
    modules = cfg.get('modules', {})
    errors = []
    for name, mod in modules.items():
        if not mod.get('enabled'):
            continue
        deps = mod.get('depends_on', [])
        for dep in deps:
            dep_mod = modules.get(dep)
            if not dep_mod or not dep_mod.get('enabled'):
                errors.append(f"'{name}' depende de '{dep}' pero no esta habilitado")
    return errors


def save_config(new_config):
    """Guarda una nueva configuracion en modules_config.json."""
    global _ACTIVE_CACHE
    try:
        with open(_CONFIG_PATH, 'w') as f:
            json.dump(new_config, f, indent=4)
        _ACTIVE_CACHE = new_config
        return True
    except Exception as e:
        logger.error(f"Error guardando config: {e}")
        return False


def enable_module(name):
    """Habilita un modulo (y sus dependencias)."""
    cfg = load_config()
    mod = cfg.get('modules', {}).get(name)
    if not mod:
        return False, f"Modulo '{name}' no existe"
    
    # Habilitar dependencias primero
    for dep in mod.get('depends_on', []):
        dep_mod = cfg['modules'].get(dep)
        if dep_mod:
            dep_mod['enabled'] = True
    
    mod['enabled'] = True
    save_config(cfg)
    return True, f"Modulo '{name}' habilitado"


def disable_module(name):
    """Deshabilita un modulo (si no es required)."""
    cfg = load_config()
    mod = cfg.get('modules', {}).get(name)
    if not mod:
        return False, f"Modulo '{name}' no existe"
    if mod.get('required'):
        return False, f"Modulo '{name}' es obligatorio, no se puede deshabilitar"
    
    # Deshabilitar modulos que dependen de este
    for other_name, other_mod in cfg['modules'].items():
        if name in other_mod.get('depends_on', []):
            other_mod['enabled'] = False
    
    mod['enabled'] = False
    save_config(cfg)
    return True, f"Modulo '{name}' deshabilitado"
