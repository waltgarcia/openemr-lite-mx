"""Prescriptions routes - Digital prescriptions with QR, PDF, WhatsApp"""
import os, re, base64, io, qrcode
from datetime import datetime, date, timedelta
from pathlib import Path
from urllib.parse import quote
from flask import Blueprint, request, redirect, url_for, flash, send_file, current_app
from flask_login import login_required, current_user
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
        rows += '<td><a href="' + url_for('prescriptions.receta_pdf', id=r.id) + '" class="btn btn-pdf btn-sm" title="PDF con QR"></a>'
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
        # Folio secuencial desde 0
        ultimo = Prescription.query.order_by(Prescription.id.desc()).first()
        if ultimo and ultimo.folio and ultimo.folio.isdigit():
            folio = str(int(ultimo.folio) + 1)
        else:
            folio = '0'
        r = Prescription(patient_id=request.form['patient_id'], doctor_id=current_user.id,
                         folio=folio, notas=request.form.get('notas'),
                         recomendaciones_no_farmacologicas=request.form.get('recomendaciones_no_farmacologicas'))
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
    html += '<div class="card" style="background:#e8f5e9;margin-bottom:1rem"><h2>Buscar medicamento</h2><p style="font-size:0.8rem;color:#555">Selecciona de la lista o escribe manualmente</p></div>'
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
    html += '<div class="card" style="background:#fff8e1;margin:1rem 0;padding:1rem;border:1px solid #ffe082"><h2>Medidas No Farmacológicas</h2>'
    html += '<p style="font-size:0.8rem;color:#666">Recomendaciones para el paciente (dieta, ejercicio, cuidados, etc.)</p>'
    html += '<div style="margin-bottom:0.5rem"><button type="button" class="btn btn-sm" style="background:#1565c0;color:white" onclick="sugerirRecomendaciones()">Sugerir recomendaciones</button>'
    html += ' <span id="sugiriendo" style="font-size:0.8rem;color:#888;display:none">Generando...</span></div>'
    html += '<textarea name="recomendaciones_no_farmacologicas" id="recomendaciones" rows="4" style="width:100%" placeholder="Ej: Dieta baja en sodio, actividad física 30 min/día, control de glucosa capilar..."></textarea></div>'
    html += '<script>function sugerirRecomendaciones(){var p=document.querySelector("[name=patient_id]").value;if(!p){alert("Selecciona un paciente primero");return}document.getElementById("sugiriendo").style.display="inline";fetch("/sugerir-recomendaciones/"+p).then(r=>r.json()).then(d=>{if(d.recomendaciones){document.getElementById("recomendaciones").value=d.recomendaciones}}).finally(()=>{document.getElementById("sugiriendo").style.display="none"})}</script>'
    html += '<div class="flex"><button class="btn btn-primary">Generar Receta con QR</button><a href="' + url_for('prescriptions.recetas') + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)


@prescriptions_bp.route("/sugerir-recomendaciones/<int:patient_id>")
@login_required
def sugerir_recomendaciones(patient_id):
    from app.models import Patient
    p = Patient.query.get_or_404(patient_id)
    dx = (p.diagnosticos or '').lower()
    recs = []
    if 'diabetes' in dx or 'e11' in dx or 'e10' in dx or 'dm2' in dx or 'dm' in dx:
        recs.append('Control de glucosa capilar según indicación médica')
        recs.append('Dieta para diabetes: fraccionada, baja en carbohidratos simples')
        recs.append('Actividad física moderada 30-45 min al día, 5 días por semana')
        recs.append('Hidratación adecuada (1.5-2 L de agua al día, salvo contraindicación)')
        recs.append('Cuidado e inspección diaria de pies')
    if 'hipertensión' in dx or 'hta' in dx or 'i10' in dx or 'presión' in dx:
        recs.append('Dieta baja en sodio (menos de 2g de sodio/día)')
        recs.append('Monitoreo de presión arterial en domicilio')
        recs.append('Reducción del consumo de alcohol y tabaco')
        recs.append('Control de peso corporal')
    if 'herida' in dx or 'ulcera' in dx or 'l89' in dx or 'l97' in dx or 'lesión' in dx:
        recs.append('Curación cada 24-48 horas con material estéril')
        recs.append('Descarga de la zona afectada (evitar presión directa)')
        recs.append('Vigilar signos de infección: enrojecimiento, calor local, exudado purulento')
        recs.append('Nutrición adecuada: alto consumo de proteínas y vitamina C')
        recs.append('Mantener la herida limpia y seca entre curaciones')
    if 'obesidad' in dx or 'e66' in dx or 'sobrepeso' in dx:
        recs.append('Plan de alimentación hipocalórica supervisado por nutrición')
        recs.append('Actividad física aeróbica 150 min/semana')
        recs.append('Evaluación de comorbilidades asociadas')
    if 'dislipidemia' in dx or 'e78' in dx or 'colesterol' in dx or 'triglicéridos' in dx:
        recs.append('Dieta baja en grasas saturadas y azúcares refinados')
        recs.append('Aumentar consumo de fibra soluble (avena, legumbres, frutas)')
        recs.append('Ejercicio aeróbico regular')
    if not recs:
        recs.append('Dieta equilibrada y variada')
        recs.append('Actividad física regular (30 min al día)')
        recs.append('Hidratación adecuada')
        recs.append('Evitar automedicación')
    return {'recomendaciones': '\n'.join(f'• {r}' for r in recs)}


@prescriptions_bp.route("/receta/<int:id>/pdf")
@login_required
def receta_pdf(id):
    r = Prescription.query.get_or_404(id)
    p = r.patient
    medico = r.doctor_rel.nombre if r.doctor_rel else 'Dr.'
    cedula = r.doctor_rel.cedula if r.doctor_rel else ''

    base_url = request.host_url.rstrip('/')
    # QR apunta directo al PDF
    pdf_url = base_url + '/receta/' + str(id) + '/pdf'
    qr = qrcode.make(pdf_url)
    buf = io.BytesIO()
    qr.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode()

    # Logo de la universidad
    logo_b64 = ''
    logo_path = Path(__file__).resolve().parent.parent.parent / 'static' / 'img' / 'logo.png'
    if logo_path.exists():
        with open(logo_path, 'rb') as f:
            logo_b64 = base64.b64encode(f.read()).decode()

    items = ''
    for i in r.items:
        items += '<tr><td style="border:1px solid #999;padding:0.08cm;font-size:7pt;vertical-align:top;font-weight:bold;font-family:Helvetica,Arial,sans-serif">' + str(i.medicamento) + '</td>'
        items += '<td style="border:1px solid #999;padding:0.08cm;font-size:7pt;vertical-align:top;text-align:center;font-family:Helvetica,Arial,sans-serif">' + str(i.dosis or '') + '</td>'
        items += '<td style="border:1px solid #999;padding:0.08cm;font-size:7pt;vertical-align:top;text-align:center;font-family:Helvetica,Arial,sans-serif">' + str(i.frecuencia or '') + '</td>'
        items += '<td style="border:1px solid #999;padding:0.08cm;font-size:7pt;vertical-align:top;text-align:center;font-family:Helvetica,Arial,sans-serif">' + str(i.via or '') + '</td>'
        items += '<td style="border:1px solid #999;padding:0.08cm;font-size:7pt;vertical-align:top;text-align:center;font-family:Helvetica,Arial,sans-serif">' + str(i.duracion or '') + '</td>'
        items += '<td style="border:1px solid #999;padding:0.08cm;font-size:7pt;vertical-align:top;font-family:Helvetica,Arial,sans-serif;font-weight:normal">' + str(i.indicaciones or '') + '</td></tr>'

    def _half(rotulo='ORIGINAL'):
        """HTML de media receta en horizontal (apaisado, 8.5x5.5in)"""
        h = '<div style="width:100%;height:5.2in;overflow:hidden;position:relative;font-family:Helvetica,Arial,sans-serif;border-bottom:1px dashed #bbb;padding:0.2in 0.25in 1.1in 0.25in;box-sizing:border-box">'
        h += '<div style="position:absolute;top:0.04in;left:0.25in;font-size:6pt;color:#999;letter-spacing:1px">' + rotulo + '</div>'
        if logo_b64:
            h += '<div style="position:absolute;top:0.04in;right:0.25in"><img src="data:image/png;base64,' + logo_b64 + '" style="height:0.85in"></div>'

        # Titulo centrado
        h += '<div style="text-align:center;margin-bottom:0.08in">'
        h += '<div style="font-size:11pt;font-weight:bold;color:#1a1a2e;letter-spacing:2px">RECETA MÉDICA</div>'
        h += '<div style="font-size:6pt;color:#888">Electrónica — NOM-004-SSA3-2012</div></div>'

        # Info medico-paciente: dos columnas
        h += '<table style="width:100%;font-size:7pt;border-collapse:collapse;margin-bottom:0.08in">'
        h += '<tr><td style="width:12%;font-weight:bold;color:#555;padding:0.02in 0.05in 0.02in 0">Médico:</td>'
        h += '<td style="width:38%;padding:0.02in 0.05in">' + medico + ' — Médico Cirujano y Partero | Céd. ' + cedula + '</td>'
        h += '<td style="width:12%;font-weight:bold;color:#555;padding:0.02in 0.05in">Folio:</td>'
        h += '<td style="width:38%;padding:0.02in 0.05in;font-weight:bold">' + str(r.folio) + '</td></tr>'
        h += '<tr><td style="font-weight:bold;color:#555;padding:0.02in 0.05in 0.02in 0">Institución:</td>'
        h += '<td style="padding:0.02in 0.05in" colspan="3">Facultad de Medicina. Universidad Autónoma de Nuevo León.</td></tr>'
        h += '<tr><td style="font-weight:bold;color:#555;padding:0.02in 0.05in 0.02in 0">Paciente:</td>'
        h += '<td style="padding:0.02in 0.05in">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</td>'
        fec = r.created_at.strftime('%d/%m/%Y') if r.created_at else ''
        h += '<td style="font-weight:bold;color:#555;padding:0.02in 0.05in">Fecha:</td>'
        h += '<td style="padding:0.02in 0.05in">' + fec + '</td></tr>'
        h += '<tr><td style="font-weight:bold;color:#555;padding:0.02in 0.05in 0.02in 0">Nacimiento:</td>'
        nac = p.fecha_nacimiento.strftime('%d/%m/%Y') if p.fecha_nacimiento else '—'
        h += '<td style="padding:0.02in 0.05in">' + nac + ' (' + str(p.edad) + ' años)</td>'
        h += '<td style="font-weight:bold;color:#555;padding:0.02in 0.05in">Valida:</td>'
        h += '<td style="padding:0.02in 0.05in">' + str(r.valida_hasta.strftime('%d/%m/%Y') if r.valida_hasta else 'Indefinido') + '</td></tr>'
        h += '</table>'

        # Tabla de medicamentos
        if items:
            h += '<table style="width:100%;border-collapse:collapse;font-size:7pt;margin-bottom:0.08in">'
            h += '<thead><tr style="background:#1a1a2e;color:white">'
            h += '<th style="padding:0.06in 0.08in;text-align:left;font-size:6.5pt">Medicamento</th>'
            h += '<th style="padding:0.06in 0.08in;text-align:center;font-size:6.5pt;width:10%">Dosis</th>'
            h += '<th style="padding:0.06in 0.08in;text-align:center;font-size:6.5pt;width:10%">Frec.</th>'
            h += '<th style="padding:0.06in 0.08in;text-align:center;font-size:6.5pt;width:8%">Vía</th>'
            h += '<th style="padding:0.06in 0.08in;text-align:center;font-size:6.5pt;width:10%">Dur.</th>'
            h += '<th style="padding:0.06in 0.08in;text-align:left;font-size:6.5pt">Indicaciones</th>'
            h += '</tr></thead><tbody>' + items + '</tbody></table>'

        if r.notas:
            h += '<div style="font-size:6.5pt;padding:0.04in 0.08in;background:#f5f5f5;border-radius:3px;margin-bottom:0.06in"><strong>Notas:</strong> ' + str(r.notas) + '</div>'
        if r.recomendaciones_no_farmacologicas:
            h += '<div style="font-size:6.5pt;padding:0.04in 0.08in;background:#e8f5e9;border-radius:3px;margin-bottom:0.06in;border:1px solid #a5d6a7">'
            h += '<div style="font-weight:bold;color:#2e7d32;margin-bottom:0.02in">Medidas No Farmacológicas</div>'
            h += r.recomendaciones_no_farmacologicas.replace('\n', '<br>')
            h += '</div>'

        # Footer fijo al fondo: firma + QR + contacto
        tel_med = str(r.doctor_rel.telefono or '')
        dir_med = str(r.doctor_rel.direccion_consultorio or '')
        email_med = str(r.doctor_rel.email or '')
        h += '<div style="position:absolute;bottom:0;left:0.25in;right:0.25in;font-family:Helvetica,Arial,sans-serif">'
        # Firma + QR
        h += '<div style="display:flex;align-items:flex-end;justify-content:space-between;padding:0.03in 0 0.02in 0">'
        h += '<div style="font-size:7pt"><div style="border-top:1px solid #333;width:2in;padding-top:0.04in">Firma del médico</div>'
        h += '<div style="font-size:5.5pt;color:#888;margin-top:0.02in">' + medico + ' — Médico Cirujano y Partero | Céd. ' + cedula + ' | Folio: ' + str(r.folio) + '</div></div>'
        h += '<div style="text-align:center"><img src="data:image/png;base64,' + qr_b64 + '" style="width:0.6in;height:0.6in"></div></div>'
        # Contacto
        h += '<div style="border-top:1px dotted #bbb;padding:0.02in 0;font-size:5.5pt;color:#666;text-align:center">'
        contact_parts = []
        if dir_med:
            contact_parts.append(dir_med)
        if tel_med:
            contact_parts.append('Tel. ' + tel_med)
        if email_med:
            contact_parts.append(email_med)
        h += ' | '.join(contact_parts)
        h += '</div></div>'
        h += '</div>'
        return h

    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
    doc += '@page{size:letter;margin:0.15in}'
    doc += 'body{margin:0;padding:0;font-family:Helvetica,Arial,sans-serif}'
    doc += '.guia{text-align:center;font-size:5pt;color:#aaa;padding:0.02in 0;letter-spacing:3px}'
    doc += '</style></head><body>'
    doc += _half('ORIGINAL')
    doc += '<div class="guia">- - - - - - - - - - - - - - - - - - CORTE AQUÍ - - - - - - - - - - - - - - - - - -</div>'
    doc += _half('COPIA')
    doc += '</body></html>'

    fn = 'receta_' + str(r.folio).replace('/', '-') + '.pdf'
    PDF_DIR = Path(current_app.config.get('PDF_DIR', str(Path.home() / 'Documents/my_vault/Pacientes/pdf')))
    pdf_path = PDF_DIR / fn
    os.makedirs(PDF_DIR, exist_ok=True)
    from weasyprint import HTML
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
    doc += '<div class="footer" style="position:fixed;bottom:0;text-align:center;font-size:7pt;color:#999">Integral Health - ' + datetime.now().strftime('%d/%m/%Y %H:%M') + '</div>'
    doc += '</body></html>'

    fn = 'paciente_' + str(p.id) + '_' + datetime.now().strftime('%Y%m%d') + '.pdf'
    PDF_DIR = Path(current_app.config.get('PDF_DIR', str(Path.home() / 'Documents/my_vault/Pacientes/pdf')))
    pdf_path = PDF_DIR / fn
    os.makedirs(PDF_DIR, exist_ok=True)
    from weasyprint import HTML
    HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)
