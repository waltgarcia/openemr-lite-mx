"""Pendientes / Seguimiento routes - track pending patient info and send reminders"""
from datetime import datetime, date
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, PatientPendiente, PENDIENTE_TIPOS
from app.utils import render_content, generate_csrf_token

pendientes_bp = Blueprint('pendientes', __name__, url_prefix='')


def _append_seguimiento(patient, texto):
    """Append a line to the patient's notas_seguimiento log."""
    now = datetime.now().strftime('%d/%m/%Y %H:%M')
    entry = f'\n[{now}] {texto}'
    current = patient.notas_seguimiento or ''
    patient.notas_seguimiento = (current + entry).strip()


def _tipo_label(t):
    labels = {'analisis': 'Analisis', 'estudio_imagen': 'Estudio de Imagen',
              'referencia': 'Referencia', 'cita_especialista': 'Cita Especialista',
              'resultado_lab': 'Resultado Lab', 'documentacion': 'Documentacion',
              'medicamento': 'Medicamento', 'otro': 'Otro'}
    return labels.get(t, t)


# ── Nuevo pendiente ─────────────────────────────────────────────────────

@pendientes_bp.route("/paciente/<int:id>/pendiente/nuevo", methods=["GET", "POST"])
@login_required
def nuevo_pendiente(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        pend = PatientPendiente(
            patient_id=id,
            descripcion=request.form.get('descripcion', ''),
            tipo=request.form.get('tipo', 'otro'),
            notas=request.form.get('notas', '')
        )
        if request.form.get('fecha_limite'):
            pend.fecha_limite = datetime.strptime(request.form['fecha_limite'], '%Y-%m-%d').date()
            if request.form.get('fecha_recordatorio'):
                try:
                    pend.fecha_recordatorio = datetime.strptime(request.form['fecha_recordatorio'], '%Y-%m-%dT%H:%M')
                except ValueError:
                    pend.fecha_recordatorio = None

        db.session.add(pend)
        _append_seguimiento(p, f'Pendiente agregado: {pend.descripcion} ({_tipo_label(pend.tipo)})')
        db.session.commit()
        flash('Pendiente registrado', 'success')
        return redirect(url_for('pacientes.ver_paciente', id=id))

    tipo_opts = ''
    for t in PENDIENTE_TIPOS:
        sel = ' selected' if t == 'otro' else ''
        tipo_opts += '<option value="' + t + '"' + sel + '>' + _tipo_label(t) + '</option>'

    html = '<div class="header-bar"><h1>Nuevo Pendiente</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<div class="card"><form method="POST">'
    html += '<div><label>Tipo</label><select name="tipo">' + tipo_opts + '</select></div>'
    html += '<div><label>Descripcion *</label><textarea name="descripcion" rows="3" required placeholder="Que informacion hace falta? Ej: Resultados de biometria hematica, referral a dermatologia..."></textarea></div>'
    html += '<div class="grid-2">'
    html += '<div><label>Fecha limite (opcional)</label><input type="date" name="fecha_limite"></div>'
    html += '<div><label>Recordatorio (fecha y hora)</label><input type="datetime-local" name="fecha_recordatorio"></div></div>'
    html += '<div><label>Notas adicionales</label><textarea name="notas" rows="2"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button>'
    html += '<a href="' + url_for('pacientes.ver_paciente', id=id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Nuevo Pendiente')


# ── Completar pendiente ─────────────────────────────────────────────────

@pendientes_bp.route("/pendiente/<int:pid>/completar", methods=["POST"])
@login_required
def completar_pendiente(pid):
    pend = PatientPendiente.query.get_or_404(pid)
    p = pend.patient
    pend.completar()
    _append_seguimiento(p, f'Pendiente completado: {pend.descripcion}')
    db.session.commit()
    flash('Pendiente marcado como completado', 'success')
    return redirect(url_for('pacientes.ver_paciente', id=p.id))


# ── Notificar ahora ─────────────────────────────────────────────────────

@pendientes_bp.route("/pendiente/<int:pid>/notificar", methods=["POST"])
@login_required
def notificar_pendiente(pid):
    pend = PatientPendiente.query.get_or_404(pid)
    p = pend.patient

    if not pend.notificado:
        pend.notificado = True
        pend.fecha_recordatorio = datetime.utcnow()
        _append_seguimiento(p, f'Notificacion registrada para pendiente: {pend.descripcion}')
        db.session.commit()
        flash('Notificacion registrada. Recuerde contactar al paciente.', 'success')
    else:
        flash('Ya se habia notificado este pendiente anteriormente', 'info')

    return redirect(url_for('pacientes.ver_paciente', id=p.id))


# ── Reprogramar recordatorio ────────────────────────────────────────────

@pendientes_bp.route("/pendiente/<int:pid>/reprogramar", methods=["POST"])
@login_required
def reprogramar_pendiente(pid):
    pend = PatientPendiente.query.get_or_404(pid)
    p = pend.patient
    nueva_fecha = request.form.get('fecha_recordatorio')
    if nueva_fecha:
        try:
            pend.fecha_recordatorio = datetime.strptime(nueva_fecha, '%Y-%m-%dT%H:%M')
        except ValueError:
            pend.fecha_recordatorio = None
    pend.notificado = False  # Reset so it can be notified again
    _append_seguimiento(p, f'Recordatorio reprogramado para pendiente: {pend.descripcion}')
    db.session.commit()
    flash('Recordatorio reprogramado', 'success')
    return redirect(url_for('pacientes.ver_paciente', id=p.id))


# ── Editar pendiente ────────────────────────────────────────────────────

@pendientes_bp.route("/pendiente/<int:pid>/editar", methods=["GET", "POST"])
@login_required
def editar_pendiente(pid):
    pend = PatientPendiente.query.get_or_404(pid)
    p = pend.patient
    if request.method == "POST":
        old_desc = pend.descripcion
        pend.descripcion = request.form.get('descripcion', pend.descripcion)
        pend.tipo = request.form.get('tipo', pend.tipo)
        pend.notas = request.form.get('notas', pend.notas)
        if request.form.get('fecha_limite'):
            pend.fecha_limite = datetime.strptime(request.form['fecha_limite'], '%Y-%m-%d').date()
        else:
            pend.fecha_limite = None
        if request.form.get('fecha_recordatorio'):
            try:
                pend.fecha_recordatorio = datetime.strptime(request.form['fecha_recordatorio'], '%Y-%m-%dT%H:%M')
            except ValueError:
                pend.fecha_recordatorio = None
        else:
            pend.fecha_recordatorio = None
        if pend.descripcion != old_desc:
            _append_seguimiento(p, f'Pendiente actualizado: "{old_desc}" -> "{pend.descripcion}"')
        db.session.commit()
        flash('Pendiente actualizado', 'success')
        return redirect(url_for('pacientes.ver_paciente', id=p.id))

    tipo_opts = ''
    for t in PENDIENTE_TIPOS:
        sel = ' selected' if pend.tipo == t else ''
        tipo_opts += '<option value="' + t + '"' + sel + '>' + _tipo_label(t) + '</option>'

    html = '<div class="header-bar"><h1>Editar Pendiente</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<div class="card"><form method="POST">'
    html += '<div><label>Tipo</label><select name="tipo">' + tipo_opts + '</select></div>'
    html += '<div><label>Descripcion</label><textarea name="descripcion" rows="3" required>' + str(pend.descripcion or '') + '</textarea></div>'
    fl = pend.fecha_limite.isoformat() if pend.fecha_limite else ''
    fr = pend.fecha_recordatorio.strftime('%Y-%m-%dT%H:%M') if pend.fecha_recordatorio else ''
    html += '<div class="grid-2"><div><label>Fecha limite</label><input type="date" name="fecha_limite" value="' + fl + '"></div>'
    html += '<div><label>Recordatorio (fecha y hora)</label><input type="datetime-local" name="fecha_recordatorio" value="' + fr + '"></div></div>'
    html += '<div><label>Notas</label><textarea name="notas" rows="2">' + str(pend.notas or '') + '</textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar cambios</button>'
    html += '<a href="' + url_for('pacientes.ver_paciente', id=p.id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Editar Pendiente')


# ── Eliminar pendiente ──────────────────────────────────────────────────

@pendientes_bp.route("/pendiente/<int:pid>/eliminar", methods=["POST"])
@login_required
def eliminar_pendiente(pid):
    pend = PatientPendiente.query.get_or_404(pid)
    p = pend.patient
    _append_seguimiento(p, f'Pendiente eliminado: {pend.descripcion}')
    db.session.delete(pend)
    db.session.commit()
    flash('Pendiente eliminado', 'success')
    return redirect(url_for('pacientes.ver_paciente', id=p.id))
