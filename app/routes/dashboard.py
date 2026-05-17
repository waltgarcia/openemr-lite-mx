"""Dashboard route"""
from datetime import datetime, timedelta, date
from flask import Blueprint, render_template, url_for
from flask_login import login_required
from app.extensions import db
from app.models import Patient, Appointment, Wound, Invoice
from app.telemetry import is_enabled

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='')


@dashboard_bp.route("/")
@login_required
def dashboard():
    now = datetime.now()
    en_4h = now + timedelta(hours=4)

    stats = {
        'total_pacientes': Patient.query.count(),
        'citas_hoy': Appointment.query.filter(
            db.func.date(Appointment.fecha) == date.today()).count(),
        'heridas_activas': Wound.query.filter_by(activa=True).count(),
        'facturas_pendientes': Invoice.query.filter_by(pagado=False).count(),
        'recordatorios_pendientes': Appointment.query.filter(
            Appointment.fecha >= now, Appointment.fecha <= en_4h,
            Appointment.completed == False, Appointment.notificado == False).count(),
    }

    prox_citas = Appointment.query.filter(
        Appointment.fecha >= now).order_by(Appointment.fecha).limit(5).all()

    analytics_enabled = is_enabled()
    analytics_url = url_for('admin.admin_analytics')

    return render_template('dashboard.html',
                           stats=stats,
                           prox_citas=prox_citas,
                           now=now.strftime('%d/%m/%Y %H:%M'),
                           analytics_enabled=analytics_enabled,
                           analytics_url=analytics_url)
