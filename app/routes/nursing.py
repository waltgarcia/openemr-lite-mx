"""Nursing notes routes"""
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required
from app.extensions import db
from app.models import Patient, NursingNote
from app.utils import render_content

nursing_bp = Blueprint('nursing', __name__, url_prefix='')


@nursing_bp.route("/paciente/<int:id>/nota-enfermeria", methods=["GET", "POST"])
@login_required
def nota_enfermeria(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = NursingNote(patient_id=id, enfermero=request.form.get('enfermero'),
                        signos_vitales=request.form.get('signos_vitales'),
                        medicamentos_administrados=request.form.get('medicamentos_administrados'),
                        observaciones=request.form.get('observaciones'))
        db.session.add(n)
        db.session.commit()
        flash('Nota de Enfermeria guardada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Nota de Enfermeria - NOM-004 6.7</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<form method="POST"><label>Enfermero(a)</label><input name="enfermero" required>'
    html += '<label>Signos Vitales</label><textarea name="signos_vitales" rows="3" placeholder="TA: 120/80, FC: 72, FR: 16, T: 36.5C, SpO2: 98%"></textarea>'
    html += '<label>Medicamentos Administrados</label><textarea name="medicamentos_administrados" rows="3" placeholder="Medicamento - Dosis - Via - Horario"></textarea>'
    html += '<label>Observaciones</label><textarea name="observaciones" rows="3"></textarea>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota de Enfermeria')
