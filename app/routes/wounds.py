"""Wounds and wound evolution routes"""
from datetime import date, datetime
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required
from app.extensions import db
from app.models import Patient, Wound, WoundEvolution
from app.utils import render_content

wounds_bp = Blueprint('wounds', __name__, url_prefix='')


@wounds_bp.route("/paciente/<int:id>/herida", methods=["GET", "POST"])
@login_required
def nueva_herida(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        w = Wound(patient_id=id, tipo=request.form['tipo'], localizacion=request.form['localizacion'],
                  tamano=request.form.get('tamano'), profundidad=request.form.get('profundidad'),
                  exudado=request.form.get('exudado'), color=request.form.get('color'),
                  infectada='infectada' in request.form, descripcion=request.form.get('descripcion'))
        db.session.add(w)
        db.session.commit()
        flash('Herida registrada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Registrar Herida - ' + p.nombre + '</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Tipo</label><select name="tipo" required><option>Ulcera venosa</option><option>Ulcera por presion</option><option>Ulcera arterial</option><option>Herida quirurgica</option><option>Herida traumatica</option><option>Quemadura</option><option>Ampollas</option><option>Otra</option></select></div>'
    html += '<div><label>Localizacion</label><input name="localizacion" required></div>'
    html += '<div><label>Tamano</label><input name="tamano" placeholder="Ej: 3x2 cm"></div><div><label>Profundidad</label><input name="profundidad"></div>'
    html += '<div><label>Exudado</label><select name="exudado"><option value="">-</option><option>Leve</option><option>Moderado</option><option>Abundante</option></select></div>'
    html += '<div><label>Color/Tejido</label><select name="color"><option value="">-</option><option>Tejido granulacion</option><option>Fibrina</option><option>Necrotico</option><option>Mixto</option></select></div></div>'
    html += '<div><label><input type="checkbox" name="infectada"> Infectada</label></div>'
    html += '<div><label>Descripcion</label><textarea name="descripcion"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)


@wounds_bp.route("/herida/<int:id>")
@login_required
def ver_herida(id):
    w = Wound.query.get_or_404(id)
    p = w.patient
    evo = ''
    for e in w.evoluciones:
        evo += '<tr><td>' + str(e.fecha) + '</td><td>' + str(e.tamano or '-') + '</td><td>' + str(e.exudado or '-') + '</td><td>' + str(e.color or '-') + '</td><td>' + str(e.descripcion or '-') + '</td></tr>'
    if not evo:
        evo = '<tr><td colspan="5" class="empty">Sin evoluciones</td></tr>'
    html = '<div class="header-bar"><div><h1>' + w.tipo + '</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + ' - ' + w.localizacion + '</div></div>'
    html += '<div class="flex"><a href="' + url_for('wounds.nueva_evolucion', id=w.id) + '" class="btn btn-info">Registrar evolucion</a><a href="/paciente/' + str(p.id) + '" class="btn btn-outline"><- Paciente</a></div></div>'
    html += '<div class="grid-4"><div class="card"><strong>Localizacion:</strong><br>' + w.localizacion + '</div>'
    html += '<div class="card"><strong>Tamano:</strong><br>' + str(w.tamano or '-') + '</div>'
    html += '<div class="card"><strong>Exudado:</strong><br>' + str(w.exudado or '-') + '</div>'
    html += '<div class="card"><strong>Infectada:</strong><br>' + ('Si' if w.infectada else 'No') + '</div></div>'
    html += '<div class="card"><h2>Evolucion</h2><table><thead><tr><th>Fecha</th><th>Tamano</th><th>Exudado</th><th>Color</th><th>Desc</th></tr></thead><tbody>' + evo + '</tbody></table></div>'
    return render_content(html)


@wounds_bp.route("/herida/<int:id>/evolucion", methods=["GET", "POST"])
@login_required
def nueva_evolucion(id):
    w = Wound.query.get_or_404(id)
    if request.method == "POST":
        e = WoundEvolution(wound_id=id,
                           fecha=datetime.strptime(request.form['fecha'], '%Y-%m-%d') if request.form.get('fecha') else date.today(),
                           tamano=request.form.get('tamano'), exudado=request.form.get('exudado'),
                           color=request.form.get('color'), descripcion=request.form.get('descripcion'))
        if e.tamano: w.tamano = e.tamano
        if e.exudado: w.exudado = e.exudado
        if e.color: w.color = e.color
        db.session.add(e)
        db.session.commit()
        flash('Evolucion registrada', 'success')
        return redirect(url_for('wounds.ver_herida', id=id))
    html = '<div class="header-bar"><h1>Evolucion - ' + w.tipo + '</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Fecha</label><input type="date" name="fecha" value="' + str(date.today()) + '"></div>'
    html += '<div><label>Tamano</label><input name="tamano" value="' + str(w.tamano or '') + '"></div>'
    html += '<div><label>Exudado</label><select name="exudado"><option value="">-</option><option>Leve</option><option>Moderado</option><option>Abundante</option></select></div>'
    html += '<div><label>Color</label><select name="color"><option value="">-</option><option>Tejido granulacion</option><option>Fibrina</option><option>Necrotico</option><option>Mixto</option></select></div></div>'
    html += '<div><label>Descripcion</label><textarea name="descripcion"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="' + url_for('wounds.ver_herida', id=id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)
