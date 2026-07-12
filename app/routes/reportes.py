"""Report generation routes"""
import os
from datetime import datetime, timedelta
from pathlib import Path
from flask import Blueprint, send_file, current_app
from flask_login import login_required
from app.models import Patient, Wound, Appointment, PharmacyProduct
from app.utils import render_content

reportes_bp = Blueprint('reportes', __name__, url_prefix='')


@reportes_bp.route("/reportes")
@login_required
def reportes():
    html = '<div class="header-bar"><h1>Reportes</h1></div><div class="grid-3">'
    html += '<div class="card"><h2>Listado pacientes</h2><a href="' + '/reporte/pacientes' + '" class="btn btn-primary">PDF</a></div>'
    html += '<div class="card"><h2>Heridas activas</h2><a href="' + '/reporte/heridas' + '" class="btn btn-primary">PDF</a></div>'
    html += '<div class="card"><h2>Citas proximas</h2><a href="' + '/reporte/citas' + '" class="btn btn-primary">PDF</a></div>'
    html += '<div class="card"><h2>Farmacia</h2><a href="' + '/reporte/farmacia' + '" class="btn btn-primary">PDF</a></div></div>'
    return render_content(html)


def _make_pdf(doc, fn):
    from weasyprint import HTML
    PDF_DIR = Path(current_app.config.get('PDF_DIR', str(Path.home() / 'Documents/my_vault/Pacientes/pdf')))
    os.makedirs(PDF_DIR, exist_ok=True)
    pdf_path = PDF_DIR / fn
    HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)


@reportes_bp.route("/reporte/pacientes")
@login_required
def reporte_pacientes():
    pats = Patient.query.order_by(Patient.nombre).all()
    rows = ''
    for p in pats:
        rows += '<tr><td>' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</td><td>' + str(p.edad) + '</td><td>' + str(p.sexo or '') + '</td><td>' + str((p.diagnosticos or '')[:60]) + '</td></tr>'
    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Helvetica,sans-serif;padding:1cm}h1{color:#1a1a2e}table{width:100%;border-collapse:collapse;font-size:9pt}th,td{border:1px solid #ccc;padding:0.2cm;text-align:left}th{background:#f0f0f0}</style></head><body>'
    doc += '<h1>Pacientes</h1><p>Total: ' + str(len(pats)) + '</p><table><thead><tr><th>Nombre</th><th>Edad</th><th>Sexo</th><th>Dx</th></tr></thead><tbody>' + rows + '</tbody></table></body></html>'
    fn = 'pacientes_' + datetime.now().strftime('%Y%m%d') + '.pdf'
    return _make_pdf(doc, fn)


@reportes_bp.route("/reporte/heridas")
@login_required
def reporte_heridas():
    wounds = Wound.query.filter_by(activa=True).all()
    rows = ''
    for w in wounds:
        rows += '<tr><td>' + w.patient.nombre + ' ' + str(w.patient.apellidos or '') + '</td><td>' + str(w.tipo) + '</td><td>' + str(w.localizacion) + '</td><td>' + str(w.tamano or '') + '</td></tr>'
    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Helvetica,sans-serif;padding:1cm}h1{color:#1a1a2e}table{width:100%;border-collapse:collapse;font-size:9pt}th,td{border:1px solid #ccc;padding:0.2cm;text-align:left}th{background:#f0f0f0}</style></head><body>'
    doc += '<h1>Heridas Activas</h1><p>Total: ' + str(len(wounds)) + '</p><table><thead><tr><th>Paciente</th><th>Tipo</th><th>Localizacion</th><th>Tamano</th></tr></thead><tbody>' + rows + '</tbody></table></body></html>'
    fn = 'heridas_' + datetime.now().strftime('%Y%m%d') + '.pdf'
    return _make_pdf(doc, fn)


@reportes_bp.route("/reporte/citas")
@login_required
def reporte_citas():
    week = datetime.now() + timedelta(days=7)
    citas = Appointment.query.filter(Appointment.fecha >= datetime.now(), Appointment.fecha <= week).order_by(Appointment.fecha).all()
    rows = ''
    for c in citas:
        rows += '<tr><td>' + c.fecha.strftime('%d/%m/%Y %H:%M') + '</td><td>' + c.patient.nombre + ' ' + str(c.patient.apellidos or '') + '</td><td>' + str(c.tipo or '') + '</td><td>' + str(c.lugar or '') + '</td></tr>'
    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Helvetica,sans-serif;padding:1cm}h1{color:#1a1a2e}table{width:100%;border-collapse:collapse;font-size:9pt}th,td{border:1px solid #ccc;padding:0.2cm;text-align:left}th{background:#f0f0f0}</style></head><body>'
    doc += '<h1>Citas Proximas (7d)</h1><p>Total: ' + str(len(citas)) + '</p><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Lugar</th></tr></thead><tbody>' + rows + '</tbody></table></body></html>'
    fn = 'citas_' + datetime.now().strftime('%Y%m%d') + '.pdf'
    return _make_pdf(doc, fn)


@reportes_bp.route("/reporte/farmacia")
@login_required
def reporte_farmacia():
    prods = [p for p in PharmacyProduct.query.all() if p.stock <= p.stock_minimo]
    rows = ''
    for p in prods:
        rows += '<tr><td>' + str(p.codigo or '') + '</td><td>' + str(p.nombre) + '</td><td>' + str(p.stock) + '</td><td>' + str(p.stock_minimo) + '</td></tr>'
    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Helvetica,sans-serif;padding:1cm}h1{color:#1a1a2e}table{width:100%;border-collapse:collapse;font-size:9pt}th,td{border:1px solid #ccc;padding:0.2cm;text-align:left}th{background:#f0f0f0}</style></head><body>'
    doc += '<h1>Stock Bajo</h1><p>' + str(len(prods)) + ' productos</p><table><thead><tr><th>Codigo</th><th>Producto</th><th>Stock</th><th>Min</th></tr></thead><tbody>' + rows + '</tbody></table></body></html>'
    fn = 'stock_' + datetime.now().strftime('%Y%m%d') + '.pdf'
    return _make_pdf(doc, fn)
