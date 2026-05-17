"""OpenEMR Lite - App Factory"""
import os
from pathlib import Path

from flask import Flask, g, session
from config import DevelopmentConfig, ProductionConfig, BASE_DIR, INSTANCE_DIR

from app.extensions import db, login_manager
from app.utils import generate_csrf_token


def create_app(config_name='development'):
    app = Flask(__name__)

    if config_name == 'production':
        app.config.from_object(ProductionConfig)
    else:
        app.config.from_object(DevelopmentConfig)

    # ── Seguridad: Configuración de sesión ────────────────────────────
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['PERMANENT_SESSION_LIFETIME'] = 28800  # 8 horas
    app.config['SESSION_REFRESH_EACH_REQUEST'] = True

    # Ensure instance dir exists
    os.makedirs(INSTANCE_DIR, exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Inicia sesion para acceder'

    # ── User loader ───────────────────────────────────────────────────
    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    # ── CSRF Token en todos los templates ────────────────────────────
    @app.context_processor
    def inject_csrf():
        return {
            '_csrf_token': generate_csrf_token(),
        }

    # ── Security Headers Middleware ────────────────────────────────────
    @app.after_request
    def security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'same-origin'
        if not app.debug:
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        return response

    # ── Register blueprints ───────────────────────────────────────────
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.pacientes import pacientes_bp
    from app.routes.clinical_notes import clinical_notes_bp
    from app.routes.wounds import wounds_bp
    from app.routes.prescriptions import prescriptions_bp
    from app.routes.appointments import appointments_bp
    from app.routes.pharmacy import pharmacy_bp
    from app.routes.lab import lab_bp
    from app.routes.vaccines import vaccines_bp
    from app.routes.invoices import invoices_bp
    from app.routes.consents import consents_bp
    from app.routes.nursing import nursing_bp
    from app.routes.clinical_history import clinical_history_bp
    from app.routes.bariatria import bariatria_bp
    from app.routes.norma import norma_bp
    from app.routes.admin import admin_bp
    from app.routes.reportes import reportes_bp
    from app.routes.lab_pdf import lab_pdf_bp
    from app.routes.imaging import imaging_bp
    from app.routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(pacientes_bp)
    app.register_blueprint(clinical_notes_bp)
    app.register_blueprint(wounds_bp)
    app.register_blueprint(prescriptions_bp)
    app.register_blueprint(appointments_bp)
    app.register_blueprint(pharmacy_bp)
    app.register_blueprint(lab_bp)
    app.register_blueprint(vaccines_bp)
    app.register_blueprint(invoices_bp)
    app.register_blueprint(consents_bp)
    app.register_blueprint(nursing_bp)
    app.register_blueprint(clinical_history_bp)
    app.register_blueprint(bariatria_bp)
    app.register_blueprint(norma_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(reportes_bp)
    app.register_blueprint(lab_pdf_bp)
    app.register_blueprint(imaging_bp)
    app.register_blueprint(api_bp)

    # Create tables and seed
    with app.app_context():
        db.create_all()
        from seeds import seed_all
        seed_all()

    # Telemetria (intento silencioso, solo si activado)
    with app.app_context():
        try:
            from app.telemetry import collect_and_send
            collect_and_send(app)
        except Exception:
            pass

    return app
