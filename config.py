"""Configuración de Integral Health"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).parent
INSTANCE_DIR = BASE_DIR / "instance"


class Config:
    """Configuración base"""
    SECRET_KEY = os.environ.get('SECRET_KEY', 'cambiar-por-valor-seguro-en-produccion')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    OBSIDIAN_VAULT = os.environ.get('OBSIDIAN_VAULT',
                                     str(Path.home() / 'Documents' / 'misdocs'))
    PACIENTES_DIR = Path(OBSIDIAN_VAULT) / "Pacientes"
    PDF_DIR = PACIENTES_DIR / "pdf"
    # Telemetria anonima (opt-in, desactivado por defecto)
    ANALYTICS_ENABLED = False
    ANALYTICS_ENDPOINT = os.environ.get('ANALYTICS_ENDPOINT',
                                        'https://analytics.openemr-lite.mx/api/ping')


class DevelopmentConfig(Config):
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + str(INSTANCE_DIR / "openemr.db")


class ProductionConfig(Config):
    DEBUG = False
    # SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL')
