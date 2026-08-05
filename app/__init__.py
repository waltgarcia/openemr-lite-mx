"""Integral Health - App Factory con soporte de modulos"""
import os
from pathlib import Path

from flask import Flask, g, session
from config import DevelopmentConfig, ProductionConfig, BASE_DIR, INSTANCE_DIR

from app.extensions import db, login_manager
from app.utils import generate_csrf_token
from app.module_loader import load_config, get_all_enabled_blueprints, validate_config, is_module_enabled

# ── Mapa: nombre_blueprint → (archivo, modulo) ────────────────────────
BLUEPRINT_MAP = {
    'auth':             ('app.routes.auth',             'auth_bp'),
    'dashboard':        ('app.routes.dashboard',        'dashboard_bp'),
    'pacientes':        ('app.routes.pacientes',        'pacientes_bp'),
    'clinical_notes':   ('app.routes.clinical_notes',   'clinical_notes_bp'),
    'prescriptions':    ('app.routes.prescriptions',    'prescriptions_bp'),
    'appointments':     ('app.routes.appointments',     'appointments_bp'),
    'pharmacy':         ('app.routes.pharmacy',         'pharmacy_bp'),
    'lab':              ('app.routes.lab',              'lab_bp'),
    'vaccines':         ('app.routes.vaccines',         'vaccines_bp'),
    'invoices':         ('app.routes.invoices',         'invoices_bp'),
    'consents':         ('app.routes.consents',         'consents_bp'),
    'nursing':          ('app.routes.nursing',          'nursing_bp'),
    'clinical_history': ('app.routes.clinical_history', 'clinical_history_bp'),
    'norma':            ('app.routes.norma',            'norma_bp'),
    'admin':            ('app.routes.admin',            'admin_bp'),
    'api':              ('app.routes.api',              'api_bp'),
    'pendientes':       ('app.routes.pendientes',       'pendientes_bp'),
    'formatos':         ('app.routes.formatos',         'formatos_bp'),
    'lab_pdf':          ('app.routes.lab_pdf',          'lab_pdf_bp'),
    # Modulo: heridas
    'wounds':           ('app.routes.wounds',           'wounds_bp'),
    'imaging':          ('app.routes.imaging',          'imaging_bp'),
    # Modulo: bariatria
    'bariatria':        ('app.routes.bariatria',        'bariatria_bp'),
    'reportes':         ('app.routes.reportes',         'reportes_bp'),
}


def create_app(config_name='development'):
    app = Flask(__name__)

    if config_name == 'production':
        app.config.from_object(ProductionConfig)
    else:
        app.config.from_object(DevelopmentConfig)

    # ── Seguridad ──────────────────────────────────────────────────────
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['PERMANENT_SESSION_LIFETIME'] = 28800
    app.config['SESSION_REFRESH_EACH_REQUEST'] = True

    os.makedirs(INSTANCE_DIR, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Inicia sesion para acceder'

    # User loader
    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # CSRF Token
    @app.context_processor
    def inject_csrf():
        return {'_csrf_token': generate_csrf_token()}

    # Security Headers
    @app.after_request
    def security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'same-origin'
        if not app.debug:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        return response

    # ── Carga condicional de modulos ──────────────────────────────────
    cfg = load_config()
    enabled_bps = get_all_enabled_blueprints()

    # Validar dependencias
    dep_errors = validate_config()
    for err in dep_errors:
        app.logger.warning(err)

    for bp_name in enabled_bps:
        if bp_name not in BLUEPRINT_MAP:
            app.logger.warning(f"Blueprint '{bp_name}' no esta en BLUEPRINT_MAP, ignorando")
            continue
        module_path, bp_var = BLUEPRINT_MAP[bp_name]
        try:
            bp_module = __import__(module_path, fromlist=[bp_var])
            blueprint = getattr(bp_module, bp_var)
            app.register_blueprint(blueprint)
        except Exception as e:
            app.logger.error(f"Error cargando blueprint '{bp_name}': {e}")

    app.logger.info(f"Modulos activos: {cfg.get('modules', {}).keys()}")
    app.logger.info(f"Blueprints registrados: {enabled_bps}")

    # Create tables and seed
    with app.app_context():
        db.create_all()
        from seeds import seed_all
        seed_all()

    # Telemetria
    with app.app_context():
        try:
            from app.telemetry import collect_and_send
            collect_and_send(app)
        except Exception:
            pass

    return app
