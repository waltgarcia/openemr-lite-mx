"""Laboratory routes"""
from datetime import date
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, LabOrder, LabResult, LabCategory, LabTest
from app.utils import render_content

lab_bp = Blueprint('lab', __name__, url_prefix='')


@lab_bp.route("/laboratorio")
@login_required
def laboratorio():
    ordenes = LabOrder.query.order_by(LabOrder.fecha_orden.desc()).all()
    rows = ''
    for o in ordenes:
        rows += '<tr><td>' + str(o.fecha_orden) + '</td><td><a href="/paciente/' + str(o.patient.id) + '">' + o.patient.nombre + ' ' + str(o.patient.apellidos or '') + '</a></td>'
        rows += '<td>' + str(o.doctor or '') + '</td><td>' + ('Pendiente' if not o.completado else 'Completo') + '</td>'
        rows += '<td><a href="' + url_for('lab.ver_lab', id=o.id) + '" class="btn btn-sm btn-outline">Ver</a></td></tr>'
    if not rows: rows = '<tr><td colspan="5" class="empty">Sin ordenes</td></tr>'
    html = '<div class="header-bar"><h1>Laboratorio</h1><a href="' + url_for('lab.nuevo_lab') + '" class="btn btn-primary">Nueva orden</a></div>'
    html += '<div class="card"><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Doctor</th><th>Estado</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html)


@lab_bp.route("/nuevo-lab", methods=["GET", "POST"])
@login_required
def nuevo_lab():
    opts = ''.join('<option value="' + str(p.id) + '">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</option>'
                   for p in Patient.query.order_by(Patient.nombre).all())
    cats_html = ''
    for cat in LabCategory.query.all():
        cats_html += '<optgroup label="' + cat.name + '">'
        for t in cat.tests:
            cats_html += '<option value="' + str(t.id) + '">' + t.name + ' (' + str(t.valor_ref_min or '') + '-' + str(t.valor_ref_max or '') + ')</option>'
        cats_html += '</optgroup>'
    if request.method == "POST":
        o = LabOrder(patient_id=request.form['patient_id'], doctor=request.form.get('doctor', current_user.nombre), notas=request.form.get('notas'))
        db.session.add(o)
        db.session.commit()
        for tid in request.form.getlist('tests'):
            t = LabTest.query.get(int(tid))
            if t:
                db.session.add(LabResult(order_id=o.id, test_name=t.name, unidad=t.unidad or '',
                                         valor_ref=str(t.valor_ref_min or '') + '-' + str(t.valor_ref_max or '')))
        db.session.commit()
        flash('Orden creada', 'success')
        return redirect(url_for('lab.lab_resultados', id=o.id))
    html = '<div class="header-bar"><h1>Nueva Orden de Laboratorio</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>' + opts + '</select></div>'
    html += '<div><label>Doctor</label><input name="doctor" value="' + current_user.nombre + '"></div></div>'
    html += '<div><label>Estudios</label><select name="tests" multiple size="10" style="height:200px">' + cats_html + '</select></div>'
    html += '<div><label>Notas</label><textarea name="notas"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Crear</button><a href="/laboratorio" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)


@lab_bp.route("/lab/<int:id>")
@login_required
def ver_lab(id):
    o = LabOrder.query.get_or_404(id)
    p = o.patient
    res = ''
    for r in o.results:
        res += '<tr><td>' + str(r.test_name) + '</td><td>' + str(r.resultado or '') + '</td><td>' + str(r.unidad or '') + '</td><td>' + str(r.valor_ref or '') + '</td><td>' + str(r.flag or '') + '</td></tr>'
    if not res: res = '<tr><td colspan="5" class="empty">Sin resultados</td></tr>'
    html = '<div class="header-bar"><div><h1>Laboratorio</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + ' - ' + str(o.fecha_orden) + '</div></div>'
    html += '<a href="' + url_for('lab.lab_resultados', id=o.id) + '" class="btn btn-success">Resultados</a>'
    html += '<a href="/paciente/' + str(p.id) + '" class="btn btn-outline">Paciente</a></div>'
    html += '<div class="card"><table><thead><tr><th>Estudio</th><th>Resultado</th><th>Unidad</th><th>Ref</th><th>Flag</th></tr></thead><tbody>' + res + '</tbody></table></div>'
    return render_content(html)


@lab_bp.route("/lab/<int:id>/resultados", methods=["GET", "POST"])
@login_required
def lab_resultados(id):
    o = LabOrder.query.get_or_404(id)
    if request.method == "POST":
        for r in o.results:
            r.resultado = request.form.get('res_' + str(r.id))
            r.flag = request.form.get('flag_' + str(r.id), 'normal')
        o.completado = True
        o.fecha_resultado = date.today()
        db.session.commit()
        flash('Resultados guardados', 'success')
        return redirect(url_for('lab.ver_lab', id=id))
    form_html = ''
    for r in o.results:
        form_html += '<div style="border:1px solid #eee;border-radius:8px;padding:0.8rem;margin-bottom:0.5rem">'
        form_html += '<div class="grid-2"><div><label>' + str(r.test_name) + '</label><input name="res_' + str(r.id) + '" value="' + str(r.resultado or '') + '"></div>'
        form_html += '<div><label>Flag</label><select name="flag_' + str(r.id) + '"><option value="normal">Normal</option><option value="alto">Alto</option><option value="bajo">Bajo</option><option value="critico">Critico</option></select></div></div>'
        form_html += '<small>Ref: ' + str(r.valor_ref or '') + '</small></div>'
    html = '<div class="header-bar"><h1>Capturar Resultados</h1></div><div class="card"><form method="POST">' + form_html
    html += '<div class="flex"><button class="btn btn-success">Guardar</button><a href="' + url_for('lab.ver_lab', id=id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)
