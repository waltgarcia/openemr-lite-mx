"""Formatos / Formularios - upload, download, manage PDF templates"""

import os, uuid
from datetime import datetime
from pathlib import Path
from flask import Blueprint, request, redirect, url_for, flash, send_file
from flask_login import login_required
from app.extensions import db
from app.models import Formato
from app.utils import render_content

formatos_bp = Blueprint('formatos', __name__, url_prefix='')

BASE = Path(__file__).resolve().parent.parent.parent / 'static' / 'formatos'
BASE.mkdir(parents=True, exist_ok=True)


@formatos_bp.route("/formatos", methods=["GET", "POST"])
@login_required
def formatos():
    if request.method == "POST":
        file = request.files.get('pdf_file')
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        if not file or not file.filename.lower().endswith('.pdf'):
            flash('Selecciona un archivo PDF valido', 'error')
            return redirect(request.path)
        if not nombre:
            nombre = file.filename.rsplit('.', 1)[0]

        # Save file
        safe_name = str(uuid.uuid4())[:8] + '_' + file.filename
        file.save(str(BASE / safe_name))

        f = Formato(nombre=nombre, filename=safe_name, descripcion=descripcion)
        db.session.add(f)
        db.session.commit()
        flash('Formato agregado: ' + nombre, 'success')
        return redirect(url_for('formatos.formatos'))

    formatos = Formato.query.order_by(Formato.uploaded_at.desc()).all()
    rows = ''
    for f in formatos:
        rows += '<tr>'
        rows += '<td>' + f.nombre + '</td>'
        rows += '<td style="font-size:0.8rem;color:#666">' + (f.descripcion or '')[:60] + '</td>'
        rows += '<td>' + f.uploaded_at.strftime('%d/%m/%Y') + '</td>'
        rows += '<td class="flex" style="gap:0.3rem">'
        rows += '<a href="' + url_for('formatos.descargar_formato', fid=f.id) + '" class="btn btn-sm btn-primary">Descargar</a>'
        rows += '<form method="POST" action="' + url_for('formatos.eliminar_formato', fid=f.id) + '" style="display:inline" onsubmit="return confirm(\'Eliminar este formato?\')">'
        rows += '<button class="btn btn-sm" style="background:#e53935;color:white">Eliminar</button></form>'
        rows += '</td></tr>'
    if not rows:
        rows = '<tr><td colspan="4" class="empty">Sin formatos todavia. Sube tu primer PDF.</td></tr>'

    html = '<div class="header-bar"><h1>Formatoteca</h1><div class="sub">Formatos y formularios para pacientes</div></div>'

    html += '<div class="card"><form method="POST" enctype="multipart/form-data" class="flex" style="gap:0.5rem;flex-wrap:wrap;align-items:end">'
    html += '<div><label>Nombre</label><input name="nombre" placeholder="Ej: Control de Glucosa"></div>'
    html += '<div><label>PDF</label><input type="file" name="pdf_file" accept=".pdf" required></div>'
    html += '<div><label>Descripcion (opcional)</label><input name="descripcion" placeholder="Para que sirve este formato"></div>'
    html += '<button class="btn btn-primary">Subir</button></form></div>'

    html += '<div class="card"><table><thead><tr><th>Nombre</th><th>Descripcion</th><th>Subido</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'

    return render_content(html, 'Formatoteca')


@formatos_bp.route("/formato/<int:fid>/descargar")
@login_required
def descargar_formato(fid):
    f = Formato.query.get_or_404(fid)
    filepath = BASE / f.filename
    if not filepath.exists():
        flash('Archivo no encontrado en el servidor', 'error')
        return redirect(url_for('formatos.formatos'))
    return send_file(str(filepath), as_attachment=True, download_name=f.nombre + '.pdf')


@formatos_bp.route("/formato/<int:fid>/eliminar", methods=["POST"])
@login_required
def eliminar_formato(fid):
    f = Formato.query.get_or_404(fid)
    filepath = BASE / f.filename
    if filepath.exists():
        filepath.unlink()
    db.session.delete(f)
    db.session.commit()
    flash('Formato eliminado', 'success')
    return redirect(url_for('formatos.formatos'))
