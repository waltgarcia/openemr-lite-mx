"""Bariatria clinica (GLP-1) routes"""
from datetime import date, datetime
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required
from app.extensions import db
from app.models import Patient, BariatricPatient, BariatricMeasurement
from app.utils import render_content

bariatria_bp = Blueprint('bariatria', __name__, url_prefix='')


@bariatria_bp.route("/bariatria")
@login_required
def bariatria():
    bp_list = BariatricPatient.query.filter_by(activo=True).order_by(BariatricPatient.created_at.desc()).all()
    rows = ''
    for bp in bp_list:
        ult = BariatricMeasurement.query.filter_by(bariatric_id=bp.id).order_by(BariatricMeasurement.fecha.desc()).first()
        perdida = ''
        if ult and bp.peso_inicial:
            diff = bp.peso_inicial - ult.peso
            pct = (diff / bp.peso_inicial) * 100
            perdida = '-' + str(round(diff, 1)) + 'kg (' + str(round(pct, 1)) + '%)'
        rows += '<tr><td><a href="' + url_for('bariatria.bariatria_ver', bpid=bp.id) + '">' + bp.patient.nombre + ' ' + str(bp.patient.apellidos or '') + '</a></td>'
        rows += '<td>' + str(bp.medicamento or '-') + '</td><td>' + str(bp.dosis_actual or '-') + '</td>'
        rows += '<td>' + str(bp.peso_inicial or '-') + '</td><td style="color:' + ('#2e7d32' if perdida else '#888') + '">' + perdida + '</td>'
        rows += '<td>' + str(ult.fecha if ult else '-') + '</td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty">Sin pacientes en bariatria</td></tr>'
    html = '<div class="header-bar"><h1>🏥 Bariatria Clinica</h1><div class="sub">Seguimiento GLP-1</div><a href="' + url_for('bariatria.bariatria_nuevo') + '" class="btn btn-primary">+ Nuevo</a></div>'
    html += '<div class="card"><table><thead><tr><th>Paciente</th><th>Medicamento</th><th>Dosis</th><th>Peso inicial</th><th>Perdida</th><th>Ultima medicion</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html, 'Bariatria')


@bariatria_bp.route("/bariatria/nuevo", methods=["GET", "POST"])
@login_required
def bariatria_nuevo():
    opts = ''.join('<option value="' + str(p.id) + '">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</option>'
                   for p in Patient.query.order_by(Patient.nombre).all())
    if request.method == "POST":
        bp = BariatricPatient(patient_id=request.form['patient_id'],
                              peso_inicial=float(request.form.get('peso_inicial', 0) or 0),
                              peso_objetivo=float(request.form.get('peso_objetivo', 0) or 0),
                              talla=float(request.form.get('talla', 0) or 0),
                              imc_inicial=float(request.form.get('imc_inicial', 0) or 0),
                              circunferencia_cintura=float(request.form.get('circunferencia_cintura', 0) or 0),
                              medicamento=request.form.get('medicamento'),
                              dosis_inicial=request.form.get('dosis_inicial'),
                              dosis_actual=request.form.get('dosis_actual'),
                              frecuencia=request.form.get('frecuencia'),
                              diabetes=request.form.get('diabetes') == 'on',
                              hipertension=request.form.get('hipertension') == 'on',
                              dislipidemia=request.form.get('dislipidemia') == 'on',
                              otras_comorbilidades=request.form.get('otras_comorbilidades'),
                              notas_generales=request.form.get('notas_generales'))
        if request.form.get('fecha_inicio'):
            bp.fecha_inicio = datetime.strptime(request.form['fecha_inicio'], '%Y-%m-%d')
        db.session.add(bp)
        db.session.commit()
        flash('Paciente registrado en bariatria', 'success')
        return redirect(url_for('bariatria.bariatria_ver', bpid=bp.id))
    html = '<div class="header-bar"><h1>Nuevo Paciente Bariatria</h1></div><div class="card"><form method="POST" style="max-width:600px">'
    html += '<div class="grid-2"><div><label>Paciente</label><select name="patient_id" required>' + opts + '</select></div>'
    html += '<div><label>Medicamento GLP-1</label><select name="medicamento"><option>Ozempic (semaglutida)</option><option>Wegovy (semaglutida)</option><option>Mounjaro (tirzepatida)</option><option>Saxenda (liraglutida)</option><option>Victoza (liraglutida)</option><option>Rybelsus (semaglutida oral)</option><option>Trulicity (dulaglutida)</option><option>Otro</option></select></div>'
    html += '<div><label>Dosis inicial</label><input name="dosis_inicial" placeholder="Ej: 0.25mg"></div>'
    html += '<div><label>Dosis actual</label><input name="dosis_actual" placeholder="Ej: 0.5mg"></div>'
    html += '<div><label>Frecuencia</label><select name="frecuencia"><option>Semanal</option><option>Diario</option><option>Cada 2 semanas</option><option>Mensual</option></select></div>'
    html += '<div><label>Fecha de inicio</label><input type="date" name="fecha_inicio"></div>'
    html += '<div><label>Peso inicial (kg)</label><input type="number" step="0.1" name="peso_inicial"></div>'
    html += '<div><label>Peso objetivo (kg)</label><input type="number" step="0.1" name="peso_objetivo"></div>'
    html += '<div><label>Talla (cm)</label><input type="number" step="0.1" name="talla"></div>'
    html += '<div><label>IMC inicial</label><input type="number" step="0.1" name="imc_inicial"></div>'
    html += '<div><label>Circunferencia cintura (cm)</label><input type="number" step="0.1" name="circunferencia_cintura"></div></div>'
    html += '<div class="card"><h2>Comorbilidades</h2><div class="flex"><label><input type="checkbox" name="diabetes"> Diabetes</label>'
    html += '<label><input type="checkbox" name="hipertension"> Hipertension</label>'
    html += '<label><input type="checkbox" name="dislipidemia"> Dislipidemia</label></div>'
    html += '<label>Otras</label><textarea name="otras_comorbilidades" rows="2"></textarea></div>'
    html += '<label>Notas generales</label><textarea name="notas_generales" rows="2"></textarea>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/bariatria" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Nuevo Paciente')


@bariatria_bp.route("/bariatria/<int:bpid>")
@login_required
def bariatria_ver(bpid):
    bp = BariatricPatient.query.get_or_404(bpid)
    p = bp.patient
    mediciones = BariatricMeasurement.query.filter_by(bariatric_id=bpid).order_by(BariatricMeasurement.fecha).all()
    m_rows = ''
    chart_data = []
    for m in mediciones:
        eficacia = ''
        if bp.peso_inicial and m.peso:
            pct = ((bp.peso_inicial - m.peso) / bp.peso_inicial) * 100
            if pct >= 10: eficacia = '<span class="badge badge-active">Excelente</span>'
            elif pct >= 5: eficacia = '<span class="badge badge-info">Buena</span>'
            else: eficacia = '<span class="badge badge-pending">Moderada</span>'
        m_rows += '<tr><td>' + m.fecha.strftime('%d/%m/%Y') + '</td><td><strong>' + str(m.peso) + '</strong></td>'
        m_rows += '<td>' + str(m.imc or '') + '</td><td>' + str(m.hba1c or '') + '</td>'
        m_rows += '<td>' + str(m.glucosa_ayuno or '') + '</td><td>' + str(m.dosis or '') + '</td>'
        m_rows += '<td>' + eficacia + '</td><td>' + str(m.decision or '') + '</td></tr>'
        chart_data.append({'fecha': m.fecha.strftime('%d/%m'), 'peso': m.peso})
    if not m_rows:
        m_rows = '<tr><td colspan="8" class="empty">Sin mediciones</td></tr>'

    ult = mediciones[-1] if mediciones else None
    perdida_total = ''
    perdida_pct = 0
    if ult and bp.peso_inicial:
        diff = bp.peso_inicial - ult.peso
        perdida_pct = round((diff / bp.peso_inicial) * 100, 1)
        perdida_total = str(round(diff, 1)) + ' kg (' + str(perdida_pct) + '%)'

    metas = '<div class="stats"><div class="stat-card blue"><div class="num">' + str(bp.peso_inicial or '-') + '</div><div class="label">Peso inicial</div></div>'
    metas += '<div class="stat-card green"><div class="num">' + str(ult.peso if ult else '-') + '</div><div class="label">Peso actual</div></div>'
    metas += '<div class="stat-card orange"><div class="num">' + str(bp.peso_objetivo or '-') + '</div><div class="label">Meta</div></div>'
    if perdida_total:
        metas += '<div class="stat-card"><div class="num" style="color:' + ('#2e7d32' if perdida_pct >= 5 else '#e65100') + '">' + perdida_total + '</div><div class="label">Perdida total</div></div>'
    metas += '</div>'

    chart = ''
    if chart_data:
        max_w = max(d['peso'] for d in chart_data) + 5
        bars = ''
        for d in chart_data:
            h = max(3, (d['peso'] / max_w) * 100)
            bars += '<div style="display:flex;flex-direction:column;align-items:center;flex:1">'
            bars += '<div style="font-size:0.6rem;color:#555">' + str(d['peso']) + '</div>'
            bars += '<div style="width:100%;background:#0d3b66;height:' + str(h) + 'px;border-radius:3px 3px 0 0;min-height:10px"></div>'
            bars += '<div style="font-size:0.55rem;color:#888;margin-top:0.15rem">' + d['fecha'] + '</div></div>'
        chart = '<div class="card"><h2>📈 Evolucion de peso</h2><div style="display:flex;align-items:flex-end;gap:0.3rem;height:130px;padding:0.5rem;border-bottom:2px solid #ddd">' + bars + '</div></div>'

    soporte = ''
    if ult and bp.peso_inicial:
        semanas = len(mediciones)
        soporte = '<div class="card" style="background:#f0f7ff"><h2>💡 Recomendacion</h2>'
        if perdida_pct >= 5:
            soporte += '<p style="color:#2e7d32"><strong>✅ Respuesta adecuada:</strong> Perdida del ' + str(perdida_pct) + '% en ' + str(semanas) + ' mediciones.</p>'
        elif perdida_pct >= 3:
            soporte += '<p style="color:#e65100"><strong>⚠️ Respuesta moderada:</strong> Perdida del ' + str(perdida_pct) + '%.</p>'
        else:
            soporte += '<p style="color:#c62828"><strong>🔴 Respuesta insuficiente:</strong> Perdida del ' + str(perdida_pct) + '%.</p>'
        soporte += '</div>'

    info = '<div class="grid-2"><div><p><strong>Medicamento:</strong> ' + str(bp.medicamento or '-') + '</p>'
    info += '<p><strong>Dosis actual:</strong> ' + str(bp.dosis_actual or '-') + ' <strong>Frec:</strong> ' + str(bp.frecuencia or '-') + '</p>'
    info += '<p><strong>Inicio:</strong> ' + str(bp.fecha_inicio or '-') + '</p></div>'
    info += '<div><p><strong>Talla:</strong> ' + str(bp.talla or '-') + ' cm</p>'
    info += '<p><strong>IMC inicial:</strong> ' + str(bp.imc_inicial or '-') + '</p>'
    info += '<p><strong>Circ. cintura:</strong> ' + str(bp.circunferencia_cintura or '-') + ' cm</p>'
    info += '<p><strong>Peso objetivo:</strong> ' + str(bp.peso_objetivo or '-') + ' kg</p></div></div>'

    html = '<div class="header-bar"><h1>🏥 ' + p.nombre + ' ' + str(p.apellidos or '') + '</h1><div class="sub">GLP-1: ' + str(bp.medicamento or '-') + ' - Dosis: ' + str(bp.dosis_actual or '-') + '</div>'
    html += '<a href="' + url_for('bariatria.bariatria_medir', bpid=bpid) + '" class="btn btn-success">+ Medir</a>'
    html += '<a href="' + url_for('bariatria.bariatria_editar', bpid=bpid) + '" class="btn btn-outline">Editar</a>'
    html += '<a href="' + url_for('bariatria.bariatria_evaluacion', bpid=bpid) + '" class="btn btn-outline">Evaluacion Inicial</a>'
    html += '<a href="/bariatria" class="btn btn-outline">←</a></div>'
    html += metas + '<div class="card"><h2>Informacion</h2>' + info + '</div>' + soporte + chart
    html += '<div class="card"><h2>Mediciones</h2><table><thead><tr><th>Fecha</th><th>Peso</th><th>IMC</th><th>HbA1c</th><th>Glucosa</th><th>Dosis</th><th>Eficacia</th><th>Decision</th></tr></thead><tbody>' + m_rows + '</tbody></table>'
    html += '<a href="' + url_for('bariatria.bariatria_medir', bpid=bpid) + '" class="btn btn-success">+ Nueva medicion</a></div>'
    return render_content(html, 'Bariatria - ' + str(p.nombre))


@bariatria_bp.route("/bariatria/<int:bpid>/medir", methods=["GET", "POST"])
@login_required
def bariatria_medir(bpid):
    bp = BariatricPatient.query.get_or_404(bpid)
    p = bp.patient
    if request.method == "POST":
        m = BariatricMeasurement(bariatric_id=bpid,
                                 fecha=datetime.strptime(request.form['fecha'], '%Y-%m-%d') if request.form.get('fecha') else date.today(),
                                 peso=float(request.form.get('peso', 0)),
                                 imc=float(request.form.get('imc', 0) or 0),
                                 circunferencia_cintura=float(request.form.get('circunferencia_cintura', 0) or 0),
                                 presion_arterial=request.form.get('presion_arterial'),
                                 hba1c=float(request.form.get('hba1c', 0) or 0),
                                 glucosa_ayuno=float(request.form.get('glucosa_ayuno', 0) or 0),
                                 colesterol_total=float(request.form.get('colesterol_total', 0) or 0),
                                 trigliceridos=float(request.form.get('trigliceridos', 0) or 0),
                                 dosis=request.form.get('dosis'),
                                 cambio_dosis=request.form.get('cambio_dosis'),
                                 nauseas=request.form.get('nauseas'), vomito=request.form.get('vomito'),
                                 diarrea=request.form.get('diarrea'), estreñimiento=request.form.get('estreñimiento'),
                                 dolor_abdominal=request.form.get('dolor_abdominal'), cefalea=request.form.get('cefalea'),
                                 fatiga=request.form.get('fatiga'), otros_efectos=request.form.get('otros_efectos'),
                                 dosis_perdidas=int(request.form.get('dosis_perdidas', 0) or 0),
                                 cumplio_esquema=request.form.get('cumplio_esquema') == 'on',
                                 tolerancia=request.form.get('tolerancia'), decision=request.form.get('decision'),
                                 observaciones=request.form.get('observaciones'))
        db.session.add(m)
        db.session.commit()
        bp.dosis_actual = request.form.get('dosis') or bp.dosis_actual
        db.session.commit()
        flash('Medicion registrada', 'success')
        return redirect(url_for('bariatria.bariatria_ver', bpid=bpid))

    ef_opts = '<option value="">Ninguno</option><option value="leve">Leve</option><option value="moderado">Moderado</option><option value="severo">Severo</option>'
    html = '<div class="header-bar"><h1>Nueva Medicion</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + ' - ' + str(bp.medicamento or '') + '</div></div>'
    html += '<form method="POST" style="max-width:600px"><div class="grid-2">'
    html += '<div><label>Fecha</label><input type="date" name="fecha" value="' + date.today().isoformat() + '"></div>'
    html += '<div><label>Peso (kg) *</label><input type="number" step="0.1" name="peso" required></div>'
    html += '<div><label>IMC</label><input type="number" step="0.1" name="imc"></div>'
    html += '<div><label>Circ. cintura (cm)</label><input type="number" step="0.1" name="circunferencia_cintura"></div>'
    html += '<div><label>Presion arterial</label><input name="presion_arterial" placeholder="120/80"></div>'
    html += '<div><label>HbA1c (%)</label><input type="number" step="0.1" name="hba1c"></div>'
    html += '<div><label>Glucosa ayuno (mg/dL)</label><input type="number" name="glucosa_ayuno"></div>'
    html += '<div><label>Colesterol total</label><input type="number" name="colesterol_total"></div>'
    html += '<div><label>Trigliceridos</label><input type="number" name="trigliceridos"></div>'
    html += '<div><label>Dosis actual</label><input name="dosis" value="' + str(bp.dosis_actual or '') + '"></div>'
    html += '<div><label>Cambio de dosis</label><select name="cambio_dosis"><option value="">Sin cambio</option><option value="subio">Subio</option><option value="mantuvo">Mantuvo</option><option value="bajo">Bajo</option></select></div></div>'
    html += '<div class="card"><h2>Efectos secundarios</h2><div class="grid-3">'
    for ef in ['Nauseas', 'Vomito', 'Diarrea', 'Estreñimiento', 'Dolor abdominal', 'Cefalea', 'Fatiga']:
        ef_key = ef.lower().replace(' ', '_').replace('ñ', 'n').replace('ó', 'o')
        html += '<div><label>' + ef + '</label><select name="' + ef_key + '">' + ef_opts + '</select></div>'
    html += '</div><label>Otros efectos</label><textarea name="otros_efectos" rows="2"></textarea></div>'
    html += '<div class="card"><h2>Evaluacion</h2><div class="grid-2">'
    html += '<div><label>Dosis perdidas</label><input type="number" name="dosis_perdidas" value="0" min="0"></div>'
    html += '<div><label style="margin-top:1.5rem"><input type="checkbox" name="cumplio_esquema" checked> Cumplio esquema</label></div>'
    html += '<div><label>Tolerancia</label><select name="tolerancia"><option value="buena">Buena</option><option value="aceptable">Aceptable</option><option value="mala">Mala</option></select></div>'
    html += '<div><label>Decision terapeutica</label><select name="decision"><option value="">--</option><option value="subir_dosis">Subir dosis</option><option value="mantener">Mantener dosis</option><option value="bajar_dosis">Bajar dosis</option><option value="suspender">Suspender</option><option value="cambiar">Cambiar de molecula</option></select></div></div>'
    html += '<label>Observaciones</label><textarea name="observaciones" rows="3"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-success">Guardar Medicion</button><a href="' + url_for('bariatria.bariatria_ver', bpid=bpid) + '" class="btn btn-outline">Cancelar</a></div></form>'
    return render_content(html, 'Nueva Medicion')


@bariatria_bp.route("/bariatria/<int:bpid>/editar", methods=["GET", "POST"])
@login_required
def bariatria_editar(bpid):
    bp = BariatricPatient.query.get_or_404(bpid)
    if request.method == "POST":
        bp.medicamento = request.form.get('medicamento')
        bp.dosis_inicial = request.form.get('dosis_inicial')
        bp.dosis_actual = request.form.get('dosis_actual')
        bp.frecuencia = request.form.get('frecuencia')
        bp.peso_inicial = float(request.form.get('peso_inicial', 0) or 0)
        bp.peso_objetivo = float(request.form.get('peso_objetivo', 0) or 0)
        bp.talla = float(request.form.get('talla', 0) or 0)
        bp.imc_inicial = float(request.form.get('imc_inicial', 0) or 0)
        bp.circunferencia_cintura = float(request.form.get('circunferencia_cintura', 0) or 0)
        bp.diabetes = request.form.get('diabetes') == 'on'
        bp.hipertension = request.form.get('hipertension') == 'on'
        bp.dislipidemia = request.form.get('dislipidemia') == 'on'
        bp.otras_comorbilidades = request.form.get('otras_comorbilidades')
        bp.notas_generales = request.form.get('notas_generales')
        if request.form.get('fecha_inicio'):
            bp.fecha_inicio = datetime.strptime(request.form['fecha_inicio'], '%Y-%m-%d')
        db.session.commit()
        flash('Datos actualizados', 'success')
        return redirect(url_for('bariatria.bariatria_ver', bpid=bpid))
    fec = bp.fecha_inicio.strftime('%Y-%m-%d') if bp.fecha_inicio else ''
    html = '<div class="header-bar"><h1>Editar: ' + str(bp.patient.nombre) + '</h1></div>'
    html += '<div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Medicamento</label><select name="medicamento"><option>Ozempic (semaglutida)</option><option>Mounjaro (tirzepatida)</option><option>Wegovy (semaglutida)</option></select></div>'
    html += '<div><label>Dosis inicial</label><input name="dosis_inicial" value="' + str(bp.dosis_inicial or '') + '"></div>'
    html += '<div><label>Dosis actual</label><input name="dosis_actual" value="' + str(bp.dosis_actual or '') + '"></div>'
    html += '<div><label>Frecuencia</label><select name="frecuencia"><option>Semanal</option><option>Diario</option></select></div>'
    html += '<div><label>Fecha inicio</label><input type="date" name="fecha_inicio" value="' + fec + '"></div>'
    html += '<div><label>Peso inicial</label><input type="number" step="0.1" name="peso_inicial" value="' + str(bp.peso_inicial or '') + '"></div>'
    html += '<div><label>Peso objetivo</label><input type="number" step="0.1" name="peso_objetivo" value="' + str(bp.peso_objetivo or '') + '"></div>'
    html += '<div><label>Talla</label><input type="number" step="0.1" name="talla" value="' + str(bp.talla or '') + '"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="' + url_for('bariatria.bariatria_ver', bpid=bpid) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Editar Bariatria')


@bariatria_bp.route("/bariatria/<int:bpid>/evaluacion", methods=["GET", "POST"])
@login_required
def bariatria_evaluacion(bpid):
    bp = BariatricPatient.query.get_or_404(bpid)
    p = bp.patient
    if request.method == "POST":
        bp.intentos_previos = request.form.get('intentos_previos')
        bp.actividad_fisica = request.form.get('actividad_fisica')
        bp.habitos_alimenticios = request.form.get('habitos_alimenticios')
        bp.notas_generales = request.form.get('notas_generales')
        db.session.commit()
        flash('Evaluacion guardada', 'success')
        return redirect(url_for('bariatria.bariatria_ver', bpid=bpid))
    html = '<div class="header-bar"><h1>Evaluacion Inicial Bariatria</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
    html += '<div class="card"><form method="POST" style="max-width:600px">'
    html += '<label>Historial de intentos previos para bajar de peso</label><textarea name="intentos_previos" rows="3">' + str(bp.intentos_previos or '') + '</textarea>'
    html += '<label>Actividad fisica actual (tipo, frecuencia, duracion)</label><textarea name="actividad_fisica" rows="3">' + str(bp.actividad_fisica or '') + '</textarea>'
    html += '<label>Habitos alimenticios (horarios, tipo de alimentos, ayunos)</label><textarea name="habitos_alimenticios" rows="3">' + str(bp.habitos_alimenticios or '') + '</textarea>'
    html += '<label>Notas adicionales</label><textarea name="notas_generales" rows="3">' + str(bp.notas_generales or '') + '</textarea>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar Evaluacion</button><a href="' + url_for('bariatria.bariatria_ver', bpid=bpid) + '" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Evaluacion Bariatria')
