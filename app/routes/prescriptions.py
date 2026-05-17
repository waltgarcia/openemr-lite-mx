"""Prescriptions routes - Digital prescriptions with QR, PDF, WhatsApp"""
import os, re, base64, io, qrcode
from datetime import datetime, date, timedelta
from pathlib import Path
from urllib.parse import quote
from flask import Blueprint, request, redirect, url_for, flash, send_file, current_app
from flask_login import login_required, current_user
from weasyprint import HTML
from app.extensions import db
from app.models import Patient, Prescription, PrescriptionItem, PharmacyProduct
from app.utils import render_content

prescriptions_bp = Blueprint('prescriptions', __name__, url_prefix='')


@prescriptions_bp.route("/recetas")
@login_required
def recetas():
    rx = Prescription.query.order_by(Prescription.created_at.desc()).all()
    rows = ''
    for r in rx:
        vigente = '<span class="badge badge-active">Vigente</span>' if (not r.valida_hasta or r.valida_hasta >= date.today()) else '<span class="badge badge-inactive">Vencida</span>'
        rows += '<tr><td>' + str(r.folio) + '</td><td>' + r.created_at.strftime('%d/%m/%Y') + '</td>'
        rows += '<td><a href="/paciente/' + str(r.patient.id) + '">' + r.patient.nombre + ' ' + str(r.patient.apellidos or '') + '</a></td>'
        rows += '<td>' + str(len(r.items)) + ' items</td><td>' + vigente + '</td>'
        rows += '<td><a href="' + url_for('prescriptions.receta_pdf', id=r.id) + '" class="btn btn-pdf btn-sm" title="PDF con QR">📄</a>'
        rows += '<a href="' + url_for('prescriptions.receta_whatsapp', id=r.id) + '" class="btn btn-success btn-sm" title="Enviar por WhatsApp">📱</a>'
        rows += '<a href="/validar/' + str(r.folio or r.id) + '" class="btn btn-info btn-sm" target="_blank" title="Validar receta">✓</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="7" class="empty">Sin recetas</td></tr>'
    html = '<div class="header-bar"><h1>Recetas Digitales</h1><div class="sub">Con QR de validacion</div><a href="' + url_for('prescriptions.nueva_receta') + '" class="btn btn-primary">+ Nueva</a></div>'
    html += '<div class="card"><table><thead><tr><th>Folio</th><th>Fecha</th><th>Paciente</th><th>Items</th><th>Vigencia</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    html += '<div class="card" style="background:#f5f5f5"><h2>🔍 Validar receta</h2>'
    html += '<form class="flex" onsubmit="window.location.href=\'/validar/\'+document.getElementById(\'fv\').value;return false">'
    html += '<input id="fv" type="text" placeholder="Folio de la receta" style="width:250px;margin:0">'
    html += '<button type="submit" class="btn btn-primary btn-sm">Validar</button></form></div>'
    return render_content(html)


@prescriptions_bp.route("/nueva-receta", methods=["GET", "POST"])
@login_required
def nueva_receta():
    opts = ''.join('<option value="' + str(p.id) + '">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</option>'
                   for p in Patient.query.order_by(Patient.nombre).all())
    if request.method == "POST":
        folio = 'RX-' + datetime.now().strftime('%Y%m%d-%H%M%S')
        r = Prescription(patient_id=request.form['patient_id'], doctor_id=current_user.id,
                         folio=folio, notas=request.form.get('notas'))
        if request.form.get('valida_hasta'):
            r.valida_hasta = datetime.strptime(request.form['valida_hasta'], '%Y-%m-%d')
        db.session.add(r)
        db.session.flush()
        for i in range(8):
            med = request.form.get('med_' + str(i))
            if med:
                pi = PrescriptionItem(prescription_id=r.id, medicamento=med,
                                      dosis=request.form.get('dosis_' + str(i), ''),
                                      frecuencia=request.form.get('frec_' + str(i), ''),
                                      via=request.form.get('via_' + str(i), ''),
                                      duracion=request.form.get('dur_' + str(i), ''),
                                      indicaciones=request.form.get('ind_' + str(i), ''))
                db.session.add(pi)
        db.session.commit()
        flash('Receta creada', 'success')
        return redirect(url_for('prescriptions.recetas'))

    med_catalog = []
    for prod in PharmacyProduct.query.order_by(PharmacyProduct.nombre).all():
        if prod.nombre and prod.concentracion:
            med_catalog.append(prod.nombre + ' ' + prod.concentracion)
    med_catalog += ['Amoxicilina 500mg', 'Paracetamol 500mg', 'Ibuprofeno 600mg', 'Metformina 850mg',
                    'Losartan 50mg', 'Enoxaparina 40mg', 'Omeprazol 20mg', 'Dexametasona 8mg',
                    'Ceftriaxona 1g', 'Clindamicina 300mg', 'Tramadol 50mg', 'Diclofenaco 75mg',
                    'Naproxeno 550mg', 'Lidocaina 2%', 'Mupirocina 2%', 'Colagenasa 250U/g',
                    'Alginato de Calcio', 'Apósito de Plata', 'Apósito Hidrocelular',
                    'Clorhexidina 2%', 'Solución Salina 0.9%', 'Venda Elástica Cohesiva']
    med_opts = ''.join('<option value="' + m + '">' + m + '</option>' for m in sorted(set(med_catalog)))
    tom = (date.today() + timedelta(days=30)).isoformat()

    html = '<div class="header-bar"><h1>Nueva Receta Electrónica</h1><div class="sub">Con QR de validacion</div></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>' + opts + '</select></div>'
    html += '<div><label>Valida hasta</label><input type="date" name="valida_hasta" value="' + tom + '"></div></div>'
    html += '<div class="card" style="background:#e8f5e9;margin-bottom:1rem"><h2>📋 Buscar medicamento</h2><p style="font-size:0.8rem;color:#555">Selecciona de la lista o escribe manualmente</p></div>'
    for i in range(8):
        html += '<div class="grid-2" style="border:1px solid #e0e0e0;border-radius:8px;padding:1rem;margin-bottom:0.5rem;background:#fafafa">'
        html += '<div><label>Medicamento ' + str(i + 1) + '</label>'
        html += '<input name="med_' + str(i) + '" list="med-list" placeholder="Escribe o selecciona..." style="width:100%"></div>'
        html += '<div><label>Dosis</label><input name="dosis_' + str(i) + '" placeholder="Ej: 500mg"></div>'
        html += '<div><label>Frecuencia</label><select name="frec_' + str(i) + '"><option value="">--</option><option>C/8h</option><option>C/12h</option><option>C/24h</option><option>C/6h</option><option>C/4h</option><option>PRN</option><option>Diario</option><option>Semanal</option></select></div>'
        html += '<div><label>Via</label><select name="via_' + str(i) + '"><option>Oral</option><option>Topica</option><option>IV</option><option>IM</option><option>SC</option><option>Inhalada</option><option>Sublingual</option><option>Rectal</option></select></div>'
        html += '<div><label>Duracion</label><input name="dur_' + str(i) + '" placeholder="Ej: 7 dias"></div>'
        html += '<div><label>Indicaciones</label><input name="ind_' + str(i) + '" placeholder="Ej: Despues de alimentos"></div></div>'
    html += '<datalist id="med-list">' + med_opts + '</datalist>'
    html += '<div><label>Notas adicionales</label><textarea name="notas" rows="2"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">💊 Generar Receta con QR</button><a href="' + url_for('prescriptions.recetas') + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)


@prescriptions_bp.route("/receta/<int:id>/pdf")
@login_required
def receta_pdf(id):
    r = Prescription.query.get_or_404(id)
    p = r.patient
    medico = r.doctor_rel.nombre if r.doctor_rel else 'Dr.'
    cedula = r.doctor_rel.cedula if r.doctor_rel else ''

    base_url = request.host_url.rstrip('/')
    val_url = base_url + '/validar/' + str(r.folio or r.id)
    qr = qrcode.make(val_url)
    buf = io.BytesIO()
    qr.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode()

    items = ''
    for i in r.items:
        items += '<tr><td style="border:1px solid #ccc;padding:0.15cm">' + str(i.medicamento) + '</td>'
        items += '<td style="border:1px solid #ccc;padding:0.15cm">' + str(i.dosis or '') + '</td>'
        items += '<td style="border:1px solid #ccc;padding:0.15cm">' + str(i.frecuencia or '') + '</td>'
        items += '<td style="border:1px solid #ccc;padding:0.15cm">' + str(i.via or '') + '</td>'
        items += '<td style="border:1px solid #ccc;padding:0.15cm">' + str(i.duracion or '') + '</td>'
        items += '<td style="border:1px solid #ccc;padding:0.15cm">' + str(i.indicaciones or '') + '</td></tr>'

    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
    doc += 'body{font-family:Helvetica,Arial,sans-serif;padding:1.2cm;color:#222;font-size:10pt}'
    doc += '.header{text-align:center;border-bottom:2px solid #1a1a2e;padding-bottom:0.3cm;margin-bottom:0.5cm}'
    doc += '.header h1{font-size:16pt;color:#1a1a2e;margin:0;letter-spacing:2px}'
    doc += '.folio{font-size:8pt;color:#666;text-align:right}'
    doc += '.info-table{width:100%;margin-bottom:0.3cm}.info-table td{padding:0.08cm 0.2cm;font-size:8.5pt}'
    doc += '.label{color:#888;font-weight:bold}'
    doc += 'table.meds{width:100%;border-collapse:collapse;font-size:8pt;margin-top:0.3cm}'
    doc += 'table.meds th{background:#1a1a2e;color:white;padding:0.15cm;text-align:left;font-size:7pt}'
    doc += 'table.meds td{padding:0.15cm;border-bottom:1px solid #ddd}'
    doc += '.qr-section{text-align:center;margin-top:0.5cm;page-break-inside:avoid}'
    doc += '.qr-section img{width:120px;height:120px}.qr-section p{font-size:7pt;color:#888;margin:0.1cm 0}'
    doc += '.firma{margin-top:1cm;border-top:1px solid #333;padding-top:0.3cm;font-size:8pt}'
    doc += '.footer{position:fixed;bottom:0;left:0;right:0;text-align:center;font-size:6pt;color:#aaa;padding:0.2cm}'
    doc += '@page{margin:1.2cm}'
    doc += '</style></head><body>'
    doc += '<div class="folio">Folio: <strong>' + str(r.folio) + '</strong></div>'
    doc += '<div class="header"><h1>RECETA MÉDICA</h1><div class="sub" style="font-size:7pt;color:#888;margin-top:0.1cm">Electrónica - NOM-004</div></div>'
    doc += '<table class="info-table"><tr><td class="label">Paciente:</td><td>' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</td><td class="label">Edad:</td><td>' + str(p.edad) + '</td></tr>'
    doc += '<tr><td class="label">Medico:</td><td>' + medico + '</td><td class="label">Cedula:</td><td>' + cedula + '</td></tr>'
    doc += '<tr><td class="label">Fecha:</td><td>' + r.created_at.strftime('%d/%m/%Y') + '</td><td class="label">Valida hasta:</td><td>' + str(r.valida_hasta or 'Indefinido') + '</td></tr></table>'
    doc += '<table class="meds"><thead><tr><th>Medicamento</th><th>Dosis</th><th>Frecuencia</th><th>Via</th><th>Duracion</th><th>Indicaciones</th></tr></thead><tbody>' + items + '</tbody></table>'
    if r.notas:
        doc += '<div class="notas" style="margin-top:0.3cm;padding:0.2cm;background:#f9f9f9;border-radius:4px;font-size:8pt"><strong>Notas:</strong> ' + str(r.notas) + '</div>'
    doc += '<div class="qr-section"><img src="data:image/png;base64,' + qr_b64 + '" alt="QR"><p>Escanee para validar la receta</p></div>'
    doc += '<div class="firma"><p>Firma del medico: _________________________________</p>'
    doc += '<p class="sello" style="display:inline-block;border:1px solid #999;padding:0.15cm 0.4cm;border-radius:4px;font-size:7pt;color:#555;margin-top:0.2cm">' + medico + ' | Ced. ' + cedula + ' | ' + r.created_at.strftime('%d/%m/%Y %H:%M') + ' | Folio: ' + str(r.folio) + '</p></div>'
    doc += '<div class="footer">Documento generado por OpenEMR Lite - Valide esta receta en: ' + val_url + '</div></body></html>'

    fn = 'receta_' + str(r.folio).replace('/', '-') + '.pdf'
    PDF_DIR = Path(current_app.config.get('PDF_DIR', '/home/kali/Documents/misdocs/Pacientes/pdf'))
    pdf_path = PDF_DIR / fn
    os.makedirs(PDF_DIR, exist_ok=True)
    HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)


@prescriptions_bp.route("/receta/<int:id>/whatsapp")
@login_required
def receta_whatsapp(id):
    r = Prescription.query.get_or_404(id)
    p = r.patient
    tel = p.telefono or ''
    if tel:
        tel = re.sub(r'[^0-9]', '', tel)
        if tel and len(tel) >= 10:
            pdf_url = request.host_url.rstrip('/') + '/receta/' + str(r.id) + '/pdf'
            msg = 'Hola ' + str(p.nombre) + ', tu receta folio ' + str(r.folio) + ' esta lista. Descargala aqui: ' + pdf_url
            wa_url = 'https://wa.me/52' + tel + '?text=' + quote(msg)
            return redirect(wa_url)
    flash('Paciente sin telefono registrado', 'error')
    return redirect(url_for('prescriptions.recetas'))


@prescriptions_bp.route("/paciente/<int:id>/pdf")
@login_required
def paciente_pdf(id):
    """Generate a comprehensive patient PDF report"""
    from app.models import Patient
    p = Patient.query.get_or_404(id)
    notas = ''
    for n in p.clinical_notes:
        notas += '<tr><td style="border:1px solid #ccc;padding:0.15cm">' + n.created_at.strftime('%d/%m/%Y') + '</td>'
        notas += '<td style="border:1px solid #ccc;padding:0.15cm">' + str(n.nota_type or n.tipo or 'consulta') + '</td>'
        notas += '<td style="border:1px solid #ccc;padding:0.15cm">' + str((n.subjetivo or '')[:80]) + '</td></tr>'
    wounds = ''
    for w in p.wounds:
        wounds += '<tr><td style="border:1px solid #ccc;padding:0.15cm">' + str(w.tipo) + '</td>'
        wounds += '<td style="border:1px solid #ccc;padding:0.15cm">' + str(w.localizacion) + '</td>'
        wounds += '<td style="border:1px solid #ccc;padding:0.15cm">' + str(w.tamano or '-') + '</td>'
        wounds += '<td style="border:1px solid #ccc;padding:0.15cm">' + ('Si' if w.infectada else 'No') + '</td></tr>'

    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
    doc += 'body{font-family:Helvetica,sans-serif;padding:1cm;font-size:10pt}'
    doc += 'h1{color:#1a1a2e;border-bottom:2px solid #1a1a2e;padding-bottom:0.3cm}'
    doc += 'h2{color:#333;margin-top:0.5cm}'
    doc += 'table{width:100%;border-collapse:collapse;font-size:8pt;margin-bottom:0.3cm}'
    doc += 'th,td{border:1px solid #ccc;padding:0.15cm;text-align:left}'
    doc += 'th{background:#f0f0f0;font-size:7pt}'
    doc += '.info{padding:0.3cm 0}</style></head><body>'
    doc += '<h1>' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</h1>'
    doc += '<div class="info"><strong>Edad:</strong> ' + str(p.edad) + ' | <strong>Sexo:</strong> ' + str(p.sexo or '-') + ' | <strong>Tel:</strong> ' + str(p.telefono or '-') + '</div>'
    doc += '<div class="info"><strong>Dx:</strong> ' + str(p.diagnosticos or '-') + '</div>'
    doc += '<div class="info"><strong>Alergias:</strong> ' + str(p.alergias or '-') + '</div>'
    if notas:
        doc += '<h2>Notas Clinicas</h2><table><thead><tr><th>Fecha</th><th>Tipo</th><th>Contenido</th></tr></thead><tbody>' + notas + '</tbody></table>'
    if wounds:
        doc += '<h2>Heridas</h2><table><thead><tr><th>Tipo</th><th>Localizacion</th><th>Tamano</th><th>Infectada</th></tr></thead><tbody>' + wounds + '</tbody></table>'
    doc += '<div class="footer" style="position:fixed;bottom:0;text-align:center;font-size:7pt;color:#999">OpenEMR Lite - ' + datetime.now().strftime('%d/%m/%Y %H:%M') + '</div>'
    doc += '</body></html>'

    fn = 'paciente_' + str(p.id) + '_' + datetime.now().strftime('%Y%m%d') + '.pdf'
    PDF_DIR = Path(current_app.config.get('PDF_DIR', '/home/kali/Documents/misdocs/Pacientes/pdf'))
    pdf_path = PDF_DIR / fn
    os.makedirs(PDF_DIR, exist_ok=True)
    HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)
