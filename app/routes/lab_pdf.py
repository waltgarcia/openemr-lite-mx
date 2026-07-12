"""Lab PDF scanner routes - upload PDFs and auto-extract lab values"""
import os, re
from datetime import datetime
from pathlib import Path
from flask import Blueprint, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, LabOrder, LabResult, LabPDF
from app.utils import render_content

lab_pdf_bp = Blueprint('lab_pdf', __name__, url_prefix='')


@lab_pdf_bp.route("/paciente/<int:id>/lab-pdf", methods=["GET", "POST"])
@login_required
def lab_pdf_upload(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        file = request.files.get('pdf_file')
        if not file or not file.filename.lower().endswith('.pdf'):
            flash('Sube un archivo PDF valido', 'error')
            return redirect(request.path)
        # Validar MIME type
        import mimetypes
        file.seek(0)
        magic_bytes = file.read(5)
        file.seek(0)
        if not magic_bytes.startswith(b'%PDF-'):
            flash('El archivo no es un PDF valido', 'error')
            return redirect(request.path)

        PDF_DIR = Path(current_app.config.get('PDF_DIR', str(Path.home() / 'Documents/my_vault/Pacientes/pdf')))
        fn = 'lab_' + str(id) + '_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.pdf'
        pdf_dir = PDF_DIR / 'lab_pdfs'
        pdf_dir.mkdir(exist_ok=True)
        pdf_path = pdf_dir / fn
        file.save(str(pdf_path))

        texto = ''
        try:
            import fitz
            doc = fitz.open(str(pdf_path))
            for page in doc:
                texto += page.get_text()
            doc.close()
        except Exception as e:
            texto = '[Error al extraer texto: ' + str(e) + ']'

        lpdf = LabPDF(patient_id=id, filename=file.filename, pdf_path=str(pdf_path),
                      texto_extraido=texto, procesado=bool(texto.strip()), notas=request.form.get('notas', ''))
        db.session.add(lpdf)

        if texto.strip():
            lab_parsed = _parse_lab_text(texto)
            for test_name, result, unidad, ref in lab_parsed:
                lo = LabOrder(patient_id=id, doctor=current_user.nombre, notas='Auto-extraido de PDF: ' + file.filename)
                db.session.add(lo)
                db.session.flush()
                lr = LabResult(order_id=lo.id, test_name=test_name, resultado=str(result),
                               unidad=unidad or '', valor_ref=ref or '')
                db.session.add(lr)

        db.session.commit()
        flash('PDF procesado y resultados extraidos', 'success')
        return redirect('/paciente/' + str(id))

    pdfs = LabPDF.query.filter_by(patient_id=id).order_by(LabPDF.fecha.desc()).all()
    rows = ''
    for lpdf in pdfs:
        rows += '<tr><td>' + lpdf.fecha.strftime('%d/%m/%Y %H:%M') + '</td><td>' + str(lpdf.filename) + '</td>'
        rows += '<td>' + ('Si' if lpdf.procesado else 'No') + '</td>'
        rows += '<td><a href="' + url_for('lab_pdf.lab_pdf_ver', lpdf_id=lpdf.id) + '" class="btn btn-sm btn-outline">Texto</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="4" class="empty">Sin PDFs subidos</td></tr>'

    html = '<div class="header-bar"><h1>Escanear Resultados PDF</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<div class="card"><form method="POST" enctype="multipart/form-data">'
    html += '<label>Selecciona el PDF con resultados de laboratorio</label>'
    html += '<input type="file" name="pdf_file" accept=".pdf" required>'
    html += '<label>Notas (opcional)</label><textarea name="notas" rows="2"></textarea>'
    html += '<button class="btn btn-primary">📤 Subir y Extraer</button>'
    html += '<a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></form></div>'
    html += '<div class="card"><h2>PDFs subidos</h2><table><thead><tr><th>Fecha</th><th>Archivo</th><th>Procesado</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html, 'Lab PDF')


@lab_pdf_bp.route("/lab-pdf/<int:lpdf_id>")
@login_required
def lab_pdf_ver(lpdf_id):
    lpdf = LabPDF.query.get_or_404(lpdf_id)
    p = lpdf.patient
    html = '<div class="header-bar"><h1>Texto extraido:</h1><div class="sub">' + str(lpdf.filename) + '</div></div>'
    html += '<div class="card"><pre style="white-space:pre-wrap;font-size:0.8rem;max-height:500px;overflow-y:auto">' + str(lpdf.texto_extraido or 'Sin texto extraido') + '</pre></div>'
    html += '<a href="/paciente/' + str(p.id) + '/lab-pdf" class="btn btn-outline">← Volver</a>'
    return render_content(html, 'Texto PDF')


def _parse_lab_text(texto):
    """Parse common Mexican lab result formats from text"""
    results = []
    patterns = [
        (r'(Glucosa|Glucose)[:\s]*([\d.]+)\s*(mg/dL)?', 'Glucosa'),
        (r'Hemoglobina[^0-9]*?glucosilada[^0-9]*?HbA1c[:\s]*([\d.]+)\s*(%)?', 'HbA1c'),
        (r'(HbA1c|A1c)[:\s]*([\d.]+)\s*(%)?', 'HbA1c'),
        (r'Creatinina[:\s]*([\d.]+)\s*(mg/dL)?', 'Creatinina'),
        (r'Urea[:\s]*([\d.]+)\s*(mg/dL)?', 'Urea'),
        (r'Colesterol[^0-9]*?total[:\s]*([\d]+)\s*(mg/dL)?', 'Colesterol Total'),
        (r'Colesterol[^0-9]*?HDL[:\s]*([\d]+)\s*(mg/dL)?', 'HDL'),
        (r'Colesterol[^0-9]*?LDL[:\s]*([\d]+)\s*(mg/dL)?', 'LDL'),
        (r'Triglic[eé]ridos[:\s]*([\d]+)\s*(mg/dL)?', 'Trigliceridos'),
        (r'Ácido[^0-9]*?[Uu]rico[:\s]*([\d.]+)\s*(mg/dL)?', 'Acido Urico'),
        (r'Proteína[^0-9]*?C[^0-9]*?Reactiva[^0-9]*?PCR[:\s]*([\d.]+)\s*(mg/L)?', 'PCR'),
        (r'VSG[:\s]*([\d]+)\s*(mm/h)?', 'VSG'),
        (r'(Leucocitos|WBC)[:\s]*([\d.]+)\s*(x10[³3]/µL)?', 'Leucocitos'),
        (r'Hemoglobina[:\s]*([\d.]+)\s*(g/dL)?', 'Hemoglobina'),
        (r'Hematocrito[:\s]*([\d.]+)\s*(%)?', 'Hematocrito'),
        (r'Plaquetas[:\s]*([\d,]+)\s*(x10[³3]/µL)?', 'Plaquetas'),
        (r'(TGP|ALT)[:\s]*([\d.]+)\s*(U/L)?', 'TGP/ALT'),
        (r'(TGO|AST)[:\s]*([\d.]+)\s*(U/L)?', 'TGO/AST'),
        (r'(GGT|Gamma GT)[:\s]*([\d.]+)\s*(U/L)?', 'GGT'),
        (r'(Bilirrubina[^0-9]*?total|Bt)[:\s]*([\d.]+)\s*(mg/dL)?', 'Bilirrubina Total'),
        (r'Hierro[:\s]*([\d.]+)\s*(µg/dL)?', 'Hierro'),
        (r'Ferritina[:\s]*([\d.]+)\s*(ng/mL)?', 'Ferritina'),
        (r'Vitamina[^0-9]*?B12[:\s]*([\d.]+)\s*(pg/mL)?', 'Vitamina B12'),
        (r'Vitamina[^0-9]*?D[:\s]*([\d.]+)\s*(ng/mL)?', 'Vitamina D'),
        (r'TSH[:\s]*([\d.]+)\s*(µUI/mL)?', 'TSH'),
        (r'T4[^0-9]*?libre[:\s]*([\d.]+)\s*(ng/dL)?', 'T4 Libre'),
        (r'Insulina[:\s]*([\d.]+)\s*(µUI/mL)?', 'Insulina'),
    ]
    for pat, name in patterns:
        m = re.search(pat, texto, re.IGNORECASE)
        if m:
            groups = m.groups()
            val = None
            unit = None
            for g in groups:
                if g and re.match(r'^[\d.]+$', g.replace(',', '')):
                    val = g
                elif g and re.match(r'^[\w/µ%]+$', g):
                    unit = g
            if val:
                results.append((name, val, unit or '', ''))
    return results
