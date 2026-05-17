"""Pacientes routes"""
from datetime import datetime
from pathlib import Path
import html
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, ClinicalNote, ClinicalHistory
from app.utils import render_content

pacientes_bp = Blueprint('pacientes', __name__, url_prefix='')

OBSIDIAN_VAULT = Path("/home/kali/Documents/misdocs")
PACIENTES_DIR = OBSIDIAN_VAULT / "Pacientes"


@pacientes_bp.route("/pacientes")
@login_required
def pacientes():
    q = request.args.get('q', '')
    if q:
        pats = Patient.query.filter(
            Patient.nombre.contains(q) | Patient.apellidos.contains(q)
        ).order_by(Patient.nombre).all()
    else:
        pats = Patient.query.order_by(Patient.nombre).all()

    rows = ''
    for p in pats:
        wa = sum(1 for w in p.wounds if w.activa)
        rows += '<tr><td><a href="' + url_for('pacientes.ver_paciente', id=p.id) + '">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</a></td>'
        rows += '<td>' + str(p.edad) + '</td><td>' + str(p.sexo or '-') + '</td>'
        rows += '<td>' + (str(p.diagnosticos)[:40] if p.diagnosticos else '-') + '</td>'
        rows += '<td>' + str(wa) + '</td>'
        rows += '<td class="flex"><a href="' + url_for('pacientes.ver_paciente', id=p.id) + '" class="btn btn-primary btn-sm">Ver</a>'
        rows += '<a href="' + url_for('prescriptions.paciente_pdf', id=p.id) + '" class="btn btn-pdf btn-sm">PDF</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty"><a href="' + url_for('pacientes.nuevo_paciente') + '">Crear primer paciente</a></td></tr>'

    from html import escape as h_escape
    html_out = '<div class="header-bar"><h1>Pacientes</h1><div class="flex">'
    html_out += '<form method="GET" class="flex" style="margin:0"><input type="text" name="q" value="' + h_escape(q) + '" placeholder="Buscar..." style="width:200px;margin:0"><button class="btn btn-sm">Buscar</button></form>'
    html_out += '<a href="' + url_for('pacientes.nuevo_paciente') + '" class="btn btn-primary">Nuevo</a></div></div>'
    html_out += '<div class="card"><table><thead><tr><th>Nombre</th><th>Edad</th><th>Sexo</th><th>Diagnostico</th><th>Heridas</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html_out)


@pacientes_bp.route("/nuevo-paciente", methods=["GET", "POST"])
@login_required
def nuevo_paciente():
    if request.method == "POST":
        p = Patient(nombre=request.form['nombre'], apellidos=request.form.get('apellidos', ''))
        if request.form.get('fecha_nacimiento'):
            p.fecha_nacimiento = datetime.strptime(request.form['fecha_nacimiento'], '%Y-%m-%d')
        p.sexo = request.form.get('sexo')
        p.telefono = request.form.get('telefono')
        p.email = request.form.get('email')
        p.direccion = request.form.get('direccion')
        p.alergias = request.form.get('alergias')
        p.diagnosticos = request.form.get('diagnosticos')
        p.antecedentes = request.form.get('antecedentes')
        db.session.add(p)
        db.session.commit()
        try:
            md = '---\nid: ' + str(p.id) + '\nnombre: ' + str(p.nombre) + '\n---\n' + str(p.diagnosticos or '')
            fn = PACIENTES_DIR / (str(p.nombre).lower().replace(' ', '_') + '.md')
            with open(fn, 'w') as f:
                f.write(md)
        except:
            pass
        flash('Paciente creado', 'success')
        return redirect(url_for('pacientes.ver_paciente', id=p.id))

    html = '<div class="header-bar"><h1>Nuevo Paciente</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Nombre *</label><input name="nombre" required></div>'
    html += '<div><label>Apellidos</label><input name="apellidos"></div>'
    html += '<div><label>Fecha Nac</label><input type="date" name="fecha_nacimiento"></div>'
    html += '<div><label>Sexo</label><select name="sexo"><option value="">-</option><option>Masculino</option><option>Femenino</option></select></div>'
    html += '<div><label>Telefono</label><input name="telefono"></div>'
    html += '<div><label>Email</label><input type="email" name="email"></div></div>'
    html += '<div><label>Direccion</label><textarea name="direccion" style="min-height:50px"></textarea></div>'
    html += '<div><label>Diagnosticos</label><textarea name="diagnosticos"></textarea></div>'
    html += '<div><label>Antecedentes</label><textarea name="antecedentes"></textarea></div>'
    html += '<div><label>Alergias</label><textarea name="alergias"></textarea></div>'
    html += '<div class="flex actions"><button class="btn btn-primary">Guardar</button><a href="' + url_for('pacientes.pacientes') + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Nuevo Paciente')


@pacientes_bp.route("/paciente/<int:id>")
@login_required
def ver_paciente(id):
    p = Patient.query.get_or_404(id)
    hc = ClinicalHistory.query.filter_by(patient_id=id).order_by(ClinicalHistory.created_at.desc()).first()
    
    # Build notas table
    nr = ''
    ntype_labels = {
        'urgencias': 'Urgencias', 'evolucion': 'Evolucion', 'referencia': 'Referencia',
        'interconsulta': 'Interconsulta', 'preoperatoria': 'Pre-Op', 'preanestesica': 'Pre-Anestesica',
        'postoperatoria': 'Post-Op', 'postanestesica': 'Post-Anestesica', 'egreso': 'Egreso',
        'consulta': 'SOAP', 'seguimiento': 'Seguimiento', 'procedimiento': 'Procedimiento'
    }
    for n in p.clinical_notes:
        ntype = str(n.nota_type or n.tipo or 'consulta')
        nlabel = ntype_labels.get(ntype, ntype)
        nr += '<tr><td>' + n.created_at.strftime('%d/%m/%Y') + '</td><td>' + nlabel + '</td>'
        nr += '<td>' + (str(n.subjetivo or '')[:60] if n.subjetivo else '-') + '</td>'
        nr += '<td>' + str(n.cie10_codes or '-') + '</td>'
        nr += '<td><a href="' + url_for('clinical_notes.ver_nota_nom004', nid=n.id) + '" class="btn btn-sm btn-outline">Ver</a></td></tr>'
    if not nr:
        nr = '<tr><td colspan="5" class="empty">Sin notas</td></tr>'

    # Heridas
    wh = ''
    for w in p.wounds:
        if w.activa:
            wh += '<div style="border:1px solid #eee;border-radius:8px;padding:0.8rem;margin-bottom:0.5rem">'
            wh += '<strong>' + str(w.tipo) + '</strong> - ' + str(w.localizacion)
            wh += ' <span style="color:#888;font-size:0.8rem">[' + str(w.tamano or '-') + ']</span>'
            wh += '<br><a href="' + url_for('wounds.ver_herida', id=w.id) + '" class="btn btn-sm btn-outline">Ver evolucion</a></div>'
    if not wh:
        wh = '<div class="empty">Sin heridas activas</div>'

    # Medicamentos
    mr = ''
    for m in p.medications:
        if m.activo:
            mr += '<tr><td>' + str(m.nombre) + '</td><td>' + str(m.dosis or '-') + '</td><td>' + str(m.frecuencia or '-') + '</td><td>' + str(m.via or '-') + '</td></tr>'
    if not mr:
        mr = '<tr><td colspan="4" class="empty">Sin medicamentos</td></tr>'

    # Nom groups
    nom_types = {
        'urgencias': 'Urgencias', 'evolucion': 'Evolucion', 'referencia': 'Referencia',
        'interconsulta': 'Interconsulta', 'preoperatoria': 'Pre-Op', 'preanestesica': 'Pre-Anestesica',
        'postoperatoria': 'Post-Op', 'postanestesica': 'Post-Anestesica', 'egreso': 'Egreso'
    }
    nom_groups = {}
    for n in p.clinical_notes:
        if n.nota_type in nom_types:
            nom_groups.setdefault(n.nota_type, []).append(n)

    ntype_colors = {
        'urgencias': '#d32f2f', 'evolucion': '#1976d2', 'referencia': '#f57c00',
        'interconsulta': '#388e3c', 'preoperatoria': '#7b1fa2', 'preanestesica': '#0097a7',
        'postoperatoria': '#c2185b', 'postanestesica': '#455a64', 'egreso': '#00838f'
    }
    nom_sections = ''
    for nt, label in nom_types.items():
        nlist = nom_groups.get(nt, [])
        if nlist:
            nom_sections += '<div class="card"><h2><span style="background:' + ntype_colors[nt] + ';color:white;padding:0.1rem 0.5rem;border-radius:4px;font-size:0.7rem">' + label + '</span> <span style="font-weight:normal;font-size:0.8rem;color:#888">(' + str(len(nlist)) + ')</span></h2>'
            nom_sections += '<table><thead><tr><th>Fecha</th><th>Doctor</th><th>Resumen</th><th></th></tr></thead><tbody>'
            for n in nlist:
                summary = n.subjetivo or n.motivo_ingreso or n.motivo_interconsulta or n.dx_quirurgico or n.evaluacion_via_aerea or n.procedimiento_realizado or n.resumen_clinico or n.resumen_egreso or '-'
                nom_sections += '<tr><td>' + n.created_at.strftime('%d/%m/%Y') + '</td><td>' + str(n.doctor or '-') + '</td><td>' + str(summary)[:60] + '</td>'
                nom_sections += '<td><a href="' + url_for('clinical_notes.ver_nota_nom004', nid=n.id) + '" class="btn btn-sm btn-outline">Ver</a></td></tr>'
            nom_sections += '</tbody></table></div>'

    # Consents
    consents_html = ''
    for c in p.consents:
        consents_html += '<tr><td>' + str(c.tipo_procedimiento) + '</td><td>' + str(c.fecha_firma or '-') + '</td><td>' + ('Firmado' if c.firmado else 'Pendiente') + '</td>'
        consents_html += '<td><a href="' + url_for('consents.ver_consentimiento_detalle', cid=c.id) + '" class="btn btn-sm btn-outline">Ver</a></td></tr>'
    if not consents_html:
        consents_html = '<tr><td colspan="4" class="empty">Sin consentimientos</td></tr>'

    # Nursing
    enfermeria_html = ''
    for n in p.nursing_notes:
        enfermeria_html += '<tr><td>' + str(n.fecha) + '</td><td>' + str(n.enfermero or '-') + '</td><td>' + str((n.observaciones or '')[:50]) + '</td></tr>'
    if not enfermeria_html:
        enfermeria_html = '<tr><td colspan="3" class="empty">Sin notas de enfermeria</td></tr>'

    html = '<div class="header-bar"><div><h1>' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</h1>'
    html += '<div class="sub">' + str(p.edad) + ' años - ' + str(p.sexo or '-') + ' - ' + str(p.telefono or '-') + '</div></div>'
    hc_btn = '/ver" class="btn btn-warning">📋 Ver HC' if hc else '" class="btn" style="background:#1a237e;color:white">📋 Historia Clinica'
    html += '<div class="flex"><a href="' + url_for('clinical_history.hc_new_fn', pid=p.id) + '' + hc_btn + '</a>'
    html += '<a href="' + url_for('clinical_notes.nueva_nota', id=p.id) + '" class="btn btn-info">Nota SOAP</a>'
    html += '<a href="' + url_for('wounds.nueva_herida', id=p.id) + '" class="btn" style="background:#e65100;color:white">Herida</a>'
    html += '<a href="' + url_for('prescriptions.nueva_receta') + '" class="btn" style="background:#1565c0;color:white">Receta</a>'
    html += '<a href="' + url_for('lab.nuevo_lab') + '" class="btn" style="background:#6a1b9a;color:white">Lab</a>'
    html += '<a href="' + url_for('vaccines.nueva_vacuna') + '" class="btn" style="background:#00838f;color:white">Vacuna</a>'
    html += '<a href="' + url_for('invoices.nueva_factura') + '" class="btn" style="background:#2e7d32;color:white">Factura</a>'
    html += '<a href="' + url_for('prescriptions.paciente_pdf', id=p.id) + '" class="btn btn-pdf">PDF</a></div>'

    # NOM-004 note types section
    html += '<div class="card"><h2>Notas Clínicas (NOM-004)</h2><div class="flex" style="gap:0.3rem;flex-wrap:wrap">'
    html += '<a href="' + url_for('clinical_notes.nota_urgencias', id=p.id) + '" class="btn btn-sm" style="background:#d32f2f;color:white">Urgencias</a>'
    html += '<a href="' + url_for('clinical_notes.nota_evolucion', id=p.id) + '" class="btn btn-sm" style="background:#1976d2;color:white">Evolucion</a>'
    html += '<a href="' + url_for('clinical_notes.nota_referencia', id=p.id) + '" class="btn btn-sm" style="background:#f57c00;color:white">Referencia</a>'
    html += '<a href="' + url_for('clinical_notes.nota_interconsulta', id=p.id) + '" class="btn btn-sm" style="background:#388e3c;color:white">Interconsulta</a>'
    html += '<a href="' + url_for('clinical_notes.nota_preoperatoria', id=p.id) + '" class="btn btn-sm" style="background:#7b1fa2;color:white">Pre-Op</a>'
    html += '<a href="' + url_for('clinical_notes.nota_preanestesica', id=p.id) + '" class="btn btn-sm" style="background:#0097a7;color:white">Pre-Anestesica</a>'
    html += '<a href="' + url_for('clinical_notes.nota_postoperatoria', id=p.id) + '" class="btn btn-sm" style="background:#c2185b;color:white">Post-Op</a>'
    html += '<a href="' + url_for('clinical_notes.nota_postanestesica', id=p.id) + '" class="btn btn-sm" style="background:#455a64;color:white">Post-Anestesica</a>'
    html += '<a href="' + url_for('clinical_notes.nota_egreso', id=p.id) + '" class="btn btn-sm" style="background:#00838f;color:white">Egreso</a></div></div>'

    # Documentos
    html += '<div class="card"><h2>Documentos</h2><div class="flex" style="gap:0.3rem;flex-wrap:wrap">'
    html += '<a href="' + url_for('consents.consentimiento', id=p.id) + '" class="btn btn-sm" style="background:#1565c0;color:white">Consentimiento</a>'
    html += '<a href="' + url_for('consents.lista_consentimientos', id=p.id) + '" class="btn btn-sm btn-outline">Ver Consentimientos</a>'
    html += '<a href="' + url_for('nursing.nota_enfermeria', id=p.id) + '" class="btn btn-sm" style="background:#2e7d32;color:white">Enfermeria</a>'
    html += '<a href="' + url_for('lab_pdf.lab_pdf_upload', id=p.id) + '" class="btn btn-sm" style="background:#6a1b9a;color:white">📄 Lab PDF</a>'
    html += '<a href="' + url_for('imaging.imagenes_lista', id=p.id) + '" class="btn btn-sm" style="background:#37474f;color:white">📷 Imagen</a></div></div>'

    html += '<div class="grid-2"><div class="card"><h2>Informacion</h2>'
    html += '<p><strong>Dx:</strong> ' + str(p.diagnosticos or '-') + '</p>'
    html += '<p><strong>Antecedentes:</strong> ' + str(p.antecedentes or '-') + '</p>'
    html += '<p><strong>Alergias:</strong> ' + str(p.alergias or '-') + '</p></div>'
    html += '<div class="card"><h2>Heridas activas</h2>' + wh + '</div></div>'
    html += '<div class="card"><h2>Medicamentos</h2><table><thead><tr><th>Medicamento</th><th>Dosis</th><th>Frecuencia</th><th>Via</th></tr></thead><tbody>' + mr + '</tbody></table></div>'
    html += '<div class="card"><h2>Notas Clínicas</h2><table><thead><tr><th>Fecha</th><th>Tipo</th><th>Subjetivo</th><th>CIE-10</th><th></th></tr></thead><tbody>' + nr + '</tbody></table></div>'
    html += nom_sections
    html += '<div class="card"><h2>Consentimientos Informados</h2><table><thead><tr><th>Procedimiento</th><th>Fecha Firma</th><th>Estado</th><th></th></tr></thead><tbody>' + consents_html + '</tbody></table></div>'
    html += '<div class="card"><h2>Notas de Enfermería</h2><table><thead><tr><th>Fecha</th><th>Enfermero</th><th>Observaciones</th></tr></thead><tbody>' + enfermeria_html + '</tbody></table></div>'
    return render_content(html)
