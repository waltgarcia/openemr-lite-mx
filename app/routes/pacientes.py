"""Pacientes routes"""
from datetime import datetime, date
from pathlib import Path
from html import escape as h_escape
from flask import Blueprint, request, redirect, url_for, flash, send_file, jsonify
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, ClinicalNote, ClinicalHistory, Medication, PatientPendiente, Wound, WoundEvolution
from app.utils import render_content, generate_csrf_token, csrf_input
import json
import tempfile

pacientes_bp = Blueprint('pacientes', __name__, url_prefix='')

OBSIDIAN_VAULT = Path.home() / "Documents" / "my_vault"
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
    html_out += '<a href="' + url_for('pacientes.nuevo_paciente') + '" class="btn btn-primary">Nuevo</a>'
    html_out += '<a href="' + url_for('pacientes.exportar_todos_json') + '" class="btn btn-sm" style="background:#2e7d32;color:white">Exportar JSON</a></div></div>'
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


@pacientes_bp.route("/paciente/<int:id>/editar", methods=["GET", "POST"])
@login_required
def editar_paciente(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        from app.utils import validate_csrf
        if not validate_csrf():
            flash('Token de seguridad invalido', 'error')
            return redirect(url_for('pacientes.editar_paciente', id=p.id))
        p.nombre = request.form.get('nombre', p.nombre)
        p.apellidos = request.form.get('apellidos', '')
        if request.form.get('fecha_nacimiento'):
            p.fecha_nacimiento = datetime.strptime(request.form['fecha_nacimiento'], '%Y-%m-%d')
        p.sexo = request.form.get('sexo')
        p.telefono = request.form.get('telefono')
        p.email = request.form.get('email')
        p.direccion = request.form.get('direccion')
        p.alergias = request.form.get('alergias')
        p.diagnosticos = request.form.get('diagnosticos')
        p.antecedentes = request.form.get('antecedentes')
        db.session.commit()
        flash('Paciente actualizado', 'success')
        return redirect(url_for('pacientes.ver_paciente', id=p.id))

    fn = str(p.fecha_nacimiento or '')
    html = '<div class="header-bar"><h1>Editar Paciente - ' + p.nombre + ' ' + str(p.apellidos or '') + '</h1></div>'
    html += '<div class="card"><form method="POST"><div class="grid-2">'
    html += '<input type="hidden" name="_csrf_token" value="' + generate_csrf_token() + '">'
    html += '<div><label>Nombre *</label><input name="nombre" value="' + h_escape(p.nombre or '') + '" required></div>'
    html += '<div><label>Apellidos</label><input name="apellidos" value="' + h_escape(p.apellidos or '') + '"></div>'
    html += '<div><label>Fecha Nac</label><input type="date" name="fecha_nacimiento" value="' + fn + '"></div>'
    html += '<div><label>Sexo</label><select name="sexo"><option value="">-</option><option' + (' selected' if p.sexo == 'Masculino' else '') + '>Masculino</option><option' + (' selected' if p.sexo == 'Femenino' else '') + '>Femenino</option></select></div>'
    html += '<div><label>Telefono</label><input name="telefono" value="' + h_escape(p.telefono or '') + '"></div>'
    html += '<div><label>Email</label><input type="email" name="email" value="' + h_escape(p.email or '') + '"></div></div>'
    html += '<div><label>Direccion</label><textarea name="direccion" style="min-height:50px">' + h_escape(p.direccion or '') + '</textarea></div>'
    html += '<div><label>Diagnosticos</label><textarea name="diagnosticos">' + h_escape(p.diagnosticos or '') + '</textarea></div>'
    html += '<div><label>Antecedentes</label><textarea name="antecedentes">' + h_escape(p.antecedentes or '') + '</textarea></div>'
    html += '<div><label>Alergias</label><textarea name="alergias">' + h_escape(p.alergias or '') + '</textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar cambios</button>'
    html += '<a href="' + url_for('pacientes.ver_paciente', id=p.id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Editar Paciente')


@pacientes_bp.route("/paciente/<int:id>")
@login_required
def ver_paciente(id):
    p = Patient.query.get_or_404(id)
    hc = ClinicalHistory.query.filter_by(patient_id=id).order_by(ClinicalHistory.created_at.desc()).first()
    
    # Build notas table
    nr = ''
    ntype_labels = {
        'urgencias': 'Urgencias', 'evolucion': 'Evolucion Clinica', 'referencia': 'Referencia',
        'interconsulta': 'Interconsulta', 'preoperatoria': 'Pre-Op', 'preanestesica': 'Pre-Anestesica',
        'postoperatoria': 'Post-Op', 'postanestesica': 'Post-Anestesica', 'egreso': 'Egreso',
        'consulta': 'SOAP', 'seguimiento': 'Seguimiento', 'procedimiento': 'Procedimiento',
        'cura_heridas': 'Curacion Heridas'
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
            wh += '<br><a href="' + url_for('wounds.ver_herida', id=w.id) + '" class="btn btn-sm btn-outline">Evolucion</a> '
            wh += '<a href="' + url_for('wounds.editar_herida', id=w.id) + '" class="btn btn-sm btn-outline">Editar</a></div>'
    if not wh:
        wh = '<div class="empty">Sin heridas activas</div>'

    # Medicamentos
    mr = ''
    for m in p.medications:
        if m.activo:
            mr += '<tr><td>' + str(m.nombre) + '</td><td>' + str(m.dosis or '-') + '</td><td>' + str(m.frecuencia or '-') + '</td><td>' + str(m.via or '-') + '</td>'
            mr += '<td><a href="' + url_for('pacientes.editar_medicamento', mid=m.id) + '" class="btn btn-sm btn-outline">Editar</a> '
            mr += '<form method="POST" action="' + url_for('pacientes.suspender_medicamento', mid=m.id) + '" style="display:inline">'
            mr += '<input type="hidden" name="_csrf_token" value="' + generate_csrf_token() + '">'
            mr += '<button class="btn btn-sm btn-danger" onclick="return confirm(\'Suspender este medicamento?\')">Suspender</button></form></td></tr>'
    if not mr:
        mr = '<tr><td colspan="5" class="empty">Sin medicamentos activos</td></tr>'

    # Nom groups
    nom_types = {
        'urgencias': 'Urgencias', 'evolucion': 'Evolucion Clinica', 'referencia': 'Referencia',
        'interconsulta': 'Interconsulta', 'preoperatoria': 'Pre-Op', 'preanestesica': 'Pre-Anestesica',
        'postoperatoria': 'Post-Op', 'postanestesica': 'Post-Anestesica', 'egreso': 'Egreso',
        'cura_heridas': 'Curacion Heridas'
    }
    nom_groups = {}
    for n in p.clinical_notes:
        if n.nota_type in nom_types:
            nom_groups.setdefault(n.nota_type, []).append(n)

    ntype_colors = {
        'urgencias': '#d32f2f', 'evolucion': '#1976d2', 'referencia': '#f57c00',
        'interconsulta': '#388e3c', 'preoperatoria': '#7b1fa2', 'preanestesica': '#0097a7',
        'postoperatoria': '#c2185b', 'postanestesica': '#455a64', 'egreso': '#00838f',
        'cura_heridas': '#e65100'
    }
    nom_sections = ''
    for nt, label in nom_types.items():
        nlist = nom_groups.get(nt, [])
        if nlist:
            nom_sections += '<div class="card"><h2><span style="background:' + ntype_colors[nt] + ';color:white;padding:0.1rem 0.5rem;border-radius:4px;font-size:0.7rem">' + label + '</span> <span style="font-weight:normal;font-size:0.8rem;color:#888">(' + str(len(nlist)) + ')</span></h2>'
            nom_sections += '<table><thead><tr><th>Fecha</th><th>Doctor</th><th>Resumen</th><th></th></tr></thead><tbody>'
            for n in nlist:
                summary = n.subjetivo or n.motivo_ingreso or n.motivo_interconsulta or n.dx_quirurgico or n.evaluacion_via_aerea or n.procedimiento_realizado or n.resumen_clinico or n.resumen_egreso or n.cura_materiales or n.plan or '-'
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
    hc_btn = '/ver" class="btn btn-warning">Ver HC' if hc else '" class="btn" style="background:#1a237e;color:white">Historia Clinica'
    html += '<div class="flex"><a href="' + url_for('clinical_history.hc_new', pid=p.id) + '' + hc_btn + '</a>'
    html += '<a href="' + url_for('clinical_notes.nueva_nota', id=p.id) + '" class="btn btn-info">Nota SOAP</a>'
    html += '<a href="' + url_for('pacientes.editar_paciente', id=p.id) + '" class="btn btn-outline">Editar</a>'
    html += '<a href="' + url_for('wounds.nueva_herida', id=p.id) + '" class="btn" style="background:#e65100;color:white">Herida</a>'
    html += '<a href="' + url_for('prescriptions.nueva_receta') + '" class="btn" style="background:#1565c0;color:white">Receta</a>'
    html += '<a href="' + url_for('lab.nuevo_lab') + '" class="btn" style="background:#6a1b9a;color:white">Lab</a>'
    html += '<a href="' + url_for('vaccines.nueva_vacuna') + '" class="btn" style="background:#00838f;color:white">Vacuna</a>'
    html += '<a href="' + url_for('invoices.nueva_factura') + '" class="btn" style="background:#2e7d32;color:white">Factura</a>'
    html += '<a href="' + url_for('prescriptions.paciente_pdf', id=p.id) + '" class="btn btn-pdf">PDF</a>'
    html += '<a href="' + url_for('pacientes.exportar_paciente_json', id=p.id) + '" class="btn btn-sm" style="background:#2e7d32;color:white">Exportar JSON</a></div>'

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
    html += '<a href="' + url_for('lab_pdf.lab_pdf_upload', id=p.id) + '" class="btn btn-sm" style="background:#6a1b9a;color:white">Lab PDF</a>'
    html += '<a href="' + url_for('imaging.imagenes_lista', id=p.id) + '" class="btn btn-sm" style="background:#37474f;color:white">Imagen</a></div></div>'

    html += '<div class="grid-2"><div class="card"><h2>Informacion</h2>'
    html += '<p><strong>Dx:</strong> ' + str(p.diagnosticos or '-') + '</p>'
    html += '<p><strong>Antecedentes:</strong> ' + str(p.antecedentes or '-') + '</p>'
    html += '<p><strong>Alergias:</strong> ' + str(p.alergias or '-') + '</p></div>'
    html += '<div class="card"><h2>Heridas activas</h2>' + wh + '</div></div>'
    html += '<div class="card"><h2>Medicamentos  <a href="' + url_for('pacientes.nuevo_medicamento', id=p.id) + '" class="btn btn-sm btn-primary" style="float:right">+ Nuevo</a></h2><table><thead><tr><th>Medicamento</th><th>Dosis</th><th>Frecuencia</th><th>Via</th><th></th></tr></thead><tbody>' + mr + '</tbody></table></div>'
    html += '<div class="card"><h2>Notas Clínicas</h2><table><thead><tr><th>Fecha</th><th>Tipo</th><th>Subjetivo</th><th>CIE-10</th><th></th></tr></thead><tbody>' + nr + '</tbody></table></div>'
    html += nom_sections
    html += '<div class="card"><h2>Consentimientos Informados</h2><table><thead><tr><th>Procedimiento</th><th>Fecha Firma</th><th>Estado</th><th></th></tr></thead><tbody>' + consents_html + '</tbody></table></div>'
    html += '<div class="card"><h2>Notas de Enfermería</h2><table><thead><tr><th>Fecha</th><th>Enfermero</th><th>Observaciones</th></tr></thead><tbody>' + enfermeria_html + '</tbody></table></div>'

    # ── Pendientes ──────────────────────────────────────────────────
    pend_html = ''
    for pend in p.pendientes:
        if not pend.completado:
            estado = '<span style="color:#e65100">Pendiente</span>' if not pend.notificado else '<span style="color:#1976d2">Notificado</span>'
            fl = pend.fecha_limite.isoformat() if pend.fecha_limite else '-'
            pend_html += '<tr>'
            pend_html += '<td>' + str(pend.tipo) + '</td>'
            pend_html += '<td>' + str(pend.descripcion)[:60] + '</td>'
            pend_html += '<td>' + fl + '</td>'
            pend_html += '<td>' + estado + '</td>'
            pend_html += '<td class="flex" style="gap:0.2rem;flex-wrap:wrap">'
            pend_html += '<form method="POST" action="' + url_for('pendientes.completar_pendiente', pid=pend.id) + '" style="display:inline">'
            pend_html += '<input type="hidden" name="_csrf_token" value="' + generate_csrf_token() + '">'
            pend_html += '<button class="btn btn-sm btn-success">Completar</button></form>'
            if not pend.notificado:
                pend_html += '<form method="POST" action="' + url_for('pendientes.notificar_pendiente', pid=pend.id) + '" style="display:inline">'
                pend_html += '<input type="hidden" name="_csrf_token" value="' + generate_csrf_token() + '">'
                pend_html += '<button class="btn btn-sm" style="background:#1976d2;color:white">Notificar</button></form>'
            else:
                pend_html += '<form method="POST" action="' + url_for('pendientes.reprogramar_pendiente', pid=pend.id) + '" style="display:inline">'
                pend_html += '<input type="hidden" name="_csrf_token" value="' + generate_csrf_token() + '">'
                pend_html += '<input type="hidden" name="fecha_recordatorio" value="">'
                pend_html += '<button class="btn btn-sm btn-info">Reprogramar</button></form>'
            pend_html += '<a href="' + url_for('pendientes.editar_pendiente', pid=pend.id) + '" class="btn btn-sm btn-outline">Editar</a>'
            pend_html += '<form method="POST" action="' + url_for('pendientes.eliminar_pendiente', pid=pend.id) + '" style="display:inline" onsubmit="return confirm(\'Eliminar este pendiente?\')">'
            pend_html += '<input type="hidden" name="_csrf_token" value="' + generate_csrf_token() + '">'
            pend_html += '<button class="btn btn-sm btn-danger">Eliminar</button></form>'
            pend_html += '</td></tr>'
    if not pend_html:
        pend_html = '<tr><td colspan="5" class="empty">Sin pendientes activos</td></tr>'
    html += '<div class="card"><h2>Pendientes <a href="' + url_for('pendientes.nuevo_pendiente', id=p.id) + '" class="btn btn-sm btn-primary" style="float:right">+ Nuevo</a></h2>'
    html += '<table><thead><tr><th>Tipo</th><th>Descripcion</th><th>Fecha Limite</th><th>Estado</th><th></th></tr></thead><tbody>' + pend_html + '</tbody></table></div>'

    # ── Notas de Seguimiento ────────────────────────────────────────
    notas_html = ''
    if p.notas_seguimiento:
        for linea in p.notas_seguimiento.split('\n'):
            linea = linea.strip()
            if linea:
                notas_html += '<p style="margin:0.15rem 0;font-size:0.9rem;line-height:1.4">' + str(linea) + '</p>'
    if not notas_html:
        notas_html = '<p class="empty">Sin notas de seguimiento</p>'
    html += '<div class="card"><h2>Notas de Seguimiento</h2>'
    html += '<div style="max-height:300px;overflow-y:auto;background:#fafafa;border-radius:4px;padding:0.5rem;margin-bottom:0.5rem">' + notas_html + '</div>'
    html += '<form method="POST" action="' + url_for('pacientes.agregar_nota_seguimiento', id=p.id) + '" class="flex" style="gap:0.5rem">'
    html += '<input type="hidden" name="_csrf_token" value="' + generate_csrf_token() + '">'
    html += '<textarea name="nota" rows="2" style="flex:1;min-width:200px" placeholder="Agregar nota de seguimiento..."></textarea>'
    html += '<button class="btn btn-sm btn-primary">Agregar</button></form></div>'

    return render_content(html)


# ── Medicamentos ────────────────────────────────────────────────────────

@pacientes_bp.route("/paciente/<int:id>/medicamento/nuevo", methods=["GET", "POST"])
@login_required
def nuevo_medicamento(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        m = Medication(
            patient_id=id, nombre=request.form.get('nombre', ''),
            dosis=request.form.get('dosis'), frecuencia=request.form.get('frecuencia'),
            via=request.form.get('via'), indicaciones=request.form.get('indicaciones'),
            fecha_inicio=datetime.strptime(request.form['fecha_inicio'], '%Y-%m-%d') if request.form.get('fecha_inicio') else date.today(),
            fecha_fin=datetime.strptime(request.form['fecha_fin'], '%Y-%m-%d') if request.form.get('fecha_fin') else None,
            activo=True)
        db.session.add(m)
        db.session.commit()
        flash('Medicamento registrado', 'success')
        return redirect(url_for('pacientes.ver_paciente', id=id))
    html = '<div class="header-bar"><h1>Nuevo Medicamento - ' + p.nombre + ' ' + str(p.apellidos or '') + '</h1></div>'
    html += '<div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Medicamento *</label><input name="nombre" required></div>'
    html += '<div><label>Dosis</label><input name="dosis" placeholder="Ej: 500mg"></div>'
    html += '<div><label>Frecuencia</label><select name="frecuencia"><option value="">--</option><option>C/8h</option><option>C/12h</option><option>C/24h</option><option>C/6h</option><option>C/4h</option><option>PRN</option><option>Diario</option><option>Semanal</option></select></div>'
    html += '<div><label>Via</label><select name="via"><option>Oral</option><option>Topica</option><option>IV</option><option>IM</option><option>SC</option><option>Inhalada</option><option>Sublingual</option><option>Rectal</option></select></div>'
    html += '<div><label>Fecha inicio</label><input type="date" name="fecha_inicio" value="' + str(date.today()) + '"></div>'
    html += '<div><label>Fecha fin (opcional)</label><input type="date" name="fecha_fin"></div></div>'
    html += '<div><label>Indicaciones</label><textarea name="indicaciones" rows="2"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="' + url_for('pacientes.ver_paciente', id=id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Nuevo Medicamento')


@pacientes_bp.route("/medicamento/<int:mid>/editar", methods=["GET", "POST"])
@login_required
def editar_medicamento(mid):
    m = Medication.query.get_or_404(mid)
    p = m.patient
    if request.method == "POST":
        m.nombre = request.form.get('nombre', m.nombre)
        m.dosis = request.form.get('dosis', m.dosis)
        m.frecuencia = request.form.get('frecuencia', m.frecuencia)
        m.via = request.form.get('via', m.via)
        m.indicaciones = request.form.get('indicaciones', m.indicaciones)
        if request.form.get('fecha_inicio'):
            m.fecha_inicio = datetime.strptime(request.form['fecha_inicio'], '%Y-%m-%d')
        if request.form.get('fecha_fin'):
            m.fecha_fin = datetime.strptime(request.form['fecha_fin'], '%Y-%m-%d')
        else:
            m.fecha_fin = None
        m.activo = 'activo' in request.form
        db.session.commit()
        flash('Medicamento actualizado', 'success')
        return redirect(url_for('pacientes.ver_paciente', id=p.id))
    html = '<div class="header-bar"><h1>Editar Medicamento - ' + p.nombre + ' ' + str(p.apellidos or '') + '</h1></div>'
    html += '<div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Medicamento *</label><input name="nombre" value="' + str(m.nombre or '') + '" required></div>'
    html += '<div><label>Dosis</label><input name="dosis" value="' + str(m.dosis or '') + '" placeholder="Ej: 500mg"></div>'
    html += '<div><label>Frecuencia</label><select name="frecuencia"><option value="">--</option><option' + (' selected' if m.frecuencia == 'C/8h' else '') + '>C/8h</option><option' + (' selected' if m.frecuencia == 'C/12h' else '') + '>C/12h</option><option' + (' selected' if m.frecuencia == 'C/24h' else '') + '>C/24h</option><option' + (' selected' if m.frecuencia == 'C/6h' else '') + '>C/6h</option><option' + (' selected' if m.frecuencia == 'C/4h' else '') + '>C/4h</option><option' + (' selected' if m.frecuencia == 'PRN' else '') + '>PRN</option><option' + (' selected' if m.frecuencia == 'Diario' else '') + '>Diario</option><option' + (' selected' if m.frecuencia == 'Semanal' else '') + '>Semanal</option></select></div>'
    html += '<div><label>Via</label><select name="via"><option>Oral</option><option' + (' selected' if m.via == 'Topica' else '') + '>Topica</option><option' + (' selected' if m.via == 'IV' else '') + '>IV</option><option' + (' selected' if m.via == 'IM' else '') + '>IM</option><option' + (' selected' if m.via == 'SC' else '') + '>SC</option><option' + (' selected' if m.via == 'Inhalada' else '') + '>Inhalada</option><option' + (' selected' if m.via == 'Sublingual' else '') + '>Sublingual</option><option' + (' selected' if m.via == 'Rectal' else '') + '>Rectal</option></select></div>'
    html += '<div><label>Fecha inicio</label><input type="date" name="fecha_inicio" value="' + str(m.fecha_inicio or date.today()) + '"></div>'
    html += '<div><label>Fecha fin (opcional)</label><input type="date" name="fecha_fin" value="' + str(m.fecha_fin or '') + '"></div></div>'
    html += '<div><label>Indicaciones</label><textarea name="indicaciones" rows="2">' + str(m.indicaciones or '') + '</textarea></div>'
    html += '<div><label><input type="checkbox" name="activo"' + (' checked' if m.activo else '') + '> Medicamento activo</label></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar cambios</button>'
    html += '<a href="' + url_for('pacientes.ver_paciente', id=p.id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Editar Medicamento')


@pacientes_bp.route("/medicamento/<int:mid>/suspender", methods=["POST"])
@login_required
def suspender_medicamento(mid):
    m = Medication.query.get_or_404(mid)
    p = m.patient
    m.activo = False
    db.session.commit()
    flash('Medicamento suspendido', 'success')
    return redirect(url_for('pacientes.ver_paciente', id=p.id))


# ── Notas de Seguimiento ──────────────────────────────────────────────

@pacientes_bp.route("/paciente/<int:id>/nota-seguimiento", methods=["POST"])
@login_required
def agregar_nota_seguimiento(id):
    p = Patient.query.get_or_404(id)
    nota = request.form.get('nota', '').strip()
    if nota:
        from datetime import datetime as dt
        now = dt.now().strftime('%d/%m/%Y %H:%M')
        entry = '\n[' + now + '] ' + nota
        current = p.notas_seguimiento or ''
        p.notas_seguimiento = (current + entry).strip()
        db.session.commit()
        flash('Nota de seguimiento agregada', 'success')
    else:
        flash('La nota no puede estar vacia', 'error')
    return redirect(url_for('pacientes.ver_paciente', id=id))


# ── Exportar ───────────────────────────────────────────────────────────

def _serialize_paciente(p):
    """Build a complete serializable dict for one patient."""
    data = {
        'id': p.id,
        'nombre': p.nombre,
        'apellidos': p.apellidos,
        'fecha_nacimiento': str(p.fecha_nacimiento) if p.fecha_nacimiento else None,
        'sexo': p.sexo,
        'telefono': p.telefono,
        'email': p.email,
        'direccion': p.direccion,
        'alergias': p.alergias,
        'diagnosticos': p.diagnosticos,
        'antecedentes': p.antecedentes,
        'notas_seguimiento': p.notas_seguimiento,
        'telegram_id': p.telegram_id,
        'created_at': str(p.created_at) if p.created_at else None,
        'heridas': [],
        'medicamentos': [],
        'notas_clinicas': [],
        'pendientes': [],
    }
    for w in p.wounds:
        evoluciones = []
        for e in w.evoluciones:
            evoluciones.append({
                'id': e.id, 'fecha': str(e.fecha), 'tamano': e.tamano,
                'exudado': e.exudado, 'color': e.color,
                'descripcion': e.descripcion, 'foto_path': e.foto_path,
            })
        data['heridas'].append({
            'id': w.id, 'tipo': w.tipo, 'localizacion': w.localizacion,
            'tamano': w.tamano, 'profundidad': w.profundidad,
            'exudado': w.exudado, 'color': w.color,
            'infectada': w.infectada, 'descripcion': w.descripcion,
            'activa': w.activa, 'created_at': str(w.created_at) if w.created_at else None,
            'evoluciones': evoluciones,
        })
    for m in p.medications:
        data['medicamentos'].append({
            'id': m.id, 'nombre': m.nombre, 'dosis': m.dosis,
            'frecuencia': m.frecuencia, 'via': m.via,
            'indicaciones': m.indicaciones,
            'fecha_inicio': str(m.fecha_inicio) if m.fecha_inicio else None,
            'fecha_fin': str(m.fecha_fin) if m.fecha_fin else None,
            'activo': m.activo,
        })
    for n in p.clinical_notes:
        nc = {'id': n.id, 'tipo': n.nota_type, 'fecha': str(n.created_at) if n.created_at else None,
              'doctor': n.doctor, 'lugar': n.lugar, 'cie10': n.cie10_codes,
              'subjetivo': n.subjetivo, 'objetivo': n.objetivo,
              'assessment': n.assessment, 'plan': n.plan}
        if n.wound_data:
            try:
                nc['curacion_heridas'] = json.loads(n.wound_data)
            except (json.JSONDecodeError, TypeError):
                nc['curacion_heridas'] = n.wound_data
            nc['materiales_curacion'] = n.cura_materiales
        data['notas_clinicas'].append(nc)
    for pend in p.pendientes:
        data['pendientes'].append({
            'id': pend.id, 'tipo': pend.tipo, 'descripcion': pend.descripcion,
            'fecha_limite': str(pend.fecha_limite) if pend.fecha_limite else None,
            'completado': pend.completado,
            'fecha_completado': str(pend.fecha_completado) if pend.fecha_completado else None,
            'notificado': pend.notificado, 'notas': pend.notas,
            'created_at': str(pend.created_at) if pend.created_at else None,
        })
    return data


@pacientes_bp.route("/paciente/<int:id>/exportar-json")
@login_required
def exportar_paciente_json(id):
    p = Patient.query.get_or_404(id)
    data = _serialize_paciente(p)
    fn = f"paciente_{p.id}_{p.nombre.replace(' ', '_')}.json"
    return _download_json(data, fn)


@pacientes_bp.route("/exportar-pacientes-json")
@login_required
def exportar_todos_json():
    pacientes = Patient.query.order_by(Patient.nombre).all()
    data = [_serialize_paciente(p) for p in pacientes]
    fn = f"openemr_pacientes_{date.today().isoformat()}.json"
    return _download_json(data, fn)


def _download_json(data, filename):
    """Return a JSON file download response."""
    import tempfile, os
    tmp = tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8')
    json.dump(data, tmp, ensure_ascii=False, indent=2, default=str)
    tmp.close()
    return send_file(tmp.name, as_attachment=True, download_name=filename,
                     mimetype='application/json')
