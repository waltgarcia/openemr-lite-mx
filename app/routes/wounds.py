"""Wounds and wound evolution routes"""
import os
import uuid
from datetime import date, datetime
from flask import Blueprint, request, redirect, url_for, flash, current_app
from flask_login import login_required
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models import Patient, Wound, WoundEvolution
from app.utils import render_content, append_seguimiento

wounds_bp = Blueprint('wounds', __name__, url_prefix='')

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)),
                             'static', 'uploads', 'wound_photos')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp', 'heic'}


def _allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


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
        append_seguimiento(p, 'Herida registrada: ' + str(w.tipo) + ' en ' + str(w.localizacion))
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
        foto_cell = '-'
        if e.foto_path:
            foto_url = url_for('static', filename=e.foto_path)
            foto_cell = f'<a href="{foto_url}" target="_blank"><img src="{foto_url}" class="wound-thumb" title="Antes"></a>'
            if e.foto_despues_path:
                foto_url2 = url_for('static', filename=e.foto_despues_path)
                foto_cell += f' <a href="{foto_url2}" target="_blank"><img src="{foto_url2}" class="wound-thumb" title="Despues"></a>'
        evo += '<tr><td>' + str(e.fecha) + '</td><td>' + str(e.tamano or '-') + '</td><td>' + str(e.exudado or '-') + '</td><td>' + str(e.color or '-') + '</td><td>' + str(e.descripcion or '-') + '</td><td>' + foto_cell + '</td></tr>'
    if not evo:
        evo = '<tr><td colspan="6" class="empty">Sin evoluciones</td></tr>'
    html = '<div class="header-bar"><div><h1>' + w.tipo + '</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + ' - ' + w.localizacion + '</div></div>'
    html += '<div class="flex"><a href="' + url_for('wounds.editar_herida', id=w.id) + '" class="btn btn-sm btn-outline">Editar herida</a><a href="' + url_for('wounds.nueva_evolucion', id=w.id) + '" class="btn btn-info">Registrar evolucion</a><a href="/paciente/' + str(p.id) + '" class="btn btn-outline"><- Paciente</a></div></div>'
    html += '<div class="grid-4"><div class="card"><strong>Localizacion:</strong><br>' + w.localizacion + '</div>'
    html += '<div class="card"><strong>Tamano:</strong><br>' + str(w.tamano or '-') + '</div>'
    html += '<div class="card"><strong>Exudado:</strong><br>' + str(w.exudado or '-') + '</div>'
    html += '<div class="card"><strong>Infectada:</strong><br>' + ('Si' if w.infectada else 'No') + '</div></div>'
    html += '<div class="card"><h2>Evolucion</h2><table><thead><tr><th>Fecha</th><th>Tamano</th><th>Exudado</th><th>Color</th><th>Desc</th><th>Foto</th></tr></thead><tbody>' + evo + '</tbody></table></div>'
    return render_content(html)


@wounds_bp.route("/herida/<int:id>/evolucion", methods=["GET", "POST"])
@login_required
def nueva_evolucion(id):
    w = Wound.query.get_or_404(id)
    if request.method == "POST":
        foto_path = None
        foto = request.files.get('foto_antes')
        if foto and foto.filename and _allowed_file(foto.filename):
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            ext = foto.filename.rsplit('.', 1)[1].lower()
            safe_name = f"{uuid.uuid4().hex}.{ext}"
            filepath = os.path.join(UPLOAD_FOLDER, safe_name)
            foto.save(filepath)
            foto_path = f"uploads/wound_photos/{safe_name}"
        foto_despues_path = None
        foto2 = request.files.get('foto_despues')
        if foto2 and foto2.filename and _allowed_file(foto2.filename):
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            ext2 = foto2.filename.rsplit('.', 1)[1].lower()
            safe_name2 = f"{uuid.uuid4().hex}.{ext2}"
            filepath2 = os.path.join(UPLOAD_FOLDER, safe_name2)
            foto2.save(filepath2)
            foto_despues_path = f"uploads/wound_photos/{safe_name2}"
        e = WoundEvolution(wound_id=id,
                           fecha=datetime.strptime(request.form['fecha'], '%Y-%m-%d') if request.form.get('fecha') else date.today(),
                           tamano=request.form.get('tamano'), exudado=request.form.get('exudado'),
                           color=request.form.get('color'), descripcion=request.form.get('descripcion'),
                           foto_path=foto_path, foto_despues_path=foto_despues_path)
        if e.tamano: w.tamano = e.tamano
        if e.exudado: w.exudado = e.exudado
        if e.color: w.color = e.color
        db.session.add(e)
        db.session.commit()
        append_seguimiento(w.patient, 'Evolucion de herida registrada: ' + str(w.tipo) + ' (' + str(e.tamano or '-') + ')')
        flash('Evolucion registrada con foto' if foto_path else 'Evolucion registrada', 'success')
        return redirect(url_for('wounds.ver_herida', id=id))
    html = '<div class="header-bar"><h1>Evolucion - ' + w.tipo + '</h1></div><div class="card"><form method="POST" enctype="multipart/form-data"><div class="grid-2">'
    html += '<div><label>Fecha</label><input type="date" name="fecha" value="' + str(date.today()) + '"></div>'
    html += '<div><label>Tamano</label><input name="tamano" value="' + str(w.tamano or '') + '"></div>'
    html += '<div><label>Exudado</label><select name="exudado"><option value="">-</option><option>Leve</option><option>Moderado</option><option>Abundante</option></select></div>'
    html += '<div><label>Color</label><select name="color"><option value="">-</option><option>Tejido granulacion</option><option>Fibrina</option><option>Necrotico</option><option>Mixto</option></select></div></div>'
    html += '<div><label>Descripcion</label><textarea name="descripcion"></textarea></div>'
    html += '<div><label>Foto ANTES (opcional)</label><input type="file" name="foto_antes" accept="image/*"></div>'
    html += '<div><label>Foto DESPUES (opcional)</label><input type="file" name="foto_despues" accept="image/*"></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="' + url_for('wounds.ver_herida', id=id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)


@wounds_bp.route("/herida/<int:id>/editar", methods=["GET", "POST"])
@login_required
def editar_herida(id):
    w = Wound.query.get_or_404(id)
    if request.method == "POST":
        w.tipo = request.form.get('tipo', w.tipo)
        w.localizacion = request.form.get('localizacion', w.localizacion)
        w.tamano = request.form.get('tamano', w.tamano)
        w.profundidad = request.form.get('profundidad', w.profundidad)
        w.exudado = request.form.get('exudado', w.exudado)
        w.color = request.form.get('color', w.color)
        w.infectada = 'infectada' in request.form
        w.descripcion = request.form.get('descripcion', w.descripcion)
        w.activa = 'activa' in request.form
        db.session.commit()
        append_seguimiento(w.patient, 'Herida editada: ' + str(w.tipo) + ' en ' + str(w.localizacion) + (' (activa)' if w.activa else ' (cerrada)'))
        flash('Herida actualizada', 'success')
        return redirect(url_for('wounds.ver_herida', id=id))

    html = '<div class="header-bar"><h1>Editar Herida - ' + w.tipo + '</h1><div class="sub">' + w.patient.nombre + ' ' + str(w.patient.apellidos or '') + ' - ' + w.localizacion + '</div></div>'
    html += '<div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Tipo</label><select name="tipo" required>'
    for opt in ['Ulcera venosa', 'Ulcera por presion', 'Ulcera arterial', 'Herida quirurgica', 'Herida traumatica', 'Quemadura', 'Ampollas', 'Otra']:
        sel = ' selected' if w.tipo == opt else ''
        html += '<option' + sel + '>' + opt + '</option>'
    html += '</select></div>'
    html += '<div><label>Localizacion</label><input name="localizacion" value="' + str(w.localizacion or '') + '" required></div>'
    html += '<div><label>Tamano</label><input name="tamano" value="' + str(w.tamano or '') + '" placeholder="Ej: 3x2 cm"></div>'
    html += '<div><label>Profundidad</label><input name="profundidad" value="' + str(w.profundidad or '') + '"></div>'
    html += '<div><label>Exudado</label><select name="exudado"><option value="">-</option><option' + (' selected' if w.exudado == 'Leve' else '') + '>Leve</option><option' + (' selected' if w.exudado == 'Moderado' else '') + '>Moderado</option><option' + (' selected' if w.exudado == 'Abundante' else '') + '>Abundante</option></select></div>'
    html += '<div><label>Color/Tejido</label><select name="color"><option value="">-</option><option' + (' selected' if w.color == 'Tejido granulacion' else '') + '>Tejido granulacion</option><option' + (' selected' if w.color == 'Fibrina' else '') + '>Fibrina</option><option' + (' selected' if w.color == 'Necrotico' else '') + '>Necrotico</option><option' + (' selected' if w.color == 'Mixto' else '') + '>Mixto</option></select></div></div>'
    html += '<div><label><input type="checkbox" name="infectada"' + (' checked' if w.infectada else '') + '> Infectada</label></div>'
    html += '<div><label><input type="checkbox" name="activa"' + (' checked' if w.activa else '') + '> Herida activa (desmarca para cerrar)</label></div>'
    html += '<div><label>Descripcion</label><textarea name="descripcion">' + str(w.descripcion or '') + '</textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar cambios</button>'
    html += '<a href="' + url_for('wounds.ver_herida', id=id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)
