#!/usr/bin/env python3
"""OpenEMR Lite v2.0 - Sistema Clinico completo"""
import os, re, json, base64, io
from datetime import datetime, date, timedelta
from pathlib import Path
from functools import wraps
from urllib.parse import quote
import qrcode

from flask import (Flask, render_template_string, request, redirect, url_for,
                   send_file, flash, jsonify, abort, session)
from flask_login import (LoginManager, login_user, logout_user, login_required, current_user)
from weasyprint import HTML

from models import (db, User, Role, Patient, ClinicalNote, Wound, WoundEvolution,
                    Medication, Prescription, PrescriptionItem, Appointment,
                    LabOrder, LabResult, LabCategory, LabTest,
                    Vaccine, PharmacyProduct, PharmacyMovement, Invoice, InvoiceItem, CIE10,
                    FacilityType, NormRequirement, InformedConsent, NursingNote, ClinicalHistory,
                    BariatricPatient, BariatricMeasurement, LabPDF, ImagingStudy)

BASE_DIR = Path(__file__).parent
OBSIDIAN_VAULT = Path("/home/kali/Documents/misdocs")
PACIENTES_DIR = OBSIDIAN_VAULT / "Pacientes"
PDF_DIR = PACIENTES_DIR / "pdf"
INSTANCE_DIR = BASE_DIR / "instance"
os.makedirs(PDF_DIR, exist_ok=True)
os.makedirs(INSTANCE_DIR, exist_ok=True)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'openemr-lite-secret-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + str(INSTANCE_DIR / "openemr.db")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

with app.app_context():
    db.create_all()
    from seeds import seed_all
    seed_all()

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def require_permission(perm):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if current_user.has_permission('all'):
                return f(*args, **kwargs)
            if not current_user.has_permission(perm):
                flash('Sin permiso', 'error')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return wrapper
    return decorator

# ── Template rendering ────────────────────────────────────────────────────
def render(content_block, title="OpenEMR Lite"):
    tmpl = '''<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>''' + title + '''</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:system-ui,-apple-system,sans-serif;background:#f0f2f5;color:#222;min-height:100vh}
.sidebar{position:fixed;left:0;top:0;bottom:0;width:220px;background:#1a1a2e;color:white;padding:1rem;overflow-y:auto;z-index:100}
.sidebar h2{font-size:1rem;padding:0.5rem 0;border-bottom:1px solid #333;margin-bottom:0.5rem}
.sidebar a{display:block;color:#a0d2ff;text-decoration:none;padding:0.4rem 0.6rem;border-radius:6px;font-size:0.8rem;margin:1px 0}
.sidebar a:hover{background:#2d2d5e;color:#fff}
.sidebar .section{font-size:0.7rem;color:#666;text-transform:uppercase;padding:0.5rem 0.6rem 0.2rem}
.sidebar .user-info{margin-top:auto;padding-top:1rem;border-top:1px solid #333;font-size:0.75rem;color:#888}
.main{margin-left:220px;padding:1.5rem;max-width:1400px}
.header-bar{background:white;padding:1rem 1.5rem;border-radius:10px;box-shadow:0 1px 3px rgba(0,0,0,.08);margin-bottom:1.5rem;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:0.5rem}
.header-bar h1{font-size:1.2rem;color:#1a1a2e}
.header-bar .sub{font-size:0.8rem;color:#888}
.card{background:white;border-radius:10px;box-shadow:0 1px 3px rgba(0,0,0,.08);padding:1.5rem;margin-bottom:1rem}
.card h2{font-size:1rem;color:#1a1a2e;margin-bottom:0.8rem;padding-bottom:0.4rem;border-bottom:1px solid #eee}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:0.5rem 0.7rem;border-bottom:1px solid #eee;font-size:0.82rem}
th{background:#f8f9fa;font-weight:600;color:#555;font-size:0.72rem;text-transform:uppercase}
tr:hover{background:#f0f4ff}
.btn{display:inline-block;padding:0.4rem 0.8rem;border-radius:6px;text-decoration:none;font-size:0.78rem;cursor:pointer;border:none;font-weight:500;transition:.2s}
.btn-primary{background:#1a1a2e;color:white}.btn-primary:hover{background:#2d2d5e}
.btn-sm{padding:0.25rem 0.5rem;font-size:0.7rem}
.btn-danger{background:#dc3545;color:white}
.btn-pdf{background:#e74c3c;color:white}
.btn-obsidian{background:#6c31b3;color:white}
.btn-success{background:#28a745;color:white}
.btn-warning{background:#ffc107;color:#333}
.btn-info{background:#17a2b8;color:white}
.btn-outline{background:transparent;border:1px solid #ccc;color:#555}
.flex{display:flex;gap:0.5rem;align-items:center;flex-wrap:wrap}
.grid-2{display:grid;grid-template-columns:1fr 1fr;gap:1rem}
.grid-3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:1rem}
.grid-4{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:1rem}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:1rem;margin-bottom:1rem}
.stat-card{background:white;border-radius:10px;padding:1.2rem;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.stat-card .num{font-size:1.6rem;font-weight:700;color:#1a1a2e}
.stat-card .label{font-size:0.7rem;color:#888;margin-top:0.2rem;text-transform:uppercase}
.stat-card.blue .num{color:#1565c0}.stat-card.green .num{color:#2e7d32}.stat-card.red .num{color:#c62828}.stat-card.orange .num{color:#e65100}
label{display:block;font-size:0.78rem;color:#555;margin-bottom:0.2rem;font-weight:500}
input,select,textarea{width:100%;padding:0.45rem;border:1px solid #ddd;border-radius:6px;font-size:0.82rem;margin-bottom:0.7rem;font-family:inherit}
textarea{min-height:70px;font-family:monospace}
.empty{text-align:center;color:#999;padding:2rem}
.badge{display:inline-block;padding:0.15rem 0.4rem;border-radius:10px;font-size:0.65rem;font-weight:600}
.badge-active{background:#e8f5e9;color:#2e7d32}.badge-inactive{background:#fce4ec;color:#c62828}
.badge-pending{background:#fff3e0;color:#e65100}.badge-info{background:#e3f2fd;color:#1565c0}
.flash{padding:0.7rem;border-radius:6px;margin-bottom:0.8rem;font-size:0.82rem}
.flash-success{background:#e8f5e9;color:#2e7d32;border:1px solid #a5d6a7}
.flash-error{background:#fce4ec;color:#c62828;border:1px solid #ef9a9a}
.login-page{display:flex;justify-content:center;align-items:center;min-height:100vh;background:linear-gradient(135deg,#1a1a2e,#16213e)}
.login-box{background:white;border-radius:12px;padding:2rem;width:360px;box-shadow:0 10px 40px rgba(0,0,0,.3)}
.login-box h1{text-align:center;margin-bottom:0.5rem;color:#1a1a2e;font-size:1.3rem}
.login-box .sub{text-align:center;color:#888;font-size:0.78rem;margin-bottom:1.2rem}
@media(max-width:768px){.sidebar{width:100%;height:auto;position:relative}.main{margin-left:0;padding:0.8rem}.grid-2,.grid-3,.grid-4{grid-template-columns:1fr}}
</style>
</head>
<body>
'''
    if current_user.is_authenticated:
        tmpl += '''<div class="sidebar">
<h2>EMR Lite</h2>
<div class="section">Principal</div>
<a href="/">Dashboard</a>
<a href="/pacientes">Pacientes</a>
<a href="/citas">Calendario</a>
<a href="/citas/hoy">Citas Hoy</a>
<a href="/citas/recordatorios">Recordatorios</a>
<div class="section">Clinico</div>
<a href="/recetas">Recetas</a>
<a href="/laboratorio">Laboratorio</a>
<a href="/vacunas">Vacunas</a>
<a href="/todos-imagenes">Imagenes</a>
<a href="/todos-imagenes">Imagenes</a>
<a href="/bariatria">Bariatria GLP-1</a>
<div class="section">Admin</div>
<a href="/farmacia">Farmacia</a>
<a href="/facturacion">Facturacion</a>
<a href="/reportes">Reportes</a>
<div class="section">Normatividad</div>
<a href="/norma">NOM-004</a>
'''
        if current_user.has_permission('all'):
            tmpl += '<div class="section">Sistema</div>\n'
            tmpl += '<a href="/admin/usuarios">Usuarios</a>\n'
            tmpl += '<a href="/admin/cie10">CIE-10</a>\n'
        tmpl += '<div class="user-info">' + str(current_user.nombre)
        if current_user.role:
            tmpl += ' (' + current_user.role.name + ')'
        tmpl += '<br><a href="/logout" style="color:#888;font-size:0.7rem;">Cerrar sesion</a></div></div>\n'
        tmpl += '<div class="main">'
        from flask import get_flashed_messages
        for cat, msg in get_flashed_messages(with_categories=True):
            tmpl += '<div class="flash flash-' + cat + '">' + str(msg) + '</div>\n'
        tmpl += content_block + '</div>'
    else:
        tmpl += content_block
    tmpl += '</body></html>'
    return render_template_string(tmpl)

# ── Login ──────────────────────────────────────────────────────────────────
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(username=request.form['username']).first()
        if user and user.check_password(request.form['password']):
            login_user(user)
            return redirect(url_for('dashboard'))
        return render('<div class="login-page"><div class="login-box"><h1>OpenEMR Lite</h1>'
            '<div class="sub">Usuario o contrasena incorrectos</div>'
            '<form method="POST"><label>Usuario</label><input type="text" name="username" required>'
            '<label>Contrasena</label><input type="password" name="password" required>'
            '<button type="submit" class="btn btn-primary" style="width:100%">Entrar</button></form></div></div>')
    return render('<div class="login-page"><div class="login-box">'
        '<h1>OpenEMR Lite</h1><div class="sub">Sistema de Expediente Clinico v2.0</div>'
        '<form method="POST"><label>Usuario</label><input type="text" name="username" required autofocus>'
        '<label>Contrasena</label><input type="password" name="password" required>'
        '<button type="submit" class="btn btn-primary" style="width:100%">Entrar</button></form>'
        '<div style="text-align:center;margin-top:0.8rem;font-size:0.7rem;color:#999;">admin/admin123 . doctor/doctor123</div>'
        '</div></div>')

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ── Dashboard ──────────────────────────────────────────────────────────────
@app.route("/")
@login_required
def dashboard():
    total = Patient.query.count()
    hoy = Appointment.query.filter(db.func.date(Appointment.fecha) == date.today()).count()
    heridas = Wound.query.filter_by(activa=True).count()
    pendientes = Invoice.query.filter_by(pagado=False).count()
    prox = Appointment.query.filter(Appointment.fecha >= datetime.now()).order_by(Appointment.fecha).limit(5).all()
    rows = ''
    for c in prox:
        p = c.patient
        rows += '<tr><td>' + c.fecha.strftime('%d/%m %H:%M') + '</td>'
        rows += '<td><a href="/paciente/' + str(p.id) + '">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</a></td>'
        rows += '<td>' + str(c.tipo or '-') + '</td>'
        rows += '<td>' + str(c.lugar or '-') + '</td>'
        rows += '<td>' + ('Pendiente' if not c.completed else 'Completada') + '</td></tr>'
    if not rows:
        rows = '<tr><td colspan="5" class="empty">Sin citas proximas</td></tr>'
    
    html = '<div class="header-bar"><div><h1>Dashboard</h1><div class="sub">' + datetime.now().strftime('%d/%m/%Y %H:%M') + '</div></div>'
    html += '<div class="flex"><a href="/nuevo-paciente" class="btn btn-primary">Nuevo Paciente</a>'
    html += '<a href="/nueva-cita" class="btn btn-success">Nueva Cita</a></div></div>'
    html += '<div class="stats">'
    html += '<div class="stat-card blue"><div class="num">' + str(total) + '</div><div class="label">Pacientes</div></div>'
    html += '<div class="stat-card orange"><div class="num">' + str(heridas) + '</div><div class="label">Heridas activas</div></div>'
    html += '<div class="stat-card green"><div class="num">' + str(hoy) + '</div><div class="label">Citas hoy</div></div>'
    html += '<div class="stat-card red"><div class="num">' + str(pendientes) + '</div><div class="label">Facturas pendientes</div></div></div>'
    # Recordatorios para hoy
    now = datetime.now()
    en_4h = now + timedelta(hours=4)
    prox_recordar = Appointment.query.filter(
        Appointment.fecha >= now, Appointment.fecha <= en_4h,
        Appointment.completed == False, Appointment.notificado == False
    ).count()
    if prox_recordar:
        html += '<div class="card" style="background:#fff3e0"><h2>📢 Recordatorios pendientes</h2>'
        html += '<p>Tienes <strong>'+str(prox_recordar)+' citas</strong> en las proximas 4h por notificar. '
        html += '<a href="/citas/recordatorios" class="btn btn-sm btn-warning">Ver recordatorios</a></p></div>'
    
    html += '<div class="card"><h2>Proximas citas</h2><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Lugar</th><th>Estado</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render(html)

# ── SOAP Notes ────────────────────────────────────────────────────────────
@app.route("/paciente/<int:id>/nota", methods=["GET","POST"])
@login_required
def nueva_nota(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, tipo=request.form.get('tipo','consulta'),
            subjetivo=request.form.get('subjetivo'), objetivo=request.form.get('objetivo'),
            assessment=request.form.get('assessment'), plan=request.form.get('plan'),
            cie10_codes=request.form.get('cie10_codes'), doctor=request.form.get('doctor',current_user.nombre),
            lugar=request.form.get('lugar'))
        db.session.add(n); db.session.commit()
        flash('Nota guardada','success'); return redirect('/paciente/'+str(id))
    cie_opts = ''
    for c in CIE10.query.order_by(CIE10.codigo).all():
        cie_opts += '<option value="'+c.codigo+'">'+c.codigo+' - '+c.descripcion[:80]+'</option>'
    html = '<div class="header-bar"><h1>Nota SOAP - '+p.nombre+' '+str(p.apellidos or '')+'</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Tipo</label><select name="tipo"><option value="consulta">Consulta</option><option value="seguimiento">Seguimiento</option><option value="procedimiento">Procedimiento</option></select></div>'
    html += '<div><label>Lugar</label><input name="lugar"></div></div>'
    html += '<div><label>CIE-10</label><select name="cie10_codes" style="height:120px" multiple size="5">'+cie_opts+'</select><small style="color:#888">Ctrl+clic para multiple</small></div>'
    html += '<div><label>S - Subjetivo</label><textarea name="subjetivo" style="min-height:80px"></textarea></div>'
    html += '<div><label>O - Objetivo</label><textarea name="objetivo" style="min-height:80px"></textarea></div>'
    html += '<div><label>A - Assessment</label><textarea name="assessment" style="min-height:80px"></textarea></div>'
    html += '<div><label>P - Plan</label><textarea name="plan" style="min-height:80px"></textarea></div>'
    html += '<div><label>Doctor</label><input name="doctor" value="'+current_user.nombre+'"></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/nota/<int:id>")
@login_required
def ver_nota(id):
    n = ClinicalNote.query.get_or_404(id); p = n.patient
    html = '<div class="header-bar"><div><h1>Nota SOAP</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+' - '+n.created_at.strftime('%d/%m/%Y %H:%M')+' - CIE-10: '+str(n.cie10_codes or '-')+'</div></div>'
    html += '<a href="/paciente/'+str(p.id)+'" class="btn btn-outline"><- Paciente</a></div>'
    for label, field in [('S - Subjetivo',n.subjetivo),('O - Objetivo',n.objetivo),('A - Assessment',n.assessment),('P - Plan',n.plan)]:
        html += '<div class="card"><h2>'+label+'</h2><p>'+str(field or '-')+'</p></div>'
    return render(html)

# ── Heridas ────────────────────────────────────────────────────────────────
@app.route("/paciente/<int:id>/herida", methods=["GET","POST"])
@login_required
def nueva_herida(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        w = Wound(patient_id=id, tipo=request.form['tipo'], localizacion=request.form['localizacion'],
            tamano=request.form.get('tamano'), profundidad=request.form.get('profundidad'),
            exudado=request.form.get('exudado'), color=request.form.get('color'),
            infectada='infectada' in request.form, descripcion=request.form.get('descripcion'))
        db.session.add(w); db.session.commit()
        flash('Herida registrada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Registrar Herida - '+p.nombre+'</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Tipo</label><select name="tipo" required><option>Ulcera venosa</option><option>Ulcera por presion</option><option>Ulcera arterial</option><option>Herida quirurgica</option><option>Herida traumatica</option><option>Quemadura</option><option>Ampollas</option><option>Otra</option></select></div>'
    html += '<div><label>Localizacion</label><input name="localizacion" required></div>'
    html += '<div><label>Tamano</label><input name="tamano" placeholder="Ej: 3x2 cm"></div>'
    html += '<div><label>Profundidad</label><input name="profundidad"></div>'
    html += '<div><label>Exudado</label><select name="exudado"><option value="">-</option><option>Leve</option><option>Moderado</option><option>Abundante</option></select></div>'
    html += '<div><label>Color/Tejido</label><select name="color"><option value="">-</option><option>Tejido granulacion</option><option>Fibrina</option><option>Necrotico</option><option>Mixto</option></select></div></div>'
    html += '<div><label><input type="checkbox" name="infectada"> Infectada</label></div>'
    html += '<div><label>Descripcion</label><textarea name="descripcion"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/herida/<int:id>")
@login_required
def ver_herida(id):
    w = Wound.query.get_or_404(id); p = w.patient
    evo = ''
    for e in w.evoluciones:
        evo += '<tr><td>'+str(e.fecha)+'</td><td>'+str(e.tamano or '-')+'</td><td>'+str(e.exudado or '-')+'</td><td>'+str(e.color or '-')+'</td><td>'+str(e.descripcion or '-')+'</td></tr>'
    if not evo:
        evo = '<tr><td colspan="5" class="empty">Sin evoluciones</td></tr>'
    html = '<div class="header-bar"><div><h1>'+w.tipo+'</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+' - '+w.localizacion+'</div></div>'
    html += '<div class="flex"><a href="/herida/'+str(w.id)+'/evolucion" class="btn btn-info">Registrar evolucion</a><a href="/paciente/'+str(p.id)+'" class="btn btn-outline"><- Paciente</a></div></div>'
    html += '<div class="grid-4"><div class="card"><strong>Localizacion:</strong><br>'+w.localizacion+'</div>'
    html += '<div class="card"><strong>Tamano:</strong><br>'+str(w.tamano or '-')+'</div>'
    html += '<div class="card"><strong>Exudado:</strong><br>'+str(w.exudado or '-')+'</div>'
    html += '<div class="card"><strong>Infectada:</strong><br>'+('Si' if w.infectada else 'No')+'</div></div>'
    html += '<div class="card"><h2>Evolucion</h2><table><thead><tr><th>Fecha</th><th>Tamano</th><th>Exudado</th><th>Color</th><th>Desc</th></tr></thead><tbody>'+evo+'</tbody></table></div>'
    return render(html)

@app.route("/herida/<int:id>/evolucion", methods=["GET","POST"])
@login_required
def nueva_evolucion(id):
    w = Wound.query.get_or_404(id)
    if request.method == "POST":
        e = WoundEvolution(wound_id=id,
            fecha=datetime.strptime(request.form['fecha'],'%Y-%m-%d') if request.form.get('fecha') else date.today(),
            tamano=request.form.get('tamano'), exudado=request.form.get('exudado'),
            color=request.form.get('color'), descripcion=request.form.get('descripcion'))
        if e.tamano: w.tamano = e.tamano
        if e.exudado: w.exudado = e.exudado
        if e.color: w.color = e.color
        db.session.add(e); db.session.commit()
        flash('Evolucion registrada','success'); return redirect('/herida/'+str(id))
    html = '<div class="header-bar"><h1>Evolucion - '+w.tipo+'</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Fecha</label><input type="date" name="fecha" value="'+str(date.today())+'"></div>'
    html += '<div><label>Tamano</label><input name="tamano" value="'+str(w.tamano or '')+'"></div>'
    html += '<div><label>Exudado</label><select name="exudado"><option value="">-</option><option>Leve</option><option>Moderado</option><option>Abundante</option></select></div>'
    html += '<div><label>Color</label><select name="color"><option value="">-</option><option>Tejido granulacion</option><option>Fibrina</option><option>Necrotico</option><option>Mixto</option></select></div></div>'
    html += '<div><label>Descripcion</label><textarea name="descripcion"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/herida/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

# ── Citas ──────────────────────────────────────────────────────────────────
@app.route("/citas")
@login_required
def citas():
    # Parse month/year
    now = datetime.now()
    year = request.args.get('year', now.year, type=int)
    month = request.args.get('month', now.month, type=int)
    try:
        month_start = datetime(year, month, 1)
    except:
        month_start = datetime(now.year, now.month, 1)
    if month == 12:
        month_end = datetime(year+1, 1, 1)
    else:
        month_end = datetime(year, month+1, 1)
    
    # Get appointments for this month
    citas_mes = Appointment.query.filter(
        Appointment.fecha >= month_start,
        Appointment.fecha < month_end
    ).order_by(Appointment.fecha).all()
    
    # Build day lookup
    dia_citas = {}
    for c in citas_mes:
        d = c.fecha.day
        dia_citas.setdefault(d, []).append(c)
    
    # Calendar grid
    first_weekday = month_start.weekday()  # 0=Monday
    days_in_month = (month_end - month_start).days
    
    # Navigation
    prev_m = 12 if month == 1 else month - 1
    prev_y = year - 1 if month == 1 else year
    next_m = 1 if month == 12 else month + 1
    next_y = year + 1 if month == 12 else year
    
    names_mes = ['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']
    
    # Pastel colors per type
    tipo_colors = {'consulta':'#e3f2fd','curacion':'#e8f5e9','seguimiento':'#fff3e0','procedimiento':'#fce4ec'}
    tipo_labels = {'consulta':'C','curacion':'U','seguimiento':'S','procedimiento':'P'}
    
    grid = '<table style="width:100%;border-collapse:collapse;table-layout:fixed">'
    grid += '<thead><tr>'
    for dia in ['Lun','Mar','Mie','Jue','Vie','Sab','Dom']:
        grid += '<th style="padding:0.3rem;font-size:0.7rem;color:#555;border:1px solid #ddd;text-align:center">'+dia+'</th>'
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
                today_class = ' style="background:#e8f0fe;border:1px solid #1a73e8"' if (year==now.year and month==now.month and day_num==now.day) else ' style="border:1px solid #ddd;height:80px;width:14.28%;vertical-align:top;padding:0.2rem;background:white"'
                grid += '<td'+today_class+'>'
                grid += '<div style="font-size:0.75rem;font-weight:600;color:#333;margin-bottom:0.1rem">'+str(day_num)+'</div>'
                # Show appointments for this day
                if day_num in dia_citas:
                    for c in dia_citas[day_num]:
                        color = tipo_colors.get(c.tipo.lower() if c.tipo else '','#f5f5f5')
                        lbl = tipo_labels.get(c.tipo.lower() if c.tipo else '','?')
                        done = 'line-through;opacity:0.5' if c.completed else ''
                        grid += '<div style="background:'+color+';border-radius:3px;padding:0.05rem 0.15rem;margin:0.05rem 0;font-size:0.55rem;'+done+'" title="'+str(c.patient.nombre)+' - '+str(c.lugar or '')+'">'
                        grid += '<a href="/paciente/'+str(c.patient.id)+'" style="color:#333;text-decoration:none">'+lbl+' '+str(c.patient.nombre)[:8]+'</a>'
                        grid += '<a href="/cita/'+str(c.id)+'/ics" style="float:right;color:#1a73e8;text-decoration:none;font-size:0.5rem" title="Exportar a Google Calendar">G</a>'
                        grid += '</div>'
                grid += '</td>'
                day_num += 1
            else:
                grid += '<td style="border:1px solid #eee;background:#fafafa;height:80px"></td>'
        grid += '</tr>'
    grid += '</tbody></table>'
    
    # Upcoming appointments list 
    prox = Appointment.query.filter(Appointment.fecha >= datetime.now(), Appointment.completed == False).order_by(Appointment.fecha).limit(5).all()
    prox_rows = ''
    for c in prox:
        prox_rows += '<tr><td>'+c.fecha.strftime('%d/%m %H:%M')+'</td><td><a href="/paciente/'+str(c.patient.id)+'">'+c.patient.nombre+' '+str(c.patient.apellidos or '')+'</a></td>'
        prox_rows += '<td>'+str(c.tipo or '-')+'</td><td>'+str(c.lugar or '-')+'</td>'
        prox_rows += '<td><a href="/cita/'+str(c.id)+'/completar" class="btn btn-success btn-sm">OK</a></td></tr>'
    if not prox_rows:
        prox_rows = '<tr><td colspan="5" class="empty">Sin citas pendientes</td></tr>'
    
    # Counts
    total_mes = len(citas_mes)
    pendientes = Appointment.query.filter(Appointment.fecha >= datetime.now(), Appointment.completed == False).count()
    
    # Stats bar
    stats = '<div class="stats">'
    stats += '<div class="stat-card blue"><div class="num">'+str(total_mes)+'</div><div class="label">Citas este mes</div></div>'
    stats += '<div class="stat-card orange"><div class="num">'+str(pendientes)+'</div><div class="label">Pendientes</div></div>'
    stats += '<div class="stat-card green"><div class="num">'+str(Appointment.query.filter(Appointment.completed==True, Appointment.fecha >= month_start, Appointment.fecha < month_end).count())+'</div><div class="label">Completadas</div></div>'
    stats += '</div>'
    
    # Navigation arrows
    nav = '<div class="flex" style="justify-content:space-between;align-items:center;margin-bottom:0.5rem">'
    nav += '<a href="/citas?year='+str(prev_y)+'&month='+str(prev_m)+'" class="btn btn-outline btn-sm">← '+names_mes[prev_m-1]+'</a>'
    nav += '<h2 style="font-size:1rem;margin:0">'+names_mes[month-1]+' '+str(year)+'</h2>'
    nav += '<a href="/citas?year='+str(next_y)+'&month='+str(next_m)+'" class="btn btn-outline btn-sm">'+names_mes[next_m-1]+' →</a>'
    nav += '</div>'
    
    html = '<div class="header-bar"><h1>Calendario de Citas</h1><div class="sub">'+str(pendientes)+' pendientes</div><div class="flex">'
    html += '<a href="/nueva-cita" class="btn btn-primary">+ Nueva Cita</a>'
    html += '<a href="/citas/hoy" class="btn btn-outline">Hoy</a>'
    html += '<a href="/citas/ics" class="btn btn-outline">Exportar todo (.ics)</a></div></div>'
    html += stats
    html += '<div class="card">'+nav+grid+'</div>'
    html += '<div class="card"><h2>Proximas Citas</h2><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Lugar</th><th></th></tr></thead><tbody>'+prox_rows+'</tbody></table></div>'
    
    # Recordatorios help
    html += '<div class="card" style="background:#fff3e0"><h2>📢 Recordatorios</h2>'
    html += '<p style="font-size:0.82rem;color:#555">Puedes exportar citas individuales a Google Calendar haciendo clic en <strong>G</strong> en cada cita del calendario, o descargar el archivo .ics completo. Los recordatorios se muestran en el dashboard.</p></div>'
    return render(html, 'Citas - Calendario')

@app.route("/nueva-cita", methods=["GET","POST"])
@login_required
def nueva_cita():
    opts = ''
    for p in Patient.query.order_by(Patient.nombre).all():
        opts += '<option value="'+str(p.id)+'">'+str(p.nombre)+' '+str(p.apellidos or '')+'</option>'
    if request.method == "POST":
        c = Appointment(patient_id=request.form['patient_id'],
            fecha=datetime.strptime(request.form['fecha']+' '+request.form['hora'],'%Y-%m-%d %H:%M'),
            tipo=request.form.get('tipo'), lugar=request.form.get('lugar'), notas=request.form.get('notas'),
            doctor=current_user.nombre)
        db.session.add(c); db.session.commit()
        flash('Cita creada','success'); return redirect('/citas')
    html = '<div class="header-bar"><h1>Nueva Cita</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>'+opts+'</select></div>'
    html += '<div><label>Tipo</label><select name="tipo"><option>Consulta</option><option>Curacion</option><option>Seguimiento</option><option>Procedimiento</option></select></div>'
    html += '<div><label>Fecha</label><input type="date" name="fecha" value="'+str(date.today())+'"></div>'
    html += '<div><label>Hora</label><input type="time" name="hora" value="10:00"></div>'
    html += '<div><label>Lugar</label><input name="lugar"></div></div>'
    html += '<div><label>Notas</label><textarea name="notas"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/citas" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/cita/<int:id>/completar")
@login_required
def completar_cita(id):
    c = Appointment.query.get_or_404(id); c.completed = True; db.session.commit()
    flash('Cita completada','success'); return redirect('/citas')

@app.route("/cita/<int:id>/ics")
@login_required
def cita_ics(id):
    """Export single appointment as .ics for Google Calendar"""
    c = Appointment.query.get_or_404(id)
    p = c.patient
    uid = 'cita-'+str(c.id)+'@openemrlite'
    dtstart = c.fecha.strftime('%Y%m%dT%H%M%S')
    dtend = (c.fecha + timedelta(hours=1)).strftime('%Y%m%dT%H%M%S')
    now_s = datetime.now().strftime('%Y%m%dT%H%M%S')
    desc = 'Paciente: '+str(p.nombre)+' '+str(p.apellidos or '')+' | Tel: '+str(p.telefono or '-')+'\n'+str(c.notas or '')
    loc = str(c.lugar or '')
    summary = str(c.tipo or 'Cita')+' - '+str(p.nombre)+' '+str(p.apellidos or '')
    
    ics = '''BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//OpenEMR Lite//ES
CALSCALE:GREGORIAN
METHOD:PUBLISH
BEGIN:VEVENT
UID:'''+uid+'''
DTSTART:'''+dtstart+'''
DTEND:'''+dtend+'''
SUMMARY:'''+summary+'''
DESCRIPTION:'''+desc+'''
LOCATION:'''+loc+'''
STATUS:'''+('CONFIRMED' if not c.completed else 'CANCELLED')+'''
DTSTAMP:'''+now_s+'''
END:VEVENT
END:VCALENDAR'''
    
    from flask import Response
    return Response(ics, mimetype='text/calendar', headers={'Content-Disposition':'attachment; filename=cita_'+str(c.id)+'.ics'})

@app.route("/citas/ics")
@login_required
def citas_ics():
    """Export all pending appointments as .ics"""
    citas = Appointment.query.filter(Appointment.fecha >= datetime.now(), Appointment.completed == False).order_by(Appointment.fecha).all()
    lines = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//OpenEMR Lite//ES','CALSCALE:GREGORIAN','METHOD:PUBLISH']
    for c in citas:
        p = c.patient
        uid = 'cita-'+str(c.id)+'@openemrlite'
        dtstart = c.fecha.strftime('%Y%m%dT%H%M%S')
        dtend = (c.fecha + timedelta(hours=1)).strftime('%Y%m%dT%H%M%S')
        now_s = datetime.now().strftime('%Y%m%dT%H%M%S')
        desc = 'Paciente: '+str(p.nombre)+' '+str(p.apellidos or '')+' | Tel: '+str(p.telefono or '-')
        loc = str(c.lugar or '')
        summary = str(c.tipo or 'Cita')+' - '+str(p.nombre)+' '+str(p.apellidos or '')
        lines.append('BEGIN:VEVENT')
        lines.append('UID:'+uid)
        lines.append('DTSTART:'+dtstart)
        lines.append('DTEND:'+dtend)
        lines.append('SUMMARY:'+summary)
        lines.append('DESCRIPTION:'+desc)
        lines.append('LOCATION:'+loc)
        lines.append('STATUS:CONFIRMED')
        lines.append('DTSTAMP:'+now_s)
        lines.append('END:VEVENT')
    lines.append('END:VCALENDAR')
    from flask import Response
    return Response('\r\n'.join(lines), mimetype='text/calendar', headers={'Content-Disposition':'attachment; filename=citas_pendientes.ics'})

@app.route("/citas/hoy")
@login_required
def citas_hoy():
    """View today's appointments"""
    hoy = datetime.now().replace(hour=0, minute=0, second=0)
    manana = hoy + timedelta(days=1)
    citas_hoy = Appointment.query.filter(Appointment.fecha >= hoy, Appointment.fecha < manana).order_by(Appointment.fecha).all()
    rows = ''
    for c in citas_hoy:
        rows += '<tr><td>'+c.fecha.strftime('%H:%M')+'</td><td><a href="/paciente/'+str(c.patient.id)+'">'+c.patient.nombre+' '+str(c.patient.apellidos or '')+'</a></td>'
        rows += '<td>'+str(c.tipo or '-')+'</td><td>'+str(c.lugar or '-')+'</td>'
        rows += '<td>'+('Pendiente' if not c.completed else 'Hecho')+'</td>'
        rows += '<td><a href="/cita/'+str(c.id)+'/completar" class="btn btn-success btn-sm">OK</a>'
        rows += '<a href="/cita/'+str(c.id)+'/ics" class="btn btn-sm btn-outline" style="margin-left:0.3rem">G</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty">Sin citas para hoy</td></tr>'
    html = '<div class="header-bar"><h1>Citas de Hoy</h1><div class="sub">'+str(len(citas_hoy))+' citas</div>'
    html += '<a href="/citas" class="btn btn-outline">← Calendario</a></div>'
    html += '<div class="card"><table><thead><tr><th>Hora</th><th>Paciente</th><th>Tipo</th><th>Lugar</th><th>Estado</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html, 'Citas de Hoy')

@app.route("/citas/recordatorios")
@login_required
def citas_recordatorios():
    """Show appointments needing reminder calls"""
    now = datetime.now()
    en_un_dia = now + timedelta(hours=24)
    prox_citas = Appointment.query.filter(
        Appointment.fecha >= now,
        Appointment.fecha <= en_un_dia,
        Appointment.completed == False,
        Appointment.notificado == False
    ).order_by(Appointment.fecha).all()
    rows = ''
    for c in prox_citas:
        tel = str(c.patient.telefono or 'Sin telefono')
        time_to = c.fecha - now
        hours_left = int(time_to.total_seconds() / 3600)
        rows += '<tr><td>'+c.fecha.strftime('%d/%m %H:%M')+'</td><td><a href="/paciente/'+str(c.patient.id)+'">'+c.patient.nombre+' '+str(c.patient.apellidos or '')+'</a></td>'
        rows += '<td>'+str(c.tipo or '-')+'</td><td>'+tel+'</td><td><strong>'+str(hours_left)+'h</strong></td>'
        rows += '<td><a href="/cita/'+str(c.id)+'/notificar" class="btn btn-sm btn-warning">✓ Notificar</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty">Sin citas proximas para recordatorio</td></tr>'
    notificadas = Appointment.query.filter(Appointment.notificado == True).order_by(Appointment.fecha.desc()).limit(5).all()
    not_rows = ''
    for c in notificadas:
        not_rows += '<tr><td>'+c.fecha.strftime('%d/%m %H:%M')+'</td><td>'+c.patient.nombre+' '+str(c.patient.apellidos or '')+'</td><td>'+str(c.tipo or '-')+'</td><td>'+str(c.patient.telefono or '-')+'</td></tr>'
    if not not_rows:
        not_rows = '<tr><td colspan="4" class="empty">Ninguna notificada aun</td></tr>'
    html = '<div class="header-bar"><h1>Recordatorios de Citas</h1><div class="sub">Proximas 24h - llama o envia mensaje</div><a href="/citas" class="btn btn-outline">← Calendario</a></div>'
    html += '<div class="card" style="background:#fff8e1"><h2>📞 Citas en las proximas 24h</h2><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Telefono</th><th>Falta</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    html += '<div class="card"><h2>✅ Ya notificadas</h2><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Telefono</th></tr></thead><tbody>'+not_rows+'</tbody></table></div>'
    return render(html, 'Recordatorios')

@app.route("/cita/<int:id>/notificar")
@login_required
def notificar_cita(id):
    c = Appointment.query.get_or_404(id)
    c.notificado = True
    db.session.commit()
    flash('Recordatorio marcado para '+str(c.patient.nombre)+' (Tel: '+str(c.patient.telefono or 'N/A')+')', 'success')
    return redirect('/citas/recordatorios')


@app.route("/pacientes")
@login_required
def pacientes():
    q = request.args.get('q', '')
    if q:
        pats = Patient.query.filter(Patient.nombre.contains(q) | Patient.apellidos.contains(q)).order_by(Patient.nombre).all()
    else:
        pats = Patient.query.order_by(Patient.nombre).all()
    rows = ''
    for p in pats:
        wa = sum(1 for w in p.wounds if w.activa)
        rows += '<tr><td><a href="/paciente/' + str(p.id) + '">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</a></td>'
        rows += '<td>' + str(p.edad) + '</td><td>' + str(p.sexo or '-') + '</td>'
        rows += '<td>' + (str(p.diagnosticos)[:40] if p.diagnosticos else '-') + '</td>'
        rows += '<td>' + str(wa) + '</td>'
        rows += '<td class="flex"><a href="/paciente/' + str(p.id) + '" class="btn btn-primary btn-sm">Ver</a>'
        rows += '<a href="/paciente/' + str(p.id) + '/pdf" class="btn btn-pdf btn-sm">PDF</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty"><a href="/nuevo-paciente">Crear primer paciente</a></td></tr>'
    html = '<div class="header-bar"><h1>Pacientes</h1><div class="flex">'
    html += '<form method="GET" class="flex" style="margin:0"><input type="text" name="q" value="' + q + '" placeholder="Buscar..." style="width:200px;margin:0"><button class="btn btn-sm">Buscar</button></form>'
    html += '<a href="/nuevo-paciente" class="btn btn-primary">Nuevo</a></div></div>'
    html += '<div class="card"><table><thead><tr><th>Nombre</th><th>Edad</th><th>Sexo</th><th>Diagnostico</th><th>Heridas</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render(html)

@app.route("/nuevo-paciente", methods=["GET","POST"])
@login_required
def nuevo_paciente():
    if request.method == "POST":
        p = Patient(nombre=request.form['nombre'], apellidos=request.form.get('apellidos',''))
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
            fn = PACIENTES_DIR / (str(p.nombre).lower().replace(' ','_') + '.md')
            with open(fn, 'w') as f: f.write(md)
        except: pass
        flash('Paciente creado', 'success')
        return redirect('/paciente/' + str(p.id))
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
    html += '<div class="flex actions"><button class="btn btn-primary">Guardar</button><a href="/pacientes" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html, 'Nuevo Paciente')

@app.route("/paciente/<int:id>")
@login_required
def ver_paciente(id):
    p = Patient.query.get_or_404(id)
    # Notas
    nr = ''
    ntype_labels = {'urgencias':'Urgencias','evolucion':'Evolucion','referencia':'Referencia','interconsulta':'Interconsulta','preoperatoria':'Pre-Op','preanestesica':'Pre-Anestesica','postoperatoria':'Post-Op','postanestesica':'Post-Anestesica','egreso':'Egreso','consulta':'SOAP','seguimiento':'Seguimiento','procedimiento':'Procedimiento'}
    for n in p.clinical_notes:
        ntype = str(n.nota_type or n.tipo or 'consulta')
        nlabel = ntype_labels.get(ntype, ntype)
        nr += '<tr><td>' + n.created_at.strftime('%d/%m/%Y') + '</td><td>' + nlabel + '</td>'
        nr += '<td>' + (str(n.subjetivo or '')[:60] if n.subjetivo else '-') + '</td>'
        nr += '<td>' + str(n.cie10_codes or '-') + '</td>'
        nr += '<td><a href="/nota/' + str(n.id) + '" class="btn btn-sm btn-outline">Ver</a></td></tr>'
    if not nr:
        nr = '<tr><td colspan="5" class="empty">Sin notas</td></tr>'
    # Heridas
    wh = ''
    for w in p.wounds:
        if w.activa:
            wh += '<div style="border:1px solid #eee;border-radius:8px;padding:0.8rem;margin-bottom:0.5rem">'
            wh += '<strong>' + str(w.tipo) + '</strong> - ' + str(w.localizacion)
            wh += ' <span style="color:#888;font-size:0.8rem">[' + str(w.tamano or '-') + ']</span>'
            wh += '<br><a href="/herida/' + str(w.id) + '" class="btn btn-sm btn-outline">Ver evolucion</a></div>'
    if not wh:
        wh = '<div class="empty">Sin heridas activas</div>'
    # Medicamentos
    mr = ''
    for m in p.medications:
        if m.activo:
            mr += '<tr><td>' + str(m.nombre) + '</td><td>' + str(m.dosis or '-') + '</td><td>' + str(m.frecuencia or '-') + '</td><td>' + str(m.via or '-') + '</td></tr>'
    if not mr:
        mr = '<tr><td colspan="4" class="empty">Sin medicamentos</td></tr>'
    
    html = '<div class="header-bar"><div><h1>' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</h1>'
    html += '<div class="sub">' + str(p.edad) + ' anios - ' + str(p.sexo or '-') + ' - ' + str(p.telefono or '-') + '</div></div>'
    has_hc = ClinicalHistory.query.filter_by(patient_id=p.id).first()
    hc_btn = '/ver" class="btn btn-warning">📋 Ver HC' if has_hc else '" class="btn" style="background:#1a237e;color:white">📋 Historia Clinica'
    html += '<div class="flex"><a href="/hc/' + str(p.id) + '' + hc_btn + '</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota" class="btn btn-info">Nota SOAP</a>'
    html += '<a href="/paciente/' + str(p.id) + '/herida" class="btn" style="background:#e65100;color:white">Herida</a>'
    html += '<a href="/nueva-receta" class="btn" style="background:#1565c0;color:white">Receta</a>'
    html += '<a href="/nuevo-lab" class="btn" style="background:#6a1b9a;color:white">Lab</a>'
    html += '<a href="/nueva-vacuna" class="btn" style="background:#00838f;color:white">Vacuna</a>'
    html += '<a href="/nueva-factura" class="btn" style="background:#2e7d32;color:white">Factura</a>'
    html += '<a href="/paciente/' + str(p.id) + '/pdf" class="btn btn-pdf">PDF</a></div>'
    html += '<div class="card"><h2>Notas Clinicas (NOM-004)</h2><div class="flex" style="gap:0.3rem;flex-wrap:wrap">'
    html += '<a href="/paciente/' + str(p.id) + '/nota-urgencias" class="btn btn-sm" style="background:#d32f2f;color:white">Urgencias</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota-evolucion" class="btn btn-sm" style="background:#1976d2;color:white">Evolucion</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota-referencia" class="btn btn-sm" style="background:#f57c00;color:white">Referencia</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota-interconsulta" class="btn btn-sm" style="background:#388e3c;color:white">Interconsulta</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota-preoperatoria" class="btn btn-sm" style="background:#7b1fa2;color:white">Pre-Op</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota-preanestesica" class="btn btn-sm" style="background:#0097a7;color:white">Pre-Anestesica</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota-postoperatoria" class="btn btn-sm" style="background:#c2185b;color:white">Post-Op</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota-postanestesica" class="btn btn-sm" style="background:#455a64;color:white">Post-Anestesica</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota-egreso" class="btn btn-sm" style="background:#00838f;color:white">Egreso</a></div></div>'
    html += '<div class="card"><h2>Documentos</h2><div class="flex" style="gap:0.3rem;flex-wrap:wrap">'
    html += '<a href="/paciente/' + str(p.id) + '/consentimiento" class="btn btn-sm" style="background:#1565c0;color:white">Consentimiento</a>'
    html += '<a href="/paciente/' + str(p.id) + '/consentimientos" class="btn btn-sm btn-outline">Ver Consentimientos</a>'
    html += '<a href="/paciente/' + str(p.id) + '/nota-enfermeria" class="btn btn-sm" style="background:#2e7d32;color:white">Enfermeria</a>'
    html += '<a href="/paciente/' + str(p.id) + '/lab-pdf" class="btn btn-sm" style="background:#6a1b9a;color:white">📄 Lab PDF</a>'
    html += '<a href="/paciente/' + str(p.id) + '/imagenes" class="btn btn-sm" style="background:#37474f;color:white">📷 Imagen</a></div></div>'
    html += '<div class="grid-2"><div class="card"><h2>Informacion</h2>'
    html += '<p><strong>Dx:</strong> ' + str(p.diagnosticos or '-') + '</p>'
    html += '<p><strong>Antecedentes:</strong> ' + str(p.antecedentes or '-') + '</p>'
    html += '<p><strong>Alergias:</strong> ' + str(p.alergias or '-') + '</p></div>'
    html += '<div class="card"><h2>Heridas activas</h2>' + wh + '</div></div>'
    html += '<div class="card"><h2>Medicamentos</h2><table><thead><tr><th>Medicamento</th><th>Dosis</th><th>Frecuencia</th><th>Via</th></tr></thead><tbody>' + mr + '</tbody></table></div>'
    # Build grouped NOM-004 notes
    nom_types = {'urgencias':'Urgencias','evolucion':'Evolucion','referencia':'Referencia','interconsulta':'Interconsulta','preoperatoria':'Pre-Op','preanestesica':'Pre-Anestesica','postoperatoria':'Post-Op','postanestesica':'Post-Anestesica','egreso':'Egreso'}
    nom_groups = {}
    for n in p.clinical_notes:
        if n.nota_type in nom_types:
            nom_groups.setdefault(n.nota_type, []).append(n)
    nom_sections = ''
    ntype_colors = {'urgencias':'#d32f2f','evolucion':'#1976d2','referencia':'#f57c00','interconsulta':'#388e3c','preoperatoria':'#7b1fa2','preanestesica':'#0097a7','postoperatoria':'#c2185b','postanestesica':'#455a64','egreso':'#00838f'}
    for nt, label in nom_types.items():
        nlist = nom_groups.get(nt, [])
        if nlist:
            nom_sections += '<div class="card"><h2><span style="background:'+ntype_colors[nt]+';color:white;padding:0.1rem 0.5rem;border-radius:4px;font-size:0.7rem">'+label+'</span> <span style="font-weight:normal;font-size:0.8rem;color:#888">('+str(len(nlist))+')</span></h2>'
            nom_sections += '<table><thead><tr><th>Fecha</th><th>Doctor</th><th>Resumen</th><th></th></tr></thead><tbody>'
            for n in nlist:
                summary = n.subjetivo or n.motivo_ingreso or n.motivo_interconsulta or n.dx_quirurgico or n.evaluacion_via_aerea or n.procedimiento_realizado or n.resumen_clinico or n.resumen_egreso or '-'
                nom_sections += '<tr><td>'+n.created_at.strftime('%d/%m/%Y')+'</td><td>'+str(n.doctor or '-')+'</td><td>'+str(summary)[:60]+'</td>'
                nom_sections += '<td><a href="/nota/'+str(n.id)+'" class="btn btn-sm btn-outline">Ver</a></td></tr>'
            nom_sections += '</tbody></table></div>'
    # Consents
    consents_html = ''
    for c in p.consents:
        consents_html += '<tr><td>'+str(c.tipo_procedimiento)+'</td><td>'+str(c.fecha_firma or '-')+'</td><td>'+('Firmado' if c.firmado else 'Pendiente')+'</td>'
        consents_html += '<td><a href="/consentimiento/'+str(c.id)+'" class="btn btn-sm btn-outline">Ver</a></td></tr>'
    if not consents_html:
        consents_html = '<tr><td colspan="4" class="empty">Sin consentimientos</td></tr>'
    # Nursing notes
    enfermeria_html = ''
    for n in p.nursing_notes:
        enfermeria_html += '<tr><td>'+str(n.fecha)+'</td><td>'+str(n.enfermero or '-')+'</td><td>'+str((n.observaciones or '')[:50])+'</td></tr>'
    if not enfermeria_html:
        enfermeria_html = '<tr><td colspan="3" class="empty">Sin notas de enfermeria</td></tr>'
    html += '<div class="card"><h2>Notas Clinicas</h2><table><thead><tr><th>Fecha</th><th>Tipo</th><th>Subjetivo</th><th>CIE-10</th><th></th></tr></thead><tbody>' + nr + '</tbody></table></div>'
    html += nom_sections
    html += '<div class="card"><h2>Consentimientos Informados</h2><table><thead><tr><th>Procedimiento</th><th>Fecha Firma</th><th>Estado</th><th></th></tr></thead><tbody>'+consents_html+'</tbody></table></div>'
    html += '<div class="card"><h2>Notas de Enfermeria</h2><table><thead><tr><th>Fecha</th><th>Enfermero</th><th>Observaciones</th></tr></thead><tbody>'+enfermeria_html+'</tbody></table></div>'
    return render(html)
# ── Recetas ────────────────────────────────────────────────────────────────
@app.route("/recetas")
@login_required
def recetas():
    rx = Prescription.query.order_by(Prescription.created_at.desc()).all()
    rows = ''
    for r in rx:
        rows += '<tr><td>'+str(r.folio)+'</td><td>'+r.created_at.strftime('%d/%m/%Y')+'</td>'
        rows += '<td><a href="/paciente/'+str(r.patient.id)+'">'+r.patient.nombre+' '+str(r.patient.apellidos or '')+'</a></td>'
        rows += '<td>'+str(len(r.items))+' items</td>'
        vigente = '<span class="badge badge-active">Vigente</span>' if (not r.valida_hasta or r.valida_hasta >= date.today()) else '<span class="badge badge-inactive">Vencida</span>'
        rows += '<td>'+vigente+'</td>'
        rows += '<td><a href="/receta/'+str(r.id)+'/pdf" class="btn btn-pdf btn-sm" title="PDF con QR">📄</a>'
        rows += '<a href="/receta/'+str(r.id)+'/whatsapp" class="btn btn-success btn-sm" title="Enviar por WhatsApp">📱</a>'
        rows += '<a href="/validar/'+str(r.folio or r.id)+'" class="btn btn-info btn-sm" target="_blank" title="Validar receta">✓</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="7" class="empty">Sin recetas</td></tr>'
    html = '<div class="header-bar"><h1>Recetas Digitales</h1><div class="sub">Con QR de validacion</div><a href="/nueva-receta" class="btn btn-primary">+ Nueva</a></div>'
    html += '<div class="card"><table><thead><tr><th>Folio</th><th>Fecha</th><th>Paciente</th><th>Items</th><th>Vigencia</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    html += '<div class="card" style="background:#f5f5f5"><h2>🔍 Validar receta</h2>'
    html += '<form class="flex" onsubmit="window.location.href=\'/validar/\'+document.getElementById(\'fv\').value;return false">'
    html += '<input id="fv" type="text" placeholder="Folio de la receta" style="width:250px;margin:0">'
    html += '<button type="submit" class="btn btn-primary btn-sm">Validar</button></form></div>'
    return render(html)

@app.route("/nueva-receta", methods=["GET","POST"])
@login_required
def nueva_receta():
    opts = ''
    for p in Patient.query.order_by(Patient.nombre).all():
        opts += '<option value="'+str(p.id)+'">'+str(p.nombre)+' '+str(p.apellidos or '')+'</option>'
    if request.method == "POST":
        folio = 'RX-'+datetime.now().strftime('%Y%m%d-%H%M%S')
        r = Prescription(patient_id=request.form['patient_id'], doctor_id=current_user.id,
            folio=folio, notas=request.form.get('notas'))
        if request.form.get('valida_hasta'):
            r.valida_hasta = datetime.strptime(request.form['valida_hasta'],'%Y-%m-%d')
        db.session.add(r); db.session.flush()
        for i in range(6):
            med = request.form.get('med_'+str(i))
            if med:
                pi = PrescriptionItem(prescription_id=r.id, medicamento=med,
                    dosis=request.form.get('dosis_'+str(i),''), frecuencia=request.form.get('frec_'+str(i),''),
                    via=request.form.get('via_'+str(i),''), duracion=request.form.get('dur_'+str(i),''),
                    indicaciones=request.form.get('ind_'+str(i),''))
                db.session.add(pi)
        db.session.commit()
        flash('Receta creada','success'); return redirect('/recetas')
    # Medication catalog from pharmacy + common meds
    med_catalog = []
    for prod in PharmacyProduct.query.order_by(PharmacyProduct.nombre).all():
        if prod.nombre and prod.concentracion:
            med_catalog.append(prod.nombre + ' ' + prod.concentracion)
    med_catalog += ['Amoxicilina 500mg','Paracetamol 500mg','Ibuprofeno 600mg','Metformina 850mg','Losartan 50mg','Enoxaparina 40mg','Omeprazol 20mg','Dexametasona 8mg','Ceftriaxona 1g','Clindamicina 300mg','Tramadol 50mg','Diclofenaco 75mg','Naproxeno 550mg','Lidocaina 2%','Mupirocina 2%','Colagenasa 250U/g','Alginato de Calcio','Apósito de Plata','Apósito Hidrocelular','Clorhexidina 2%','Solución Salina 0.9%','Venda Elástica Cohesiva']
    med_opts = ''.join('<option value="'+m+'">'+m+'</option>' for m in sorted(set(med_catalog)))
    
    tom = (date.today()+timedelta(days=30)).isoformat()
    html = '<div class="header-bar"><h1>Nueva Receta Electrónica</h1><div class="sub">Con QR de validacion</div></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>'+opts+'</select></div>'
    html += '<div><label>Valida hasta</label><input type="date" name="valida_hasta" value="'+tom+'"></div></div>'
    html += '<div class="card" style="background:#e8f5e9;margin-bottom:1rem"><h2>📋 Buscar medicamento</h2>'
    html += '<p style="font-size:0.8rem;color:#555">Selecciona de la lista o escribe manualmente</p></div>'
    for i in range(8):
        html += '<div class="grid-2" style="border:1px solid #e0e0e0;border-radius:8px;padding:1rem;margin-bottom:0.5rem;background:#fafafa">'
        html += '<div><label>Medicamento ' + str(i+1) + '</label>'
        html += '<input name="med_'+str(i)+'" list="med-list" placeholder="Escribe o selecciona..." style="width:100%">'
        html += '</div>'
        html += '<div><label>Dosis</label><input name="dosis_'+str(i)+'" placeholder="Ej: 500mg"></div>'
        html += '<div><label>Frecuencia</label><select name="frec_'+str(i)+'"><option value="">--</option><option>C/8h</option><option>C/12h</option><option>C/24h</option><option>C/6h</option><option>C/4h</option><option>PRN</option><option>Diario</option><option>Semanal</option></select></div>'
        html += '<div><label>Via</label><select name="via_'+str(i)+'"><option>Oral</option><option>Topica</option><option>IV</option><option>IM</option><option>SC</option><option>Inhalada</option><option>Sublingual</option><option>Rectal</option></select></div>'
        html += '<div><label>Duracion</label><input name="dur_'+str(i)+'" placeholder="Ej: 7 dias"></div>'
        html += '<div><label>Indicaciones</label><input name="ind_'+str(i)+'" placeholder="Ej: Despues de alimentos"></div></div>'
    html += '<datalist id="med-list">'+med_opts+'</datalist>'
    html += '<div><label>Notas adicionales</label><textarea name="notas" rows="2"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">💊 Generar Receta con QR</button><a href="/recetas" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/receta/<int:id>/pdf")
@login_required
def receta_pdf(id):
    r = Prescription.query.get_or_404(id); p = r.patient
    medico = r.doctor_rel.nombre if r.doctor_rel else 'Dr.'
    cedula = r.doctor_rel.cedula if r.doctor_rel else ''
    
    # Build QR with validation URL
    base_url = request.host_url.rstrip('/')
    val_url = base_url + '/validar/' + str(r.folio or r.id)
    qr = qrcode.make(val_url)
    buf = io.BytesIO()
    qr.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode()
    
    # Items table
    items = ''
    for i in r.items:
        items += '<tr><td style="border:1px solid #ccc;padding:0.15cm">'+str(i.medicamento)+'</td><td style="border:1px solid #ccc;padding:0.15cm">'+str(i.dosis or '')+'</td>'
        items += '<td style="border:1px solid #ccc;padding:0.15cm">'+str(i.frecuencia or '')+'</td><td style="border:1px solid #ccc;padding:0.15cm">'+str(i.via or '')+'</td>'
        items += '<td style="border:1px solid #ccc;padding:0.15cm">'+str(i.duracion or '')+'</td><td style="border:1px solid #ccc;padding:0.15cm">'+str(i.indicaciones or '')+'</td></tr>'
    
    doc = '''<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
body{font-family:Helvetica,Arial,sans-serif;padding:1.2cm;color:#222;font-size:10pt}
.header{text-align:center;border-bottom:2px solid #1a1a2e;padding-bottom:0.3cm;margin-bottom:0.5cm}
.header h1{font-size:16pt;color:#1a1a2e;margin:0;letter-spacing:2px}
.header .sub{font-size:7pt;color:#888;margin-top:0.1cm}
.folio{font-size:8pt;color:#666;text-align:right}
.info-table{width:100%;margin-bottom:0.3cm}
.info-table td{padding:0.08cm 0.2cm;font-size:8.5pt}
.label{color:#888;font-weight:bold}
table.meds{width:100%;border-collapse:collapse;font-size:8pt;margin-top:0.3cm}
table.meds th{background:#1a1a2e;color:white;padding:0.15cm;text-align:left;font-size:7pt}
table.meds td{padding:0.15cm;border-bottom:1px solid #ddd}
.qr-section{text-align:center;margin-top:0.5cm;page-break-inside:avoid}
.qr-section img{width:120px;height:120px}
.qr-section p{font-size:7pt;color:#888;margin:0.1cm 0}
.firma{margin-top:1cm;border-top:1px solid #333;padding-top:0.3cm;font-size:8pt}
.firma .sello{display:inline-block;border:1px solid #999;padding:0.15cm 0.4cm;border-radius:4px;font-size:7pt;color:#555;margin-top:0.2cm}
.footer{position:fixed;bottom:0;left:0;right:0;text-align:center;font-size:6pt;color:#aaa;padding:0.2cm}
.notas{margin-top:0.3cm;padding:0.2cm;background:#f9f9f9;border-radius:4px;font-size:8pt}
</style></head><body>
'''
    doc += '<div class="folio">Folio: <strong>'+str(r.folio)+'</strong></div>'
    doc += '<div class="header"><h1>RECETA MÉDICA</h1><div class="sub">Electrónica - NOM-004</div></div>'
    doc += '<table class="info-table"><tr><td class="label">Paciente:</td><td>'+str(p.nombre)+' '+str(p.apellidos or '')+'</td><td class="label">Edad:</td><td>'+str(p.edad)+'</td></tr>'
    doc += '<tr><td class="label">Medico:</td><td>'+medico+'</td><td class="label">Cedula:</td><td>'+cedula+'</td></tr>'
    doc += '<tr><td class="label">Fecha:</td><td>'+r.created_at.strftime('%d/%m/%Y')+'</td><td class="label">Valida hasta:</td><td>'+str(r.valida_hasta or 'Indefinido')+'</td></tr></table>'
    doc += '<table class="meds"><thead><tr><th>Medicamento</th><th>Dosis</th><th>Frecuencia</th><th>Via</th><th>Duracion</th><th>Indicaciones</th></tr></thead><tbody>'+items+'</tbody></table>'
    if r.notas:
        doc += '<div class="notas"><strong>Notas:</strong> '+str(r.notas)+'</div>'
    doc += '<div class="qr-section"><img src="data:image/png;base64,'+qr_b64+'" alt="QR"><p>Escanee para validar la receta</p></div>'
    doc += '<div class="firma"><p>Firma del medico: _________________________________</p>'
    doc += '<p class="sello">'+medico+' | Ced. '+cedula+' | '+r.created_at.strftime('%d/%m/%Y %H:%M')+' | Folio: '+str(r.folio)+'</p></div>'
    doc += '<div class="footer">Documento generado por OpenEMR Lite - www.openemr.kali - Valide esta receta en: '+val_url+'</div></body></html>'
    fn = 'receta_'+str(r.folio).replace('/','-')+'.pdf'
    pdf_path = PDF_DIR / fn
    HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)

# ── Receta Validation ──────────────────────────────────────────────────────

@app.route("/validar/<folio>")
def validar_receta(folio):
    """Public page to validate a prescription by folio"""
    r = Prescription.query.filter_by(folio=folio).first()
    if not r:
        # Try by ID
        try:
            r = Prescription.query.get(int(folio))
        except:
            pass
    if not r:
        return '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:sans-serif;display:flex;justify-content:center;align-items:center;min-height:100vh;background:#f0f2f5}.card{background:white;border-radius:12px;padding:2rem;text-align:center;max-width:400px;box-shadow:0 2px 10px rgba(0,0,0,.1)}h1{color:#c62828}.badge{display:inline-block;padding:0.3rem 0.8rem;border-radius:20px;font-size:0.8rem;font-weight:600}</style></head><body><div class="card"><h1>❌</h1><h2>Receta no encontrada</h2><p>El folio ingresado no corresponde a ninguna receta registrada.</p><div class="badge" style="background:#fce4ec;color:#c62828">NO VÁLIDA</div></div></body></html>'
    
    p = r.patient
    medico = r.doctor_rel.nombre if r.doctor_rel else 'Dr.'
    cedula = r.doctor_rel.cedula if r.doctor_rel else ''
    items = ''
    for i in r.items:
        items += '<tr><td>'+str(i.medicamento)+'</td><td>'+str(i.dosis or '')+'</td><td>'+str(i.frecuencia or '')+'</td><td>'+str(i.via or '')+'</td><td>'+str(i.duracion or '')+'</td></tr>'
    vigente = '✅ VIGENTE' if (not r.valida_hasta or r.valida_hasta >= date.today()) else '❌ VENCIDA'
    color = '#2e7d32' if 'VIGENTE' in vigente else '#c62828'
    
    html = '''<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>
body{font-family:sans-serif;display:flex;justify-content:center;align-items:center;min-height:100vh;background:#f0f2f5;margin:0;padding:1rem}
.card{background:white;border-radius:12px;padding:2rem;max-width:500px;width:100%;box-shadow:0 2px 10px rgba(0,0,0,.1)}
h1{color:#1a1a2e;margin:0 0 0.3rem 0;font-size:1.2rem}
.badge{display:inline-block;padding:0.3rem 0.8rem;border-radius:20px;font-size:0.8rem;font-weight:600;margin-bottom:1rem}
table{width:100%;border-collapse:collapse;font-size:0.8rem;margin-top:0.5rem}
th{background:#1a1a2e;color:white;padding:0.2rem;text-align:left;font-size:0.65rem}
td{padding:0.2rem;border-bottom:1px solid #eee}
.label{color:#888;font-size:0.7rem}
.footer{text-align:center;font-size:0.6rem;color:#aaa;margin-top:1rem}
</style></head><body>
'''
    html += '<div class="card"><div class="badge" style="background:'+color+'15;color:'+color+'">'+vigente+'</div>'
    html += '<h1>Receta: '+str(r.folio)+'</h1>'
    html += '<p><span class="label">Paciente:</span> '+str(p.nombre)+' '+str(p.apellidos or '')+'</p>'
    html += '<p><span class="label">Medico:</span> '+medico+' (Ced. '+cedula+')</p>'
    html += '<p><span class="label">Emision:</span> '+r.created_at.strftime('%d/%m/%Y')+' | <span class="label">Valida hasta:</span> '+str(r.valida_hasta or 'Indefinido')+'</p>'
    if items:
        html += '<table><thead><tr><th>Medicamento</th><th>Dosis</th><th>Frec</th><th>Via</th><th>Dur</th></tr></thead><tbody>'+items+'</tbody></table>'
    html += '<div class="footer">Validado por OpenEMR Lite</div></div></body></html>'
    return html

# ── WhatsApp share ──────────────────────────────────────────────────────────

@app.route("/receta/<int:id>/whatsapp")
@login_required
def receta_whatsapp(id):
    r = Prescription.query.get_or_404(id)
    p = r.patient
    tel = p.telefono or ''
    if tel:
        # Clean phone number
        tel = re.sub(r'[^0-9]', '', tel)
        if tel and len(tel) >= 10:
            pdf_url = request.host_url.rstrip('/') + '/receta/' + str(r.id) + '/pdf'
            msg = 'Hola '+str(p.nombre)+', tu receta folio '+str(r.folio)+' esta lista. Descargala aqui: '+pdf_url
            wa_url = 'https://wa.me/52'+tel+'?text='+quote(msg)  # Mexico +52
            return redirect(wa_url)
    flash('Paciente sin telefono registrado', 'error')
    return redirect('/recetas')

# ── Laboratorio ────────────────────────────────────────────────────────────
@app.route("/laboratorio")
@login_required
def laboratorio():
    ordenes = LabOrder.query.order_by(LabOrder.fecha_orden.desc()).all()
    rows = ''
    for o in ordenes:
        rows += '<tr><td>'+str(o.fecha_orden)+'</td><td><a href="/paciente/'+str(o.patient.id)+'">'+o.patient.nombre+' '+str(o.patient.apellidos or '')+'</a></td>'
        rows += '<td>'+str(o.doctor or '')+'</td><td>'+('Pendiente' if not o.completado else 'Completo')+'</td>'
        rows += '<td><a href="/lab/'+str(o.id)+'" class="btn btn-sm btn-outline">Ver</a></td></tr>'
    if not rows: rows = '<tr><td colspan="5" class="empty">Sin ordenes</td></tr>'
    html = '<div class="header-bar"><h1>Laboratorio</h1><a href="/nuevo-lab" class="btn btn-primary">Nueva orden</a></div>'
    html += '<div class="card"><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Doctor</th><th>Estado</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html)

@app.route("/nuevo-lab", methods=["GET","POST"])
@login_required
def nuevo_lab():
    opts = ''
    for p in Patient.query.order_by(Patient.nombre).all():
        opts += '<option value="'+str(p.id)+'">'+str(p.nombre)+' '+str(p.apellidos or '')+'</option>'
    cats_html = ''
    for cat in LabCategory.query.all():
        cats_html += '<optgroup label="'+cat.name+'">'
        for t in cat.tests:
            cats_html += '<option value="'+str(t.id)+'">'+t.name+' ('+str(t.valor_ref_min or '')+'-'+str(t.valor_ref_max or '')+')</option>'
        cats_html += '</optgroup>'
    if request.method == "POST":
        o = LabOrder(patient_id=request.form['patient_id'], doctor=request.form.get('doctor',current_user.nombre), notas=request.form.get('notas'))
        db.session.add(o); db.session.commit()
        for tid in request.form.getlist('tests'):
            t = LabTest.query.get(int(tid))
            if t:
                db.session.add(LabResult(order_id=o.id, test_name=t.name, unidad=t.unidad or '',
                    valor_ref=str(t.valor_ref_min or '')+'-'+str(t.valor_ref_max or '')))
        db.session.commit()
        flash('Orden creada','success'); return redirect('/lab/'+str(o.id)+'/resultados')
    html = '<div class="header-bar"><h1>Nueva Orden de Laboratorio</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>'+opts+'</select></div>'
    html += '<div><label>Doctor</label><input name="doctor" value="'+current_user.nombre+'"></div></div>'
    html += '<div><label>Estudios</label><select name="tests" multiple size="10" style="height:200px">'+cats_html+'</select></div>'
    html += '<div><label>Notas</label><textarea name="notas"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Crear</button><a href="/laboratorio" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/lab/<int:id>")
@login_required
def ver_lab(id):
    o = LabOrder.query.get_or_404(id); p = o.patient
    res = ''
    for r in o.results:
        res += '<tr><td>'+str(r.test_name)+'</td><td>'+str(r.resultado or '')+'</td><td>'+str(r.unidad or '')+'</td><td>'+str(r.valor_ref or '')+'</td><td>'+str(r.flag or '')+'</td></tr>'
    if not res: res = '<tr><td colspan="5" class="empty">Sin resultados</td></tr>'
    html = '<div class="header-bar"><div><h1>Laboratorio</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+' - '+str(o.fecha_orden)+'</div></div><a href="/lab/'+str(o.id)+'/resultados" class="btn btn-success">Resultados</a><a href="/paciente/'+str(p.id)+'" class="btn btn-outline">Paciente</a></div>'
    html += '<div class="card"><table><thead><tr><th>Estudio</th><th>Resultado</th><th>Unidad</th><th>Ref</th><th>Flag</th></tr></thead><tbody>'+res+'</tbody></table></div>'
    return render(html)

@app.route("/lab/<int:id>/resultados", methods=["GET","POST"])
@login_required
def lab_resultados(id):
    o = LabOrder.query.get_or_404(id)
    if request.method == "POST":
        for r in o.results:
            r.resultado = request.form.get('res_'+str(r.id))
            r.flag = request.form.get('flag_'+str(r.id), 'normal')
        o.completado = True; o.fecha_resultado = date.today()
        db.session.commit()
        flash('Resultados guardados','success'); return redirect('/lab/'+str(id))
    form_html = ''
    for r in o.results:
        form_html += '<div style="border:1px solid #eee;border-radius:8px;padding:0.8rem;margin-bottom:0.5rem">'
        form_html += '<div class="grid-2"><div><label>'+str(r.test_name)+'</label><input name="res_'+str(r.id)+'" value="'+str(r.resultado or '')+'"></div>'
        form_html += '<div><label>Flag</label><select name="flag_'+str(r.id)+'"><option value="normal">Normal</option><option value="alto">Alto</option><option value="bajo">Bajo</option><option value="critico">Critico</option></select></div></div>'
        form_html += '<small>Ref: '+str(r.valor_ref or '')+'</small></div>'
    html = '<div class="header-bar"><h1>Capturar Resultados</h1></div><div class="card"><form method="POST">'+form_html
    html += '<div class="flex"><button class="btn btn-success">Guardar</button><a href="/lab/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

# ── Vacunas ────────────────────────────────────────────────────────────────
@app.route("/vacunas")
@login_required
def vacunas():
    vacs = Vaccine.query.order_by(Vaccine.fecha_aplicacion.desc()).all()
    rows = ''
    for v in vacs:
        rows += '<tr><td>'+str(v.vacuna)+'</td><td>'+str(v.fecha_aplicacion)+'</td><td><a href="/paciente/'+str(v.patient.id)+'">'+v.patient.nombre+' '+str(v.patient.apellidos or '')+'</a></td>'
        rows += '<td>'+str(v.dosis or '')+'</td><td>'+str(v.lote or '')+'</td><td>'+str(v.proxima_dosis or '')+'</td></tr>'
    if not rows: rows = '<tr><td colspan="6" class="empty">Sin vacunas</td></tr>'
    html = '<div class="header-bar"><h1>Vacunas</h1><a href="/nueva-vacuna" class="btn btn-primary">Aplicar</a></div>'
    html += '<div class="card"><table><thead><tr><th>Vacuna</th><th>Fecha</th><th>Paciente</th><th>Dosis</th><th>Lote</th><th>Proxima</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html)

@app.route("/nueva-vacuna", methods=["GET","POST"])
@login_required
def nueva_vacuna():
    opts = ''; pats = Patient.query.order_by(Patient.nombre).all()
    for p in pats: opts += '<option value="'+str(p.id)+'">'+str(p.nombre)+' '+str(p.apellidos or '')+'</option>'
    if request.method == "POST":
        v = Vaccine(patient_id=request.form['patient_id'], vacuna=request.form['vacuna'],
            fecha_aplicacion=datetime.strptime(request.form['fecha_aplicacion'],'%Y-%m-%d'),
            lote=request.form.get('lote'), laboratorio=request.form.get('laboratorio'),
            dosis=request.form.get('dosis'), aplicador=request.form.get('aplicador',current_user.nombre))
        if request.form.get('proxima_dosis'):
            v.proxima_dosis = datetime.strptime(request.form['proxima_dosis'],'%Y-%m-%d')
        v.notas = request.form.get('notas')
        db.session.add(v); db.session.commit()
        flash('Vacuna registrada','success'); return redirect('/vacunas')
    html = '<div class="header-bar"><h1>Aplicar Vacuna</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>'+opts+'</select></div>'
    html += '<div><label>Vacuna</label><select name="vacuna" required><option>Influenza</option><option>COVID-19</option><option>Hepatitis B</option><option>Tetanos</option><option>Neumococo</option><option>VPH</option><option>Varicela</option><option>Otra</option></select></div>'
    html += '<div><label>Fecha</label><input type="date" name="fecha_aplicacion" value="'+str(date.today())+'"></div>'
    html += '<div><label>Dosis</label><select name="dosis"><option>1ra</option><option>2da</option><option>Refuerzo</option><option>Unica</option></select></div>'
    html += '<div><label>Lote</label><input name="lote"></div><div><label>Laboratorio</label><input name="laboratorio"></div>'
    html += '<div><label>Proxima</label><input type="date" name="proxima_dosis"></div><div><label>Aplicador</label><input name="aplicador" value="'+current_user.nombre+'"></div></div>'
    html += '<div><label>Notas</label><textarea name="notas"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/vacunas" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

# ── Farmacia ────────────────────────────────────────────────────────────────
@app.route("/farmacia")
@login_required
def farmacia():
    prods = PharmacyProduct.query.order_by(PharmacyProduct.nombre).all()
    rows = ''
    for p in prods:
        rows += '<tr><td>'+str(p.codigo or '')+'</td><td>'+str(p.nombre)+'</td><td>'+str(p.presentacion or '')+'</td><td>'+str(p.stock)+'</td><td>$'+'{:.2f}'.format(p.precio)+'</td>'
        rows += '<td><a href="/farmacia/'+str(p.id)+'/movimiento" class="btn btn-sm btn-outline">Mov</a></td></tr>'
    if not rows: rows = '<tr><td colspan="6" class="empty">Sin productos</td></tr>'
    html = '<div class="header-bar"><h1>Farmacia</h1><a href="/farmacia/nuevo" class="btn btn-primary">Nuevo producto</a></div>'
    html += '<div class="card"><table><thead><tr><th>Codigo</th><th>Producto</th><th>Presentacion</th><th>Stock</th><th>Precio</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html)

@app.route("/farmacia/nuevo", methods=["GET","POST"])
@login_required
def farmacia_nuevo():
    if request.method == "POST":
        p = PharmacyProduct(codigo=request.form.get('codigo'), nombre=request.form['nombre'],
            presentacion=request.form.get('presentacion'),
            stock=int(request.form.get('stock',0)), stock_minimo=int(request.form.get('stock_minimo',5)),
            precio=float(request.form.get('precio',0)))
        db.session.add(p); db.session.commit()
        flash('Producto agregado','success'); return redirect('/farmacia')
    html = '<div class="header-bar"><h1>Nuevo Producto</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Codigo</label><input name="codigo"></div><div><label>Nombre</label><input name="nombre" required></div>'
    html += '<div><label>Presentacion</label><input name="presentacion"></div><div><label>Stock</label><input type="number" name="stock" value="0"></div>'
    html += '<div><label>Stock minimo</label><input type="number" name="stock_minimo" value="5"></div><div><label>Precio</label><input type="number" step="0.01" name="precio" value="0"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/farmacia" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/farmacia/<int:id>/movimiento", methods=["GET","POST"])
@login_required
def farmacia_movimiento(id):
    p = PharmacyProduct.query.get_or_404(id)
    if request.method == "POST":
        tipo = request.form['tipo']; cant = int(request.form['cantidad'])
        m = PharmacyMovement(product_id=id, tipo=tipo, cantidad=cant, referencia=request.form.get('referencia'))
        if tipo == 'entrada': p.stock += cant
        else: p.stock = max(0, p.stock - cant)
        db.session.add(m); db.session.commit()
        flash('Movimiento registrado','success'); return redirect('/farmacia')
    html = '<div class="header-bar"><h1>Movimiento - '+p.nombre+'</h1><div class="sub">Stock: '+str(p.stock)+'</div></div>'
    html += '<div class="card"><form method="POST"><div class="grid-2"><div><label>Tipo</label><select name="tipo"><option value="entrada">Entrada</option><option value="salida">Salida</option></select></div>'
    html += '<div><label>Cantidad</label><input type="number" name="cantidad" required min="1"></div>'
    html += '<div><label>Referencia</label><input name="referencia"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/farmacia" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

# ── Facturacion ────────────────────────────────────────────────────────────
@app.route("/facturacion")
@login_required
def facturacion():
    invs = Invoice.query.order_by(Invoice.fecha.desc()).all()
    total_p = sum(i.total for i in invs if not i.pagado)
    total_c = sum(i.total for i in invs if i.pagado)
    rows = ''
    for i in invs:
        rows += '<tr><td>'+str(i.folio)+'</td><td>'+str(i.fecha)+'</td><td><a href="/paciente/'+str(i.patient.id)+'">'+i.patient.nombre+' '+str(i.patient.apellidos or '')+'</a></td>'
        rows += '<td>$'+'{:.2f}'.format(i.total)+'</td><td>'+('Pendiente' if not i.pagado else 'Pagado')+'</td>'
        rows += '<td><a href="/factura/'+str(i.id)+'/pagar" class="btn btn-success btn-sm">Pagar</a></td></tr>'
    if not rows: rows = '<tr><td colspan="6" class="empty">Sin facturas</td></tr>'
    html = '<div class="header-bar"><h1>Facturacion</h1><a href="/nueva-factura" class="btn btn-primary">Nueva factura</a></div>'
    html += '<div class="stats"><div class="stat-card red"><div class="num">$'+'{:.2f}'.format(total_p)+'</div><div class="label">Pendiente</div></div>'
    html += '<div class="stat-card green"><div class="num">$'+'{:.2f}'.format(total_c)+'</div><div class="label">Cobrado</div></div></div>'
    html += '<div class="card"><table><thead><tr><th>Folio</th><th>Fecha</th><th>Paciente</th><th>Total</th><th>Estado</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html)

@app.route("/nueva-factura", methods=["GET","POST"])
@login_required
def nueva_factura():
    opts = ''; pats = Patient.query.order_by(Patient.nombre).all()
    for p in pats: opts += '<option value="'+str(p.id)+'">'+str(p.nombre)+' '+str(p.apellidos or '')+'</option>'
    if request.method == "POST":
        folio = 'FAC-'+datetime.now().strftime('%Y%m%d-%H%M%S')
        total = 0
        inv = Invoice(patient_id=request.form['patient_id'], folio=folio, concepto=request.form.get('concepto'),
            forma_pago=request.form.get('forma_pago'), descuento=float(request.form.get('descuento',0)))
        db.session.add(inv); db.session.flush()
        for i in range(6):
            desc = request.form.get('desc_'+str(i))
            if desc:
                cant = int(request.form.get('cant_'+str(i),1))
                pu = float(request.form.get('pu_'+str(i),0))
                imp = cant * pu
                db.session.add(InvoiceItem(invoice_id=inv.id, descripcion=desc, cantidad=cant, precio_unitario=pu, importe=imp))
                total += imp
        inv.subtotal = total; inv.total = total - inv.descuento
        db.session.commit()
        flash('Factura creada','success'); return redirect('/facturacion')
    html = '<div class="header-bar"><h1>Nueva Factura</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>'+opts+'</select></div>'
    html += '<div><label>Concepto</label><input name="concepto"></div>'
    html += '<div><label>Pago</label><select name="forma_pago"><option>Efectivo</option><option>Tarjeta</option><option>Transferencia</option></select></div>'
    html += '<div><label>Descuento</label><input type="number" step="0.01" name="descuento" value="0"></div></div>'
    for i in range(6):
        html += '<div class="grid-3" style="border:1px solid #eee;border-radius:8px;padding:0.8rem;margin-bottom:0.3rem">'
        html += '<div><label>Item '+str(i+1)+'</label><input name="desc_'+str(i)+'"></div>'
        html += '<div><label>Cant</label><input type="number" name="cant_'+str(i)+'" value="1" min="1"></div>'
        html += '<div><label>P/U</label><input type="number" step="0.01" name="pu_'+str(i)+'" value="0"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Crear</button><a href="/facturacion" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/factura/<int:id>/pagar")
@login_required
def pagar_factura(id):
    i = Invoice.query.get_or_404(id); i.pagado = True; i.fecha_pago = date.today(); db.session.commit()
    flash('Factura pagada','success'); return redirect('/facturacion')

# ── Admin ──────────────────────────────────────────────────────────────────
@app.route("/admin/usuarios")
@login_required
@require_permission('all')
def admin_usuarios():
    users = User.query.all(); rows = ''
    for u in users:
        rows += '<tr><td>'+str(u.username)+'</td><td>'+str(u.nombre or '')+'</td><td>'+str(u.cedula or '')+'</td><td>'+(u.role.name if u.role else '')+'</td><td>'+('Activo' if u.is_active else 'Inactivo')+'</td></tr>'
    html = '<div class="header-bar"><h1>Usuarios</h1><a href="/admin/usuario/nuevo" class="btn btn-primary">Nuevo</a></div>'
    html += '<div class="card"><table><thead><tr><th>Usuario</th><th>Nombre</th><th>Cedula</th><th>Rol</th><th>Estado</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html)

@app.route("/admin/usuario/nuevo", methods=["GET","POST"])
@login_required
@require_permission('all')
def admin_usuario_nuevo():
    roles_opts = ''; roles = Role.query.all()
    for r in roles: roles_opts += '<option value="'+str(r.id)+'">'+r.name+'</option>'
    if request.method == "POST":
        u = User(username=request.form['username'], nombre=request.form.get('nombre'),
            cedula=request.form.get('cedula'), role_id=request.form.get('role_id'))
        u.set_password(request.form['password'])
        db.session.add(u); db.session.commit()
        flash('Usuario creado','success'); return redirect('/admin/usuarios')
    html = '<div class="header-bar"><h1>Nuevo Usuario</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Usuario</label><input name="username" required></div><div><label>Nombre</label><input name="nombre"></div>'
    html += '<div><label>Cedula</label><input name="cedula"></div><div><label>Rol</label><select name="role_id" required>'+roles_opts+'</select></div>'
    html += '<div><label>Password</label><input type="password" name="password" required></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/admin/usuarios" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/admin/cie10")
@login_required
def admin_cie10():
    q = request.args.get('q','')
    codes = CIE10.query.filter(CIE10.codigo.contains(q) | CIE10.descripcion.contains(q)).order_by(CIE10.codigo).all() if q else CIE10.query.order_by(CIE10.codigo).all()
    rows = ''
    for c in codes: rows += '<tr><td>'+c.codigo+'</td><td>'+c.descripcion[:100]+'</td><td>'+str(c.categoria or '')+'</td></tr>'
    if not rows: rows = '<tr><td colspan="3" class="empty">Sin resultados</td></tr>'
    html = '<div class="header-bar"><h1>CIE-10</h1><form method="GET" class="flex"><input type="text" name="q" value="'+q+'" placeholder="Buscar..." style="width:250px"><button class="btn btn-sm">Buscar</button></form></div>'
    html += '<div class="card"><p>'+str(len(codes))+' codigos</p><table><thead><tr><th>Codigo</th><th>Descripcion</th><th>Categoria</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html)

# ── Reportes ───────────────────────────────────────────────────────────────
@app.route("/reportes")
@login_required
def reportes():
    html = '<div class="header-bar"><h1>Reportes</h1></div><div class="grid-3">'
    html += '<div class="card"><h2>Listado pacientes</h2><a href="/reporte/pacientes" class="btn btn-primary">PDF</a></div>'
    html += '<div class="card"><h2>Heridas activas</h2><a href="/reporte/heridas" class="btn btn-primary">PDF</a></div>'
    html += '<div class="card"><h2>Citas proximas</h2><a href="/reporte/citas" class="btn btn-primary">PDF</a></div>'
    html += '<div class="card"><h2>Farmacia</h2><a href="/reporte/farmacia" class="btn btn-primary">PDF</a></div></div>'
    return render(html)

@app.route("/reporte/pacientes")
@login_required
def reporte_pacientes():
    pats = Patient.query.order_by(Patient.nombre).all(); rows = ''
    for p in pats: rows += '<tr><td>'+str(p.nombre)+' '+str(p.apellidos or '')+'</td><td>'+str(p.edad)+'</td><td>'+str(p.sexo or '')+'</td><td>'+str((p.diagnosticos or '')[:60])+'</td></tr>'
    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Helvetica,sans-serif;padding:1cm}h1{color:#1a1a2e}table{width:100%;border-collapse:collapse;font-size:9pt}th,td{border:1px solid #ccc;padding:0.2cm;text-align:left}th{background:#f0f0f0}</style></head><body>'
    doc += '<h1>Pacientes</h1><p>Total: '+str(len(pats))+'</p><table><thead><tr><th>Nombre</th><th>Edad</th><th>Sexo</th><th>Dx</th></tr></thead><tbody>'+rows+'</tbody></table></body></html>'
    fn = 'pacientes_'+datetime.now().strftime('%Y%m%d')+'.pdf'
    pdf_path = PDF_DIR / fn; HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)

@app.route("/reporte/heridas")
@login_required
def reporte_heridas():
    wounds = Wound.query.filter_by(activa=True).all(); rows = ''
    for w in wounds: rows += '<tr><td>'+w.patient.nombre+' '+str(w.patient.apellidos or '')+'</td><td>'+str(w.tipo)+'</td><td>'+str(w.localizacion)+'</td><td>'+str(w.tamano or '')+'</td></tr>'
    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Helvetica,sans-serif;padding:1cm}h1{color:#1a1a2e}table{width:100%;border-collapse:collapse;font-size:9pt}th,td{border:1px solid #ccc;padding:0.2cm;text-align:left}th{background:#f0f0f0}</style></head><body>'
    doc += '<h1>Heridas Activas</h1><p>Total: '+str(len(wounds))+'</p><table><thead><tr><th>Paciente</th><th>Tipo</th><th>Localizacion</th><th>Tamano</th></tr></thead><tbody>'+rows+'</tbody></table></body></html>'
    fn = 'heridas_'+datetime.now().strftime('%Y%m%d')+'.pdf'
    pdf_path = PDF_DIR / fn; HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)

@app.route("/reporte/citas")
@login_required
def reporte_citas():
    week = datetime.now()+timedelta(days=7)
    citas = Appointment.query.filter(Appointment.fecha >= datetime.now(), Appointment.fecha <= week).order_by(Appointment.fecha).all(); rows = ''
    for c in citas: rows += '<tr><td>'+c.fecha.strftime('%d/%m/%Y %H:%M')+'</td><td>'+c.patient.nombre+' '+str(c.patient.apellidos or '')+'</td><td>'+str(c.tipo or '')+'</td><td>'+str(c.lugar or '')+'</td></tr>'
    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Helvetica,sans-serif;padding:1cm}h1{color:#1a1a2e}table{width:100%;border-collapse:collapse;font-size:9pt}th,td{border:1px solid #ccc;padding:0.2cm;text-align:left}th{background:#f0f0f0}</style></head><body>'
    doc += '<h1>Citas Proximas (7d)</h1><p>Total: '+str(len(citas))+'</p><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Lugar</th></tr></thead><tbody>'+rows+'</tbody></table></body></html>'
    fn = 'citas_'+datetime.now().strftime('%Y%m%d')+'.pdf'
    pdf_path = PDF_DIR / fn; HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)

@app.route("/reporte/farmacia")
@login_required
def reporte_farmacia():
    prods = [p for p in PharmacyProduct.query.all() if p.stock <= p.stock_minimo]; rows = ''
    for p in prods: rows += '<tr><td>'+str(p.codigo or '')+'</td><td>'+str(p.nombre)+'</td><td>'+str(p.stock)+'</td><td>'+str(p.stock_minimo)+'</td></tr>'
    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Helvetica,sans-serif;padding:1cm}h1{color:#1a1a2e}table{width:100%;border-collapse:collapse;font-size:9pt}th,td{border:1px solid #ccc;padding:0.2cm;text-align:left}th{background:#f0f0f0}</style></head><body>'
    doc += '<h1>Stock Bajo</h1><p>'+str(len(prods))+' productos</p><table><thead><tr><th>Codigo</th><th>Producto</th><th>Stock</th><th>Min</th></tr></thead><tbody>'+rows+'</tbody></table></body></html>'
    fn = 'stock_'+datetime.now().strftime('%Y%m%d')+'.pdf'
    pdf_path = PDF_DIR / fn; HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)

# ═══════════════════════════════════════════════════════════════════════════
# ── NOM-004 Compliance Module ─────────────────────────────────────────────
# ═══════════════════════════════════════════════════════════════════════════

def _norma_nav(active):
    types = FacilityType.query.order_by(FacilityType.id).all()
    nav = '<div class="flex" style="margin-bottom:1rem;flex-wrap:wrap;gap:0.3rem">'
    nav += '<a href="/norma" class="btn ' + ('btn-primary' if active=='resumen' else 'btn-outline') + '">Resumen</a>'
    for t in types:
        nav += '<a href="/norma/' + t.code + '" class="btn ' + ('btn-primary' if active==t.code else 'btn-outline') + ' btn-sm">' + t.name + '</a>'
    nav += '</div>'
    return nav

def _cat_badge(cat):
    colors = {'guarda': '#1565c0', 'general': '#2e7d32', 'hospitalizacion': '#e65100', 'consulta': '#6a1b9a', 
              'quirurgico': '#c62828', 'egreso': '#00838f', 'contenido': '#4a148c', 'criterios': '#37474f',
              'urgencias': '#d32f2f', 'evolucion': '#1976d2', 'referencia': '#f57c00', 'interconsulta': '#388e3c',
              'preoperatoria': '#7b1fa2', 'preanestesica': '#0097a7', 'postoperatoria': '#c2185b',
              'postanestesica': '#455a64', 'papel': '#1565c0', 'generales': '#2e7d32', 'mobiliario': '#1565c0',
              'equipo': '#2e7d32', 'instrumental': '#e65100', 'varios': '#6a1b9a',
              'infraestructura': '#c62828'}
    c = colors.get(cat, '#888')
    return '<span style="background:'+c+';color:white;padding:0.1rem 0.4rem;border-radius:4px;font-size:0.6rem;font-weight:600">'+cat+'</span>'

def _status_badge(status):
    if status == 'cumple': return '<span class="badge badge-active">✓ Cumple</span>'
    if status == 'no_cumple': return '<span class="badge badge-inactive">✗ No cumple</span>'
    if status == 'n_a': return '<span class="badge badge-info">N/A</span>'
    return '<span class="badge badge-pending">? Pendiente</span>'

@app.route("/norma")
@login_required
def norma_resumen():
    types = FacilityType.query.order_by(FacilityType.id).all()
    cards = ''
    for t in types:
        req_count = NormRequirement.query.filter_by(facility_type_id=t.id).count()
        cards += '<div class="card"><h2>Sección '+t.apendice+' — '+t.name+'</h2>'
        cards += '<p style="color:#666;font-size:0.8rem;margin-bottom:0.5rem">'+str(t.description)+'</p>'
        cards += '<div class="flex"><span class="badge badge-info">'+str(req_count)+' requisitos</span>'

        cards += '</div></div>'
    
    # Count total reqs
    total_reqs = NormRequirement.query.count()
    content = '<div class="header-bar"><h1>NOM-004-SSA3-2012</h1><div class="sub">Del expediente clínico — '+str(total_reqs)+' requisitos en total</div></div>'
    content += _norma_nav('resumen')
    content += cards
    return render(content, 'NOM-004 - OpenEMR Lite')

@app.route("/norma/<type_code>")
@login_required
def norma_type_detail(type_code):
    ft = FacilityType.query.filter_by(code=type_code).first_or_404()
    reqs = NormRequirement.query.filter_by(facility_type_id=ft.id).order_by(NormRequirement.order_num).all()
    
    cats = {}
    for r in reqs:
        cats.setdefault(r.category, []).append(r)
    
    blocks = ''
    for cat, items in cats.items():
        rows = ''
        for r in items:
            rows += '<tr><td>'+r.code+'</td><td>'+r.description+'</td></tr>'
        blocks += '<div class="card"><h2>'+_cat_badge(cat)+' '+cat.capitalize()+'</h2>'
        blocks += '<table><thead><tr><th>Codigo</th><th>Requisito</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    
    content = '<div class="header-bar"><h1>Sección '+ft.apendice+': '+ft.name+'</h1><div class="sub">'+str(ft.description)+'</div></div>'
    content += _norma_nav(ft.code)
    content += blocks
    return render(content, ft.name+' - NOM-004')

# ── NOM-004 Notas Clínicas ─────────────────────────────────────────────────

def _ntype_label(t):
    labels = {'urgencias':'Urgencias','evolucion':'Evolucion','referencia':'Referencia','interconsulta':'Interconsulta',
              'preoperatoria':'Pre-Op','preanestesica':'Pre-Anestesica','postoperatoria':'Post-Op',
              'postanestesica':'Post-Anestesica','egreso':'Egreso','consulta':'SOAP'}
    return labels.get(t, t)

def _cie_opts(selected=None):
    opts = ''
    for c in CIE10.query.order_by(CIE10.codigo).all():
        sel = ' selected' if selected and c.codigo in selected else ''
        opts += '<option value="'+c.codigo+'"'+sel+'>'+c.codigo+' - '+c.descripcion[:60]+'</option>'
    return opts

def _sig_card(p):
    sv = '<div class="card"><h2>Signos Vitales</h2>'
    sv += '<div class="grid-2"><div><label>TA (mmHg)</label><input name="tension_arterial" value="'+str(p.get('tension_arterial','') or '')+'" placeholder="120/80"></div>'
    sv += '<div><label>FC (lpm)</label><input name="frecuencia_cardiaca" value="'+str(p.get('frecuencia_cardiaca','') or '')+'" placeholder="72"></div>'
    sv += '<div><label>FR (rpm)</label><input name="frecuencia_respiratoria" value="'+str(p.get('frecuencia_respiratoria','') or '')+'" placeholder="16"></div>'
    sv += '<div><label>Temperatura (°C)</label><input name="temperatura" value="'+str(p.get('temperatura','') or '')+'" placeholder="36.5"></div>'
    sv += '<div><label>SpO2 (%)</label><input name="saturacion" value="'+str(p.get('saturacion','') or '')+'" placeholder="98"></div>'
    sv += '<div><label>Peso (kg)</label><input name="peso" value="'+str(p.get('peso','') or '')+'" placeholder="70"></div></div></div>'
    return sv

@app.route("/paciente/<int:id>/nota-urgencias", methods=["GET","POST"])
@login_required
def nota_urgencias(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='urgencias',
            motivo_ingreso=request.form.get('motivo_ingreso'),
            subjetivo=request.form.get('subjetivo'), objetivo=request.form.get('objetivo'),
            assessment=request.form.get('assessment'), plan=request.form.get('plan'),
            servicio=request.form.get('servicio'), destino=request.form.get('destino'),
            doctor=request.form.get('doctor',current_user.nombre), cedula=request.form.get('cedula'),
            cie10_codes=','.join(request.form.getlist('cie10_codes')),
            hora_ingreso=datetime.strptime(request.form.get('hora_ingreso','00:00'),'%H:%M').time() if request.form.get('hora_ingreso') else None,
            tension_arterial=request.form.get('tension_arterial'), frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'),
            frecuencia_respiratoria=request.form.get('frecuencia_respiratoria'), temperatura=request.form.get('temperatura'),
            saturacion=request.form.get('saturacion'), lugar=request.form.get('lugar'))
        db.session.add(n); db.session.commit()
        flash('Nota de Urgencias guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota de Urgencias (NU) - NOM-004 8.1</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-2">'
    html += '<div><label>Servicio</label><select name="servicio"><option>Urgencias</option><option>Hospitalizacion</option><option>Consulta</option></select></div>'
    html += '<div><label>Hora de Ingreso</label><input type="time" name="hora_ingreso" value="'+datetime.now().strftime('%H:%M')+'"></div>'
    html += '</div><label>Motivo de Ingreso</label><textarea name="motivo_ingreso" rows="2" required></textarea>'
    html += '<div class="grid-2"><div><label>Subjetivo (interrogatorio)</label><textarea name="subjetivo" rows="4"></textarea></div>'
    html += '<div><label>Objetivo (exploracion)</label><textarea name="objetivo" rows="4"></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Diagnostico (Assessment)</label><textarea name="assessment" rows="3" required></textarea></div>'
    html += '<div><label>Plan / Tratamiento</label><textarea name="plan" rows="3" required></textarea></div></div>'
    html += _sig_card({})
    html += '<div class="grid-2"><div><label>Destino del paciente</label><select name="destino"><option>Observacion</option><option>Hospitalizacion</option><option>Domicilio</option><option>Referencia a otro hospital</option><option>Defuncion</option></select></div>'
    html += '<div><label>Lugar de atencion</label><input name="lugar" placeholder="Hospital, Clinica"></div></div>'
    html += '<div class="grid-2"><div><label>Medico</label><input name="doctor" value="'+current_user.nombre+'"></div>'
    html += '<div><label>Cedula Profesional</label><input name="cedula" placeholder="12345678"></div></div>'
    html += '<div><label>CIE-10 (multi-select)</label><select name="cie10_codes" multiple size="5">'+_cie_opts()+'''</select></div>
    <div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'''+str(id)+'''" class="btn btn-outline">Cancelar</a></div></form>'''
    return render(html, 'Nota de Urgencias')

@app.route("/paciente/<int:id>/nota-evolucion", methods=["GET","POST"])
@login_required
def nota_evolucion(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='evolucion',
            subjetivo=request.form.get('evolucion'), objetivo=request.form.get('exploracion'),
            assessment=request.form.get('assessment'), plan=request.form.get('plan'),
            doctor=request.form.get('doctor',current_user.nombre), lugar=request.form.get('lugar'),
            tension_arterial=request.form.get('tension_arterial'), frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'),
            frecuencia_respiratoria=request.form.get('frecuencia_respiratoria'), temperatura=request.form.get('temperatura'),
            saturacion=request.form.get('saturacion'), cie10_codes=','.join(request.form.getlist('cie10_codes')))
        db.session.add(n); db.session.commit()
        flash('Nota de Evolucion guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota de Evolucion (NE) - NOM-004 8.2</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Evolucion</label><textarea name="evolucion" rows="5" required></textarea></div>'
    html += '<div><label>Exploracion Fisica</label><textarea name="exploracion" rows="5" required></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Evaluacion / Diagnostico</label><textarea name="assessment" rows="3"></textarea></div>'
    html += '<div><label>Plan</label><textarea name="plan" rows="3"></textarea></div></div>'
    html += _sig_card({})
    html += '<div class="grid-2"><div><label>Medico</label><input name="doctor" value="'+current_user.nombre+'"></div>'
    html += '<div><label>Lugar</label><input name="lugar" placeholder="Servicio / Area"></div></div>'
    html += '<div><label>CIE-10</label><select name="cie10_codes" multiple size="3">'+_cie_opts()+'''</select></div>
    <div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'''+str(id)+'''" class="btn btn-outline">Cancelar</a></div></form>'''
    return render(html, 'Nota de Evolucion')

@app.route("/paciente/<int:id>/nota-referencia", methods=["GET","POST"])
@login_required
def nota_referencia(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='referencia',
            establecimiento_origen=request.form.get('establecimiento_origen'),
            establecimiento_destino=request.form.get('establecimiento_destino'),
            resumen_clinico=request.form.get('resumen_clinico'),
            assessment=request.form.get('diagnostico'), plan=request.form.get('plan'),
            doctor=request.form.get('doctor',current_user.nombre), cedula=request.form.get('cedula'))
        db.session.add(n); db.session.commit()
        flash('Nota de Referencia guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota de Referencia/Traslado (NT) - NOM-004 8.3</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Establecimiento Origen</label><input name="establecimiento_origen" required></div>'
    html += '<div><label>Establecimiento Destino</label><input name="establecimiento_destino" required></div></div>'
    html += '<label>Resumen Clinico</label><textarea name="resumen_clinico" rows="4" required></textarea>'
    html += '<div class="grid-2"><div><label>Diagnostico</label><textarea name="diagnostico" rows="2"></textarea></div>'
    html += '<div><label>Plan de Tratamiento</label><textarea name="plan" rows="2"></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Medico</label><input name="doctor" value="'+current_user.nombre+'"></div>'
    html += '<div><label>Cedula</label><input name="cedula" placeholder="12345678"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form>'
    return render(html, 'Nota de Referencia')

@app.route("/paciente/<int:id>/nota-interconsulta", methods=["GET","POST"])
@login_required
def nota_interconsulta(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='interconsulta',
            motivo_interconsulta=request.form.get('motivo_interconsulta'),
            subjetivo=request.form.get('interrogatorio'), objetivo=request.form.get('exploracion'),
            assessment=request.form.get('diagnostico'), sugerencias=request.form.get('sugerencias'),
            doctor=request.form.get('doctor',current_user.nombre), lugar=request.form.get('servicio_solicitante'))
        db.session.add(n); db.session.commit()
        flash('Nota de Interconsulta guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota de Interconsulta - NOM-004 8.4</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><label>Motivo de Interconsulta</label><textarea name="motivo_interconsulta" rows="2" required></textarea>'
    html += '<div class="grid-2"><div><label>Interrogatorio</label><textarea name="interrogatorio" rows="4"></textarea></div>'
    html += '<div><label>Exploracion</label><textarea name="exploracion" rows="4"></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Diagnostico</label><textarea name="diagnostico" rows="2"></textarea></div>'
    html += '<div><label>Sugerencias</label><textarea name="sugerencias" rows="2"></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Medico solicitante</label><input name="doctor" value="'+current_user.nombre+'"></div>'
    html += '<div><label>Servicio solicitante</label><input name="servicio_solicitante" placeholder="Ej: Cirugia, Medicina Interna"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form>'
    return render(html, 'Nota de Interconsulta')

@app.route("/paciente/<int:id>/nota-preoperatoria", methods=["GET","POST"])
@login_required
def nota_preoperatoria(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='preoperatoria',
            dx_quirurgico=request.form.get('dx_quirurgico'), cirugia_propuesta=request.form.get('cirugia_propuesta'),
            hallazgos_relevantes=request.form.get('hallazgos_relevantes'), riesgos_quirurgicos=request.form.get('riesgos_quirurgicos'),
            plan=request.form.get('alternativas'), doctor=request.form.get('doctor',current_user.nombre),
            tension_arterial=request.form.get('tension_arterial'), frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'),
            frecuencia_respiratoria=request.form.get('frecuencia_respiratoria'), temperatura=request.form.get('temperatura'))
        db.session.add(n); db.session.commit()
        flash('Nota Pre-Operatoria guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota Pre-Operatoria (NPE-O) - NOM-004 8.5</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Diagnostico Quirurgico</label><textarea name="dx_quirurgico" rows="2" required></textarea></div>'
    html += '<div><label>Cirugia Propuesta</label><textarea name="cirugia_propuesta" rows="2" required></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Hallazgos Relevantes</label><textarea name="hallazgos_relevantes" rows="3"></textarea></div>'
    html += '<div><label>Riesgos Quirurgicos</label><textarea name="riesgos_quirurgicos" rows="3"></textarea></div></div>'
    html += '<label>Alternativas de Tratamiento</label><textarea name="alternativas" rows="2"></textarea>'
    html += _sig_card({})
    html += '<label>Medico</label><input name="doctor" value="'+current_user.nombre+'">'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form>'
    return render(html, 'Nota Pre-Operatoria')

@app.route("/paciente/<int:id>/nota-preanestesica", methods=["GET","POST"])
@login_required
def nota_preanestesica(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='preanestesica',
            evaluacion_via_aerea=request.form.get('evaluacion_via_aerea'),
            clasificacion_asa=request.form.get('clasificacion_asa'), alergias=request.form.get('alergias'),
            plan_anestesico=request.form.get('plan_anestesico'), plan=request.form.get('medicamentos'),
            doctor=request.form.get('doctor',current_user.nombre), lugar=request.form.get('ayuno_horas'),
            tension_arterial=request.form.get('tension_arterial'), frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'))
        db.session.add(n); db.session.commit()
        flash('Nota Pre-Anestesica guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota Pre-Anestesica (NPE-A) - NOM-004 8.6</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-3"><div><label>Via Aerea (Mallampati)</label><select name="evaluacion_via_aerea"><option>Mallampati I</option><option>Mallampati II</option><option>Mallampati III</option><option>Mallampati IV</option></select></div>'
    html += '<div><label>ASA</label><select name="clasificacion_asa"><option>ASA I</option><option>ASA II</option><option>ASA III</option><option>ASA IV</option><option>ASA V</option></select></div>'
    html += '<div><label>Ayuno (horas)</label><input name="ayuno_horas" placeholder="8"></div></div>'
    html += '<label>Alergias</label><textarea name="alergias" rows="2"></textarea>'
    html += '<div class="grid-2"><div><label>Plan Anestesico</label><textarea name="plan_anestesico" rows="3" required></textarea></div>'
    html += '<div><label>Medicamentos</label><textarea name="medicamentos" rows="3"></textarea></div></div>'
    html += _sig_card({})
    html += '<label>Anestesiologo</label><input name="doctor" value="'+current_user.nombre+'">'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form>'
    return render(html, 'Nota Pre-Anestesica')

@app.route("/paciente/<int:id>/nota-postoperatoria", methods=["GET","POST"])
@login_required
def nota_postoperatoria(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='postoperatoria',
            procedimiento_realizado=request.form.get('procedimiento_realizado'),
            hallazgos_relevantes=request.form.get('hallazgos'), sangrado_estimado=request.form.get('sangrado_estimado'),
            complicaciones=request.form.get('complicaciones'), vendaje=request.form.get('vendaje'),
            drenajes=request.form.get('drenajes'), indicaciones_post=request.form.get('indicaciones_post'),
            doctor=request.form.get('doctor',current_user.nombre))
        db.session.add(n); db.session.commit()
        flash('Nota Post-Operatoria guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota Post-Operatoria (NPO-Q) - NOM-004 8.7</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Procedimiento Realizado</label><textarea name="procedimiento_realizado" rows="2" required></textarea></div>'
    html += '<div><label>Hallazgos</label><textarea name="hallazgos" rows="2"></textarea></div></div>'
    html += '<div class="grid-3"><div><label>Sangrado Estimado</label><input name="sangrado_estimado" placeholder="Ej: 200ml"></div>'
    html += '<div><label>Vendaje</label><input name="vendaje" placeholder="Tipo de vendaje"></div>'
    html += '<div><label>Drenajes</label><input name="drenajes" placeholder="Tipo/cantidad"></div></div>'
    html += '<label>Complicaciones</label><textarea name="complicaciones" rows="2"></textarea>'
    html += '<label>Indicaciones Post-Operatorias</label><textarea name="indicaciones_post" rows="3"></textarea>'
    html += '<label>Cirujano</label><input name="doctor" value="'+current_user.nombre+'">'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form>'
    return render(html, 'Nota Post-Operatoria')

@app.route("/paciente/<int:id>/nota-postanestesica", methods=["GET","POST"])
@login_required
def nota_postanestesica(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='postanestesica',
            tipo_anestesia=request.form.get('tipo_anestesia'), medicamentos_anestesia=request.form.get('medicamentos_anestesia'),
            recuperacion=request.form.get('recuperacion'), plan=request.form.get('aldesp_recuperacion'),
            tension_arterial=request.form.get('tension_arterial'), frecuencia_cardiaca=request.form.get('frecuencia_cardiaca'),
            frecuencia_respiratoria=request.form.get('frecuencia_respiratoria'), temperatura=request.form.get('temperatura'),
            saturacion=request.form.get('saturacion'), doctor=request.form.get('doctor',current_user.nombre))
        db.session.add(n); db.session.commit()
        flash('Nota Post-Anestesica guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota Post-Anestesica (NPO-A) - NOM-004 8.8</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Tipo de Anestesia</label><select name="tipo_anestesia"><option>General</option><option>Regional</option><option>Local</option><option>Sedacion</option></select></div>'
    html += '<div><label>Recuperacion</label><select name="recuperacion"><option>Satisfactoria</option><option>Con complicaciones</option><option>En observacion</option></select></div></div>'
    html += '<label>Medicamentos Administrados</label><textarea name="medicamentos_anestesia" rows="3"></textarea>'
    html += _sig_card({})
    html += '<label>Aldrete al Egreso</label><textarea name="aldesp_recuperacion" rows="2" placeholder="Puntaje Aldrete: /10"></textarea>'
    html += '<label>Anestesiologo</label><input name="doctor" value="'+current_user.nombre+'">'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form>'
    return render(html, 'Nota Post-Anestesica')

@app.route("/paciente/<int:id>/nota-egreso", methods=["GET","POST"])
@login_required
def nota_egreso(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = ClinicalNote(patient_id=id, nota_type='egreso',
            fecha_ingreso=datetime.strptime(request.form['fecha_ingreso'],'%Y-%m-%d') if request.form.get('fecha_ingreso') else None,
            fecha_egreso=datetime.strptime(request.form['fecha_egreso'],'%Y-%m-%d') if request.form.get('fecha_egreso') else date.today(),
            dx_ingreso=request.form.get('dx_ingreso'), assessment=request.form.get('dx_egreso'),
            resumen_egreso=request.form.get('resumen_egreso'), recomendaciones=request.form.get('recomendaciones'),
            destino=request.form.get('destino'), doctor=request.form.get('doctor',current_user.nombre),
            cedula=request.form.get('cedula'), cie10_codes=','.join(request.form.getlist('cie10_codes')))
        db.session.add(n); db.session.commit()
        flash('Nota de Egreso guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota de Egreso - NOM-004 8.9</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Fecha de Ingreso</label><input type="date" name="fecha_ingreso"></div>'
    html += '<div><label>Fecha de Egreso</label><input type="date" name="fecha_egreso" value="'+date.today().isoformat()+'"></div></div>'
    html += '<div class="grid-2"><div><label>Diagnostico de Ingreso</label><textarea name="dx_ingreso" rows="3"></textarea></div>'
    html += '<div><label>Diagnostico de Egreso</label><textarea name="dx_egreso" rows="3" required></textarea></div></div>'
    html += '<label>Resumen de Egreso</label><textarea name="resumen_egreso" rows="4" required></textarea>'
    html += '<div class="grid-2"><div><label>Recomendaciones</label><textarea name="recomendaciones" rows="3"></textarea></div>'
    html += '<div><label>Destino al Egreso</label><select name="destino"><option>Domicilio</option><option>Traslado a otro hospital</option><option>Defuncion</option><option>Alta voluntaria</option><option>Hospitalizacion domiciliaria</option></select></div></div>'
    html += '<div class="grid-2"><div><label>Medico</label><input name="doctor" value="'+current_user.nombre+'"></div>'
    html += '<div><label>Cedula</label><input name="cedula" placeholder="12345678"></div></div>'
    html += '<div><label>CIE-10</label><select name="cie10_codes" multiple size="3">'+_cie_opts()+'''</select></div>
    <div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'''+str(id)+'''" class="btn btn-outline">Cancelar</a></div></form>'''
    return render(html, 'Nota de Egreso')

@app.route("/paciente/<int:id>/consentimiento", methods=["GET","POST"])
@login_required
def consentimiento(id):
    p = Patient.query.get_or_404(id)
    tipos = ['Cirugia','Anestesia','Transfusion','Procedimiento invasivo','Estudio diagnostico','Investigacion','Reproduccion asistida','Necropsia','Donacion de organos','Esterilizacion','Otro']
    tipo_opts = ''.join('<option>'+t+'</option>' for t in tipos)
    if request.method == "POST":
        c = InformedConsent(patient_id=id, tipo_procedimiento=request.form.get('tipo_procedimiento'),
            descripcion=request.form.get('descripcion'), riesgos=request.form.get('riesgos'),
            beneficios=request.form.get('beneficios'), alternativas=request.form.get('alternativas'),
            medico=request.form.get('medico'), cedula_medico=request.form.get('cedula_medico'),
            testigo=request.form.get('testigo'), firmado=request.form.get('firmado')=='on',
            fecha_firma=datetime.strptime(request.form['fecha_firma'],'%Y-%m-%d') if request.form.get('fecha_firma') else date.today(),
            notas=request.form.get('notas'))
        db.session.add(c); db.session.commit()
        flash('Consentimiento registrado','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Carta de Consentimiento Informado - NOM-004 Sec.9</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><label>Tipo de Procedimiento</label><select name="tipo_procedimiento" required>'+tipo_opts+'</select>'
    html += '<label>Descripcion del Procedimiento</label><textarea name="descripcion" rows="3" required></textarea>'
    html += '<div class="grid-2"><div><label>Riesgos</label><textarea name="riesgos" rows="3" required></textarea></div>'
    html += '<div><label>Beneficios</label><textarea name="beneficios" rows="3" required></textarea></div></div>'
    html += '<label>Alternativas</label><textarea name="alternativas" rows="2"></textarea>'
    html += '<div class="grid-2"><div><label>Medico</label><input name="medico" value="'+current_user.nombre+'" required></div>'
    html += '<div><label>Cedula Medico</label><input name="cedula_medico" required></div></div>'
    html += '<div class="grid-2"><div><label>Testigo</label><input name="testigo"></div>'
    html += '<div><label>Fecha de Firma</label><input type="date" name="fecha_firma" value="'+date.today().isoformat()+'"></div></div>'
    html += '<div><label><input type="checkbox" name="firmado" checked> Documento Firmado</label></div>'
    html += '<label>Notas</label><textarea name="notas" rows="2"></textarea>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form>'
    return render(html, 'Consentimiento Informado')

@app.route("/paciente/<int:id>/consentimientos")
@login_required
def lista_consentimientos(id):
    p = Patient.query.get_or_404(id)
    rows = ''
    for c in p.consents:
        status = 'Firmado' if c.firmado else ('Revocado' if c.revocado else 'Pendiente')
        rows += '<tr><td>'+str(c.tipo_procedimiento)+'</td><td>'+str(c.fecha_firma or '-')+'</td><td>'+status+'</td>'
        rows += '<td>'+str(c.medico or '-')+'</td><td><a href="/consentimiento/'+str(c.id)+'" class="btn btn-sm btn-outline">Ver</a></td></tr>'
    if not rows: rows = '<tr><td colspan="5" class="empty">Sin consentimientos</td></tr>'
    html = '<div class="header-bar"><h1>Consentimientos: '+p.nombre+' '+str(p.apellidos or '')+'</h1></div>'
    html += '<a href="/paciente/'+str(id)+'/consentimiento" class="btn btn-primary" style="margin-bottom:1rem">+ Nuevo</a>'
    html += '<div class="card"><table><thead><tr><th>Procedimiento</th><th>Fecha</th><th>Estado</th><th>Medico</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    html += '<a href="/paciente/'+str(id)+'" class="btn btn-outline">← Volver</a>'
    return render(html, 'Consentimientos')

@app.route("/paciente/<int:id>/nota-enfermeria", methods=["GET","POST"])
@login_required
def nota_enfermeria(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        n = NursingNote(patient_id=id, enfermero=request.form.get('enfermero'),
            signos_vitales=request.form.get('signos_vitales'),
            medicamentos_administrados=request.form.get('medicamentos_administrados'),
            observaciones=request.form.get('observaciones'))
        db.session.add(n); db.session.commit()
        flash('Nota de Enfermeria guardada','success'); return redirect('/paciente/'+str(id))
    html = '<div class="header-bar"><h1>Nota de Enfermeria - NOM-004 6.7</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><label>Enfermero(a)</label><input name="enfermero" required>'
    html += '<label>Signos Vitales</label><textarea name="signos_vitales" rows="3" placeholder="TA: 120/80, FC: 72, FR: 16, T: 36.5C, SpO2: 98%"></textarea>'
    html += '<label>Medicamentos Administrados</label><textarea name="medicamentos_administrados" rows="3" placeholder="Medicamento - Dosis - Via - Horario"></textarea>'
    html += '<label>Observaciones</label><textarea name="observaciones" rows="3"></textarea>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form>'
    return render(html, 'Nota de Enfermeria')

@app.route("/nota/<int:nid>")
@login_required
def ver_nota_nom004(nid):
    n = ClinicalNote.query.get_or_404(nid)
    p = n.patient
    ntype = _ntype_label(n.nota_type or n.tipo or "consulta")
    details = '<div class="card"><h2>'+ntype+'</h2>'
    if n.nota_type == 'urgencias':
        details += '<p><strong>Servicio:</strong> '+str(n.servicio or '-')+' | <strong>Hora ingreso:</strong> '+str(n.hora_ingreso or '-')+'</p>'
        details += '<p><strong>Motivo:</strong> '+str(n.motivo_ingreso or '-')+'</p>'
        if n.subjetivo: details += '<p><strong>Interrogatorio:</strong> '+n.subjetivo+'</p>'
        if n.objetivo: details += '<p><strong>Exploracion:</strong> '+n.objetivo+'</p>'
        if n.assessment: details += '<p><strong>Diagnostico:</strong> '+n.assessment+'</p>'
        if n.plan: details += '<p><strong>Plan:</strong> '+n.plan+'</p>'
        if n.destino: details += '<p><strong>Destino:</strong> '+n.destino+'</p>'
    elif n.nota_type == 'referencia':
        details += '<p><strong>Origen:</strong> '+str(n.establecimiento_origen or '-')+'</p>'
        details += '<p><strong>Destino:</strong> '+str(n.establecimiento_destino or '-')+'</p>'
        if n.resumen_clinico: details += '<p><strong>Resumen:</strong> '+n.resumen_clinico+'</p>'
        if n.assessment: details += '<p><strong>Diagnostico:</strong> '+n.assessment+'</p>'
    elif n.nota_type == 'interconsulta':
        if n.motivo_interconsulta: details += '<p><strong>Motivo:</strong> '+n.motivo_interconsulta+'</p>'
        if n.subjetivo: details += '<p><strong>Interrogatorio:</strong> '+n.subjetivo+'</p>'
        if n.objetivo: details += '<p><strong>Exploracion:</strong> '+n.objetivo+'</p>'
        if n.sugerencias: details += '<p><strong>Sugerencias:</strong> '+n.sugerencias+'</p>'
    elif n.nota_type == 'preoperatoria':
        if n.dx_quirurgico: details += '<p><strong>Dx Quirurgico:</strong> '+n.dx_quirurgico+'</p>'
        if n.cirugia_propuesta: details += '<p><strong>Cirugia:</strong> '+n.cirugia_propuesta+'</p>'
        if n.hallazgos_relevantes: details += '<p><strong>Hallazgos:</strong> '+n.hallazgos_relevantes+'</p>'
        if n.riesgos_quirurgicos: details += '<p><strong>Riesgos:</strong> '+n.riesgos_quirurgicos+'</p>'
    elif n.nota_type == 'preanestesica':
        details += '<p><strong>Via aerea:</strong> '+str(n.evaluacion_via_aerea or '-')+' | <strong>ASA:</strong> '+str(n.clasificacion_asa or '-')+'</p>'
        if n.alergias: details += '<p><strong>Alergias:</strong> '+n.alergias+'</p>'
        if n.plan_anestesico: details += '<p><strong>Plan anestesico:</strong> '+n.plan_anestesico+'</p>'
    elif n.nota_type == 'postoperatoria':
        if n.procedimiento_realizado: details += '<p><strong>Procedimiento:</strong> '+n.procedimiento_realizado+'</p>'
        if n.hallazgos_relevantes: details += '<p><strong>Hallazgos:</strong> '+n.hallazgos_relevantes+'</p>'
        if n.sangrado_estimado: details += '<p><strong>Sangrado:</strong> '+n.sangrado_estimado+'</p>'
        if n.complicaciones: details += '<p><strong>Complicaciones:</strong> '+n.complicaciones+'</p>'
        if n.indicaciones_post: details += '<p><strong>Indicaciones:</strong> '+n.indicaciones_post+'</p>'
    elif n.nota_type == 'postanestesica':
        details += '<p><strong>Anestesia:</strong> '+str(n.tipo_anestesia or '-')+' | <strong>Recuperacion:</strong> '+str(n.recuperacion or '-')+'</p>'
        if n.medicamentos_anestesia: details += '<p><strong>Medicamentos:</strong> '+n.medicamentos_anestesia+'</p>'
    elif n.nota_type == 'egreso':
        details += '<p><strong>Ingreso:</strong> '+str(n.fecha_ingreso or '-')+' | <strong>Egreso:</strong> '+str(n.fecha_egreso or '-')+'</p>'
        if n.dx_ingreso: details += '<p><strong>Dx Ingreso:</strong> '+n.dx_ingreso+'</p>'
        if n.assessment: details += '<p><strong>Dx Egreso:</strong> '+n.assessment+'</p>'
        if n.resumen_egreso: details += '<p><strong>Resumen:</strong> '+n.resumen_egreso+'</p>'
        if n.recomendaciones: details += '<p><strong>Recomendaciones:</strong> '+n.recomendaciones+'</p>'
        if n.destino: details += '<p><strong>Destino:</strong> '+n.destino+'</p>'
    else:
        if n.subjetivo: details += '<p><strong>S:</strong> '+n.subjetivo+'</p>'
        if n.objetivo: details += '<p><strong>O:</strong> '+n.objetivo+'</p>'
        if n.assessment: details += '<p><strong>A:</strong> '+n.assessment+'</p>'
        if n.plan: details += '<p><strong>P:</strong> '+n.plan+'</p>'
    # Signs
    sv = ''
    for f in [('tension_arterial','TA'),('frecuencia_cardiaca','FC'),('frecuencia_respiratoria','FR'),('temperatura','T'),('saturacion','SpO2'),('peso','Peso')]:
        v = getattr(n, f[0], None)
        if v: sv += '<span class="badge badge-info" style="margin:0.1rem">'+f[1]+': '+str(v)+'</span>'
    if sv: details += '<p>'+sv+'</p>'
    details += '<p><strong>Medico:</strong> '+str(n.doctor or '-')+' | <strong>Cedula:</strong> '+str(n.cedula or '-')+'</p>'
    if n.cie10_codes: details += '<p><strong>CIE-10:</strong> '+n.cie10_codes+'</p>'
    details += '<p><strong>Fecha:</strong> '+n.created_at.strftime('%d/%m/%Y %H:%M')+'</p></div>'
    html = '<div class="header-bar"><h1>'+ntype+'</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div><a href="/paciente/'+str(p.id)+'" class="btn btn-outline">← Paciente</a></div>'
    html += details
    return render(html, ntype)

@app.route("/consentimiento/<int:cid>")
@login_required
def ver_consentimiento_detalle(cid):
    c = InformedConsent.query.get_or_404(cid)
    p = c.patient
    status = 'Firmado' if c.firmado else ('Revocado' if c.revocado else 'Pendiente')
    html = '<div class="header-bar"><h1>Consentimiento Informado</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<div class="card"><h2>'+str(c.tipo_procedimiento)+'</h2>'
    html += '<p><strong>Estado:</strong> '+status+'</p>'
    html += '<p><strong>Descripcion:</strong> '+str(c.descripcion or '-')+'</p>'
    html += '<div class="grid-2"><div><p><strong>Riesgos:</strong><br>'+str(c.riesgos or '-')+'</p></div>'
    html += '<div><p><strong>Beneficios:</strong><br>'+str(c.beneficios or '-')+'</p></div></div>'
    if c.alternativas: html += '<p><strong>Alternativas:</strong> '+c.alternativas+'</p>'
    html += '<p><strong>Medico:</strong> '+str(c.medico or '-')+' (Ced: '+str(c.cedula_medico or '-')+')</p>'
    html += '<p><strong>Testigo:</strong> '+str(c.testigo or '-')+' | <strong>Fecha firma:</strong> '+str(c.fecha_firma or '-')+'</p>'
    if c.notas: html += '<p><strong>Notas:</strong> '+c.notas+'</p>'
    html += '</div><a href="/paciente/'+str(p.id)+'" class="btn btn-outline">← Paciente</a>'
    return render(html, 'Consentimiento')

@app.route("/consentimiento/<int:cid>/revocar")
@login_required

def revocar_consentimiento_action(cid):
    c = InformedConsent.query.get_or_404(cid)
    c.revocado = True; c.firmado = False
    db.session.commit()
    flash('Consentimiento revocado','success')
    return redirect('/paciente/'+str(c.patient_id))
@app.route("/hc/<int:pid>", methods=["GET","POST"], endpoint="hc_new")
@login_required
def hc_new_fn(pid):
    p = Patient.query.get_or_404(pid)
    h = ClinicalHistory.query.filter_by(patient_id=pid).order_by(ClinicalHistory.created_at.desc()).first()
    if request.method == "POST":
        h = h or ClinicalHistory(patient_id=pid)
        for f in ["padecimiento_actual","tiempo_evolucion","forma_inicio","sintomas_principales",
            "ahf_diabetes","ahf_hipertension","ahf_cardiopatias","ahf_cancer","ahf_otros",
            "app_diabetes","app_hipertension","app_cardiopatias","app_quirurgicos","app_alergias",
            "app_transfusiones","app_traumatismos","app_otros",
            "anp_tabaquismo","anp_alcoholismo","anp_drogas","anp_actividad_fisica","anp_alimentacion",
            "anp_vivienda","anp_ocupacion",
            "ago_menarca","ago_gestaciones","ago_partos","ago_abortos","ago_cesareas","ago_fum","ago_metodo_plan",
            "ias_general","ias_cabeza","ias_respiratorio","ias_cardiovascular","ias_digestivo",
            "ias_genitourinario","ias_muscular","ias_piel",
            "ef_tension_arterial","ef_frecuencia_cardiaca","ef_frecuencia_respiratoria","ef_temperatura",
            "ef_saturacion","ef_peso","ef_talla","ef_imc",
            "ef_cabeza_cuello","ef_torax","ef_abdomen","ef_extremidades","ef_neurologico","ef_piel","ef_otros",
            "diagnosticos","plan_tratamiento","pronostico","medico","cedula","lugar"]:
            vv = request.form.get(f, "")
            setattr(h, f, vv)
        h.cie10_codes = ",".join(request.form.getlist("cie10_codes"))
        h.completo = True
        if not h.id: db.session.add(h)
        db.session.commit()
        flash("Historia clinica guardada","success")
        return redirect("/hc/"+str(pid)+"/ver")
    return _hc_form(p, h)

def _hc_form(p, h):
    pid = p.id
    def v(f): return str(getattr(h, f, "") or "") if h else ""
    sel = h.cie10_codes.split(",") if h and h.cie10_codes else []
    cie = ""
    for c in CIE10.query.order_by(CIE10.codigo).all():
        s = " selected" if c.codigo in sel else ""
        cie += '<option value="'+c.codigo+'"'+s+'>'+c.codigo+" - "+c.descripcion[:60]+"</option>"
    
    def inp(name, ph="", val=""):
        return '<input name="'+name+'" value="'+(v(name) or val)+'"' + (' placeholder="'+ph+'"' if ph else "")+'>'
    def sel_opts(name, opts, default=""):
        cur = v(name)
        return '<select name="'+name+'"><option value="">'+default+'</option>'+''.join('<option value="'+k+'"'+(" selected" if cur==k else "")+">"+v+"</option>" for k,v in opts.items())+'</select>'
    def ta(name, rows=3):
        return '<textarea name="'+name+'" rows="'+str(rows)+'">'+v(name)+'</textarea>'
    
    html = '''
<div class="header-bar"><h1>Historia Clinica</h1><div class="sub">'''+p.nombre+" "+str(p.apellidos or "")+'''</div><a href="/paciente/'''+str(pid)+'''" class="btn btn-outline">← Paciente</a></div>
<form method="POST">
<div class="card"><h2>1. Padecimiento Actual</h2>
<label>Padecimiento actual / Motivo de consulta</label>'''+ta("padecimiento_actual")+'''
<div class="grid-3"><div><label>Tiempo evolucion</label>'''+inp("tiempo_evolucion","Ej: 3 dias")+'''</div>
<div><label>Inicio</label>'''+sel_opts("forma_inicio",{"subito":"Subito","gradual":"Gradual"})+'''</div></div>
<label>Sintomas principales</label>'''+ta("sintomas_principales",2)+'''</div>

<div class="card"><h2>2. Antecedentes Heredofamiliares</h2>
<div class="grid-3"><div><label>Diabetes</label>'''+inp("ahf_diabetes")+'''</div>
<div><label>Hipertension</label>'''+inp("ahf_hipertension")+'''</div>
<div><label>Cardiopatias</label>'''+inp("ahf_cardiopatias")+'''</div>
<div><label>Cancer</label>'''+inp("ahf_cancer")+'''</div></div>
<label>Otros</label>'''+ta("ahf_otros",2)+'''</div>

<div class="card"><h2>3. Antecedentes Personales Patologicos</h2>
<div class="grid-3"><div><label>Diabetes</label>'''+sel_opts("app_diabetes",{"tipo1":"Tipo 1","tipo2":"Tipo 2"})+'''</div>
<div><label>Hipertension</label>'''+sel_opts("app_hipertension",{"si":"Si","controlada":"Controlada"})+'''</div>
<div><label>Cardiopatias</label>'''+inp("app_cardiopatias")+'''</div>
<div><label>Cirugias</label>'''+inp("app_quirurgicos")+'''</div>
<div><label>Alergias</label>'''+inp("app_alergias")+'''</div>
<div><label>Transfusiones</label>'''+inp("app_transfusiones")+'''</div>
<div><label>Traumatismos</label>'''+inp("app_traumatismos")+'''</div></div>
<label>Otros</label>'''+ta("app_otros",2)+'''</div>

<div class="card"><h2>4. Antecedentes No Patologicos</h2>
<div class="grid-3"><div><label>Tabaquismo</label>'''+sel_opts("anp_tabaquismo",{"exfumador":"Exfumador","fumador":"Fumador"})+'''</div>
<div><label>Alcohol</label>'''+sel_opts("anp_alcoholismo",{"ocasional":"Ocasional","frecuente":"Frecuente"})+'''</div>
<div><label>Drogas</label>'''+sel_opts("anp_drogas",{"si":"Si"})+'''</div>
<div><label>Actividad fisica</label>'''+inp("anp_actividad_fisica")+'''</div>
<div><label>Ocupacion</label>'''+inp("anp_ocupacion")+'''</div>
<div><label>Vivienda</label>'''+inp("anp_vivienda")+'''</div></div>
<label>Alimentacion</label>'''+ta("anp_alimentacion",2)+'''</div>

<div class="card"><h2>5. Antecedentes Gineco-Obstetricos</h2>
<div class="grid-3"><div><label>Menarca</label>'''+inp("ago_menarca")+'''</div>
<div><label>G:</label> '''+inp("ago_gestaciones")+''' <label>P:</label> '''+inp("ago_partos")+'''</div>
<div><label>A:</label> '''+inp("ago_abortos")+''' <label>C:</label> '''+inp("ago_cesareas")+'''</div>
<div><label>FUM</label>'''+inp("ago_fum")+'''</div>
<div><label>Metodo planificacion</label>'''+inp("ago_metodo_plan")+'''</div></div></div>

<div class="card"><h2>6. Interrogatorio por Aparatos y Sistemas</h2>
<div class="grid-2"><div><label>Estado general</label>'''+ta("ias_general",2)+'''</div>
<div><label>Cabeza</label>'''+ta("ias_cabeza",2)+'''</div>
<div><label>Respiratorio</label>'''+ta("ias_respiratorio",2)+'''</div>
<div><label>Cardiovascular</label>'''+ta("ias_cardiovascular",2)+'''</div>
<div><label>Digestivo</label>'''+ta("ias_digestivo",2)+'''</div>
<div><label>Genitourinario</label>'''+ta("ias_genitourinario",2)+'''</div>
<div><label>Musculoesqueletico</label>'''+ta("ias_muscular",2)+'''</div>
<div><label>Piel</label>'''+ta("ias_piel",2)+'''</div></div></div>

<div class="card"><h2>7. Exploracion Fisica</h2>
<div class="grid-3"><div><label>TA</label>'''+inp("ef_tension_arterial","120/80")+'''</div>
<div><label>FC</label>'''+inp("ef_frecuencia_cardiaca","72")+'''</div>
<div><label>FR</label>'''+inp("ef_frecuencia_respiratoria","16")+'''</div>
<div><label>T°</label>'''+inp("ef_temperatura","36.5")+'''</div>
<div><label>SpO2</label>'''+inp("ef_saturacion","98")+'''</div>
<div><label>Peso</label>'''+inp("ef_peso","70")+'''</div>
<div><label>Talla</label>'''+inp("ef_talla","170")+'''</div>
<div><label>IMC</label><input name="ef_imc" id="ef_imc" value="'''+v("ef_imc")+'''" readonly></div></div>
<div class="grid-2"><div><label>Cabeza y cuello</label>'''+ta("ef_cabeza_cuello",2)+'''</div>
<div><label>Torax</label>'''+ta("ef_torax",2)+'''</div>
<div><label>Abdomen</label>'''+ta("ef_abdomen",2)+'''</div>
<div><label>Extremidades</label>'''+ta("ef_extremidades",2)+'''</div>
<div><label>Neurologico</label>'''+ta("ef_neurologico",2)+'''</div>
<div><label>Piel</label>'''+ta("ef_piel",2)+'''</div></div>
<label>Otros</label>'''+ta("ef_otros",2)+'''</div>

<div class="card"><h2>8. Diagnostico y Plan</h2>
<label>Diagnosticos</label>'''+ta("diagnosticos",3)+'''
<label>CIE-10</label><select name="cie10_codes" multiple size="3">'''+cie+'''</select>
<label>Plan de tratamiento</label>'''+ta("plan_tratamiento",3)+'''
<div class="grid-2"><div><label>Pronostico</label>'''+sel_opts("pronostico",{"bueno":"Bueno","reservado":"Reservado","grave":"Grave","fatal":"Fatal"})+'''</div>
<div><label>Lugar</label>'''+inp("lugar")+'''</div></div>
<div class="grid-2"><div><label>Medico</label><input name="medico" value="'''+(v("medico") or current_user.nombre)+'''"></div>
<div><label>Cedula</label><input name="cedula" value="'''+v("cedula")+'''"></div></div></div>
<div class="flex"><button class="btn btn-primary">Guardar Historia Clinica</button>
<a href="/paciente/'''+str(pid)+'''" class="btn btn-outline">Cancelar</a></div></form>
<script>document.getElementById("ef_peso")?.addEventListener("input",calcIMC);document.getElementById("ef_talla")?.addEventListener("input",calcIMC);function calcIMC(){var p=parseFloat(document.getElementById("ef_peso").value||0),t=parseFloat(document.getElementById("ef_talla").value||0)/100;if(p&&t)document.getElementById("ef_imc").value=(p/(t*t)).toFixed(1)}</script>'''
    return render(html, "Historia Clinica")

@app.route("/hc/<int:pid>/ver", endpoint="hc_view")
@login_required
def hc_view_fn(pid):
    p = Patient.query.get_or_404(pid)
    h = ClinicalHistory.query.filter_by(patient_id=pid).order_by(ClinicalHistory.created_at.desc()).first()
    if not h: return redirect("/hc/"+str(pid))
    def s(v,l=None):
        vv = str(v or "").strip()
        return (("<p><strong>"+l+":</strong> "+vv+"</p>") if l else "<p>"+vv+"</p>") if vv else ""
    html = '<div class="header-bar"><h1>Historia Clinica</h1><div class="sub">'+p.nombre+" "+str(p.apellidos or "")+'</div>'
    html += '<a href="/hc/'+str(pid)+'" class="btn btn-warning">Editar</a>'
    html += '<a href="/paciente/'+str(pid)+'" class="btn btn-outline">← Paciente</a></div>'
    html += '<div class="card"><h2>1. Padecimiento Actual</h2>'+s(h.padecimiento_actual)+s(h.tiempo_evolucion,"Evolucion")+s(h.forma_inicio,"Inicio")+s(h.sintomas_principales,"Sintomas")+'</div>'
    html += '<div class="card"><h2>2. Antecedentes Heredofamiliares</h2>'+s(h.ahf_diabetes,"Diabetes")+s(h.ahf_hipertension,"HTA")+s(h.ahf_cardiopatias,"Cardiopatias")+s(h.ahf_cancer,"Cancer")+s(h.ahf_otros,"Otros")+'</div>'
    html += '<div class="card"><h2>3. APP</h2>'+s(h.app_diabetes,"Diabetes")+s(h.app_hipertension,"HTA")+s(h.app_cardiopatias,"Cardiopatias")+s(h.app_quirurgicos,"Cirugias")+s(h.app_alergias,"Alergias")+s(h.app_transfusiones,"Transfusiones")+s(h.app_traumatismos,"Traumatismos")+s(h.app_otros,"Otros")+'</div>'
    print("admin/admin123 - doctor/doctor123")
    app.run(host="0.0.0.0", port=5051, debug=False)

# ── Historia Clínica ───────────────────────────────────────────────────────


# ── Main ──────────────────────────────────────────────────────────────────

# ── Bariatría Clínica (GLP-1) ──────────────────────────────────────────────

@app.route("/bariatria")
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
            perdida = '-'+str(round(diff,1))+'kg ('+str(round(pct,1))+'%)'
        rows += '<tr><td><a href="/bariatria/'+str(bp.id)+'">'+bp.patient.nombre+' '+str(bp.patient.apellidos or '')+'</a></td>'
        rows += '<td>'+str(bp.medicamento or '-')+'</td>'
        rows += '<td>'+str(bp.dosis_actual or '-')+'</td>'
        rows += '<td>'+str(bp.peso_inicial or '-')+'</td>'
        rows += '<td style="color:'+('#2e7d32' if perdida else '#888')+'">'+perdida+'</td>'
        rows += '<td>'+str(ult.fecha if ult else '-')+'</td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty">Sin pacientes en bariatria</td></tr>'
    total = len(bp_list)
    html = '<div class="header-bar"><h1>🏥 Bariatria Clinica</h1><div class="sub">Seguimiento GLP-1 - '+str(total)+' pacientes</div><a href="/bariatria/nuevo" class="btn btn-primary">+ Nuevo</a></div>'
    html += '<div class="card"><table><thead><tr><th>Paciente</th><th>Medicamento</th><th>Dosis</th><th>Peso inicial</th><th>Perdida</th><th>Ultima medicion</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html, 'Bariatria')

@app.route("/bariatria/nuevo", methods=["GET","POST"])
@login_required
def bariatria_nuevo():
    opts = ''.join('<option value="'+str(p.id)+'">'+str(p.nombre)+' '+str(p.apellidos or '')+'</option>' for p in Patient.query.order_by(Patient.nombre).all())
    if request.method == "POST":
        bp = BariatricPatient(patient_id=request.form['patient_id'],
            peso_inicial=float(request.form.get('peso_inicial',0) or 0),
            peso_objetivo=float(request.form.get('peso_objetivo',0) or 0),
            talla=float(request.form.get('talla',0) or 0),
            imc_inicial=float(request.form.get('imc_inicial',0) or 0),
            circunferencia_cintura=float(request.form.get('circunferencia_cintura',0) or 0),
            medicamento=request.form.get('medicamento'),
            dosis_inicial=request.form.get('dosis_inicial'),
            dosis_actual=request.form.get('dosis_actual'),
            frecuencia=request.form.get('frecuencia'),
            diabetes=request.form.get('diabetes')=='on',
            hipertension=request.form.get('hipertension')=='on',
            dislipidemia=request.form.get('dislipidemia')=='on',
            otras_comorbilidades=request.form.get('otras_comorbilidades'),
            notas_generales=request.form.get('notas_generales'))
        if request.form.get('fecha_inicio'):
            bp.fecha_inicio = datetime.strptime(request.form['fecha_inicio'],'%Y-%m-%d')
        db.session.add(bp); db.session.commit()
        flash('Paciente registrado en bariatria','success')
        return redirect('/bariatria/'+str(bp.id))
    html = '''<div class="header-bar"><h1>Nuevo Paciente Bariatria</h1></div>
<div class="card"><form method="POST" style="max-width:600px">
<div class="grid-2"><div><label>Paciente</label><select name="patient_id" required>'''+opts+'''</select></div>
<div><label>Medicamento GLP-1</label><select name="medicamento"><option>Ozempic (semaglutida)</option><option>Wegovy (semaglutida)</option><option>Mounjaro (tirzepatida)</option><option>Saxenda (liraglutida)</option><option>Victoza (liraglutida)</option><option>Rybelsus (semaglutida oral)</option><option>Trulicity (dulaglutida)</option><option>Otro</option></select></div>
<div><label>Dosis inicial</label><input name="dosis_inicial" placeholder="Ej: 0.25mg"></div>
<div><label>Dosis actual</label><input name="dosis_actual" placeholder="Ej: 0.5mg"></div>
<div><label>Frecuencia</label><select name="frecuencia"><option>Semanal</option><option>Diario</option><option>Cada 2 semanas</option><option>Mensual</option></select></div>
<div><label>Fecha de inicio</label><input type="date" name="fecha_inicio"></div>
<div><label>Peso inicial (kg)</label><input type="number" step="0.1" name="peso_inicial"></div>
<div><label>Peso objetivo (kg)</label><input type="number" step="0.1" name="peso_objetivo"></div>
<div><label>Talla (cm)</label><input type="number" step="0.1" name="talla"></div>
<div><label>IMC inicial</label><input type="number" step="0.1" name="imc_inicial"></div>
<div><label>Circunferencia cintura (cm)</label><input type="number" step="0.1" name="circunferencia_cintura"></div></div>
<div class="card"><h2>Comorbilidades</h2>
<div class="flex"><label><input type="checkbox" name="diabetes"> Diabetes</label>
<label><input type="checkbox" name="hipertension"> Hipertension</label>
<label><input type="checkbox" name="dislipidemia"> Dislipidemia</label></div>
<label>Otras</label><textarea name="otras_comorbilidades" rows="2"></textarea></div>
<label>Notas generales</label><textarea name="notas_generales" rows="2"></textarea>
<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/bariatria" class="btn btn-outline">Cancelar</a></div></form></div>'''
    return render(html, 'Nuevo Paciente')

@app.route("/bariatria/<int:bpid>")
@login_required
def bariatria_ver(bpid):
    bp = BariatricPatient.query.get_or_404(bpid)
    p = bp.patient
    mediciones = BariatricMeasurement.query.filter_by(bariatric_id=bpid).order_by(BariatricMeasurement.fecha).all()
    
    # Table rows
    m_rows = ''
    chart_data = []
    for m in mediciones:
        eficacia = ''
        if bp.peso_inicial and m.peso:
            pct = ((bp.peso_inicial - m.peso) / bp.peso_inicial) * 100
            if pct >= 10: eficacia = '<span class="badge badge-active">Excelente</span>'
            elif pct >= 5: eficacia = '<span class="badge badge-info">Buena</span>'
            else: eficacia = '<span class="badge badge-pending">Moderada</span>'
        m_rows += '<tr><td>'+m.fecha.strftime('%d/%m/%Y')+'</td>'
        m_rows += '<td><strong>'+str(m.peso)+'</strong></td>'
        m_rows += '<td>'+str(m.imc or '')+'</td>'
        m_rows += '<td>'+str(m.hba1c or '')+'</td>'
        m_rows += '<td>'+str(m.glucosa_ayuno or '')+'</td>'
        m_rows += '<td>'+str(m.dosis or '')+'</td>'
        m_rows += '<td>'+eficacia+'</td>'
        m_rows += '<td>'+str(m.decision or '')+'</td></tr>'
        chart_data.append({'fecha': m.fecha.strftime('%d/%m'), 'peso': m.peso})
    if not m_rows:
        m_rows = '<tr><td colspan="8" class="empty">Sin mediciones</td></tr>'
    
    # Stats
    ult = mediciones[-1] if mediciones else None
    perdida_total = ''
    perdida_pct = 0
    if ult and bp.peso_inicial:
        diff = bp.peso_inicial - ult.peso
        perdida_pct = round((diff / bp.peso_inicial) * 100, 1)
        perdida_total = str(round(diff,1))+' kg ('+str(perdida_pct)+'%)'
    
    metas = '<div class="stats">'
    metas += '<div class="stat-card blue"><div class="num">'+str(bp.peso_inicial or '-')+'</div><div class="label">Peso inicial</div></div>'
    metas += '<div class="stat-card green"><div class="num">'+str(ult.peso if ult else '-')+'</div><div class="label">Peso actual</div></div>'
    metas += '<div class="stat-card orange"><div class="num">'+str(bp.peso_objetivo or '-')+'</div><div class="label">Meta</div></div>'
    if perdida_total:
        color = '#2e7d32' if perdida_pct >= 5 else '#e65100'
        metas += '<div class="stat-card"><div class="num" style="color:'+color+'">'+perdida_total+'</div><div class="label">Perdida total</div></div>'
    metas += '</div>'
    
    # Chart (simple inline bar chart)
    chart = ''
    if chart_data:
        max_w = max(d['peso'] for d in chart_data) + 5
        bars = ''
        for d in chart_data:
            h = max(3, (d['peso'] / max_w) * 100)
            bars += '<div style="display:flex;flex-direction:column;align-items:center;flex:1">'
            bars += '<div style="font-size:0.6rem;color:#555">'+str(d['peso'])+'</div>'
            bars += '<div style="width:100%;background:#0d3b66;height:'+str(h)+'px;border-radius:3px 3px 0 0;min-height:10px"></div>'
            bars += '<div style="font-size:0.55rem;color:#888;margin-top:0.15rem">'+d['fecha']+'</div></div>'
        chart = '<div class="card"><h2>📈 Evolucion de peso</h2><div style="display:flex;align-items:flex-end;gap:0.3rem;height:130px;padding:0.5rem;border-bottom:2px solid #ddd">'+bars+'</div></div>'
    
    # Decision support
    soporte = ''
    if ult and bp.peso_inicial:
        semanas = len(mediciones)
        perdida_semanal = (ult.peso - bp.peso_inicial) / max(semanas, 1)
        soporte = '<div class="card" style="background:#f0f7ff"><h2>💡 Recomendacion</h2>'
        if perdida_pct >= 5:
            soporte += '<p style="color:#2e7d32"><strong>✅ Respuesta adecuada:</strong> Perdida del '+str(perdida_pct)+'% en '+str(semanas)+' mediciones. '
            if ult.tolerancia == 'buena':
                soporte += 'Considera mantener la dosis o incrementar segun esquema.</p>'
            else:
                soporte += 'Mantener dosis actual y reevaluar en proxima medicion.</p>'
        elif perdida_pct >= 3:
            soporte += '<p style="color:#e65100"><strong>⚠️ Respuesta moderada:</strong> Perdida del '+str(perdida_pct)+'%. '
            if ult.tolerancia == 'buena':
                soporte += 'Puedes considerar incrementar la dosis al siguiente nivel.</p>'
            else:
                soporte += 'Evalua tolerancia antes de incrementar. Considerar mantener.</p>'
        else:
            soporte += '<p style="color:#c62828"><strong>🔴 Respuesta insuficiente:</strong> Perdida del '+str(perdida_pct)+'% solamente. '
            soporte += 'Valorar incremento de dosis si la tolerancia lo permite, o cambiar a molecula de mayor potencia.</p>'
        if ult.efectos_secundarios:
            soporte += '<p><strong>Efectos reportados:</strong> '+ult.efectos_secundarios+'</p>'
        soporte += '</div>'
    
    info = '<div class="grid-2"><div><p><strong>Medicamento:</strong> '+str(bp.medicamento or '-')+'</p>'
    info += '<p><strong>Dosis actual:</strong> '+str(bp.dosis_actual or '-')+' <strong>Frec:</strong> '+str(bp.frecuencia or '-')+'</p>'
    info += '<p><strong>Inicio:</strong> '+str(bp.fecha_inicio or '-')+'</p>'
    info += '<p><strong>Comorbilidades:</strong> '+', '.join(filter(None,[('Diabetes' if bp.diabetes else ''),('HTA' if bp.hipertension else ''),('DLP' if bp.dislipidemia else '')]))+'</p></div>'
    info += '<div><p><strong>Talla:</strong> '+str(bp.talla or '-')+' cm</p>'
    info += '<p><strong>IMC inicial:</strong> '+str(bp.imc_inicial or '-')+'</p>'
    info += '<p><strong>Circ. cintura:</strong> '+str(bp.circunferencia_cintura or '-')+' cm</p>'
    info += '<p><strong>Peso objetivo:</strong> '+str(bp.peso_objetivo or '-')+' kg</p></div></div>'
    
    html = '<div class="header-bar"><h1>🏥 '+p.nombre+' '+str(p.apellidos or '')+'</h1><div class="sub">GLP-1: '+str(bp.medicamento or '-')+' - Dosis: '+str(bp.dosis_actual or '-')+'</div>'
    html += '<a href="/bariatria/'+str(bpid)+'/medir" class="btn btn-success">+ Medir</a>'
    html += '<a href="/bariatria/'+str(bpid)+'/editar" class="btn btn-outline">Editar</a>'
    html += '<a href="/bariatria/'+str(bpid)+'/evaluacion" class="btn btn-outline">Evaluacion Inicial</a>'
    html += '<a href="/bariatria" class="btn btn-outline">←</a></div>'
    html += metas
    html += '<div class="card"><h2>Informacion</h2>'+info+'</div>'
    html += soporte
    html += chart
    html += '<div class="card"><h2>Mediciones</h2><table><thead><tr><th>Fecha</th><th>Peso</th><th>IMC</th><th>HbA1c</th><th>Glucosa</th><th>Dosis</th><th>Eficacia</th><th>Decision</th></tr></thead><tbody>'+m_rows+'</tbody></table>'
    html += '<a href="/bariatria/'+str(bpid)+'/medir" class="btn btn-success">+ Nueva medicion</a></div>'
    return render(html, 'Bariatria - '+str(p.nombre))

@app.route("/bariatria/<int:bpid>/medir", methods=["GET","POST"])
@login_required
def bariatria_medir(bpid):
    bp = BariatricPatient.query.get_or_404(bpid)
    p = bp.patient
    if request.method == "POST":
        m = BariatricMeasurement(bariatric_id=bpid,
            fecha=datetime.strptime(request.form['fecha'],'%Y-%m-%d') if request.form.get('fecha') else date.today(),
            peso=float(request.form.get('peso',0)), imc=float(request.form.get('imc',0) or 0),
            circunferencia_cintura=float(request.form.get('circunferencia_cintura',0) or 0),
            presion_arterial=request.form.get('presion_arterial'),
            hba1c=float(request.form.get('hba1c',0) or 0), glucosa_ayuno=float(request.form.get('glucosa_ayuno',0) or 0),
            colesterol_total=float(request.form.get('colesterol_total',0) or 0),
            trigliceridos=float(request.form.get('trigliceridos',0) or 0),
            dosis=request.form.get('dosis'), cambio_dosis=request.form.get('cambio_dosis'),
            nauseas=request.form.get('nauseas'), vomito=request.form.get('vomito'),
            diarrea=request.form.get('diarrea'), estreñimiento=request.form.get('estreñimiento'),
            dolor_abdominal=request.form.get('dolor_abdominal'), cefalea=request.form.get('cefalea'),
            fatiga=request.form.get('fatiga'), otros_efectos=request.form.get('otros_efectos'),
            dosis_perdidas=int(request.form.get('dosis_perdidas',0) or 0),
            cumplio_esquema=request.form.get('cumplio_esquema')=='on',
            tolerancia=request.form.get('tolerancia'), decision=request.form.get('decision'),
            observaciones=request.form.get('observaciones'))
        db.session.add(m); db.session.commit()
        bp.dosis_actual = request.form.get('dosis') or bp.dosis_actual
        db.session.commit()
        flash('Medicion registrada','success')
        return redirect('/bariatria/'+str(bpid))
    
    ult = BariatricMeasurement.query.filter_by(bariatric_id=bpid).order_by(BariatricMeasurement.fecha.desc()).first()
    # Side effects checklist
    ef_opts = '<option value="">Ninguno</option><option value="leve">Leve</option><option value="moderado">Moderado</option><option value="severo">Severo</option>'
    
    html = '''<div class="header-bar"><h1>Nueva Medicion</h1><div class="sub">'''+p.nombre+' '+str(p.apellidos or '')+''' - '''+str(bp.medicamento or '')+'''</div></div>
<form method="POST" style="max-width:600px">
<div class="grid-2">
<div><label>Fecha</label><input type="date" name="fecha" value="'''+date.today().isoformat()+'''"></div>
<div><label>Peso (kg) *</label><input type="number" step="0.1" name="peso" required></div>
<div><label>IMC</label><input type="number" step="0.1" name="imc"></div>
<div><label>Circ. cintura (cm)</label><input type="number" step="0.1" name="circunferencia_cintura"></div>
<div><label>Presion arterial</label><input name="presion_arterial" placeholder="120/80"></div>
<div><label>HbA1c (%)</label><input type="number" step="0.1" name="hba1c"></div>
<div><label>Glucosa ayuno (mg/dL)</label><input type="number" name="glucosa_ayuno"></div>
<div><label>Colesterol total</label><input type="number" name="colesterol_total"></div>
<div><label>Trigliceridos</label><input type="number" name="trigliceridos"></div>
<div><label>Dosis actual</label><input name="dosis" value="'''+str(bp.dosis_actual or '')+'''"></div>
<div><label>Cambio de dosis</label><select name="cambio_dosis"><option value="">Sin cambio</option><option value="subio">Subio</option><option value="mantuvo">Mantuvo</option><option value="bajo">Bajo</option></select></div>
</div>
<div class="card"><h2>Efectos secundarios</h2>
<div class="grid-3">
<div><label>Nauseas</label><select name="nauseas">'''+ef_opts+'''</select></div>
<div><label>Vomito</label><select name="vomito">'''+ef_opts+'''</select></div>
<div><label>Diarrea</label><select name="diarrea">'''+ef_opts+'''</select></div>
<div><label>Estreñimiento</label><select name="estreñimiento">'''+ef_opts+'''</select></div>
<div><label>Dolor abdominal</label><select name="dolor_abdominal">'''+ef_opts+'''</select></div>
<div><label>Cefalea</label><select name="cefalea">'''+ef_opts+'''</select></div>
<div><label>Fatiga</label><select name="fatiga">'''+ef_opts+'''</select></div></div>
<label>Otros efectos</label><textarea name="otros_efectos" rows="2"></textarea></div>
<div class="card"><h2>Evaluacion</h2>
<div class="grid-2">
<div><label>Dosis perdidas</label><input type="number" name="dosis_perdidas" value="0" min="0"></div>
<div><label style="margin-top:1.5rem"><input type="checkbox" name="cumplio_esquema" checked> Cumplio esquema</label></div>
<div><label>Tolerancia</label><select name="tolerancia"><option value="buena">Buena</option><option value="aceptable">Aceptable</option><option value="mala">Mala</option></select></div>
<div><label>Decision terapeutica</label><select name="decision"><option value="">--</option><option value="subir_dosis">Subir dosis</option><option value="mantener">Mantener dosis</option><option value="bajar_dosis">Bajar dosis</option><option value="suspender">Suspender</option><option value="cambiar">Cambiar de molecula</option></select></div></div>
<label>Observaciones</label><textarea name="observaciones" rows="3"></textarea></div>
<div class="flex"><button class="btn btn-success">Guardar Medicion</button>
<a href="/bariatria/'''+str(bpid)+'''" class="btn btn-outline">Cancelar</a></div></form>'''
    return render(html, 'Nueva Medicion')

@app.route("/bariatria/<int:bpid>/editar", methods=["GET","POST"])
@login_required
def bariatria_editar(bpid):
    bp = BariatricPatient.query.get_or_404(bpid)
    if request.method == "POST":
        bp.medicamento = request.form.get('medicamento')
        bp.dosis_inicial = request.form.get('dosis_inicial')
        bp.dosis_actual = request.form.get('dosis_actual')
        bp.frecuencia = request.form.get('frecuencia')
        bp.peso_inicial = float(request.form.get('peso_inicial',0) or 0)
        bp.peso_objetivo = float(request.form.get('peso_objetivo',0) or 0)
        bp.talla = float(request.form.get('talla',0) or 0)
        bp.imc_inicial = float(request.form.get('imc_inicial',0) or 0)
        bp.circunferencia_cintura = float(request.form.get('circunferencia_cintura',0) or 0)
        bp.diabetes = request.form.get('diabetes')=='on'
        bp.hipertension = request.form.get('hipertension')=='on'
        bp.dislipidemia = request.form.get('dislipidemia')=='on'
        bp.otras_comorbilidades = request.form.get('otras_comorbilidades')
        bp.notas_generales = request.form.get('notas_generales')
        if request.form.get('fecha_inicio'):
            bp.fecha_inicio = datetime.strptime(request.form['fecha_inicio'],'%Y-%m-%d')
        db.session.commit()
        flash('Datos actualizados','success')
        return redirect('/bariatria/'+str(bpid))
    
    fec = bp.fecha_inicio.strftime('%Y-%m-%d') if bp.fecha_inicio else ''
    html = '''<div class="header-bar"><h1>Editar: '''+str(bp.patient.nombre)+'''</h1></div>
<div class="card"><form method="POST"><div class="grid-2">
<div><label>Medicamento</label><select name="medicamento"><option '''+('selected' if 'Ozempic' in str(bp.medicamento) else '')+'''>Ozempic (semaglutida)</option><option '''+('selected' if 'Mounjaro' in str(bp.medicamento) else '')+'''>Mounjaro (tirzepatida)</option><option '''+('selected' if 'Wegovy' in str(bp.medicamento) else '')+'''>Wegovy (semaglutida)</option></select></div>
<div><label>Dosis inicial</label><input name="dosis_inicial" value="'''+str(bp.dosis_inicial or '')+'''"></div>
<div><label>Dosis actual</label><input name="dosis_actual" value="'''+str(bp.dosis_actual or '')+'''"></div>
<div><label>Frecuencia</label><select name="frecuencia"><option>Semanal</option><option>Diario</option></select></div>
<div><label>Fecha inicio</label><input type="date" name="fecha_inicio" value="'''+fec+'''"></div>
<div><label>Peso inicial</label><input type="number" step="0.1" name="peso_inicial" value="'''+str(bp.peso_inicial or '')+'''"></div>
<div><label>Peso objetivo</label><input type="number" step="0.1" name="peso_objetivo" value="'''+str(bp.peso_objetivo or '')+'''"></div>
<div><label>Talla</label><input type="number" step="0.1" name="talla" value="'''+str(bp.talla or '')+'''"></div></div>
<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/bariatria/'''+str(bpid)+'''" class="btn btn-outline">Cancelar</a></div></form></div>'''
    return render(html, 'Editar Bariatria')

# ── Bariatria: Evaluacion Inicial ──────────────────────────────────────────

@app.route("/bariatria/<int:bpid>/evaluacion", methods=["GET","POST"])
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
        flash('Evaluacion guardada','success')
        return redirect('/bariatria/'+str(bpid))
    
    html = '''<div class="header-bar"><h1>Evaluacion Inicial Bariatria</h1><div class="sub">'''+p.nombre+' '+str(p.apellidos or '')+'''</div></div>
<div class="card"><form method="POST" style="max-width:600px">
<label>Historial de intentos previos para bajar de peso</label>
<textarea name="intentos_previos" rows="3">'''+str(bp.intentos_previos or '')+'''</textarea>
<label>Actividad fisica actual (tipo, frecuencia, duracion)</label>
<textarea name="actividad_fisica" rows="3">'''+str(bp.actividad_fisica or '')+'''</textarea>
<label>Habitos alimenticios (horarios, tipo de alimentos, ayunos)</label>
<textarea name="habitos_alimenticios" rows="3">'''+str(bp.habitos_alimenticios or '')+'''</textarea>
<label>Notas adicionales</label>
<textarea name="notas_generales" rows="3">'''+str(bp.notas_generales or '')+'''</textarea>
<div class="flex"><button class="btn btn-primary">Guardar Evaluacion</button>
<a href="/bariatria/'''+str(bpid)+'''" class="btn btn-outline">Cancelar</a></div></form></div>'''
    return render(html, 'Evaluacion Bariatria')

# ── Lab PDF Scanner ───────────────────────────────────────────────────────

@app.route("/paciente/<int:id>/lab-pdf", methods=["GET","POST"])
@login_required
def lab_pdf_upload(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        file = request.files.get('pdf_file')
        if not file or not file.filename.lower().endswith('.pdf'):
            flash('Sube un archivo PDF valido','error')
            return redirect(request.path)
        
        # Save PDF
        fn = 'lab_'+str(id)+'_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.pdf'
        pdf_dir = PDF_DIR / 'lab_pdfs'
        pdf_dir.mkdir(exist_ok=True)
        pdf_path = pdf_dir / fn
        file.save(str(pdf_path))
        
        # Extract text with PyMuPDF
        texto = ''
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(str(pdf_path))
            for page in doc:
                texto += page.get_text()
            doc.close()
        except Exception as e:
            texto = '[Error al extraer texto: '+str(e)+']'
        
        # Create LabPDF record
        lpdf = LabPDF(patient_id=id, filename=file.filename, pdf_path=str(pdf_path),
            texto_extraido=texto, procesado=bool(texto.strip()), notas=request.form.get('notas',''))
        db.session.add(lpdf)
        
        # Try to auto-parse common lab values from text
        if texto.strip():
            lab_parsed = _parse_lab_text(texto)
            for test_name, result, unidad, ref in lab_parsed:
                lr = LabResult(order_id=0, test_name=test_name, resultado=str(result),
                    unidad=unidad or '', valor_ref=ref or '')
                # Create a virtual lab order for this
                lo = LabOrder(patient_id=id, doctor=current_user.nombre, notas='Auto-extraido de PDF: '+file.filename)
                db.session.add(lo)
                db.session.flush()
                lr.order_id = lo.id
                db.session.add(lr)
        
        db.session.commit()
        flash('PDF procesado y resultados extraidos','success')
        return redirect('/paciente/'+str(id))
    
    # Show existing PDFs
    pdfs = LabPDF.query.filter_by(patient_id=id).order_by(LabPDF.fecha.desc()).all()
    rows = ''
    for lpdf in pdfs:
        rows += '<tr><td>'+lpdf.fecha.strftime('%d/%m/%Y %H:%M')+'</td><td>'+str(lpdf.filename)+'</td>'
        rows += '<td>'+('Si' if lpdf.procesado else 'No')+'</td>'
        rows += '<td><a href="/'+str(lpdf.pdf_path)+'" class="btn btn-sm btn-outline" target="_blank">Ver PDF</a>'
        rows += '<a href="/lab-pdf/'+str(lpdf.id)+'" class="btn btn-sm btn-outline">Texto</a></td></tr>'
    if not rows: rows = '<tr><td colspan="4" class="empty">Sin PDFs subidos</td></tr>'
    
    html = '''<div class="header-bar"><h1>📄 Escanear Resultados PDF</h1><div class="sub">'''+p.nombre+' '+str(p.apellidos or '')+'''</div></div>
<div class="card"><form method="POST" enctype="multipart/form-data">
<label>Selecciona el PDF con resultados de laboratorio</label>
<input type="file" name="pdf_file" accept=".pdf" required>
<label>Notas (opcional)</label>
<textarea name="notas" rows="2"></textarea>
<button class="btn btn-primary">📤 Subir y Extraer</button>
<a href="/paciente/'''+str(id)+'''" class="btn btn-outline">Cancelar</a>
</form></div>
<div class="card"><h2>PDFs subidos</h2><table><thead><tr><th>Fecha</th><th>Archivo</th><th>Procesado</th><th></th></tr></thead><tbody>'''+rows+'''</tbody></table></div>'''
    return render(html, 'Lab PDF')

@app.route("/lab-pdf/<int:lpdf_id>")
@login_required
def lab_pdf_ver(lpdf_id):
    lpdf = LabPDF.query.get_or_404(lpdf_id)
    p = lpdf.patient
    html = '<div class="header-bar"><h1>Texto extraido:</h1><div class="sub">'+str(lpdf.filename)+'</div></div>'
    html += '<div class="card"><pre style="white-space:pre-wrap;font-size:0.8rem;max-height:500px;overflow-y:auto">'+str(lpdf.texto_extraido or 'Sin texto extraido')+'</pre></div>'
    html += '<a href="/paciente/'+str(p.id)+'/lab-pdf" class="btn btn-outline">← Volver</a>'
    return render(html, 'Texto PDF')

def _parse_lab_text(texto):
    """Parse common Mexican lab result formats from text"""
    import re
    results = []
    
    # Common patterns: "GLUCOSA 95 mg/dL" or "Glucosa: 95 mg/dL (70-110)"
    patterns = [
        # Name: value unit (ref)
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
            # Figure out which group is value, unit, ref
            val = None
            unit = None
            for g in groups:
                if g and re.match(r'^[\d.]+$', g.replace(',','')):
                    val = g
                elif g and re.match(r'^[\w/µ%]+$', g):
                    unit = g
            if val:
                results.append((name, val, unit or '', ''))
    
    return results

# ── Estudios de Imagen ─────────────────────────────────────────────────────

@app.route("/todos-imagenes")
@login_required
def todos_imagenes():
    pacientes = Patient.query.all()
    blocks = ""
    for p in pacientes:
        estudios = ImagingStudy.query.filter_by(patient_id=p.id).order_by(ImagingStudy.fecha_estudio.desc()).all()
        if not estudios: continue
        rows = ""
        for e in estudios:
            rows += "<tr><td>"+(e.fecha_estudio.strftime("%d/%m/%Y") if e.fecha_estudio else "-")+"</td>"
            rows += "<td><span class=\"badge badge-info\">"+str(e.tipo_estudio or "")+"</span></td>"
            rows += "<td>"+str(e.region or "")+"</td>"
            rows += "<td><a href=\"/imagen/"+str(e.id)+"\" class=\"btn btn-sm btn-outline\">Ver</a></td></tr>"
        blocks += "<div class=\"card\"><h2>📷 "+p.nombre+" "+str(p.apellidos or "")+" ("+str(len(estudios))+")</h2><table><thead><tr><th>Fecha</th><th>Tipo</th><th>Region</th><th></th></tr></thead><tbody>"+rows+"</tbody></table></div>"
    if not blocks:
        blocks = "<div class=\"card\"><p class=\"empty\">Sin estudios de imagen registrados</p></div>"
    html = "<div class=\"header-bar\"><h1>📷 Todos los Estudios de Imagen</h1></div>"+blocks
    return render(html, "Imagenes")


@app.route("/paciente/<int:id>/imagenes")
@login_required
def imagenes_lista(id):
    p = Patient.query.get_or_404(id)
    estudios = ImagingStudy.query.filter_by(patient_id=id).order_by(ImagingStudy.fecha_estudio.desc()).all()
    rows = ''
    for e in estudios:
        rows += '<tr><td>'+e.fecha_estudio.strftime('%d/%m/%Y')+'</td>' if e.fecha_estudio else '<tr><td>-</td>'
        rows += '<td><span class="badge badge-info">'+str(e.tipo_estudio or '-')+'</span></td>'
        rows += '<td>'+str(e.region or '-')+'</td>'
        rows += '<td>'+(str(e.conclusion or '')[:60])+'</td>'
        rows += '<td><a href="/imagen/'+str(e.id)+'" class="btn btn-sm btn-outline">Ver</a>'
        rows += '<a href="/'+str(e.reporte_path)+'" class="btn btn-sm btn-pdf" target="_blank">PDF</a></td></tr>'
    if not rows: rows = '<tr><td colspan="5" class="empty">Sin estudios de imagen</td></tr>'
    html = '<div class="header-bar"><h1>📷 Estudios de Imagen</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div>'
    html += '<a href="/paciente/'+str(id)+'/imagen/nuevo" class="btn btn-primary">+ Nuevo</a></div>'
    html += '<div class="card"><table><thead><tr><th>Fecha</th><th>Tipo</th><th>Region</th><th>Conclusion</th><th></th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    html += '<a href="/paciente/'+str(id)+'" class="btn btn-outline">← Paciente</a>'
    return render(html, 'Imagenes')

@app.route("/paciente/<int:id>/imagen/nuevo", methods=["GET","POST"])
@login_required
def imagen_nuevo(id):
    p = Patient.query.get_or_404(id)
    if request.method == "POST":
        file = request.files.get('reporte')
        reporte_path = ''
        filename = ''
        if file and file.filename:
            fn = 'img_'+str(id)+'_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+file.filename
            img_dir = PDF_DIR / 'imagenes'
            img_dir.mkdir(exist_ok=True)
            file.save(str(img_dir / fn))
            reporte_path = str(img_dir / fn)
            filename = file.filename
        e = ImagingStudy(patient_id=id,
            tipo_estudio=request.form.get('tipo_estudio'),
            region=request.form.get('region'),
            fecha_estudio=datetime.strptime(request.form['fecha_estudio'],'%Y-%m-%d') if request.form.get('fecha_estudio') else None,
            institucion=request.form.get('institucion'),
            medico_solicitante=request.form.get('medico_solicitante'),
            hallazgos=request.form.get('hallazgos'),
            conclusion=request.form.get('conclusion'),
            reporte_path=reporte_path, filename=filename,
            notas=request.form.get('notas'))
        db.session.add(e); db.session.commit()
        flash('Estudio registrado','success')
        return redirect('/paciente/'+str(id)+'/imagenes')
    html = '''<div class="header-bar"><h1>Nuevo Estudio de Imagen</h1><div class="sub">'''+p.nombre+' '+str(p.apellidos or '')+'''</div></div>
<div class="card"><form method="POST" enctype="multipart/form-data" style="max-width:600px">
<div class="grid-2"><div><label>Tipo de estudio</label><select name="tipo_estudio">
<option>Radiografia</option><option>Tomografia</option><option>Resonancia Magnetica</option>
<option>Ultrasonido</option><option>Mastografia</option><option>Densitometria</option>
<option>Angiografia</option><option>Medicina Nuclear</option><option>Otro</option></select></div>
<div><label>Region anatomica</label><select name="region">
<option>Torax</option><option>Abdomen</option><option>Columna</option><option>Extremidades</option>
<option>Pelvis</option><option>Cabeza</option><option>Cuello</option><option>Otra</option></select></div>
<div><label>Fecha del estudio</label><input type="date" name="fecha_estudio"></div>
<div><label>Institucion</label><input name="institucion" placeholder="Hospital o clinica"></div>
<div><label>Medico solicitante</label><input name="medico_solicitante" placeholder="Dr. ..."></div></div>
<label>Hallazgos</label><textarea name="hallazgos" rows="4"></textarea>
<label>Conclusion</label><textarea name="conclusion" rows="2"></textarea>
<label>Subir reporte (PDF)</label><input type="file" name="reporte" accept=".pdf,.jpg,.png">
<label>Notas</label><textarea name="notas" rows="2"></textarea>
<div class="flex"><button class="btn btn-primary">Guardar</button>
<a href="/paciente/'''+str(id)+'''/imagenes" class="btn btn-outline">Cancelar</a></div></form></div>'''
    return render(html, 'Nuevo Estudio')

@app.route("/imagen/<int:eid>")
@login_required
def imagen_ver(eid):
    e = ImagingStudy.query.get_or_404(eid)
    p = e.patient
    html = '<div class="header-bar"><h1>'+str(e.tipo_estudio or '')+' - '+str(e.region or '')+'</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div>'
    html += '<a href="/paciente/'+str(p.id)+'/imagenes" class="btn btn-outline">← Volver</a></div>'
    html += '<div class="card"><div class="grid-2">'
    html += '<div><p><strong>Fecha:</strong> '+str(e.fecha_estudio or '-')+'</p><p><strong>Institucion:</strong> '+str(e.institucion or '-')+'</p>'
    html += '<p><strong>Solicitante:</strong> '+str(e.medico_solicitante or '-')+'</p></div>'
    if e.reporte_path:
        html += '<div><a href="/'+str(e.reporte_path)+'" class="btn btn-pdf" target="_blank">📄 Ver Reporte PDF</a></div>'
    html += '</div></div>'
    html += '<div class="card"><h2>Hallazgos</h2><p>'+str(e.hallazgos or '-')+'</p></div>'
    html += '<div class="card"><h2>Conclusion</h2><p>'+str(e.conclusion or '-')+'</p></div>'
    if e.notas: html += '<div class="card"><p>'+e.notas+'</p></div>'
    return render(html, str(e.tipo_estudio or 'Estudio'))
if __name__ == "__main__":
    print("OpenEMR Lite v2.0 - Completo")
    print("http://0.0.0.0:5051")
    print("admin/admin123 - doctor/doctor123")
    app.run(host="0.0.0.0", port=5051, debug=True)
