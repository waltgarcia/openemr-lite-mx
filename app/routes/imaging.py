"""Imaging studies routes"""
from datetime import datetime
from pathlib import Path
from flask import Blueprint, request, redirect, url_for, flash, current_app
from flask_login import login_required
from app.extensions import db
from app.models import Patient, ImagingStudy
from app.utils import render_content

imaging_bp = Blueprint('imaging', __name__, url_prefix='')


@imaging_bp.route("/todos-imagenes")
@login_required
def todos_imagenes():
    pacientes = Patient.query.all()
    blocks = ""
    for p in pacientes:
        estudios = ImagingStudy.query.filter_by(patient_id=p.id).order_by(ImagingStudy.fecha_estudio.desc()).all()
        if not estudios:
            continue
        rows = ""
        for e in estudios:
            rows += "<tr><td>" + (e.fecha_estudio.strftime("%d/%m/%Y") if e.fecha_estudio else "-") + "</td>"
            rows += '<td><span class="badge badge-info">' + str(e.tipo_estudio or "") + "</span></td>"
            rows += "<td>" + str(e.region or "") + "</td>"
            rows += '<td><a href="' + url_for('imaging.imagen_ver', eid=e.id) + '" class="btn btn-sm btn-outline">Ver</a></td></tr>'
        blocks += '<div class="card"><h2>' + p.nombre + " " + str(p.apellidos or "") + " (" + str(len(estudios)) + ")</h2>"
        blocks += "<table><thead><tr><th>Fecha</th><th>Tipo</th><th>Region</th><th></th></tr></thead><tbody>" + rows + "</tbody></table></div>"
    if not blocks:
        blocks = '<div class="card"><p class="empty">Sin estudios de imagen registrados</p></div>'
    html = '<div class="header-bar"><h1>Todos los Estudios de Imagen</h1></div>' + blocks
    return render_content(html, "Imagenes")


@imaging_bp.route("/paciente/<int:id>/imagenes")
@login_required
def imagenes_lista(id):
    p = Patient.query.get_or_404(id)
    estudios = ImagingStudy.query.filter_by(patient_id=id).order_by(ImagingStudy.fecha_estudio.desc()).all()
    rows = ''
    for e in estudios:
        rows += '<tr><td>' + (e.fecha_estudio.strftime('%d/%m/%Y') if e.fecha_estudio else '-') + '</td>'
        rows += '<td><span class="badge badge-info">' + str(e.tipo_estudio or '-') + '</span></td>'
        rows += '<td>' + str(e.region or '-') + '</td>'
        rows += '<td>' + (str(e.conclusion or '')[:60]) + '</td>'
        rows += '<td><a href="' + url_for('imaging.imagen_ver', eid=e.id) + '" class="btn btn-sm btn-outline">Ver</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="5" class="empty">Sin estudios de imagen</td></tr>'
    html = '<div class="header-bar"><h1>Estudios de Imagen</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div>'
    html += '<a href="' + url_for('imaging.imagen_nuevo', id=id) + '" class="btn btn-primary">+ Nuevo</a></div>'
    html += '<div class="card"><table><thead><tr><th>Fecha</th><th>Tipo</th><th>Region</th><th>Conclusion</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    html += '<a href="/paciente/' + str(id) + '" class="btn btn-outline">← Paciente</a>'
    return render_content(html, 'Imagenes')


@imaging_bp.route("/paciente/<int:id>/imagen/nuevo", methods=["GET", "POST"])
@login_required
def imagen_nuevo(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        file = request.files.get('reporte')
        reporte_path = ''
        filename = ''
        if file and file.filename:
            PDF_DIR = Path(current_app.config.get('PDF_DIR', str(Path.home() / 'Documents/my_vault/Pacientes/pdf')))
            fn = 'img_' + str(id) + '_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '_' + file.filename
            img_dir = PDF_DIR / 'imagenes'
            img_dir.mkdir(exist_ok=True)
            file.save(str(img_dir / fn))
            reporte_path = str(img_dir / fn)
            filename = file.filename
        e = ImagingStudy(patient_id=id,
                         tipo_estudio=request.form.get('tipo_estudio'),
                         region=request.form.get('region'),
                         fecha_estudio=datetime.strptime(request.form['fecha_estudio'], '%Y-%m-%d') if request.form.get('fecha_estudio') else None,
                         institucion=request.form.get('institucion'),
                         medico_solicitante=request.form.get('medico_solicitante'),
                         hallazgos=request.form.get('hallazgos'),
                         conclusion=request.form.get('conclusion'),
                         reporte_path=reporte_path, filename=filename,
                         notas=request.form.get('notas'))
        db.session.add(e)
        db.session.commit()
        flash('Estudio registrado', 'success')
        return redirect(url_for('imaging.imagenes_lista', id=id))

    html = '<div class="header-bar"><h1>Nuevo Estudio de Imagen</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<div class="card"><form method="POST" enctype="multipart/form-data" style="max-width:600px">'
    html += '<div class="grid-2"><div><label>Tipo de estudio</label><select name="tipo_estudio">'
    html += '<option>Radiografia</option><option>Tomografia</option><option>Resonancia Magnetica</option>'
    html += '<option>Ultrasonido</option><option>Mastografia</option><option>Densitometria</option>'
    html += '<option>Angiografia</option><option>Medicina Nuclear</option><option>Otro</option></select></div>'
    html += '<div><label>Region anatomica</label><select name="region">'
    html += '<option>Torax</option><option>Abdomen</option><option>Columna</option><option>Extremidades</option>'
    html += '<option>Pelvis</option><option>Cabeza</option><option>Cuello</option><option>Otra</option></select></div>'
    html += '<div><label>Fecha del estudio</label><input type="date" name="fecha_estudio"></div>'
    html += '<div><label>Institucion</label><input name="institucion" placeholder="Hospital o clinica"></div>'
    html += '<div><label>Medico solicitante</label><input name="medico_solicitante" placeholder="Dr. ..."></div></div>'
    html += '<label>Hallazgos</label><textarea name="hallazgos" rows="4"></textarea>'
    html += '<label>Conclusion</label><textarea name="conclusion" rows="2"></textarea>'
    html += '<label>Subir reporte (PDF)</label><input type="file" name="reporte" accept=".pdf,.jpg,.png">'
    html += '<label>Notas</label><textarea name="notas" rows="2"></textarea>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button>'
    html += '<a href="' + url_for('imaging.imagenes_lista', id=id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Nuevo Estudio')


@imaging_bp.route("/imagen/<int:eid>")
@login_required
def imagen_ver(eid):
    e = ImagingStudy.query.get_or_404(eid)
    p = e.patient
    html = '<div class="header-bar"><h1>' + str(e.tipo_estudio or '') + ' - ' + str(e.region or '') + '</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div>'
    html += '<a href="' + url_for('imaging.imagenes_lista', id=p.id) + '" class="btn btn-outline">← Volver</a></div>'
    html += '<div class="card"><div class="grid-2">'
    html += '<div><p><strong>Fecha:</strong> ' + str(e.fecha_estudio or '-') + '</p><p><strong>Institucion:</strong> ' + str(e.institucion or '-') + '</p>'
    html += '<p><strong>Solicitante:</strong> ' + str(e.medico_solicitante or '-') + '</p></div>'
    html += '</div></div>'
    html += '<div class="card"><h2>Hallazgos</h2><p>' + str(e.hallazgos or '-') + '</p></div>'
    html += '<div class="card"><h2>Conclusion</h2><p>' + str(e.conclusion or '-') + '</p></div>'
    if e.notas:
        html += '<div class="card"><p>' + e.notas + '</p></div>'
    return render_content(html, str(e.tipo_estudio or 'Estudio'))
