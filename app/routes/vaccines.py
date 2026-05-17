"""Vaccines routes"""
from datetime import date, datetime
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, Vaccine
from app.utils import render_content

vaccines_bp = Blueprint('vaccines', __name__, url_prefix='')


@vaccines_bp.route("/vacunas")
@login_required
def vacunas():
    vacs = Vaccine.query.order_by(Vaccine.fecha_aplicacion.desc()).all()
    rows = ''
    for v in vacs:
        rows += '<tr><td>' + str(v.vacuna) + '</td><td>' + str(v.fecha_aplicacion) + '</td><td><a href="/paciente/' + str(v.patient.id) + '">' + v.patient.nombre + ' ' + str(v.patient.apellidos or '') + '</a></td>'
        rows += '<td>' + str(v.dosis or '') + '</td><td>' + str(v.lote or '') + '</td><td>' + str(v.proxima_dosis or '') + '</td></tr>'
    if not rows: rows = '<tr><td colspan="6" class="empty">Sin vacunas</td></tr>'
    html = '<div class="header-bar"><h1>Vacunas</h1><a href="' + url_for('vaccines.nueva_vacuna') + '" class="btn btn-primary">Aplicar</a></div>'
    html += '<div class="card"><table><thead><tr><th>Vacuna</th><th>Fecha</th><th>Paciente</th><th>Dosis</th><th>Lote</th><th>Proxima</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html)


@vaccines_bp.route("/nueva-vacuna", methods=["GET", "POST"])
@login_required
def nueva_vacuna():
    opts = ''.join('<option value="' + str(p.id) + '">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</option>'
                   for p in Patient.query.order_by(Patient.nombre).all())
    if request.method == "POST":
        v = Vaccine(patient_id=request.form['patient_id'], vacuna=request.form['vacuna'],
                    fecha_aplicacion=datetime.strptime(request.form['fecha_aplicacion'], '%Y-%m-%d'),
                    lote=request.form.get('lote'), laboratorio=request.form.get('laboratorio'),
                    dosis=request.form.get('dosis'), aplicador=request.form.get('aplicador', current_user.nombre))
        if request.form.get('proxima_dosis'):
            v.proxima_dosis = datetime.strptime(request.form['proxima_dosis'], '%Y-%m-%d')
        v.notas = request.form.get('notas')
        db.session.add(v)
        db.session.commit()
        flash('Vacuna registrada', 'success')
        return redirect(url_for('vaccines.vacunas'))
    html = '<div class="header-bar"><h1>Aplicar Vacuna</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>' + opts + '</select></div>'
    html += '<div><label>Vacuna</label><select name="vacuna" required><option>Influenza</option><option>COVID-19</option><option>Hepatitis B</option><option>Tetanos</option><option>Neumococo</option><option>VPH</option><option>Varicela</option><option>Otra</option></select></div>'
    html += '<div><label>Fecha</label><input type="date" name="fecha_aplicacion" value="' + str(date.today()) + '"></div>'
    html += '<div><label>Dosis</label><select name="dosis"><option>1ra</option><option>2da</option><option>Refuerzo</option><option>Unica</option></select></div>'
    html += '<div><label>Lote</label><input name="lote"></div><div><label>Laboratorio</label><input name="laboratorio"></div>'
    html += '<div><label>Proxima</label><input type="date" name="proxima_dosis"></div><div><label>Aplicador</label><input name="aplicador" value="' + current_user.nombre + '"></div></div>'
    html += '<div><label>Notas</label><textarea name="notas"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/vacunas" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)
