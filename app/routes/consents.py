"""Consentimiento Informado routes"""
from datetime import date, datetime
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, InformedConsent
from app.utils import render_content

consents_bp = Blueprint('consents', __name__, url_prefix='')


@consents_bp.route("/paciente/<int:id>/consentimiento", methods=["GET", "POST"])
@login_required
def consentimiento(id):
    p = Patient.query.get_or_404(id)
    tipos = ['Cirugia', 'Anestesia', 'Transfusion', 'Procedimiento invasivo',
             'Estudio diagnostico', 'Investigacion', 'Reproduccion asistida',
             'Necropsia', 'Donacion de organos', 'Esterilizacion', 'Otro']
    tipo_opts = ''.join('<option>' + t + '</option>' for t in tipos)
    if request.method == "POST":
        c = InformedConsent(patient_id=id, tipo_procedimiento=request.form.get('tipo_procedimiento'),
                            descripcion=request.form.get('descripcion'), riesgos=request.form.get('riesgos'),
                            beneficios=request.form.get('beneficios'), alternativas=request.form.get('alternativas'),
                            medico=request.form.get('medico'), cedula_medico=request.form.get('cedula_medico'),
                            testigo=request.form.get('testigo'), firmado=request.form.get('firmado') == 'on',
                            fecha_firma=datetime.strptime(request.form['fecha_firma'], '%Y-%m-%d') if request.form.get('fecha_firma') else date.today(),
                            notas=request.form.get('notas'))
        db.session.add(c)
        db.session.commit()
        flash('Consentimiento registrado', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Carta de Consentimiento Informado - NOM-004 Sec.9</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<form method="POST"><label>Tipo de Procedimiento</label><select name="tipo_procedimiento" required>' + tipo_opts + '</select>'
    html += '<label>Descripcion del Procedimiento</label><textarea name="descripcion" rows="3" required></textarea>'
    html += '<div class="grid-2"><div><label>Riesgos</label><textarea name="riesgos" rows="3" required></textarea></div><div><label>Beneficios</label><textarea name="beneficios" rows="3" required></textarea></div></div>'
    html += '<label>Alternativas</label><textarea name="alternativas" rows="2"></textarea>'
    html += '<div class="grid-2"><div><label>Medico</label><input name="medico" value="' + current_user.nombre + '" required></div><div><label>Cedula Medico</label><input name="cedula_medico" required></div></div>'
    html += '<div class="grid-2"><div><label>Testigo</label><input name="testigo"></div><div><label>Fecha de Firma</label><input type="date" name="fecha_firma" value="' + date.today().isoformat() + '"></div></div>'
    html += '<div><label><input type="checkbox" name="firmado" checked> Documento Firmado</label></div>'
    html += '<label>Notas</label><textarea name="notas" rows="2"></textarea>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Consentimiento Informado')


@consents_bp.route("/paciente/<int:id>/consentimientos")
@login_required
def lista_consentimientos(id):
    p = Patient.query.get_or_404(id)
    rows = ''
    for c in p.consents:
        status = 'Firmado' if c.firmado else ('Revocado' if c.revocado else 'Pendiente')
        rows += '<tr><td>' + str(c.tipo_procedimiento) + '</td><td>' + str(c.fecha_firma or '-') + '</td><td>' + status + '</td>'
        rows += '<td>' + str(c.medico or '-') + '</td><td><a href="' + url_for('consents.ver_consentimiento_detalle', cid=c.id) + '" class="btn btn-sm btn-outline">Ver</a></td></tr>'
    if not rows: rows = '<tr><td colspan="5" class="empty">Sin consentimientos</td></tr>'
    html = '<div class="header-bar"><h1>Consentimientos: ' + p.nombre + ' ' + str(p.apellidos or '') + '</h1></div>'
    html += '<a href="' + url_for('consents.consentimiento', id=id) + '" class="btn btn-primary" style="margin-bottom:1rem">+ Nuevo</a>'
    html += '<div class="card"><table><thead><tr><th>Procedimiento</th><th>Fecha</th><th>Estado</th><th>Medico</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    html += '<a href="/paciente/' + str(id) + '" class="btn btn-outline">← Volver</a>'
    return render_content(html, 'Consentimientos')


@consents_bp.route("/consentimiento/<int:cid>")
@login_required
def ver_consentimiento_detalle(cid):
    c = InformedConsent.query.get_or_404(cid)
    p = c.patient
    status = 'Firmado' if c.firmado else ('Revocado' if c.revocado else 'Pendiente')
    html = '<div class="header-bar"><h1>Consentimiento Informado</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<div class="card"><h2>' + str(c.tipo_procedimiento) + '</h2>'
    html += '<p><strong>Estado:</strong> ' + status + '</p>'
    html += '<p><strong>Descripcion:</strong> ' + str(c.descripcion or '-') + '</p>'
    html += '<div class="grid-2"><div><p><strong>Riesgos:</strong><br>' + str(c.riesgos or '-') + '</p></div><div><p><strong>Beneficios:</strong><br>' + str(c.beneficios or '-') + '</p></div></div>'
    if c.alternativas: html += '<p><strong>Alternativas:</strong> ' + c.alternativas + '</p>'
    html += '<p><strong>Medico:</strong> ' + str(c.medico or '-') + ' (Ced: ' + str(c.cedula_medico or '-') + ')</p>'
    html += '<p><strong>Testigo:</strong> ' + str(c.testigo or '-') + ' | <strong>Fecha firma:</strong> ' + str(c.fecha_firma or '-') + '</p>'
    if c.notas: html += '<p><strong>Notas:</strong> ' + c.notas + '</p>'
    html += '</div>'
    html += '<a href="' + url_for('consents.revocar_consentimiento_action', cid=c.id) + '" class="btn btn-danger" style="margin-right:0.5rem" onclick="return confirm(\'¿Revocar este consentimiento?\')">Revocar</a>'
    html += '<a href="/paciente/' + str(p.id) + '" class="btn btn-outline">← Paciente</a>'
    return render_content(html, 'Consentimiento')


@consents_bp.route("/consentimiento/<int:cid>/revocar")
@login_required
def revocar_consentimiento_action(cid):
    c = InformedConsent.query.get_or_404(cid)
    c.revocado = True
    c.firmado = False
    db.session.commit()
    flash('Consentimiento revocado', 'success')
    return redirect('/paciente/' + str(c.patient_id))
