"""Appointments routes - Calendar, Today, Reminders, ICS export"""
from datetime import datetime, date, timedelta
from flask import Blueprint, request, redirect, url_for, flash, Response
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, Appointment, PatientPendiente
from app.utils import render_content

appointments_bp = Blueprint('appointments', __name__, url_prefix='')


@appointments_bp.route("/citas")
@login_required
def citas():
    now = datetime.now()
    year = request.args.get('year', now.year, type=int)
    month = request.args.get('month', now.month, type=int)
    try:
        month_start = datetime(year, month, 1)
    except:
        month_start = datetime(now.year, now.month, 1)
    if month == 12:
        month_end = datetime(year + 1, 1, 1)
    else:
        month_end = datetime(year, month + 1, 1)

    citas_mes = Appointment.query.filter(
        Appointment.fecha >= month_start, Appointment.fecha < month_end
    ).order_by(Appointment.fecha).all()

    # Tambien pendientes con recordatorio en el mes
    pend_mes = PatientPendiente.query.filter(
        PatientPendiente.fecha_recordatorio >= month_start,
        PatientPendiente.fecha_recordatorio < month_end
    ).order_by(PatientPendiente.fecha_recordatorio).all()

    dia_citas = {}
    for c in citas_mes:
        d = c.fecha.day
        dia_citas.setdefault(d, []).append(('cita', c))
    for p in pend_mes:
        if p.fecha_recordatorio:
            d = p.fecha_recordatorio.day
            dia_citas.setdefault(d, []).append(('pend', p))

    first_weekday = month_start.weekday()
    days_in_month = (month_end - month_start).days
    prev_m = 12 if month == 1 else month - 1
    prev_y = year - 1 if month == 1 else year
    next_m = 1 if month == 12 else month + 1
    next_y = year + 1 if month == 12 else year
    names_mes = ['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre']
    tipo_colors = {'consulta': '#e3f2fd', 'curacion': '#e8f5e9', 'seguimiento': '#fff3e0', 'procedimiento': '#fce4ec'}
    tipo_labels = {'consulta': 'C', 'curacion': 'U', 'seguimiento': 'S', 'procedimiento': 'P'}

    grid = '<table style="width:100%;border-collapse:collapse;table-layout:fixed"><thead><tr>'
    for dia in ['Lun', 'Mar', 'Mie', 'Jue', 'Vie', 'Sab', 'Dom']:
        grid += '<th style="padding:0.3rem;font-size:0.7rem;color:#555;border:1px solid #ddd;text-align:center">' + dia + '</th>'
    grid += '</tr></thead><tbody>'
    day_num = 1
    for row in range(6):
        if day_num > days_in_month:
            break
        grid += '<tr>'
        for col in range(7):
            if row == 0 and col < first_weekday:
                grid += '<td style="border:1px solid #eee;background:#fafafa;height:80px;width:14.28%;vertical-align:top;padding:0.2rem"></td>'
            elif day_num <= days_in_month:
                today_class = ' style="background:#e8f0fe;border:1px solid #1a73e8"' if (year == now.year and month == now.month and day_num == now.day) else ' style="border:1px solid #ddd;height:80px;width:14.28%;vertical-align:top;padding:0.2rem;background:white"'
                grid += '<td' + today_class + '>'
                grid += '<div style="font-size:0.75rem;font-weight:600;color:#333;margin-bottom:0.1rem">' + str(day_num) + '</div>'
                if day_num in dia_citas:
                    for item in dia_citas[day_num]:
                        typ, obj = item
                        if typ == 'cita':
                            c = obj
                            color = tipo_colors.get(c.tipo.lower() if c.tipo else '', '#f5f5f5')
                            lbl = tipo_labels.get(c.tipo.lower() if c.tipo else '', '?')
                            done = 'line-through;opacity:0.5' if c.completed else ''
                            pago = ''
                            if hasattr(c, 'pagada') and c.pagada:
                                pago = ' ✅'
                            grid += '<div style="background:' + color + ';border-radius:3px;padding:0.05rem 0.15rem;margin:0.05rem 0;font-size:0.55rem;' + done + '" title="' + str(c.patient.nombre) + ' - ' + str(c.lugar or '') + '">'
                            grid += '<a href="/paciente/' + str(c.patient.id) + '" style="color:#333;text-decoration:none">' + lbl + ' ' + str(c.patient.nombre)[:8] + '</a>'
                            grid += '<a href="' + url_for('appointments.cita_ics', id=c.id) + '" style="float:right;color:#1a73e8;text-decoration:none;font-size:0.5rem" title="Exportar a Google Calendar">G</a>'
                            grid += '</div>'
                        elif typ == 'pend':
                            p = obj
                            done = 'line-through;opacity:0.5' if p.completado else ''
                            grid += '<div style="background:#fff3e0;border:1px solid #e65100;border-radius:3px;padding:0.05rem 0.15rem;margin:0.05rem 0;font-size:0.55rem;' + done + '" title="' + str(p.descripcion) + '">'
                            grid += '<a href="/paciente/' + str(p.patient_id) + '" style="color:#e65100;text-decoration:none;font-weight:600">P ' + str(p.patient.nombre)[:8] + '</a>'
                            grid += '<span style="float:right;color:#e65100;font-size:0.5rem">' + (p.fecha_recordatorio.strftime('%H:%M') if p.fecha_recordatorio else '') + '</span>'
                            grid += '</div>'
                grid += '</td>'
                day_num += 1
            else:
                grid += '<td style="border:1px solid #eee;background:#fafafa;height:80px"></td>'
        grid += '</tr>'
    grid += '</tbody></table>'

    # Proximas citas
    prox = Appointment.query.filter(Appointment.fecha >= now, Appointment.completed == False).order_by(Appointment.fecha).limit(10).all()
    prox_rows = ''
    for c in prox:
        pago_badge = '<span style="color:#2e7d32;font-weight:bold">Pagado</span>' if c.pagada else '<a href="' + url_for('appointments.marcar_pagada', id=c.id) + '" class="btn btn-sm" style="background:#f57f17;color:white;text-decoration:none;font-size:0.6rem">Pendiente</a>'
        prox_rows += '<tr><td>' + c.fecha.strftime('%d/%m %H:%M') + '</td><td><a href="/paciente/' + str(c.patient.id) + '">' + c.patient.nombre + ' ' + str(c.patient.apellidos or '') + '</a></td>'
        prox_rows += '<td>' + str(c.tipo or '-') + '</td><td>' + pago_badge + '</td>'
        prox_rows += '<td>' + (str(c.monto or '') and '$' + str(c.monto) or '-') + '</td>'
        prox_rows += '<td><a href="' + url_for('appointments.completar_cita', id=c.id) + '" class="btn btn-success btn-sm">OK</a></td></tr>'
    if not prox_rows: prox_rows = '<tr><td colspan="6" class="empty">Sin citas pendientes</td></tr>'

    # Proximos pendientes con recordatorio
    prox_pend = PatientPendiente.query.filter(
        PatientPendiente.fecha_recordatorio >= now,
        PatientPendiente.completado == False
    ).order_by(PatientPendiente.fecha_recordatorio).limit(5).all()
    pend_rows = ''
    for p in prox_pend:
        pend_rows += '<tr><td>' + p.fecha_recordatorio.strftime('%d/%m %H:%M') + '</td>'
        pend_rows += '<td><a href="/paciente/' + str(p.patient_id) + '">' + str(p.patient.nombre) + ' ' + str(p.patient.apellidos or '') + '</a></td>'
        pend_rows += '<td>' + str(p.tipo) + '</td>'
        pend_rows += '<td>' + str(p.descripcion)[:40] + '</td>'
        pend_rows += '<td>' + ('Notificado' if p.notificado else 'Pendiente') + '</td>'
        pend_rows += '<td><a href="' + url_for('pendientes.completar_pendiente', pid=p.id) + '" class="btn btn-success btn-sm">OK</a></td></tr>'
    if not pend_rows: pend_rows = '<tr><td colspan="6" class="empty">Sin pendientes con recordatorio</td></tr>'

    total_mes = len(citas_mes)
    pend_citas = Appointment.query.filter(Appointment.fecha >= now, Appointment.completed == False).count()
    pend_pendientes = PatientPendiente.query.filter(
        PatientPendiente.completado == False,
        PatientPendiente.fecha_recordatorio.isnot(None)
    ).count()

    stats = '<div class="stats"><div class="stat-card blue"><div class="num">' + str(total_mes) + '</div><div class="label">Citas este mes</div></div>'
    stats += '<div class="stat-card orange"><div class="num">' + str(pend_citas) + '</div><div class="label">Citas pendientes</div></div>'
    stats += '<div class="stat-card" style="background:#fff3e0"><div class="num" style="color:#e65100">' + str(pend_pendientes) + '</div><div class="label">Recordatorios pendientes</div></div>'
    stats += '<div class="stat-card green"><div class="num">' + str(Appointment.query.filter(Appointment.completed == True, Appointment.fecha >= month_start, Appointment.fecha < month_end).count()) + '</div><div class="label">Completadas</div></div></div>'

    nav = '<div class="flex" style="justify-content:space-between;align-items:center;margin-bottom:0.5rem">'
    nav += '<a href="/citas?year=' + str(prev_y) + '&month=' + str(prev_m) + '" class="btn btn-outline btn-sm">← ' + names_mes[prev_m - 1] + '</a>'
    nav += '<h2 style="font-size:1rem;margin:0">' + names_mes[month - 1] + ' ' + str(year) + '</h2>'
    nav += '<a href="/citas?year=' + str(next_y) + '&month=' + str(next_m) + '" class="btn btn-outline btn-sm">' + names_mes[next_m - 1] + ' →</a>'
    nav += '</div>'

    html = '<div class="header-bar"><h1>Calendario</h1><div class="sub">' + str(pend_citas) + ' citas pendientes, ' + str(pend_pendientes) + ' recordatorios</div><div class="flex">'
    html += '<a href="' + url_for('appointments.nueva_cita') + '" class="btn btn-primary">+ Nueva Cita</a>'
    html += '<a href="/citas/hoy" class="btn btn-outline">Hoy</a>'
    html += '<a href="/citas/ics" class="btn btn-outline">Exportar todo (.ics)</a></div></div>'
    html += stats + '<div class="card">' + nav + grid + '</div>'
    html += '<div class="card"><h2>Proximas Citas</h2><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Lugar</th><th></th></tr></thead><tbody>' + prox_rows + '</tbody></table></div>'
    html += '<div class="card" style="background:#fff3e0"><h2>Proximos Pendientes</h2><table><thead><tr><th>Recordatorio</th><th>Paciente</th><th>Tipo</th><th>Descripcion</th><th>Estado</th><th></th></tr></thead><tbody>' + pend_rows + '</tbody></table></div>'
    html += '<div class="card"><h2>Recordatorios de Citas</h2>'
    html += '<p style="font-size:0.82rem;color:#555">Puedes exportar citas individuales a Google Calendar haciendo clic en <strong>G</strong> en cada cita del calendario, o descargar el archivo .ics completo.</p></div>'
    return render_content(html, 'Citas - Calendario')


@appointments_bp.route("/nueva-cita", methods=["GET", "POST"])
@login_required
def nueva_cita():
    opts = ''.join('<option value="' + str(p.id) + '">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</option>'
                   for p in Patient.query.order_by(Patient.nombre).all())
    if request.method == "POST":
        c = Appointment(patient_id=request.form['patient_id'],
                        fecha=datetime.strptime(request.form['fecha'] + ' ' + request.form['hora'], '%Y-%m-%d %H:%M'),
                        tipo=request.form.get('tipo'), lugar=request.form.get('lugar'),
                        notas=request.form.get('notas'), doctor=current_user.nombre)
        db.session.add(c)
        db.session.commit()
        flash('Cita creada', 'success')
        return redirect(url_for('appointments.citas'))
    html = '<div class="header-bar"><h1>Nueva Cita</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>' + opts + '</select></div>'
    html += '<div><label>Tipo</label><select name="tipo"><option>Consulta</option><option>Curacion</option><option>Seguimiento</option><option>Procedimiento</option></select></div>'
    html += '<div><label>Fecha</label><input type="date" name="fecha" value="' + str(date.today()) + '"></div>'
    html += '<div><label>Hora</label><input type="time" name="hora" value="10:00"></div>'
    html += '<div><label>Lugar</label><input name="lugar"></div></div>'
    html += '<div><label>Notas</label><textarea name="notas"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/citas" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)


@appointments_bp.route("/cita/<int:id>/completar")
@login_required
def completar_cita(id):
    c = Appointment.query.get_or_404(id)
    c.completed = True
    db.session.commit()
    flash('Cita completada', 'success')
    return redirect(url_for('appointments.citas'))


@appointments_bp.route("/cita/<int:id>/marcar-pagada")
@login_required
def marcar_pagada(id):
    c = Appointment.query.get_or_404(id)
    c.pagada = True
    db.session.commit()
    flash('Cita marcada como pagada', 'success')
    return redirect(url_for('appointments.citas'))


@appointments_bp.route("/cita/<int:id>/ics")
@login_required
def cita_ics(id):
    c = Appointment.query.get_or_404(id)
    p = c.patient
    uid = 'cita-' + str(c.id) + '@openemrlite'
    dtstart = c.fecha.strftime('%Y%m%dT%H%M%S')
    dtend = (c.fecha + timedelta(hours=1)).strftime('%Y%m%dT%H%M%S')
    now_s = datetime.now().strftime('%Y%m%dT%H%M%S')
    desc = 'Paciente: ' + str(p.nombre) + ' ' + str(p.apellidos or '') + ' | Tel: ' + str(p.telefono or '-') + '\n' + str(c.notas or '')
    loc = str(c.lugar or '')
    summary = str(c.tipo or 'Cita') + ' - ' + str(p.nombre) + ' ' + str(p.apellidos or '')
    ics = ('BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Integral Health//ES\r\n'
           'CALSCALE:GREGORIAN\r\nMETHOD:PUBLISH\r\nBEGIN:VEVENT\r\n'
           'UID:' + uid + '\r\nDTSTART:' + dtstart + '\r\nDTEND:' + dtend + '\r\n'
           'SUMMARY:' + summary + '\r\nDESCRIPTION:' + desc + '\r\nLOCATION:' + loc + '\r\n'
           'STATUS:' + ('CONFIRMED' if not c.completed else 'CANCELLED') + '\r\n'
           'DTSTAMP:' + now_s + '\r\nEND:VEVENT\r\nEND:VCALENDAR')
    return Response(ics, mimetype='text/calendar',
                    headers={'Content-Disposition': 'attachment; filename=cita_' + str(c.id) + '.ics'})


@appointments_bp.route("/citas/ics")
@login_required
def citas_ics():
    citas = Appointment.query.filter(Appointment.fecha >= datetime.now(), Appointment.completed == False).order_by(Appointment.fecha).all()
    lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Integral Health//ES', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH']
    for c in citas:
        p = c.patient
        uid = 'cita-' + str(c.id) + '@openemrlite'
        dtstart = c.fecha.strftime('%Y%m%dT%H%M%S')
        dtend = (c.fecha + timedelta(hours=1)).strftime('%Y%m%dT%H%M%S')
        now_s = datetime.now().strftime('%Y%m%dT%H%M%S')
        desc = 'Paciente: ' + str(p.nombre) + ' ' + str(p.apellidos or '') + ' | Tel: ' + str(p.telefono or '-')
        loc = str(c.lugar or '')
        summary = str(c.tipo or 'Cita') + ' - ' + str(p.nombre) + ' ' + str(p.apellidos or '')
        lines.append('BEGIN:VEVENT')
        lines.append('UID:' + uid)
        lines.append('DTSTART:' + dtstart)
        lines.append('DTEND:' + dtend)
        lines.append('SUMMARY:' + summary)
        lines.append('DESCRIPTION:' + desc)
        lines.append('LOCATION:' + loc)
        lines.append('STATUS:CONFIRMED')
        lines.append('DTSTAMP:' + now_s)
        lines.append('END:VEVENT')
    lines.append('END:VCALENDAR')
    return Response('\r\n'.join(lines), mimetype='text/calendar',
                    headers={'Content-Disposition': 'attachment; filename=citas_pendientes.ics'})


@appointments_bp.route("/citas/hoy")
@login_required
def citas_hoy():
    hoy = datetime.now().replace(hour=0, minute=0, second=0)
    manana = hoy + timedelta(days=1)
    citas_hoy = Appointment.query.filter(Appointment.fecha >= hoy, Appointment.fecha < manana).order_by(Appointment.fecha).all()
    rows = ''
    for c in citas_hoy:
        rows += '<tr><td>' + c.fecha.strftime('%H:%M') + '</td><td><a href="/paciente/' + str(c.patient.id) + '">' + c.patient.nombre + ' ' + str(c.patient.apellidos or '') + '</a></td>'
        rows += '<td>' + str(c.tipo or '-') + '</td><td>' + str(c.lugar or '-') + '</td>'
        rows += '<td>' + ('Pendiente' if not c.completed else 'Hecho') + '</td>'
        rows += '<td><a href="' + url_for('appointments.completar_cita', id=c.id) + '" class="btn btn-success btn-sm">OK</a>'
        rows += '<a href="' + url_for('appointments.cita_ics', id=c.id) + '" class="btn btn-sm btn-outline" style="margin-left:0.3rem">G</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty">Sin citas para hoy</td></tr>'
    html = '<div class="header-bar"><h1>Citas de Hoy</h1><div class="sub">' + str(len(citas_hoy)) + ' citas</div>'
    html += '<a href="/citas" class="btn btn-outline">← Calendario</a></div>'
    html += '<div class="card"><table><thead><tr><th>Hora</th><th>Paciente</th><th>Tipo</th><th>Lugar</th><th>Estado</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html, 'Citas de Hoy')


@appointments_bp.route("/citas/recordatorios")
@login_required
def citas_recordatorios():
    now = datetime.now()
    en_un_dia = now + timedelta(hours=24)
    prox_citas = Appointment.query.filter(
        Appointment.fecha >= now, Appointment.fecha <= en_un_dia,
        Appointment.completed == False, Appointment.notificado == False
    ).order_by(Appointment.fecha).all()
    rows = ''
    for c in prox_citas:
        tel = str(c.patient.telefono or 'Sin telefono')
        time_to = c.fecha - now
        hours_left = int(time_to.total_seconds() / 3600)
        rows += '<tr><td>' + c.fecha.strftime('%d/%m %H:%M') + '</td><td><a href="/paciente/' + str(c.patient.id) + '">' + c.patient.nombre + ' ' + str(c.patient.apellidos or '') + '</a></td>'
        rows += '<td>' + str(c.tipo or '-') + '</td><td>' + tel + '</td><td><strong>' + str(hours_left) + 'h</strong></td>'
        rows += '<td><a href="' + url_for('appointments.notificar_cita', id=c.id) + '" class="btn btn-sm btn-warning">✓ Notificar</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty">Sin citas proximas para recordatorio</td></tr>'
    notificadas = Appointment.query.filter(Appointment.notificado == True).order_by(Appointment.fecha.desc()).limit(5).all()
    not_rows = ''
    for c in notificadas:
        not_rows += '<tr><td>' + c.fecha.strftime('%d/%m %H:%M') + '</td><td>' + c.patient.nombre + ' ' + str(c.patient.apellidos or '') + '</td><td>' + str(c.tipo or '-') + '</td><td>' + str(c.patient.telefono or '-') + '</td></tr>'
    if not not_rows:
        not_rows = '<tr><td colspan="4" class="empty">Ninguna notificada aun</td></tr>'
    html = '<div class="header-bar"><h1>Recordatorios de Citas</h1><div class="sub">Proximas 24h - llama o envia mensaje</div><a href="/citas" class="btn btn-outline">← Calendario</a></div>'
    html += '<div class="card" style="background:#fff8e1"><h2>📞 Citas en las proximas 24h</h2><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Telefono</th><th>Falta</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    html += '<div class="card"><h2>Ya notificadas</h2><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Telefono</th></tr></thead><tbody>' + not_rows + '</tbody></table></div>'
    return render_content(html, 'Recordatorios')


@appointments_bp.route("/cita/<int:id>/notificar")
@login_required
def notificar_cita(id):
    c = Appointment.query.get_or_404(id)
    c.notificado = True
    db.session.commit()
    flash('Recordatorio marcado para ' + str(c.patient.nombre) + ' (Tel: ' + str(c.patient.telefono or 'N/A') + ')', 'success')
    return redirect(url_for('appointments.citas_recordatorios'))
