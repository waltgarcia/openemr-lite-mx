"""Clinical notes routes - SOAP and NOM-004 note types"""
import json
from datetime import datetime, date
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, ClinicalNote, CIE10, Wound
from app.utils import render_content, generate_csrf_token, append_seguimiento

clinical_notes_bp = Blueprint('clinical_notes', __name__, url_prefix='')


def _cie_opts(selected=None):
    opts = ''
    for c in CIE10.query.order_by(CIE10.codigo).all():
        sel = ' selected' if selected and c.codigo in selected else ''
        opts += '<option value="' + c.codigo + '"' + sel + '>' + c.codigo + ' - ' + c.descripcion[:60] + '</option>'
    return opts


def _sig_card(p):
    sv = '<div class="card"><h2>Signos Vitales</h2>'
    sv += '<div class="grid-2"><div><label>TA (mmHg)</label><input name="tension_arterial" value="' + str(p.get('tension_arterial', '') or '') + '" placeholder="120/80"></div>'
    sv += '<div><label>FC (lpm)</label><input name="frecuencia_cardiaca" value="' + str(p.get('frecuencia_cardiaca', '') or '') + '" placeholder="72"></div>'
    sv += '<div><label>FR (rpm)</label><input name="frecuencia_respiratoria" value="' + str(p.get('frecuencia_respiratoria', '') or '') + '" placeholder="16"></div>'
    sv += '<div><label>Temperatura (°C)</label><input name="temperatura" value="' + str(p.get('temperatura', '') or '') + '" placeholder="36.5"></div>'
    sv += '<div><label>SpO2 (%)</label><input name="saturacion" value="' + str(p.get('saturacion', '') or '') + '" placeholder="98"></div>'
    sv += '<div><label>Peso (kg)</label><input name="peso" value="' + str(p.get('peso', '') or '') + '" placeholder="70"></div></div></div>'
    return sv


def _ntype_label(t):
    labels = {'urgencias': 'Urgencias', 'evolucion': 'Evolucion Clinica', 'referencia': 'Referencia',
              'interconsulta': 'Interconsulta', 'preoperatoria': 'Pre-Op', 'preanestesica': 'Pre-Anestesica',
              'postoperatoria': 'Post-Op', 'postanestesica': 'Post-Anestesica', 'egreso': 'Egreso',
              'consulta': 'SOAP', 'cura_heridas': 'Curacion Heridas'}
    return labels.get(t, t)


# ── SOAP Note ───────────────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota", methods=["GET", "POST"])
@login_required
def nueva_nota(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type=request.form.get('tipo', 'consulta'),
                         subjetivo=request.form.get('subjetivo'), objetivo=request.form.get('objetivo'),
                         assessment=request.form.get('assessment'), plan=request.form.get('plan'),
                         cie10_codes=','.join(request.form.getlist('cie10_codes')), doctor=request.form.get('doctor', current_user.nombre),
                         lugar=request.form.get('lugar'))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota SOAP guardada' + (': ' + n.subjetivo[:60] if n.subjetivo else ''))
        flash('Nota guardada', 'success')
        return redirect('/paciente/' + str(id))
    cie_opts = ''
    for c in CIE10.query.order_by(CIE10.codigo).all():
        cie_opts += '<option value="' + c.codigo + '">' + c.codigo + ' - ' + c.descripcion[:80] + '</option>'
    html = '<div class="header-bar"><h1>Nota SOAP - ' + p.nombre + ' ' + str(p.apellidos or '') + '</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Tipo</label><select name="tipo"><option value="consulta">Consulta</option><option value="seguimiento">Seguimiento</option><option value="procedimiento">Procedimiento</option></select></div>'
    html += '<div><label>Lugar</label><input name="lugar"></div></div>'
    html += '<div><label>CIE-10 (Ctrl+clic para multiple)</label><select name="cie10_codes" multiple size="5" style="height:auto;min-height:100px">' + cie_opts + '</select></div>'
    html += '<div><label>S - Subjetivo</label><textarea name="subjetivo" style="min-height:80px"></textarea></div>'
    html += '<div><label>O - Objetivo</label><textarea name="objetivo" style="min-height:80px"></textarea></div>'
    html += '<div><label>A - Assessment</label><textarea name="assessment" style="min-height:80px"></textarea></div>'
    html += '<div><label>P - Plan</label><textarea name="plan" style="min-height:80px"></textarea></div>'
    html += '<div><label>Doctor</label><input name="doctor" value="' + current_user.nombre + '"></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)


@clinical_notes_bp.route("/nota/<int:id>")
@login_required
def ver_nota(id):
    n = ClinicalNote.query.get_or_404(id)
    p = n.patient
    html = '<div class="header-bar"><div><h1>Nota SOAP</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + ' - ' + n.created_at.strftime('%d/%m/%Y %H:%M') + ' - CIE-10: ' + str(n.cie10_codes or '-') + '</div></div>'
    html += '<div class="flex"><a href="' + url_for('clinical_notes.editar_nota', nid=n.id) + '" class="btn btn-sm btn-outline">Editar</a><a href="/paciente/' + str(p.id) + '" class="btn btn-outline"><- Paciente</a></div>'
    for label, field in [('S - Subjetivo', n.subjetivo), ('O - Objetivo', n.objetivo), ('A - Assessment', n.assessment), ('P - Plan', n.plan)]:
        html += '<div class="card"><h2>' + label + '</h2><p>' + str(field or '-') + '</p></div>'
    return render_content(html)


# ── NOM-004 Urgencias ──────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota-urgencias", methods=["GET", "POST"])
@login_required
def nota_urgencias(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='urgencias',
                         motivo_ingreso=request.form.get('motivo_ingreso'),
                         subjetivo=request.form.get('subjetivo'), objetivo=request.form.get('objetivo'),
                         assessment=request.form.get('assessment'), plan=request.form.get('plan'),
                         servicio=request.form.get('servicio'), destino=request.form.get('destino'),
                         doctor=request.form.get('doctor', current_user.nombre), cedula=request.form.get('cedula'),
                         cie10_codes=','.join(request.form.getlist('cie10_codes')),
                         hora_ingreso=datetime.strptime(request.form.get('hora_ingreso', '00:00'), '%H:%M').time() if request.form.get('hora_ingreso') else None,
                         tension_arterial=request.form.get('tension_arterial'), frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'),
                         frecuencia_respiratoria=request.form.get('frecuencia_respiratoria'), temperatura=request.form.get('temperatura'),
                         saturacion=request.form.get('saturacion'), lugar=request.form.get('lugar'))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota de Urgencias guardada' + (': ' + (n.motivo_ingreso or n.subjetivo or '')[:60] if (n.motivo_ingreso or n.subjetivo) else ''))
        flash('Nota de Urgencias guardada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Nota de Urgencias (NU) - NOM-004 8.1</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<form method="POST"><div class="grid-2">'
    html += '<div><label>Servicio</label><select name="servicio"><option>Urgencias</option><option>Hospitalizacion</option><option>Consulta</option></select></div>'
    html += '<div><label>Hora de Ingreso</label><input type="time" name="hora_ingreso" value="' + datetime.now().strftime('%H:%M') + '"></div>'
    html += '</div><label>Motivo de Ingreso</label><textarea name="motivo_ingreso" rows="2" required></textarea>'
    html += '<div class="grid-2"><div><label>Subjetivo (interrogatorio)</label><textarea name="subjetivo" rows="4"></textarea></div>'
    html += '<div><label>Objetivo (exploracion)</label><textarea name="objetivo" rows="4"></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Diagnostico (Assessment)</label><textarea name="assessment" rows="3" required></textarea></div>'
    html += '<div><label>Plan / Tratamiento</label><textarea name="plan" rows="3" required></textarea></div></div>'
    html += _sig_card({})
    html += '<div class="grid-2"><div><label>Destino del paciente</label><select name="destino"><option>Observacion</option><option>Hospitalizacion</option><option>Domicilio</option><option>Referencia a otro hospital</option><option>Defuncion</option></select></div>'
    html += '<div><label>Lugar de atencion</label><input name="lugar" placeholder="Hospital, Clinica"></div></div>'
    html += '<div class="grid-2"><div><label>Medico</label><input name="doctor" value="' + current_user.nombre + '"></div><div><label>Cedula Profesional</label><input name="cedula" placeholder="12345678"></div></div>'
    html += '<div><label>CIE-10 (multi-select)</label><select name="cie10_codes" multiple size="5">' + _cie_opts() + '</select></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota de Urgencias')


# ── Evolucion ──────────────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota-evolucion", methods=["GET", "POST"])
@login_required
def nota_evolucion(id):
    p = Patient.query.get_or_404(id)
    tipo = request.args.get('tipo') or request.form.get('tipo_nota')

    # Show type selector if no tipo specified
    if request.method == "GET" and not tipo:
        html = '<div class="header-bar"><h1>Nota de Evolucion</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
        html += '<div class="grid-2" style="max-width:600px;margin:2rem auto">'
        html += '<a href="' + url_for('clinical_notes.nota_evolucion', id=id, tipo='clinica') + '" class="card" style="display:block;text-align:center;padding:2rem;cursor:pointer;text-decoration:none;color:inherit;border:2px solid #1976d2;border-radius:8px">'
        html += '<div style="font-size:2rem;margin-bottom:0.5rem;opacity:0.5">&#9750;</div>'
        html += '<h3>Nota de Evolucion Clinica</h3>'
        html += '<p style="color:#666;font-size:0.9rem">Formato SOAP para consulta medica de evolucion</p></a>'
        html += '<a href="' + url_for('clinical_notes.nota_evolucion', id=id, tipo='heridas') + '" class="card" style="display:block;text-align:center;padding:2rem;cursor:pointer;text-decoration:none;color:inherit;border:2px solid #e65100;border-radius:8px">'
        html += '<div style="font-size:2rem;margin-bottom:0.5rem;opacity:0.5">&#9679;</div>'
        html += '<h3>Nota de Heridas - Curacion</h3>'
        html += '<p style="color:#666;font-size:0.9rem">Registro de curacion por herida: aspecto, materiales y plan</p></a></div>'
        return render_content(html, 'Tipo de Nota de Evolucion')

    if tipo == 'heridas':
        return _form_cura_heridas(p)

    # ── Clinica (default) ──
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='evolucion',
                         subjetivo=request.form.get('evolucion'), objetivo=request.form.get('exploracion'),
                         assessment=request.form.get('assessment'), plan=request.form.get('plan'),
                         doctor=request.form.get('doctor', current_user.nombre), lugar=request.form.get('lugar'),
                         tension_arterial=request.form.get('tension_arterial'),
                         frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'),
                         frecuencia_respiratoria=request.form.get('frecuencia_respiratoria'),
                         temperatura=request.form.get('temperatura'),
                         saturacion=request.form.get('saturacion'),
                         cie10_codes=','.join(request.form.getlist('cie10_codes')))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota de Evolucion Clinica guardada' + (': ' + str(n.subjetivo or '')[:60] if n.subjetivo else ''))
        flash('Nota de Evolucion Clinica guardada', 'success')
        return redirect('/paciente/' + str(id))
    # Collect previous diagnoses from all past clinical notes
    prev_dx = set()
    for note in p.clinical_notes:
        if note.cie10_codes:
            for code in note.cie10_codes.split(','):
                code = code.strip()
                if code:
                    prev_dx.add(code)
    html = '<div class="header-bar"><h1>Nota de Evolucion Clinica (SOAP)</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Evolucion / Subjetivo</label><textarea name="evolucion" rows="5" required></textarea></div>'
    html += '<div><label>Exploracion Fisica / Objetivo</label><textarea name="exploracion" rows="5" required></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Evaluacion / Assessment</label><textarea name="assessment" rows="3"></textarea></div>'
    html += '<div><label>Plan</label><textarea name="plan" rows="3"></textarea></div></div>'
    html += _sig_card({})
    html += '<div class="grid-2"><div><label>Medico</label><input name="doctor" value="' + current_user.nombre + '"></div>'
    html += '<div><label>Lugar</label><input name="lugar" placeholder="Servicio / Area"></div></div>'
    html += '<div><label>CIE-10</label><select name="cie10_codes" multiple size="3">' + _cie_opts(prev_dx) + '</select>'
    if prev_dx:
        html += '<small style="color:#1976d2">&#10003; ' + str(len(prev_dx)) + ' diagnostico(s) previo(s) pre-seleccionado(s)</small></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota de Evolucion Clinica')


def _form_cura_heridas(p):
    """Render and handle the wound care (curacion de heridas) form."""
    id = p.id
    if request.method == "POST":
        wounds_data = []
        for key, val in request.form.items():
            if key.startswith('wound_aspect_'):
                wid = key.replace('wound_aspect_', '')
                wounds_data.append({
                    'wound_id': int(wid),
                    'aspecto': val,
                    'curacion': request.form.get('wound_curacion_' + wid, ''),
                    'plan_herida': request.form.get('wound_plan_' + wid, ''),
                })
        n = ClinicalNote(patient_id=id, nota_type='cura_heridas',
                         wound_data=json.dumps(wounds_data, ensure_ascii=False),
                         cura_materiales=request.form.get('cura_materiales'),
                         plan=request.form.get('plan_general'),
                         doctor=request.form.get('doctor', current_user.nombre),
                         lugar=request.form.get('lugar'),
                         cie10_codes=','.join(request.form.getlist('cie10_codes')))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota de Curacion de Heridas guardada' + (' - ' + str(n.cura_materiales or '')[:60] if n.cura_materiales else ''))
        flash('Nota de Curacion de Heridas guardada', 'success')
        return redirect('/paciente/' + str(id))

    active_wounds = Wound.query.filter_by(patient_id=id, activa=True).all()
    if not active_wounds:
        flash('Este paciente no tiene heridas activas. Registre una herida primero.', 'warning')
        return redirect('/paciente/' + str(id))

    html = '<div class="header-bar"><h1>Nota de Heridas - Curacion</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<form method="POST"><input type="hidden" name="tipo_nota" value="heridas">'

    for w in active_wounds:
        html += '<div class="card" style="border-left:4px solid #e65100">'
        html += '<h3>' + str(w.tipo) + ' - ' + str(w.localizacion) + ' <span style="font-weight:normal;font-size:0.85rem;color:#888">[' + str(w.tamano or '-') + ']</span></h3>'
        html += '<div><label>Aspecto de la herida (como se veia)</label>'
        html += '<textarea name="wound_aspect_' + str(w.id) + '" rows="3" placeholder="Tejido, exudado, color, tamano, bordes..."></textarea></div>'
        html += '<div><label>Curacion realizada (materiales, tecnicas)</label>'
        html += '<textarea name="wound_curacion_' + str(w.id) + '" rows="3" placeholder="Solucion, gasa, apelina, vendaje..."></textarea></div>'
        html += '<div><label>Plan para esta lesion</label>'
        html += '<textarea name="wound_plan_' + str(w.id) + '" rows="2" placeholder="Continuar curaciones, cambio de terapia, referir..."></textarea></div>'
        html += '</div>'

    html += '<div class="card">'
    html += '<div><label>Materiales generales utilizados</label>'
    html += '<textarea name="cura_materiales" rows="3" placeholder="Lista de materiales usados en la curacion..."></textarea></div>'
    html += '<div><label>Plan general / observaciones</label>'
    html += '<textarea name="plan_general" rows="3" placeholder="Plan general, indicaciones, nota evolutiva..."></textarea></div>'
    prev_dx = set()
    for note in p.clinical_notes:
        if note.cie10_codes:
            for code in note.cie10_codes.split(','):
                code = code.strip()
                if code:
                    prev_dx.add(code)
    html += '<div><label>CIE-10</label><select name="cie10_codes" multiple size="3">' + _cie_opts(prev_dx) + '</select>'
    if prev_dx:
        html += '<small style="color:#1976d2">&#10003; ' + str(len(prev_dx)) + ' diagnostico(s) previo(s) pre-seleccionado(s)</small></div>'
    html += '<div class="grid-2" style="margin-top:1rem"><div><label>Medico</label><input name="doctor" value="' + current_user.nombre + '"></div>'
    html += '<div><label>Lugar</label><input name="lugar" placeholder="Servicio / Area"></div></div>'
    html += '<div class="flex" style="margin-top:1rem"><button class="btn btn-primary">Guardar</button>'
    html += '<a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></div></form>'
    return render_content(html, 'Nota de Curacion de Heridas')


# ── Referencia ─────────────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota-referencia", methods=["GET", "POST"])
@login_required
def nota_referencia(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='referencia',
                         establecimiento_origen=request.form.get('establecimiento_origen'),
                         establecimiento_destino=request.form.get('establecimiento_destino'),
                         resumen_clinico=request.form.get('resumen_clinico'),
                         assessment=request.form.get('diagnostico'), plan=request.form.get('plan'),
                         doctor=request.form.get('doctor', current_user.nombre), cedula=request.form.get('cedula'))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota de Referencia guardada de ' + str(n.establecimiento_origen or '?') + ' a ' + str(n.establecimiento_destino or '?'))
        flash('Nota de Referencia guardada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Nota de Referencia/Traslado (NT) - NOM-004 8.3</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Establecimiento Origen</label><input name="establecimiento_origen" required></div>'
    html += '<div><label>Establecimiento Destino</label><input name="establecimiento_destino" required></div></div>'
    html += '<label>Resumen Clinico</label><textarea name="resumen_clinico" rows="4" required></textarea>'
    html += '<div class="grid-2"><div><label>Diagnostico</label><textarea name="diagnostico" rows="2"></textarea></div>'
    html += '<div><label>Plan de Tratamiento</label><textarea name="plan" rows="2"></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Medico</label><input name="doctor" value="' + current_user.nombre + '"></div>'
    html += '<div><label>Cedula</label><input name="cedula" placeholder="12345678"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota de Referencia')


# ── Interconsulta ──────────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota-interconsulta", methods=["GET", "POST"])
@login_required
def nota_interconsulta(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='interconsulta',
                         motivo_interconsulta=request.form.get('motivo_interconsulta'),
                         subjetivo=request.form.get('interrogatorio'), objetivo=request.form.get('exploracion'),
                         assessment=request.form.get('diagnostico'), sugerencias=request.form.get('sugerencias'),
                         doctor=request.form.get('doctor', current_user.nombre), lugar=request.form.get('servicio_solicitante'))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota de Interconsulta guardada' + (': ' + str(n.motivo_interconsulta or '')[:60] if n.motivo_interconsulta else ''))
        flash('Nota de Interconsulta guardada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Nota de Interconsulta - NOM-004 8.4</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<form method="POST"><label>Motivo de Interconsulta</label><textarea name="motivo_interconsulta" rows="2" required></textarea>'
    html += '<div class="grid-2"><div><label>Interrogatorio</label><textarea name="interrogatorio" rows="4"></textarea></div>'
    html += '<div><label>Exploracion</label><textarea name="exploracion" rows="4"></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Diagnostico</label><textarea name="diagnostico" rows="2"></textarea></div>'
    html += '<div><label>Sugerencias</label><textarea name="sugerencias" rows="2"></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Medico solicitante</label><input name="doctor" value="' + current_user.nombre + '"></div>'
    html += '<div><label>Servicio solicitante</label><input name="servicio_solicitante" placeholder="Ej: Cirugia, Medicina Interna"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota de Interconsulta')


# ── Pre-Operatoria ─────────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota-preoperatoria", methods=["GET", "POST"])
@login_required
def nota_preoperatoria(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='preoperatoria',
                         dx_quirurgico=request.form.get('dx_quirurgico'),
                         cirugia_propuesta=request.form.get('cirugia_propuesta'),
                         hallazgos_relevantes=request.form.get('hallazgos_relevantes'),
                         riesgos_quirurgicos=request.form.get('riesgos_quirurgicos'),
                         plan=request.form.get('alternativas'),
                         doctor=request.form.get('doctor', current_user.nombre),
                         tension_arterial=request.form.get('tension_arterial'),
                         frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'),
                         frecuencia_respiratoria=request.form.get('frecuencia_respiratoria'),
                         temperatura=request.form.get('temperatura'))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota Pre-Operatoria guardada' + (': ' + str(n.dx_quirurgico or '')[:60] if n.dx_quirurgico else ''))
        flash('Nota Pre-Operatoria guardada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Nota Pre-Operatoria (NPE-O) - NOM-004 8.5</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div><form method="POST">'
    html += '<div class="grid-2"><div><label>Diagnostico Quirurgico</label><textarea name="dx_quirurgico" rows="2" required></textarea></div><div><label>Cirugia Propuesta</label><textarea name="cirugia_propuesta" rows="2" required></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Hallazgos Relevantes</label><textarea name="hallazgos_relevantes" rows="3"></textarea></div><div><label>Riesgos Quirurgicos</label><textarea name="riesgos_quirurgicos" rows="3"></textarea></div></div>'
    html += '<label>Alternativas de Tratamiento</label><textarea name="alternativas" rows="2"></textarea>'
    html += _sig_card({})
    html += '<label>Medico</label><input name="doctor" value="' + current_user.nombre + '">'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota Pre-Operatoria')


# ── Pre-Anestesica ────────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota-preanestesica", methods=["GET", "POST"])
@login_required
def nota_preanestesica(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='preanestesica',
                         evaluacion_via_aerea=request.form.get('evaluacion_via_aerea'),
                         clasificacion_asa=request.form.get('clasificacion_asa'),
                         alergias=request.form.get('alergias'),
                         plan_anestesico=request.form.get('plan_anestesico'),
                         plan=request.form.get('medicamentos'),
                         doctor=request.form.get('doctor', current_user.nombre),
                         lugar=request.form.get('ayuno_horas'),
                         tension_arterial=request.form.get('tension_arterial'),
                         frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota Pre-Anestesica guardada')
        flash('Nota Pre-Anestesica guardada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Nota Pre-Anestesica (NPE-A) - NOM-004 8.6</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div><form method="POST">'
    html += '<div class="grid-3"><div><label>Via Aerea (Mallampati)</label><select name="evaluacion_via_aerea"><option>Mallampati I</option><option>Mallampati II</option><option>Mallampati III</option><option>Mallampati IV</option></select></div>'
    html += '<div><label>ASA</label><select name="clasificacion_asa"><option>ASA I</option><option>ASA II</option><option>ASA III</option><option>ASA IV</option><option>ASA V</option></select></div>'
    html += '<div><label>Ayuno (horas)</label><input name="ayuno_horas" placeholder="8"></div></div>'
    html += '<label>Alergias</label><textarea name="alergias" rows="2"></textarea>'
    html += '<div class="grid-2"><div><label>Plan Anestesico</label><textarea name="plan_anestesico" rows="3" required></textarea></div><div><label>Medicamentos</label><textarea name="medicamentos" rows="3"></textarea></div></div>'
    html += _sig_card({})
    html += '<label>Anestesiologo</label><input name="doctor" value="' + current_user.nombre + '">'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota Pre-Anestesica')


# ── Post-Operatoria ───────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota-postoperatoria", methods=["GET", "POST"])
@login_required
def nota_postoperatoria(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='postoperatoria',
                         procedimiento_realizado=request.form.get('procedimiento_realizado'),
                         hallazgos_relevantes=request.form.get('hallazgos'),
                         sangrado_estimado=request.form.get('sangrado_estimado'),
                         complicaciones=request.form.get('complicaciones'),
                         vendaje=request.form.get('vendaje'), drenajes=request.form.get('drenajes'),
                         indicaciones_post=request.form.get('indicaciones_post'),
                         doctor=request.form.get('doctor', current_user.nombre))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota Post-Operatoria guardada' + (': ' + str(n.procedimiento_realizado or '')[:60] if n.procedimiento_realizado else ''))
        flash('Nota Post-Operatoria guardada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Nota Post-Operatoria (NPO-Q) - NOM-004 8.7</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div><form method="POST">'
    html += '<div class="grid-2"><div><label>Procedimiento Realizado</label><textarea name="procedimiento_realizado" rows="2" required></textarea></div><div><label>Hallazgos</label><textarea name="hallazgos" rows="2"></textarea></div></div>'
    html += '<div class="grid-3"><div><label>Sangrado Estimado</label><input name="sangrado_estimado" placeholder="Ej: 200ml"></div><div><label>Vendaje</label><input name="vendaje" placeholder="Tipo de vendaje"></div><div><label>Drenajes</label><input name="drenajes" placeholder="Tipo/cantidad"></div></div>'
    html += '<label>Complicaciones</label><textarea name="complicaciones" rows="2"></textarea>'
    html += '<label>Indicaciones Post-Operatorias</label><textarea name="indicaciones_post" rows="3"></textarea>'
    html += '<label>Cirujano</label><input name="doctor" value="' + current_user.nombre + '">'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota Post-Operatoria')


# ── Post-Anestesica ───────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota-postanestesica", methods=["GET", "POST"])
@login_required
def nota_postanestesica(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='postanestesica',
                         tipo_anestesia=request.form.get('tipo_anestesia'),
                         medicamentos_anestesia=request.form.get('medicamentos_anestesia'),
                         recuperacion=request.form.get('recuperacion'),
                         plan=request.form.get('aldesp_recuperacion'),
                         tension_arterial=request.form.get('tension_arterial'),
                         frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'),
                         frecuencia_respiratoria=request.form.get('frecuencia_respiratoria'),
                         temperatura=request.form.get('temperatura'),
                         saturacion=request.form.get('saturacion'),
                         doctor=request.form.get('doctor', current_user.nombre))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota Post-Anestesica guardada')
        flash('Nota Post-Anestesica guardada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Nota Post-Anestesica (NPO-A) - NOM-004 8.8</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div><form method="POST">'
    html += '<div class="grid-2"><div><label>Tipo de Anestesia</label><select name="tipo_anestesia"><option>General</option><option>Regional</option><option>Local</option><option>Sedacion</option></select></div>'
    html += '<div><label>Recuperacion</label><select name="recuperacion"><option>Satisfactoria</option><option>Con complicaciones</option><option>En observacion</option></select></div></div>'
    html += '<label>Medicamentos Administrados</label><textarea name="medicamentos_anestesia" rows="3"></textarea>'
    html += _sig_card({})
    html += '<label>Aldrete al Egreso</label><textarea name="aldesp_recuperacion" rows="2" placeholder="Puntaje Aldrete: /10"></textarea>'
    html += '<label>Anestesiologo</label><input name="doctor" value="' + current_user.nombre + '">'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota Post-Anestesica')


# ── Egreso ────────────────────────────────────────────────────────────

@clinical_notes_bp.route("/paciente/<int:id>/nota-egreso", methods=["GET", "POST"])
@login_required
def nota_egreso(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='egreso',
                         fecha_ingreso=datetime.strptime(request.form['fecha_ingreso'], '%Y-%m-%d') if request.form.get('fecha_ingreso') else None,
                         fecha_egreso=datetime.strptime(request.form['fecha_egreso'], '%Y-%m-%d') if request.form.get('fecha_egreso') else date.today(),
                         dx_ingreso=request.form.get('dx_ingreso'),
                         assessment=request.form.get('dx_egreso'),
                         resumen_egreso=request.form.get('resumen_egreso'),
                         recomendaciones=request.form.get('recomendaciones'),
                         destino=request.form.get('destino'),
                         doctor=request.form.get('doctor', current_user.nombre),
                         cedula=request.form.get('cedula'),
                         cie10_codes=','.join(request.form.getlist('cie10_codes')))
        db.session.add(n)
        db.session.commit()
        append_seguimiento(p, 'Nota de Egreso guardada' + (': ' + str(n.assessment or '')[:60] if n.assessment else ''))
        flash('Nota de Egreso guardada', 'success')
        return redirect('/paciente/' + str(id))
    html = '<div class="header-bar"><h1>Nota de Egreso - NOM-004 8.9</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div><form method="POST">'
    html += '<div class="grid-2"><div><label>Fecha de Ingreso</label><input type="date" name="fecha_ingreso"></div><div><label>Fecha de Egreso</label><input type="date" name="fecha_egreso" value="' + date.today().isoformat() + '"></div></div>'
    html += '<div class="grid-2"><div><label>Diagnostico de Ingreso</label><textarea name="dx_ingreso" rows="3"></textarea></div><div><label>Diagnostico de Egreso</label><textarea name="dx_egreso" rows="3" required></textarea></div></div>'
    html += '<label>Resumen de Egreso</label><textarea name="resumen_egreso" rows="4" required></textarea>'
    html += '<div class="grid-2"><div><label>Recomendaciones</label><textarea name="recomendaciones" rows="3"></textarea></div>'
    html += '<div><label>Destino al Egreso</label><select name="destino"><option>Domicilio</option><option>Traslado a otro hospital</option><option>Defuncion</option><option>Alta voluntaria</option><option>Hospitalizacion domiciliaria</option></select></div></div>'
    html += '<div class="grid-2"><div><label>Medico</label><input name="doctor" value="' + current_user.nombre + '"></div><div><label>Cedula</label><input name="cedula" placeholder="12345678"></div></div>'
    html += '<div><label>CIE-10</label><select name="cie10_codes" multiple size="3">' + _cie_opts() + '</select></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nota de Egreso')


# ── Editar nota ────────────────────────────────────────────────────

@clinical_notes_bp.route("/nota/<int:nid>/editar", methods=["GET", "POST"])
@login_required
def editar_nota(nid):
    n = ClinicalNote.query.get_or_404(nid)
    p = n.patient
    if request.method == "POST":
        from app.utils import validate_csrf
        if not validate_csrf():
            flash('Token de seguridad invalido', 'error')
            return redirect(url_for('clinical_notes.editar_nota', nid=n.id))
        n.subjetivo = request.form.get('subjetivo', n.subjetivo)
        n.objetivo = request.form.get('objetivo', n.objetivo)
        n.assessment = request.form.get('assessment', n.assessment)
        n.plan = request.form.get('plan', n.plan)
        n.doctor = request.form.get('doctor', n.doctor)
        n.cedula = request.form.get('cedula', n.cedula)
        n.lugar = request.form.get('lugar', n.lugar)
        n.servicio = request.form.get('servicio', n.servicio)
        n.destino = request.form.get('destino', n.destino)
        n.cie10_codes = ','.join(request.form.getlist('cie10_codes'))
        n.tension_arterial = request.form.get('tension_arterial', n.tension_arterial)
        n.frecuencia_cardiaca = request.form.get('frecuencia_cardiaca', n.frecuencia_cardiaca)
        n.frecuencia_respiratoria = request.form.get('frecuencia_respiratoria', n.frecuencia_respiratoria)
        n.temperatura = request.form.get('temperatura', n.temperatura)
        n.saturacion = request.form.get('saturacion', n.saturacion)
        n.peso = request.form.get('peso', n.peso)
        # Type-specific
        if n.nota_type == 'urgencias':
            n.motivo_ingreso = request.form.get('motivo_ingreso', n.motivo_ingreso)
            n.hora_ingreso = datetime.strptime(request.form['hora_ingreso'], '%H:%M').time() if request.form.get('hora_ingreso') else n.hora_ingreso
        elif n.nota_type == 'referencia':
            n.establecimiento_origen = request.form.get('establecimiento_origen', n.establecimiento_origen)
            n.establecimiento_destino = request.form.get('establecimiento_destino', n.establecimiento_destino)
            n.resumen_clinico = request.form.get('resumen_clinico', n.resumen_clinico)
        elif n.nota_type == 'interconsulta':
            n.motivo_interconsulta = request.form.get('motivo_interconsulta', n.motivo_interconsulta)
            n.sugerencias = request.form.get('sugerencias', n.sugerencias)
        elif n.nota_type == 'preoperatoria':
            n.dx_quirurgico = request.form.get('dx_quirurgico', n.dx_quirurgico)
            n.cirugia_propuesta = request.form.get('cirugia_propuesta', n.cirugia_propuesta)
            n.hallazgos_relevantes = request.form.get('hallazgos_relevantes', n.hallazgos_relevantes)
            n.riesgos_quirurgicos = request.form.get('riesgos_quirurgicos', n.riesgos_quirurgicos)
        elif n.nota_type == 'preanestesica':
            n.evaluacion_via_aerea = request.form.get('evaluacion_via_aerea', n.evaluacion_via_aerea)
            n.clasificacion_asa = request.form.get('clasificacion_asa', n.clasificacion_asa)
            n.alergias = request.form.get('alergias', n.alergias)
            n.plan_anestesico = request.form.get('plan_anestesico', n.plan_anestesico)
        elif n.nota_type == 'postoperatoria':
            n.procedimiento_realizado = request.form.get('procedimiento_realizado', n.procedimiento_realizado)
            n.sangrado_estimado = request.form.get('sangrado_estimado', n.sangrado_estimado)
            n.complicaciones = request.form.get('complicaciones', n.complicaciones)
            n.vendaje = request.form.get('vendaje', n.vendaje)
            n.drenajes = request.form.get('drenajes', n.drenajes)
            n.indicaciones_post = request.form.get('indicaciones_post', n.indicaciones_post)
        elif n.nota_type == 'postanestesica':
            n.tipo_anestesia = request.form.get('tipo_anestesia', n.tipo_anestesia)
            n.medicamentos_anestesia = request.form.get('medicamentos_anestesia', n.medicamentos_anestesia)
            n.recuperacion = request.form.get('recuperacion', n.recuperacion)
        elif n.nota_type == 'egreso':
            if request.form.get('fecha_ingreso'):
                n.fecha_ingreso = datetime.strptime(request.form['fecha_ingreso'], '%Y-%m-%d')
            if request.form.get('fecha_egreso'):
                n.fecha_egreso = datetime.strptime(request.form['fecha_egreso'], '%Y-%m-%d')
            n.dx_ingreso = request.form.get('dx_ingreso', n.dx_ingreso)
            n.resumen_egreso = request.form.get('resumen_egreso', n.resumen_egreso)
            n.recomendaciones = request.form.get('recomendaciones', n.recomendaciones)
        elif n.nota_type == 'cura_heridas':
            wounds_data = []
            for key, val in request.form.items():
                if key.startswith('wound_aspect_'):
                    wid = key.replace('wound_aspect_', '')
                    wounds_data.append({
                        'wound_id': int(wid),
                        'aspecto': val,
                        'curacion': request.form.get('wound_curacion_' + wid, ''),
                        'plan_herida': request.form.get('wound_plan_' + wid, ''),
                    })
            n.wound_data = json.dumps(wounds_data, ensure_ascii=False)
            n.cura_materiales = request.form.get('cura_materiales', n.cura_materiales)
            n.plan = request.form.get('plan_general', n.plan)
        db.session.commit()
        flash('Nota actualizada', 'success')
        return redirect(url_for('clinical_notes.ver_nota_nom004', nid=n.id))

    ntype = n.nota_type or n.tipo or 'consulta'
    nlabel = _ntype_label(ntype)
    sel_codes = set(n.cie10_codes.split(',')) if n.cie10_codes else set()
    html = '<div class="header-bar"><h1>Editar ' + nlabel + ' - ' + p.nombre + ' ' + str(p.apellidos or '') + '</h1></div>'
    html += '<div class="card"><form method="POST">'
    html += '<input type="hidden" name="_csrf_token" value="' + generate_csrf_token() + '">'
    if ntype == 'consulta':
        html += '<div class="grid-2"><div><label>Subjetivo</label><textarea name="subjetivo" rows="5">' + str(n.subjetivo or '') + '</textarea></div>'
        html += '<div><label>Objetivo</label><textarea name="objetivo" rows="5">' + str(n.objetivo or '') + '</textarea></div></div>'
        html += '<div class="grid-2"><div><label>Assessment</label><textarea name="assessment" rows="3">' + str(n.assessment or '') + '</textarea></div>'
        html += '<div><label>Plan</label><textarea name="plan" rows="3">' + str(n.plan or '') + '</textarea></div></div>'
    elif ntype == 'urgencias':
        html += '<div class="grid-2"><div><label>Motivo Ingreso</label><textarea name="motivo_ingreso" rows="2">' + str(n.motivo_ingreso or '') + '</textarea></div>'
        html += '<div><label>Hora Ingreso</label><input type="time" name="hora_ingreso" value="' + (n.hora_ingreso.strftime('%H:%M') if n.hora_ingreso else '') + '"></div></div>'
        html += '<div class="grid-2"><div><label>Interrogatorio</label><textarea name="subjetivo" rows="4">' + str(n.subjetivo or '') + '</textarea></div>'
        html += '<div><label>Exploracion</label><textarea name="objetivo" rows="4">' + str(n.objetivo or '') + '</textarea></div></div>'
        html += '<div class="grid-2"><div><label>Diagnostico</label><textarea name="assessment" rows="3">' + str(n.assessment or '') + '</textarea></div>'
        html += '<div><label>Plan</label><textarea name="plan" rows="3">' + str(n.plan or '') + '</textarea></div></div>'
    elif ntype == 'evolucion':
        html += '<div class="grid-2"><div><label>Evolucion</label><textarea name="subjetivo" rows="5">' + str(n.subjetivo or '') + '</textarea></div>'
        html += '<div><label>Exploracion Fisica</label><textarea name="objetivo" rows="5">' + str(n.objetivo or '') + '</textarea></div></div>'
        html += '<div class="grid-2"><div><label>Evaluacion</label><textarea name="assessment" rows="3">' + str(n.assessment or '') + '</textarea></div>'
        html += '<div><label>Plan</label><textarea name="plan" rows="3">' + str(n.plan or '') + '</textarea></div></div>'
    elif ntype == 'referencia':
        html += '<div class="grid-2"><div><label>Est. Origen</label><input name="establecimiento_origen" value="' + str(n.establecimiento_origen or '') + '"></div>'
        html += '<div><label>Est. Destino</label><input name="establecimiento_destino" value="' + str(n.establecimiento_destino or '') + '"></div></div>'
        html += '<label>Resumen Clinico</label><textarea name="resumen_clinico" rows="4">' + str(n.resumen_clinico or '') + '</textarea>'
        html += '<div class="grid-2"><div><label>Diagnostico</label><textarea name="assessment" rows="2">' + str(n.assessment or '') + '</textarea></div>'
        html += '<div><label>Plan</label><textarea name="plan" rows="2">' + str(n.plan or '') + '</textarea></div></div>'
    elif ntype == 'interconsulta':
        html += '<label>Motivo</label><textarea name="motivo_interconsulta" rows="2">' + str(n.motivo_interconsulta or '') + '</textarea>'
        html += '<div class="grid-2"><div><label>Interrogatorio</label><textarea name="subjetivo" rows="4">' + str(n.subjetivo or '') + '</textarea></div>'
        html += '<div><label>Exploracion</label><textarea name="objetivo" rows="4">' + str(n.objetivo or '') + '</textarea></div></div>'
        html += '<div class="grid-2"><div><label>Diagnostico</label><textarea name="assessment" rows="2">' + str(n.assessment or '') + '</textarea></div>'
        html += '<div><label>Sugerencias</label><textarea name="sugerencias" rows="2">' + str(n.sugerencias or '') + '</textarea></div></div>'
    elif ntype == 'preoperatoria':
        html += '<div class="grid-2"><div><label>Dx Quirurgico</label><textarea name="dx_quirurgico" rows="2">' + str(n.dx_quirurgico or '') + '</textarea></div>'
        html += '<div><label>Cirugia</label><textarea name="cirugia_propuesta" rows="2">' + str(n.cirugia_propuesta or '') + '</textarea></div></div>'
        html += '<div class="grid-2"><div><label>Hallazgos</label><textarea name="hallazgos_relevantes" rows="3">' + str(n.hallazgos_relevantes or '') + '</textarea></div>'
        html += '<div><label>Riesgos</label><textarea name="riesgos_quirurgicos" rows="3">' + str(n.riesgos_quirurgicos or '') + '</textarea></div></div>'
    elif ntype == 'preanestesica':
        html += '<div class="grid-3"><div><label>Via Aerea</label><select name="evaluacion_via_aerea"><option>-</option><option' + (' selected' if n.evaluacion_via_aerea == 'Mallampati I' else '') + '>Mallampati I</option><option' + (' selected' if n.evaluacion_via_aerea == 'Mallampati II' else '') + '>Mallampati II</option><option' + (' selected' if n.evaluacion_via_aerea == 'Mallampati III' else '') + '>Mallampati III</option><option' + (' selected' if n.evaluacion_via_aerea == 'Mallampati IV' else '') + '>Mallampati IV</option></select></div>'
        html += '<div><label>ASA</label><select name="clasificacion_asa"><option>-</option><option' + (' selected' if n.clasificacion_asa == 'ASA I' else '') + '>ASA I</option><option' + (' selected' if n.clasificacion_asa == 'ASA II' else '') + '>ASA II</option><option' + (' selected' if n.clasificacion_asa == 'ASA III' else '') + '>ASA III</option><option' + (' selected' if n.clasificacion_asa == 'ASA IV' else '') + '>ASA IV</option><option' + (' selected' if n.clasificacion_asa == 'ASA V' else '') + '>ASA V</option></select></div>'
        html += '<div><label>Alergias</label><textarea name="alergias" rows="2">' + str(n.alergias or '') + '</textarea></div></div>'
        html += '<div class="grid-2"><div><label>Plan Anestesico</label><textarea name="plan_anestesico" rows="3">' + str(n.plan_anestesico or '') + '</textarea></div>'
        html += '<div><label>Medicamentos</label><textarea name="plan" rows="3">' + str(n.plan or '') + '</textarea></div></div>'
    elif ntype == 'postoperatoria':
        html += '<div class="grid-2"><div><label>Procedimiento</label><textarea name="procedimiento_realizado" rows="2">' + str(n.procedimiento_realizado or '') + '</textarea></div>'
        html += '<div><label>Hallazgos</label><textarea name="hallazgos_relevantes" rows="2">' + str(n.hallazgos_relevantes or '') + '</textarea></div></div>'
        html += '<div class="grid-3"><div><label>Sangrado</label><input name="sangrado_estimado" value="' + str(n.sangrado_estimado or '') + '"></div>'
        html += '<div><label>Vendaje</label><input name="vendaje" value="' + str(n.vendaje or '') + '"></div>'
        html += '<div><label>Drenajes</label><input name="drenajes" value="' + str(n.drenajes or '') + '"></div></div>'
        html += '<label>Complicaciones</label><textarea name="complicaciones" rows="2">' + str(n.complicaciones or '') + '</textarea>'
        html += '<label>Indicaciones Post-Op</label><textarea name="indicaciones_post" rows="3">' + str(n.indicaciones_post or '') + '</textarea>'
    elif ntype == 'postanestesica':
        html += '<div class="grid-2"><div><label>Tipo Anestesia</label><select name="tipo_anestesia"><option>-</option><option' + (' selected' if n.tipo_anestesia == 'General' else '') + '>General</option><option' + (' selected' if n.tipo_anestesia == 'Regional' else '') + '>Regional</option><option' + (' selected' if n.tipo_anestesia == 'Local' else '') + '>Local</option><option' + (' selected' if n.tipo_anestesia == 'Sedacion' else '') + '>Sedacion</option></select></div>'
        html += '<div><label>Recuperacion</label><select name="recuperacion"><option>-</option><option' + (' selected' if n.recuperacion == 'Satisfactoria' else '') + '>Satisfactoria</option><option' + (' selected' if n.recuperacion == 'Con complicaciones' else '') + '>Con complicaciones</option><option' + (' selected' if n.recuperacion == 'En observacion' else '') + '>En observacion</option></select></div></div>'
        html += '<label>Medicamentos</label><textarea name="medicamentos_anestesia" rows="3">' + str(n.medicamentos_anestesia or '') + '</textarea>'
        html += '<label>Aldrete</label><textarea name="plan" rows="2">' + str(n.plan or '') + '</textarea>'
    elif ntype == 'egreso':
        html += '<div class="grid-2"><div><label>Fec. Ingreso</label><input type="date" name="fecha_ingreso" value="' + (n.fecha_ingreso.isoformat() if n.fecha_ingreso else '') + '"></div>'
        html += '<div><label>Fec. Egreso</label><input type="date" name="fecha_egreso" value="' + (n.fecha_egreso.isoformat() if n.fecha_egreso else '') + '"></div></div>'
        html += '<div class="grid-2"><div><label>Dx Ingreso</label><textarea name="dx_ingreso" rows="3">' + str(n.dx_ingreso or '') + '</textarea></div>'
        html += '<div><label>Dx Egreso</label><textarea name="assessment" rows="3">' + str(n.assessment or '') + '</textarea></div></div>'
        html += '<label>Resumen</label><textarea name="resumen_egreso" rows="4">' + str(n.resumen_egreso or '') + '</textarea>'
        html += '<div class="grid-2"><div><label>Recomendaciones</label><textarea name="recomendaciones" rows="3">' + str(n.recomendaciones or '') + '</textarea></div>'
        html += '<div><label>Destino</label><select name="destino"><option value="">-</option><option' + (' selected' if n.destino == 'Domicilio' else '') + '>Domicilio</option><option' + (' selected' if n.destino == 'Traslado' else '') + '>Traslado</option><option' + (' selected' if n.destino == 'Defuncion' else '') + '>Defuncion</option></select></div></div>'
    elif ntype == 'cura_heridas':
        wdata = json.loads(n.wound_data) if n.wound_data else []
        wdata_by_id = {str(d['wound_id']): d for d in wdata}
        for w in Wound.query.filter_by(patient_id=p.id, activa=True).all():
            wd = wdata_by_id.get(str(w.id), {})
            html += '<div class="card" style="border-left:4px solid #e65100">'
            html += '<h3>' + str(w.tipo) + ' - ' + str(w.localizacion) + ' <span style="font-weight:normal;font-size:0.85rem;color:#888">[' + str(w.tamano or '-') + ']</span></h3>'
            html += '<div><label>Aspecto de la herida</label>'
            html += '<textarea name="wound_aspect_' + str(w.id) + '" rows="3">' + str(wd.get('aspecto', '') or '') + '</textarea></div>'
            html += '<div><label>Curacion realizada</label>'
            html += '<textarea name="wound_curacion_' + str(w.id) + '" rows="3">' + str(wd.get('curacion', '') or '') + '</textarea></div>'
            html += '<div><label>Plan para esta lesion</label>'
            html += '<textarea name="wound_plan_' + str(w.id) + '" rows="2">' + str(wd.get('plan_herida', '') or '') + '</textarea></div>'
            html += '</div>'
        html += '<div class="card">'
        html += '<div><label>Materiales generales utilizados</label>'
        html += '<textarea name="cura_materiales" rows="3">' + str(n.cura_materiales or '') + '</textarea></div>'
        html += '<div><label>Plan general / observaciones</label>'
        html += '<textarea name="plan_general" rows="3">' + str(n.plan or '') + '</textarea></div></div>'
    # Signos vitales
    html += _sig_card({
        'tension_arterial': n.tension_arterial, 'frecuencia_cardiaca': n.frecuencia_cardiaca,
        'frecuencia_respiratoria': n.frecuencia_respiratoria, 'temperatura': n.temperatura,
        'saturacion': n.saturacion, 'peso': n.peso,
    })
    html += '<div class="grid-2"><div><label>Medico</label><input name="doctor" value="' + str(n.doctor or current_user.nombre) + '"></div>'
    html += '<div><label>Cedula</label><input name="cedula" value="' + str(n.cedula or '') + '"></div></div>'
    html += '<div><label>CIE-10</label><select name="cie10_codes" multiple size="4">' + _cie_opts(sel_codes) + '</select></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar cambios</button>'
    html += '<a href="' + url_for('clinical_notes.ver_nota_nom004', nid=n.id) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Editar ' + nlabel)


# ── View any NOM-004 note ────────────────────────────────────────────

@clinical_notes_bp.route("/nota/<int:nid>")
@login_required
def ver_nota_nom004(nid):
    n = ClinicalNote.query.get_or_404(nid)
    p = n.patient
    ntype = _ntype_label(n.nota_type or n.tipo or "consulta")
    details = '<div class="card"><h2>' + ntype + '</h2>'
    if n.nota_type == 'urgencias':
        details += '<p><strong>Servicio:</strong> ' + str(n.servicio or '-') + ' | <strong>Hora ingreso:</strong> ' + str(n.hora_ingreso or '-') + '</p>'
        details += '<p><strong>Motivo:</strong> ' + str(n.motivo_ingreso or '-') + '</p>'
        if n.subjetivo: details += '<p><strong>Interrogatorio:</strong> ' + n.subjetivo + '</p>'
        if n.objetivo: details += '<p><strong>Exploracion:</strong> ' + n.objetivo + '</p>'
        if n.assessment: details += '<p><strong>Diagnostico:</strong> ' + n.assessment + '</p>'
        if n.plan: details += '<p><strong>Plan:</strong> ' + n.plan + '</p>'
        if n.destino: details += '<p><strong>Destino:</strong> ' + n.destino + '</p>'
    elif n.nota_type == 'referencia':
        details += '<p><strong>Origen:</strong> ' + str(n.establecimiento_origen or '-') + '</p><p><strong>Destino:</strong> ' + str(n.establecimiento_destino or '-') + '</p>'
        if n.resumen_clinico: details += '<p><strong>Resumen:</strong> ' + n.resumen_clinico + '</p>'
        if n.assessment: details += '<p><strong>Diagnostico:</strong> ' + n.assessment + '</p>'
    elif n.nota_type == 'interconsulta':
        if n.motivo_interconsulta: details += '<p><strong>Motivo:</strong> ' + n.motivo_interconsulta + '</p>'
        if n.subjetivo: details += '<p><strong>Interrogatorio:</strong> ' + n.subjetivo + '</p>'
        if n.objetivo: details += '<p><strong>Exploracion:</strong> ' + n.objetivo + '</p>'
        if n.sugerencias: details += '<p><strong>Sugerencias:</strong> ' + n.sugerencias + '</p>'
    elif n.nota_type == 'preoperatoria':
        if n.dx_quirurgico: details += '<p><strong>Dx Quirurgico:</strong> ' + n.dx_quirurgico + '</p>'
        if n.cirugia_propuesta: details += '<p><strong>Cirugia:</strong> ' + n.cirugia_propuesta + '</p>'
        if n.hallazgos_relevantes: details += '<p><strong>Hallazgos:</strong> ' + n.hallazgos_relevantes + '</p>'
        if n.riesgos_quirurgicos: details += '<p><strong>Riesgos:</strong> ' + n.riesgos_quirurgicos + '</p>'
    elif n.nota_type == 'preanestesica':
        details += '<p><strong>Via aerea:</strong> ' + str(n.evaluacion_via_aerea or '-') + ' | <strong>ASA:</strong> ' + str(n.clasificacion_asa or '-') + '</p>'
        if n.alergias: details += '<p><strong>Alergias:</strong> ' + n.alergias + '</p>'
        if n.plan_anestesico: details += '<p><strong>Plan anestesico:</strong> ' + n.plan_anestesico + '</p>'
    elif n.nota_type == 'postoperatoria':
        if n.procedimiento_realizado: details += '<p><strong>Procedimiento:</strong> ' + n.procedimiento_realizado + '</p>'
        if n.hallazgos_relevantes: details += '<p><strong>Hallazgos:</strong> ' + n.hallazgos_relevantes + '</p>'
        if n.sangrado_estimado: details += '<p><strong>Sangrado:</strong> ' + n.sangrado_estimado + '</p>'
        if n.complicaciones: details += '<p><strong>Complicaciones:</strong> ' + n.complicaciones + '</p>'
        if n.indicaciones_post: details += '<p><strong>Indicaciones:</strong> ' + n.indicaciones_post + '</p>'
    elif n.nota_type == 'postanestesica':
        details += '<p><strong>Anestesia:</strong> ' + str(n.tipo_anestesia or '-') + ' | <strong>Recuperacion:</strong> ' + str(n.recuperacion or '-') + '</p>'
        if n.medicamentos_anestesia: details += '<p><strong>Medicamentos:</strong> ' + n.medicamentos_anestesia + '</p>'
    elif n.nota_type == 'egreso':
        details += '<p><strong>Ingreso:</strong> ' + str(n.fecha_ingreso or '-') + ' | <strong>Egreso:</strong> ' + str(n.fecha_egreso or '-') + '</p>'
        if n.dx_ingreso: details += '<p><strong>Dx Ingreso:</strong> ' + n.dx_ingreso + '</p>'
        if n.assessment: details += '<p><strong>Dx Egreso:</strong> ' + n.assessment + '</p>'
        if n.resumen_egreso: details += '<p><strong>Resumen:</strong> ' + n.resumen_egreso + '</p>'
        if n.recomendaciones: details += '<p><strong>Recomendaciones:</strong> ' + n.recomendaciones + '</p>'
        if n.destino: details += '<p><strong>Destino:</strong> ' + n.destino + '</p>'
    elif n.nota_type == 'cura_heridas':
        if n.cura_materiales:
            details += '<p><strong>Materiales usados:</strong> ' + n.cura_materiales + '</p>'
        if n.wound_data:
            wdlist = json.loads(n.wound_data)
            for wd in wdlist:
                w = Wound.query.get(wd['wound_id'])
                wlabel = (w.tipo + ' - ' + w.localizacion) if w else 'Herida #' + str(wd['wound_id'])
                details += '<div class="card" style="border-left:4px solid #e65100;margin:0.5rem 0">'
                details += '<h3>' + wlabel + '</h3>'
                if wd.get('aspecto'): details += '<p><strong>Aspecto:</strong> ' + wd['aspecto'] + '</p>'
                if wd.get('curacion'): details += '<p><strong>Curacion:</strong> ' + wd['curacion'] + '</p>'
                if wd.get('plan_herida'): details += '<p><strong>Plan:</strong> ' + wd['plan_herida'] + '</p>'
                details += '</div>'
        if n.plan: details += '<p><strong>Plan general:</strong> ' + n.plan + '</p>'
    else:
        if n.subjetivo: details += '<p><strong>S:</strong> ' + n.subjetivo + '</p>'
        if n.objetivo: details += '<p><strong>O:</strong> ' + n.objetivo + '</p>'
        if n.assessment: details += '<p><strong>A:</strong> ' + n.assessment + '</p>'
        if n.plan: details += '<p><strong>P:</strong> ' + n.plan + '</p>'
    sv = ''
    for f in [('tension_arterial', 'TA'), ('frecuencia_cardiaca', 'FC'), ('frecuencia_respiratoria', 'FR'),
              ('temperatura', 'T'), ('saturacion', 'SpO2'), ('peso', 'Peso')]:
        v = getattr(n, f[0], None)
        if v: sv += '<span class="badge badge-info" style="margin:0.1rem">' + f[1] + ': ' + str(v) + '</span>'
    if sv: details += '<p>' + sv + '</p>'
    details += '<p><strong>Medico:</strong> ' + str(n.doctor or '-') + ' | <strong>Cedula:</strong> ' + str(n.cedula or '-') + '</p>'
    if n.cie10_codes: details += '<p><strong>CIE-10:</strong> ' + n.cie10_codes + '</p>'
    details += '<p><strong>Fecha:</strong> ' + n.created_at.strftime('%d/%m/%Y %H:%M') + '</p></div>'
    html = '<div class="header-bar"><h1>' + ntype + '</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div><div class="flex"><a href="' + url_for('clinical_notes.editar_nota', nid=n.id) + '" class="btn btn-sm btn-outline">Editar</a><a href="/paciente/' + str(p.id) + '" class="btn btn-outline">← Paciente</a></div></div>'
    html += details
    return render_content(html, ntype)
