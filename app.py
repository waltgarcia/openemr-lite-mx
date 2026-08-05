#!/usr/bin/env python3
"""Integral Health v2.0 - Sistema Clinico completo"""
import os, re, json, base64, io, math, sys
from datetime import datetime, date, timedelta
from pathlib import Path
from functools import wraps
from urllib.parse import quote
import qrcode
from PIL import Image, ImageDraw, ImageFont

# macOS: ensure Homebrew libraries are found by WeasyPrint
if sys.platform == 'darwin':
    brew_lib = '/opt/homebrew/lib'
    if os.path.isdir(brew_lib):
        env_key = 'DYLD_LIBRARY_PATH'
        existing = os.environ.get(env_key, '')
        if brew_lib not in existing:
            os.environ[env_key] = f'{brew_lib}:{existing}' if existing else brew_lib

from flask import (Flask, render_template_string, request, redirect, url_for,
                   send_file, flash, jsonify, abort, session)
from flask_login import (LoginManager, login_user, logout_user, login_required, current_user)

from models import (db, User, Role, Patient, ClinicalNote, Wound, WoundEvolution, ReferenciaFoto, EvolucionFoto,
                    Medication, Prescription, PrescriptionItem, Appointment,
                    LabOrder, LabResult, LabCategory, LabTest,
                    Vaccine, PharmacyProduct, PharmacyMovement, Invoice, InvoiceItem, CIE10,
                    FacilityType, NormRequirement, InformedConsent, NursingNote, ClinicalHistory,
                    BariatricPatient, BariatricMeasurement, BariatricLab, LabPDF, ImagingStudy, Formato, Pendiente)

# Validador de cédulas profesionales (SEP) — para registro de médicos
try:
    from app.cedula_validator import validar_cedula
    HAS_CEDULA = True
except ImportError:
    try:
        from cedula_validator import validar_cedula
        HAS_CEDULA = True
    except ImportError:
        HAS_CEDULA = False

BASE_DIR = Path(__file__).parent
# En un EXE onefile de PyInstaller, __file__ apunta a _MEIPASS (temporal).
# Los datos persistentes (BD, fotos, PDFs) deben vivir junto al ejecutable.
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
OBSIDIAN_VAULT = Path.home() / "Documents" / "my_vault"
PACIENTES_DIR = OBSIDIAN_VAULT / "Pacientes"
PDF_DIR = PACIENTES_DIR / "pdf"
INSTANCE_DIR = BASE_DIR / "instance"
WOUND_PHOTOS_DIR = INSTANCE_DIR / "wound_photos"
os.makedirs(WOUND_PHOTOS_DIR, exist_ok=True)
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
def render(content_block, title="Integral Health"):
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
@media(max-width:768px){
.sidebar{width:100%;height:auto;position:relative;padding:0.6rem}
.sidebar a{display:inline-block;padding:0.35rem 0.5rem;font-size:0.75rem}
.sidebar h2{font-size:0.9rem;margin-bottom:0.3rem}
.sidebar .section{display:none}
.sidebar .user-info{text-align:center}
.main{margin-left:0;padding:0.6rem;max-width:100%}
.grid-2,.grid-3,.grid-4{grid-template-columns:1fr}
.stats{grid-template-columns:1fr 1fr}
.header-bar{flex-direction:column;text-align:center;padding:0.8rem}
.header-bar h1{font-size:1rem}
.card{padding:0.8rem;overflow-x:auto}
.card h2{font-size:0.9rem}
table{font-size:0.7rem;display:block;overflow-x:auto;white-space:nowrap}
th,td{padding:0.3rem 0.4rem;font-size:0.7rem}
.btn{padding:0.45rem 0.7rem;font-size:0.75rem;min-height:44px}
.btn-sm{padding:0.4rem 0.6rem;font-size:0.7rem;min-height:38px}
input,select,textarea{font-size:16px;padding:0.45rem}
.login-box{width:90%;padding:1.5rem;margin:1rem}
.flex{gap:0.3rem}
.actions{flex-direction:column}
}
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
<a href="/formatos">Formatos</a>
<div class="section">Clinico</div>
<a href="/recetas">Recetas</a>
<a href="/laboratorio">Laboratorio</a>
<a href="/vacunas">Vacunas</a>
<a href="/todos-imagenes">Imagenes</a>
<a href="/importar-laboratorio">📄 Importar Lab</a>
<a href="/bariatria">Bariatria GLP-1</a>
<div class="section">Admin</div>
<a href="/farmacia">Farmacia</a>
<a href="/facturacion">Facturacion</a>
<a href="/mi-perfil">Mi Perfil</a>
<a href="/reportes">Reportes</a>
<div class="section">Normatividad</div>
<a href="/norma">NOM-004</a>
'''
        if current_user.has_permission('all') or current_user.has_permission('staff.gestionar'):
            tmpl += '<div class="section">Personal</div>\n'
            tmpl += '<a href="/asistentes">👥 Personal</a>\n'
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
        return render('<div class="login-page"><div class="login-box"><h1>Integral Health</h1>'
            '<div class="sub">Usuario o contrasena incorrectos</div>'
            '<form method="POST"><label>Usuario</label><input type="text" name="username" required>'
            '<label>Contrasena</label><input type="password" name="password" required>'
            '<button type="submit" class="btn btn-primary" style="width:100%">Entrar</button></form></div></div>')
    return render('<div class="login-page"><div class="login-box">'
        '<h1>Integral Health</h1><div class="sub">Sistema de Expediente Clinico v2.0</div>'
        '<form method="POST"><label>Usuario</label><input type="text" name="username" required autofocus>'
        '<label>Contrasena</label><input type="password" name="password" required>'
        '<button type="submit" class="btn btn-primary" style="width:100%">Entrar</button></form>'
        '<div style="text-align:center;margin-top:0.8rem;font-size:0.7rem;color:#999;">'
        '<a href="/registro" style="color:#D6007A">¿Eres médico? Regístrate aquí</a></div>'
        '</div></div>')

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# ── Registro de médico (self-service) ─────────────────────────────────────
@app.route("/registro", methods=["GET","POST"])
def registro():
    if request.method == "POST":
        username = (request.form.get('username') or '').strip()
        nombre = (request.form.get('nombre') or '').strip()
        cedula = (request.form.get('cedula') or '').strip()
        telefono = (request.form.get('telefono') or '').strip()
        email = (request.form.get('email') or '').strip()
        password = request.form.get('password') or ''
        password2 = request.form.get('password2') or ''

        # Validaciones
        errores = []
        if not username or not nombre or not password:
            errores.append("Nombre, usuario y contraseña son obligatorios.")
        if len(password) < 6:
            errores.append("La contraseña debe tener al menos 6 caracteres.")
        if password != password2:
            errores.append("Las contraseñas no coinciden.")
        if User.query.filter_by(username=username).first():
            errores.append("Ese nombre de usuario ya está registrado.")
        if email and User.query.filter_by(email=email).first():
            errores.append("Ese correo ya está registrado.")

        # Verificación de cédula (SEP)
        cedula_verificada = False
        titulo = institucion = ''
        if not cedula:
            errores.append("La cédula profesional es obligatoria para médicos.")
        elif HAS_CEDULA:
            try:
                resultado = validar_cedula(cedula)
                if resultado and resultado.get("valida") and resultado.get("datos"):
                    titulo = resultado["datos"].get("titulo") or ''
                    institucion = resultado["datos"].get("institucion") or ''
                    cedula_verificada = True
                else:
                    errores.append("La cédula no se pudo verificar en el Registro "
                                   "Nacional de Profesionistas (SEP). Verifica el "
                                   "número o contáctanos para activar tu cuenta.")
            except Exception as e:
                errores.append(f"Error al verificar la cédula: {e}")

        if errores:
            msgs = ''.join(f'<div class="alert-error">{e}</div>' for e in errores)
            return render('<div class="login-page"><div class="login-box" style="max-width:420px">'
                '<h1>Registro de Médico</h1>' + msgs +
                _form_registro(username, nombre, cedula, telefono, email) + '</div></div>')

        # Crear usuario con rol doctor
        rol_doctor = Role.query.filter_by(name='doctor').first()
        u = User(username=username, nombre=nombre, cedula=cedula,
                 telefono=telefono, email=email or None,
                 role_id=rol_doctor.id if rol_doctor else None,
                 titulo_profesional=titulo or None,
                 institucion_cedula=institucion or None,
                 cedula_verificada=cedula_verificada,
                 fecha_verificacion=datetime.utcnow() if cedula_verificada else None)
        u.set_password(password)
        db.session.add(u)
        db.session.commit()
        login_user(u)
        flash('¡Cuenta creada y cédula verificada! Bienvenido(a).', 'success')
        return redirect(url_for('dashboard'))
    return render('<div class="login-page"><div class="login-box" style="max-width:420px">'
        '<h1>Registro de Médico</h1>'
        '<div class="sub">Crea tu cuenta para comenzar a usar Integral Health</div>'
        + _form_registro('', '', '', '', '') + '</div></div>')

def _form_registro(username, nombre, cedula, telefono, email):
    return ('<form method="POST">'
        '<label>Nombre completo</label><input name="nombre" value="' + nombre + '" required placeholder="Dr. Juan Pérez">'
        '<label>Cédula Profesional</label><input name="cedula" id="cedula_input" value="' + cedula + '" required placeholder="12345678 (se verificará contra SEP)">'
        '<div id="cedula_status" style="font-size:0.78rem;margin-bottom:0.5rem"></div>'
        '<label>Teléfono</label><input name="telefono" value="' + telefono + '" placeholder="81 0000 0000">'
        '<label>Correo (opcional)</label><input type="email" name="email" value="' + email + '" placeholder="correo@ejemplo.com">'
        '<label>Usuario</label><input name="username" value="' + username + '" required placeholder="ej: dr.perez">'
        '<label>Contraseña</label><input type="password" name="password" required placeholder="Mínimo 6 caracteres">'
        '<label>Confirmar contraseña</label><input type="password" name="password2" required>'
        '<button type="submit" class="btn btn-primary" style="width:100%">Crear cuenta</button></form>'
        '<div style="text-align:center;margin-top:0.8rem;font-size:0.7rem;color:#999;">'
        '<a href="/login" style="color:#D6007A">← Ya tengo cuenta</a></div>'
        + _script_cedula())

def _script_cedula():
    return ('<script>'
        'let t;document.getElementById("cedula_input").addEventListener("input",function(){'
        'clearTimeout(t);var v=this.value.trim();var s=document.getElementById("cedula_status");'
        'if(v.length<5){s.innerHTML="";return;}'
        't=setTimeout(function(){s.innerHTML=\'<span style="color:#888">Verificando...</span>\';'
        'fetch("/api/validar-cedula?cedula="+encodeURIComponent(v)).then(r=>r.json()).then(d=>{'
        'if(d.valida){s.innerHTML=\'<span style="color:#2e7d32">✓ \'+d.titulo+\' - \'+d.institucion+\'</span>\';}'
        'else{s.innerHTML=\'<span style="color:#c62828">✗ No encontrada en SEP</span>\';}})'
        '.catch(function(){s.innerHTML=\'<span style="color:#888">No se pudo verificar</span>\';});},800);});'
        '</script>')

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
        rows = '<tr><td colspan="5" class="empty">Sin citas próximas</td></tr>'
    
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><div><h1>Dashboard</h1><div class="sub">' + datetime.now().strftime('%d/%m/%Y %H:%M') + '</div></div>'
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
        html += '<p>Tienes <strong>'+str(prox_recordar)+' citas</strong> en las próximas 4h por notificar. '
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota SOAP - '+p.nombre+' '+str(p.apellidos or '')+'</h1></div><div class="card"><form method="POST"><div class="grid-2">'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><div><h1>Nota SOAP</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+' - '+n.created_at.strftime('%d/%m/%Y %H:%M')+' - CIE-10: '+str(n.cie10_codes or '-')+'</div></div>'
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
        db.session.add(w); db.session.flush()
        # Fotos de referencia (enviadas por el médico que refiere)
        fotos = request.files.getlist('fotos_referencia')
        wound_photos = os.path.join(BASE_DIR, 'instance', 'wound_photos')
        os.makedirs(wound_photos, exist_ok=True)
        for f in fotos:
            if f and f.filename:
                ext = os.path.splitext(f.filename)[1] or '.jpg'
                fname = f'rf{w.id}_{datetime.now().strftime("%Y%m%d_%H%M%S")}_{os.urandom(2).hex()}{ext}'
                full_path = os.path.join(wound_photos, fname)
                f.save(full_path)
                db.session.add(ReferenciaFoto(wound_id=w.id, path=str(full_path)))
        db.session.commit()
        flash('Herida registrada','success'); return redirect('/paciente/'+str(id))
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Registrar Herida - '+p.nombre+'</h1></div><div class="card"><form method="POST" enctype="multipart/form-data"><div class="grid-2">'
    html += '<div><label>Tipo</label><select name="tipo" required><option>Ulcera venosa</option><option>Ulcera por presion</option><option>Ulcera arterial</option><option>Herida quirurgica</option><option>Herida traumatica</option><option>Quemadura</option><option>Ampollas</option><option>Otra</option></select></div>'
    html += '<div><label>Localización</label><input name="localizacion" required></div>'
    html += '<div><label>Tamaño</label><input name="tamano" placeholder="Ej: 3x2 cm"></div>'
    html += '<div><label>Profundidad</label><input name="profundidad"></div>'
    html += '<div><label>Exudado</label><select name="exudado"><option value="">-</option><option>Leve</option><option>Moderado</option><option>Abundante</option></select></div>'
    html += '<div><label>Tipo de tejido prevalente</label><select name="color"><option value="">-</option><option>Tejido granulacion</option><option>Fibrina</option><option>Necrotico</option><option>Mixto</option></select></div></div>'
    html += '<div><label><input type="checkbox" name="infectada"> Infectada</label></div>'
    html += '<div><label>Descripción de la herida</label><textarea name="descripcion" rows="3" placeholder="Aspecto, tejido, exudado, bordes..."></textarea></div>'
    html += '<div><label>📷 Fotos de referencia (enviadas por el médico que refiere)</label><input type="file" name="fotos_referencia" accept="image/*" multiple></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/paciente/'+str(id)+'" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/herida/<int:id>/fotos-referencia", methods=["GET","POST"])
@login_required
def herida_fotos_referencia(id):
    w = Wound.query.get_or_404(id)
    if request.method == "POST":
        fotos = request.files.getlist('fotos_referencia')
        wound_photos = os.path.join(BASE_DIR, 'instance', 'wound_photos')
        os.makedirs(wound_photos, exist_ok=True)
        guardadas = 0
        for f in fotos:
            if f and f.filename:
                ext = os.path.splitext(f.filename)[1] or '.jpg'
                fname = f'rf{w.id}_{datetime.now().strftime("%Y%m%d_%H%M%S")}_{os.urandom(2).hex()}{ext}'
                full_path = os.path.join(wound_photos, fname)
                f.save(full_path)
                db.session.add(ReferenciaFoto(wound_id=w.id, path=str(full_path)))
                guardadas += 1
        db.session.commit()
        flash(f'{guardadas} foto(s) de referencia guardada(s)','success')
        return redirect(f'/herida/{id}')
    fotos_html = ''
    for rf in w.fotos_referencia:
        if rf.path and os.path.exists(rf.path):
            foto_rel = rf.path.replace(str(BASE_DIR), '').lstrip('/')
            fotos_html += f'<div style="display:inline-block;margin:0.3rem;position:relative">'
            fotos_html += f'<a href="/{foto_rel}" target="_blank"><img src="/{foto_rel}" style="width:120px;height:90px;object-fit:cover;border-radius:6px;border:1px solid #ccc"></a>'
            fotos_html += f'<br><a href="/herida/{id}/foto-referencia/{rf.id}/eliminar" class="btn btn-sm" style="font-size:0.6rem;color:#c62828" onclick="return confirm(\'¿Eliminar esta foto de referencia?\')">🗑️</a></div>'
    if not fotos_html:
        fotos_html = '<p class="empty">Sin fotos de referencia aún.</p>'
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}'
    html += '<div class="header-bar"><h1>📷 Fotos de referencia - '+w.tipo+'</h1></div>'
    html += '<div class="card"><p>Fotos enviadas por el médico que refiere al paciente, documentando el estado de la herida <strong>antes de la primera consulta</strong>.</p>'
    html += '<h3>Fotos actuales</h3>'+fotos_html
    html += '<hr><h3>Agregar más fotos</h3>'
    html += '<form method="POST" enctype="multipart/form-data">'
    html += '<div><label>Seleccionar fotos (puedes elegir varias)</label><input type="file" name="fotos_referencia" accept="image/*" multiple required></div>'
    html += '<div class="flex" style="margin-top:1rem"><button class="btn btn-primary">Subir fotos</button>'
    html += '<a href="/herida/'+str(id)+'" class="btn btn-outline">Volver a la herida</a></div></form></div>'
    return render(html)

@app.route("/herida/<int:id>/foto-referencia/<int:fid>/eliminar")
@login_required
def herida_foto_referencia_eliminar(id, fid):
    rf = ReferenciaFoto.query.get_or_404(fid)
    if rf.wound_id != id:
        flash('Error: la foto no pertenece a esta herida','error')
        return redirect(f'/herida/{id}')
    if rf.path and os.path.exists(rf.path):
        os.remove(rf.path)
    db.session.delete(rf)
    db.session.commit()
    flash('Foto de referencia eliminada','success')
    return redirect(f'/herida/{id}/fotos-referencia')

@app.route("/herida/<int:wound_id>/evolucion-foto/<int:fid>/eliminar")
@login_required
def evolucion_foto_eliminar(wound_id, fid):
    ef = EvolucionFoto.query.get_or_404(fid)
    from flask import redirect as _red
    # Verificar que la foto pertenece a una evolución de esta herida
    evo = WoundEvolution.query.get_or_404(ef.evolution_id)
    if evo.wound_id != wound_id:
        flash('Error: la foto no pertenece a esta herida','error')
        return _red(f'/herida/{wound_id}')
    if ef.path and os.path.exists(ef.path):
        os.remove(ef.path)
    db.session.delete(ef)
    db.session.commit()
    flash('Foto de evolución eliminada','success')
    return _red(f'/herida/{wound_id}')

# ── NERDS / STONEES (IWII 2022) — valoración de infección de la herida ────
NERDS_LABELS = {
    'nerds_no_progresion': 'N — No progresión (herida estancada)',
    'nerds_exudado': 'E — Exudado aumentado o cambiante',
    'nerds_friable': 'R — Granulación roja / friable (sangra fácil)',
    'nerds_detritus': 'D — Detritus / tejido desvitalizado en lecho',
    'nerds_olor': 'S — Olor',
}
STONEES_LABELS = {
    'stonees_tamano': 'S — Aumento del tamaño de la herida',
    'stonees_temperatura': 'T — Temperatura local aumentada',
    'stonees_hueso': 'O — Sonda al hueso (probe-to-bone)',
    'stonees_necrosis': 'N — Áreas satélite de necrosis',
    'stonees_edema': 'E — Edema',
    'stonees_exudado': 'E — Exudado aumentado',
    'stonees_olor': 'S — Olor',
}

def _ns_signos(evo):
    """Devuelve lista de signos NERDS/STONEES presentes en la evolución."""
    return [s for s in (getattr(evo, 'nerds_stonees_detalle', '') or '').split(',') if s]

def sugerencias_nerds_stonees(evo):
    """Sugerencias clínicas según signos NERDS/STONEES presentes (IWII 2022)."""
    signos = _ns_signos(evo)
    sugs = []
    n, s = evo.nerds_count, evo.stonees_count
    if s >= 1:
        sugs.append('Infección profunda: cultivo + antibiótico sistémico + desbridamiento. Valorar ingreso.')
    if 'stonees_hueso' in signos:
        sugs.append('Sonda ósea positiva: descartar osteomielitis (Rx, VSG/PCR, considerar biopsia ósea).')
    if 'stonees_necrosis' in signos:
        sugs.append('Necrosis satélite: desbridamiento quirúrgico prioritario.')
    if 'stonees_temperatura' in signos or 'stonees_edema' in signos:
        sugs.append('Signos inflamatorios locales: valorar celulitis / linfangitis.')
    if 'stonees_tamano' in signos:
        sugs.append('Aumento de tamaño: reevaluar plan y escalar terapia.')
    if n >= 3:
        sugs.append('Infección superficial / biofilm: antiséptico tópico + apósito anti-biofilm (DACC) + desbridamiento.')
    if 'nerds_detritus' in signos:
        sugs.append('Detritus / slough: desbridamiento (quirúrgico, cortante o enzimático).')
    if 'nerds_friable' in signos:
        sugs.append('Granulación friable: sospechar biofilm / sobreinfección; usar apósito no adherente.')
    if 'nerds_exudado' in signos:
        sugs.append('Exudado aumentado: apósito absorbente, ajustar frecuencia de curación.')
    if 'nerds_olor' in signos:
        sugs.append('Olor: colonización crítica / biofilm → cultivo + terapia anti-biofilm.')
    if 'nerds_no_progresion' in signos:
        sugs.append('Falta de progresión: buscar causa (infección, isquemia, presión, nutrición).')
    if not sugs:
        sugs.append('Sin signos clínicos de infección: continuar plan de curación y vigilancia.')
    return sugs

@app.route("/herida/<int:id>")
@login_required
def ver_herida(id):
    w = Wound.query.get_or_404(id); p = w.patient
    evo = ''
    for e in w.evoluciones:
        # Foto thumbnail
        foto_html = ''
        # Mostrar fotos legacy (backward compat)
        for f_legacy_path, lbl in [(e.foto_path,"Antes"), (e.foto_despues_path,"Despues")]:
            if f_legacy_path and os.path.exists(f_legacy_path):
                foto_rel = f_legacy_path.replace(str(BASE_DIR), '').lstrip('/')
                foto_html += f'<a href="/{foto_rel}" target="_blank"><img src="/{foto_rel}" style="width:55px;height:55px;object-fit:cover;border-radius:4px;border:1px solid #ccc" alt="{lbl}" title="{lbl}"></a> '
        # Mostrar fotos multiples (EvolucionFoto)
        for ef in getattr(e, 'fotos', []) or []:
            if ef.path and os.path.exists(ef.path):
                foto_rel = ef.path.replace(str(BASE_DIR), '').lstrip('/')
                foto_html += f'<a href="/{foto_rel}" target="_blank"><img src="/{foto_rel}" style="width:55px;height:55px;object-fit:cover;border-radius:4px;border:1px solid #ccc" alt="Foto" title="Foto"></a> <a href="/herida/{id}/evolucion-foto/{ef.id}/eliminar" onclick="return confirm(\'Eliminar esta foto?\')" style="color:#c62828;font-size:0.6rem;text-decoration:none">✕</a> '

        # RESVECH badge
        resvech_badge = ''
        if e.resvech_dimension is not None:
            t = e.resvech_total
            clr = '#2e7d32' if t <= 5 else '#f57f17' if t <= 10 else '#e65100' if t <= 15 else '#c62828'
            resvech_badge = f' <span style="background:{clr};color:white;padding:0.1rem 0.4rem;border-radius:4px;font-size:0.65rem;white-space:nowrap">R{e.resvech_total}</span>'

        # NERDS/STONEES badge
        ns_badge = ''
        if e.nerds_stonees_detalle:
            ns_badge = f' <span style="background:#1565c0;color:white;padding:0.1rem 0.4rem;border-radius:4px;font-size:0.65rem;white-space:nowrap" title="NERDS {e.nerds_count}/5 · STONEES {e.stonees_count}/7">N{e.nerds_count} S{e.stonees_count}</span>'

        # Convertir bullets a HTML
        import re
        desc_html = _bullets_to_html(e.descripcion, "-")
        manejo_html = _bullets_to_html(e.manejo) if e.manejo else ''
        plan_html = _bullets_to_html(e.plan) if e.plan else ''

        evo += f'<tr><td>{e.fecha}</td><td>{foto_html}</td><td>{e.tamano or "-"}</td>'
        evo += f'<td>{e.exudado or "-"}</td><td>{e.color or "-"}</td>'
        evo += f'<td>{resvech_badge}{ns_badge} {desc_html}</td>'
        evo += f'<td style="font-size:0.7rem">{manejo_html}</td><td style="font-size:0.7rem">{plan_html}</td>'
        evo += f'<td><a href="/herida/{id}/evolucion/{e.id}/editar" class="btn btn-sm btn-outline" style="font-size:0.6rem">✏️</a></td></tr>'

    if not evo:
        evo = '<tr><td colspan="9" class="empty">Sin evoluciones</td></tr>'

    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><div><h1>'+w.tipo+'</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+' - '+w.localizacion+'</div></div>'
    html += '<div class="flex"><a href="/herida/'+str(w.id)+'/evolucion" class="btn btn-info">Registrar evolucion</a><a href="/paciente/'+str(p.id)+'" class="btn btn-outline"><- Paciente</a></div></div>'
    html += '<div class="grid-4"><div class="card"><strong>Localización:</strong><br>'+w.localizacion+'</div>'
    html += '<div class="card"><strong>Tamaño:</strong><br>'+str(w.tamano or '-')+'</div>'
    html += '<div class="card"><strong>Exudado:</strong><br>'+str(w.exudado or '-')+'</div>'
    html += '<div class="card"><strong>Infectada:</strong><br>'+('Si' if w.infectada else 'No')+'</div></div>'

    # Último RESVECH
    ult_resvech = WoundEvolution.query.filter_by(wound_id=id).filter(WoundEvolution.resvech_dimension.isnot(None)).order_by(WoundEvolution.fecha.desc()).first()
    if ult_resvech:
        clr = '#2e7d32' if ult_resvech.resvech_total <= 5 else '#f57f17' if ult_resvech.resvech_total <= 10 else '#e65100' if ult_resvech.resvech_total <= 15 else '#c62828'
        html += f'<div class="card"><h2>📊 RESVECH 2.0 - Última evaluación</h2>'
        html += f'<p style="font-size:1.5rem;font-weight:bold;color:{clr}">Puntaje: {ult_resvech.resvech_total}/34 — <span style="color:{clr}">{ult_resvech.resvech_nivel}</span></p>'
        html += '<div class="grid-4" style="margin-top:0.5rem">'
        html += f'<div><small>Dimensiones</small><br><strong>{ult_resvech.resvech_dimension}/6</strong><br><span style="font-size:0.65rem">{ult_resvech.resvech_dimension_label or ""}</span></div>'
        html += f'<div><small>Profundidad</small><br><strong>{ult_resvech.resvech_profundidad}/4</strong><br><span style="font-size:0.65rem">{ult_resvech.resvech_profundidad_label or ""}</span></div>'
        html += f'<div><small>Bordes</small><br><strong>{ult_resvech.resvech_bordes}/4</strong><br><span style="font-size:0.65rem">{ult_resvech.resvech_bordes_label or ""}</span></div>'
        html += f'<div><small>Tejido</small><br><strong>{ult_resvech.resvech_tejido}/4</strong><br><span style="font-size:0.65rem">{ult_resvech.resvech_tejido_label or ""}</span></div>'
        html += f'<div><small>Exudado</small><br><strong>{ult_resvech.resvech_exudado}/3</strong><br><span style="font-size:0.65rem">{ult_resvech.resvech_exudado_label or ""}</span></div>'
        html += f'<div><small>Infección</small><br><strong>{ult_resvech.resvech_infeccion}/14</strong></div>'
        html += '</div></div>'

        # Última valoración NERDS/STONEES
        ult_ns = WoundEvolution.query.filter_by(wound_id=id).filter(WoundEvolution.nerds_stonees_detalle.isnot(None)).order_by(WoundEvolution.fecha.desc()).first()
        if ult_ns and ult_ns.nerds_stonees_detalle:
            ncnt, scnt = ult_ns.nerds_count, ult_ns.stonees_count
            nclr = '#2e7d32' if ncnt == 0 else '#f57f17' if ncnt <= 2 else '#e65100'
            sclr = '#2e7d32' if scnt == 0 else '#e65100' if scnt <= 2 else '#c62828'
            signos_html = ''
            for k, lbl in list(NERDS_LABELS.items()) + list(STONEES_LABELS.items()):
                if k in _ns_signos(ult_ns):
                    signos_html += f'<span style="display:inline-block;background:#f0f4ff;border:1px solid #c5d5f0;color:#0d3b66;border-radius:10px;padding:1px 8px;font-size:0.7rem;margin:2px 2px 0 0">{lbl}</span>'
            sugs_html = ''.join(f'<li>{s}</li>' for s in sugerencias_nerds_stonees(ult_ns))
            html += f'''<div class="card"><h2>🦠 NERDS / STONEES — Última valoración <small style="font-weight:normal;color:#888">(IWII 2022)</small></h2>
            <p><span style="background:{nclr};color:white;padding:0.15rem 0.5rem;border-radius:4px;font-weight:bold">NERDS {ncnt}/5</span>
            <span style="background:{sclr};color:white;padding:0.15rem 0.5rem;border-radius:4px;font-weight:bold;margin-left:4px">STONEES {scnt}/7</span>
            <span style="color:{nclr};margin-left:6px">{ult_ns.nerds_nivel}</span> · <span style="color:{sclr}">{ult_ns.stonees_nivel}</span></p>
            <div style="margin:0.4rem 0">{signos_html}</div>
            <div style="background:#fff8f0;border:1px solid #f0dcc0;border-radius:6px;padding:8px 10px;font-size:0.8rem">
            <strong style="color:#0d3b66">Sugerencias clínicas:</strong><ul style="margin:4px 0 0 18px;padding:0">{sugs_html}</ul></div>
            <div style="font-size:0.65rem;color:#888;margin-top:4px">Fecha: {ult_ns.fecha} — NERDS: infección superficial/biofilm · STONEES: infección profunda (IWII)</div>
            </div>'''

        # Gráfica de tendencia RESVECH
        evoluciones_resvech = WoundEvolution.query.filter_by(wound_id=id).filter(WoundEvolution.resvech_dimension.isnot(None)).order_by(WoundEvolution.fecha).all()
        if len(evoluciones_resvech) > 1:
            puntos = ','.join(f'{{x:"{e.fecha.strftime("%d/%m")}",y:{e.resvech_total}}}' for e in evoluciones_resvech)
            html += f'''<div class="card"><h3>Tendencia RESVECH</h3>
<div style="height:120px;position:relative">
<svg viewBox="0 0 400 100" style="width:100%;max-width:400px;height:100px">
<polyline fill="none" stroke="#D6007A" stroke-width="2" points="'''
            pts = []
            for i, e in enumerate(evoluciones_resvech):
                x = 30 + (i * (340 / (len(evoluciones_resvech)-1 or 1)))
                y = 85 - (e.resvech_total * (70 / 33))
                pts.append(f'{x},{y}')
            html += ' '.join(pts)
            html += f'"/></svg><div style="display:flex;justify-content:space-between;font-size:0.6rem;color:#888">'
            html += ''.join(f'<span>{e.fecha.strftime("%d/%m")}</span>' for e in evoluciones_resvech)
            html += '</div></div></div>'

    html += '<div class="card"><h2>Evolución</h2><table><thead><tr><th>Fecha</th><th>Foto</th><th>Tamaño</th><th>Exudado</th><th>Tejido</th><th>RESVECH / Desc</th><th>Manejo</th><th>Plan</th><th>Edit</th></tr></thead><tbody>'+evo+'</tbody></table></div>'
    return render(html)

@app.route("/herida/<int:id>/evolucion", methods=["GET","POST"])
@login_required
def nueva_evolucion(id):
    w = Wound.query.get_or_404(id)
    if request.method == "POST":
        # Guardar fotos: antes, despues, y adicionales
        foto_path = None
        foto_despues_path = None
        fotos_guardadas = []
        def _save_foto(f, prefix):
            if f and f.filename:
                ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else 'jpg'
                ts = datetime.now().strftime('%Y%m%d_%H%M%S')
                fn = f"{prefix}{id}_{ts}_{len(fotos_guardadas)}.{ext}"
                full_path = WOUND_PHOTOS_DIR / fn
                f.save(str(full_path))
                fotos_guardadas.append(str(full_path))
                return str(full_path)
            return None
        if 'foto_antes' in request.files:
            for i, f in enumerate(request.files.getlist('foto_antes')):
                fp = _save_foto(f, 'a')
                if i == 0: foto_path = fp
        if 'foto_despues' in request.files:
            for i, f in enumerate(request.files.getlist('foto_despues')):
                fp = _save_foto(f, 'd')
                if i == 0: foto_despues_path = fp
        if 'fotos' in request.files:
            for f in request.files.getlist('fotos'):
                _save_foto(f, 'w')
        fecha_str = request.form.get('fecha')
        try:
            fecha = datetime.strptime(fecha_str, '%Y-%m-%d').date() if fecha_str else date.today()
        except:
            fecha = date.today()
        e = WoundEvolution(wound_id=id, fecha=fecha,
            tamano=request.form.get('tamano'), exudado=request.form.get('exudado'),
            color=request.form.get('color'), descripcion=request.form.get('descripcion'),
            manejo=request.form.get('manejo'), plan=request.form.get('plan'),
            foto_path=foto_path,
            foto_despues_path=foto_despues_path,
            # RESVECH 2.0 — 6 dimensiones, total 0-34
            resvech_dimension=min(max((request.form.get('resvech_dimension', type=int) or 0), 0), 6),
            resvech_profundidad=min(max((request.form.get('resvech_profundidad', type=int) or 0), 0), 4),
            resvech_bordes=min(max((request.form.get('resvech_bordes', type=int) or 0), 0), 4),
            resvech_tejido=min(max((request.form.get('resvech_tejido', type=int) or 0), 0), 4),
            resvech_exudado=min(max((request.form.get('resvech_exudado', type=int) or 0), 0), 3),
            resvech_infeccion=min(max((request.form.get('resvech_infeccion', type=int) or 0), 0), 14),
            resvech_dimension_label=request.form.get('resvech_dimension_label'),
            resvech_profundidad_label=request.form.get('resvech_profundidad_label'),
            resvech_bordes_label=request.form.get('resvech_bordes_label'),
            resvech_tejido_label=request.form.get('resvech_tejido_label'),
            resvech_exudado_label=request.form.get('resvech_exudado_label'),
            resvech_infeccion_detalle=request.form.get('resvech_infeccion_detalle'),
            nerds_stonees_detalle=request.form.get('nerds_stonees_detalle'))
        if e.tamano: w.tamano = e.tamano
        if e.exudado: w.exudado = e.exudado
        if e.color: w.color = e.color
        db.session.add(e); db.session.flush()
        # Guardar fotos adicionales como EvolucionFoto
        for fp in fotos_guardadas:
            db.session.add(EvolucionFoto(evolution_id=e.id, path=fp))
        db.session.commit()
        flash('Evolucion registrada','success'); return redirect('/herida/'+str(id))
    # RESVECH 2.0 — opciones (Restrepo-Medrano et al.)
    resvech_opts_dim = ''.join(
        f'<option value="{v}" data-label="{l}">{l}</option>' for v,l in
        [(0,'0 cm²'),(1,'< 4 cm²'),(2,'4 - < 16 cm²'),(3,'16 - < 36 cm²'),
         (4,'36 - < 64 cm²'),(5,'64 - < 100 cm²'),(6,'>= 100 cm²')])
    resvech_opts_prof = ''.join(
        f'<option value="{v}" data-label="{l}">{l}</option>' for v,l in
        [(0,'Piel intacta cicatrizada'),(1,'Afectacion dermis-epidermis'),
         (2,'Afectacion tejido subcutaneo'),(3,'Afectación músculo'),
         (4,'Afectacion hueso o tejidos anexos')])
    resvech_opts_bordes = ''.join(
        f'<option value="{v}" data-label="{l}">{l}</option>' for v,l in
        [(0,'No distinguibles'),(1,'Difusos'),(2,'Delimitados'),
         (3,'Danados'),(4,'Engrosados')])
    resvech_opts_tejido = ''.join(
        f'<option value="{v}" data-label="{l}">{l}</option>' for v,l in
        [(0,'Cerrada/cicatrizacion'),(1,'Tejido epitelial'),
         (2,'Tejido de granulacion'),(3,'Tejido necrotico o esfacelos'),
         (4,'Necrotico (escara negra)')])
    resvech_opts_exudado = ''.join(
        f'<option value="{v}" data-label="{l}">{l} (puntaje {v})</option>' for v,l in
        [(3,'Seco'),(0,'Humedo'),(1,'Mojado'),(2,'Saturado'),(3,'Con fuga de exudado')])
    inf_chk = """<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_dolor" value="1" onchange="calcResvech()"> 6.1. Dolor que va en aumento</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_eritema" value="1" onchange="calcResvech()"> 6.2. Eritema perilesional</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_edema" value="1" onchange="calcResvech()"> 6.3. Edema perilesional</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_temperatura" value="1" onchange="calcResvech()"> 6.4. Aumento de temperatura</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_exudado_aumento" value="1" onchange="calcResvech()"> 6.5. Exudado que va en aumento</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_exudado_purulento" value="1" onchange="calcResvech()"> 6.6. Exudado purulento</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_friable" value="1" onchange="calcResvech()"> 6.7. Tejido friable o sangra con facilidad</label><hr style="margin:4px 0"><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_estancada" value="1" onchange="calcResvech()"> 6.8. Herida estancada, que no progresa</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_biopelicula" value="1" onchange="calcResvech()"> 6.9. Tejido compatible con biopelicula</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_olor" value="1" onchange="calcResvech()"> 6.10. Olor</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_hipergranulacion" value="1" onchange="calcResvech()"> 6.11. Hipergranulacion</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_aumento_tamano" value="1" onchange="calcResvech()"> 6.12. Aumento del tamaño de la herida</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_lesiones_satelite" value="1" onchange="calcResvech()"> 6.13. Lesiones satelite</label><label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_palidez" value="1" onchange="calcResvech()"> 6.14. Palidez del tejido</label>"""
    html = '''{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Evolución - '''+w.tipo+'''</h1></div>
<div class="card"><form method="POST" enctype="multipart/form-data"><div class="grid-2">
<div><label>Fecha</label><input type="date" name="fecha" value="'''+str(date.today())+'''"></div>
<div><label>Tamaño (manual)</label><input name="tamano" value="'''+str(w.tamano or '')+'''"></div>
<div><label>Exudado</label><select name="exudado"><option value="">-</option><option>Leve</option><option>Moderado</option><option>Abundante</option></select></div>
<div><label>Tipo de tejido prevalente</label><select name="color"><option value="">-</option><option>Tejido granulacion</option><option>Fibrina</option><option>Necrotico</option><option>Mixto</option></select></div>
</div>
<div><label>Descripción de la herida</label><textarea name="descripcion" rows="3" placeholder="Aspecto, tejido, exudado, bordes..."></textarea></div>
<div><label>Manejo realizado</label><textarea name="manejo" rows="3" placeholder="Solucion, limpieza, desbridamiento, apelina, vendaje..."></textarea></div>
<div><label>Plan</label><textarea name="plan" rows="2" placeholder="Proxima curacion, cambio de terapia, referir..."></textarea></div>

<h3 style="margin-top:1rem;color:#D6007A">RESVECH 2.0 <small style="color:#888;font-weight:normal">(Restrepo-Medrano et al., Gerokomos 2011)</small></h3>
<div class="grid-2">

<div><label>1. Dimensiones de la lesion <small>(0-6)</small></label>
<select name="resvech_dimension" onchange="actualizarLabel(this,'resvech_dimension_label')">'''+resvech_opts_dim+'''</select>
<input type="hidden" name="resvech_dimension_label" id="resvech_dimension_label" value="0 cm2"></div>

<div><label>2. Profundidad/Tejidos afectados <small>(0-4)</small></label>
<select name="resvech_profundidad" onchange="actualizarLabel(this,'resvech_profundidad_label')">'''+resvech_opts_prof+'''</select>
<input type="hidden" name="resvech_profundidad_label" id="resvech_profundidad_label" value="Piel intacta cicatrizada"></div>

<div><label>3. Bordes <small>(0-4)</small></label>
<select name="resvech_bordes" onchange="actualizarLabel(this,'resvech_bordes_label')">'''+resvech_opts_bordes+'''</select>
<input type="hidden" name="resvech_bordes_label" id="resvech_bordes_label" value="No distinguibles"></div>

<div><label>4. Tipo de tejido en el lecho <small>(0-4)</small></label>
<select name="resvech_tejido" onchange="actualizarLabel(this,'resvech_tejido_label')">'''+resvech_opts_tejido+'''</select>
<input type="hidden" name="resvech_tejido_label" id="resvech_tejido_label" value="Cerrada/cicatrizacion"></div>

<div><label>5. Exudado <small>(Seco=3, Humedo=0, Mojado=1, Saturado=2, Fuga=3)</small></label>
<select name="resvech_exudado" onchange="actualizarLabel(this,'resvech_exudado_label')">'''+resvech_opts_exudado+'''</select>
<input type="hidden" name="resvech_exudado_label" id="resvech_exudado_label" value="Humedo"></div>

<div><label>6. Infección/Inflamación</label>
<div style="font-size:0.7rem;color:#888;margin-bottom:4px">Marcar signos presentes (cada uno = 1 pt, max 14)</div>
<div style="border:1px solid #ddd;border-radius:6px;padding:6px;max-height:280px;overflow-y:auto">'''+inf_chk+'''</div>
<input type="hidden" name="resvech_infeccion" id="resvech_infeccion" value="0">
<input type="hidden" name="resvech_infeccion_detalle" id="resvech_infeccion_detalle" value=""></div>
</div>

<div style="margin-top:0.5rem;padding:8px;background:#f5f5f5;border-radius:6px;text-align:center">
  <strong>Puntaje RESVECH: <span id="resvech_preview_total" style="font-size:1.3rem;color:#D6007A">0</span>/34</strong>
  &mdash; <span id="resvech_preview_nivel" style="color:#2e7d32">Cerca de la cicatrizacion</span>
</div>

<h3 style="margin-top:1rem;color:#D6007A">🦠 NERDS / STONEES <small style="color:#888;font-weight:normal">(IWII — sospecha de infección)</small></h3>
<div class="grid-2">
<div><label>NERDS — Infección superficial / biofilm</label>
<div style="font-size:0.7rem;color:#888;margin-bottom:4px">Marcar signos presentes (max 5)</div>
<div style="border:1px solid #ddd;border-radius:6px;padding:6px">
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_nerds_no_progresion" value="1" onchange="calcNS()"> <b>N</b> — No progresión (herida estancada, no cicatriza)</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_nerds_exudado" value="1" onchange="calcNS()"> <b>E</b> — Exudado aumentado o cambiante</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_nerds_friable" value="1" onchange="calcNS()"> <b>R</b> — Granulación roja / friable (sangra fácil)</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_nerds_detritus" value="1" onchange="calcNS()"> <b>D</b> — Detritus / tejido desvitalizado en el lecho</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_nerds_olor" value="1" onchange="calcNS()"> <b>S</b> — Olor</label>
</div></div>
<div><label>STONEES — Infección profunda</label>
<div style="font-size:0.7rem;color:#888;margin-bottom:4px">Marcar signos presentes (max 7)</div>
<div style="border:1px solid #ddd;border-radius:6px;padding:6px">
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_stonees_tamano" value="1" onchange="calcNS()"> <b>S</b> — Aumento del tamaño de la herida</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_stonees_temperatura" value="1" onchange="calcNS()"> <b>T</b> — Temperatura local aumentada</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_stonees_hueso" value="1" onchange="calcNS()"> <b>O</b> — Sonda al hueso (probe-to-bone)</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_stonees_necrosis" value="1" onchange="calcNS()"> <b>N</b> — Áreas satélite de necrosis</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_stonees_edema" value="1" onchange="calcNS()"> <b>E</b> — Edema</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_stonees_exudado" value="1" onchange="calcNS()"> <b>E</b> — Exudado aumentado</label>
<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_stonees_olor" value="1" onchange="calcNS()"> <b>S</b> — Olor</label>
</div></div>
</div>
<input type="hidden" name="nerds_stonees_detalle" id="nerds_stonees_detalle" value="">
<div style="margin-top:0.5rem;padding:8px;background:#f5f5f5;border-radius:6px;text-align:center">
  <strong>NERDS: <span id="ns_preview_nerds" style="font-size:1.2rem;color:#e65100">0</span>/5</strong>
  — <span id="ns_preview_nerds_nivel" style="color:#2e7d32">Sin signos de infección superficial</span>
  &nbsp;|&nbsp;
  <strong>STONEES: <span id="ns_preview_stonees" style="font-size:1.2rem;color:#c62828">0</span>/7</strong>
  — <span id="ns_preview_stonees_nivel" style="color:#2e7d32">Sin signos de infección profunda</span>
</div>

<div><label>📷 Fotos antes de la curación</label><input type="file" name="foto_antes" accept="image/*" multiple></div>
<div><label>📷 Fotos después de la curación</label><input type="file" name="foto_despues" accept="image/*" multiple></div>
<div><label>📷 Más fotos</label><input type="file" name="fotos" accept="image/*" multiple><br><small style="color:#888">Puedes seleccionar varias fotos adicionales</small></div>
<div class="flex" style="margin-top:1rem"><button class="btn btn-primary">Guardar</button><a href="/herida/'''+str(id)+'''" class="btn btn-outline">Cancelar</a></div>
</form></div>

<script>
function actualizarLabel(select, hiddenId) {
    var opt = select.options[select.selectedIndex];
    document.getElementById(hiddenId).value = opt.getAttribute("data-label") || opt.text;
    calcResvech();
}
function calcResvech() {
    var dim = parseInt(document.querySelector("[name=resvech_dimension]").value) || 0;
    var prof = parseInt(document.querySelector("[name=resvech_profundidad]").value) || 0;
    var bord = parseInt(document.querySelector("[name=resvech_bordes]").value) || 0;
    var tej = parseInt(document.querySelector("[name=resvech_tejido]").value) || 0;
    var exud = parseInt(document.querySelector("[name=resvech_exudado]").value) || 0;
    var inf = 0;
    var detalle = [];
    document.querySelectorAll("[name^=resvech_inf_]:checked").forEach(function(cb) {
        inf++;
        detalle.push(cb.name.replace("resvech_inf_",""));
    });
    document.getElementById("resvech_infeccion").value = inf;
    document.getElementById("resvech_infeccion_detalle").value = detalle.join(",");
    var total = dim + prof + bord + tej + exud + inf;
    document.getElementById("resvech_preview_total").textContent = total;
    var nivel = "", color = "";
    if (total <= 5) { nivel = "Cerca de la cicatrizacion"; color = "#2e7d32"; }
    else if (total <= 10) { nivel = "Retraso en la cicatrizacion"; color = "#f57f17"; }
    else if (total <= 15) { nivel = "Deterioro significativo"; color = "#e65100"; }
    else { nivel = "Herida critica"; color = "#c62828"; }
    document.getElementById("resvech_preview_nivel").textContent = nivel;
    document.getElementById("resvech_preview_nivel").style.color = color;
}
function calcNS() {
    var n = 0, s = 0, detalle = [];
    document.querySelectorAll("[name^=ns_]:checked").forEach(function(cb) {
        detalle.push(cb.name.replace("ns_",""));
        if (cb.name.indexOf("nerds_") > 0) n++; else s++;
    });
    document.getElementById("nerds_stonees_detalle").value = detalle.join(",");
    document.getElementById("ns_preview_nerds").textContent = n;
    document.getElementById("ns_preview_stonees").textContent = s;
    var nn = "", nc = "", sn = "", sc = "";
    if (n === 0) { nn = "Sin signos de infección superficial"; nc = "#2e7d32"; }
    else if (n <= 2) { nn = "Riesgo bajo — vigilar"; nc = "#f57f17"; }
    else { nn = "Infección superficial probable (biofilm)"; nc = "#e65100"; }
    if (s === 0) { sn = "Sin signos de infección profunda"; sc = "#2e7d32"; }
    else if (s <= 2) { sn = "Sospecha de infección profunda"; sc = "#e65100"; }
    else { sn = "Infección profunda probable"; sc = "#c62828"; }
    document.getElementById("ns_preview_nerds_nivel").textContent = nn;
    document.getElementById("ns_preview_nerds_nivel").style.color = nc;
    document.getElementById("ns_preview_stonees_nivel").textContent = sn;
    document.getElementById("ns_preview_stonees_nivel").style.color = sc;
}
document.querySelectorAll("[name^=resvech_dimension],[name^=resvech_profundidad],[name^=resvech_bordes],[name^=resvech_tejido],[name^=resvech_exudado]").forEach(function(el) {
    if (el.tagName === "SELECT") el.addEventListener("change", calcResvech);
});
calcResvech();
calcNS();
</script>'''
    return render(html)
@app.route("/herida/<int:wound_id>/evolucion/<int:evol_id>/editar", methods=["GET","POST"])
@login_required
def editar_evolucion(wound_id, evol_id):
    """Editar una evolucion existente con todos los campos RESVECH 2.0."""
    w = Wound.query.get_or_404(wound_id)
    e = WoundEvolution.query.get_or_404(evol_id)
    if request.method == "POST":
        # Manejar foto nueva (ANTES)
        foto_path = e.foto_path
        if 'foto_antes' in request.files:
            f = request.files['foto_antes']
            if f and f.filename:
                ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else 'jpg'
                fn = f"a{wound_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"
                full_path = WOUND_PHOTOS_DIR / fn
                f.save(str(full_path))
                foto_path = str(full_path)
        # Manejar foto DESPUES
        foto_despues_path = e.foto_despues_path
        if 'foto_despues' in request.files:
            f2 = request.files['foto_despues']
            if f2 and f2.filename:
                ext2 = f2.filename.rsplit('.', 1)[-1].lower() if '.' in f2.filename else 'jpg'
                fn2 = f"d{wound_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext2}"
                full_path2 = WOUND_PHOTOS_DIR / fn2
                f2.save(str(full_path2))
                foto_despues_path = str(full_path2)

        e.tamano = request.form.get('tamano')
        e.exudado = request.form.get('exudado')
        e.color = request.form.get('color')
        e.descripcion = request.form.get('descripcion')
        e.manejo = request.form.get('manejo')
        e.plan = request.form.get('plan')
        e.foto_path = foto_path
        e.foto_despues_path = foto_despues_path
        # Guardar fotos nuevas como EvolucionFoto
        if 'fotos' in request.files:
            for f in request.files.getlist('fotos'):
                if f and f.filename:
                    ext = f.filename.rsplit('.', 1)[-1].lower() if '.' in f.filename else 'jpg'
                    fn = f"e{wound_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{os.urandom(2).hex()}.{ext}"
                    full_path = WOUND_PHOTOS_DIR / fn
                    f.save(str(full_path))
                    db.session.add(EvolucionFoto(evolution_id=e.id, path=str(full_path)))
        # RESVECH 2.0
        e.resvech_dimension = min(max((request.form.get('resvech_dimension', type=int) or 0), 0), 6)
        e.resvech_profundidad = min(max((request.form.get('resvech_profundidad', type=int) or 0), 0), 4)
        e.resvech_bordes = min(max((request.form.get('resvech_bordes', type=int) or 0), 0), 4)
        e.resvech_tejido = min(max((request.form.get('resvech_tejido', type=int) or 0), 0), 4)
        e.resvech_exudado = min(max((request.form.get('resvech_exudado', type=int) or 0), 0), 3)
        e.resvech_infeccion = min(max((request.form.get('resvech_infeccion', type=int) or 0), 0), 14)
        e.resvech_dimension_label = request.form.get('resvech_dimension_label')
        e.resvech_profundidad_label = request.form.get('resvech_profundidad_label')
        e.resvech_bordes_label = request.form.get('resvech_bordes_label')
        e.resvech_tejido_label = request.form.get('resvech_tejido_label')
        e.resvech_exudado_label = request.form.get('resvech_exudado_label')
        e.resvech_infeccion_detalle = request.form.get('resvech_infeccion_detalle')
        e.nerds_stonees_detalle = request.form.get('nerds_stonees_detalle')
        # Actualizar datos de la herida
        if e.tamano: w.tamano = e.tamano
        if e.exudado: w.exudado = e.exudado
        if e.color: w.color = e.color
        db.session.commit()
        flash('Evolucion actualizada', 'success')
        return redirect('/herida/'+str(wound_id))

    # Pre-popular selects con los valores actuales
    def sel(name, val, opts):
        return ''.join(f'<option value="{v}"{" selected" if v==val else ""}>{l}</option>' for v,l in opts)

    opts_dim = [(0,'0 cm²'),(1,'< 4 cm²'),(2,'4 - < 16 cm²'),(3,'16 - < 36 cm²'),(4,'36 - < 64 cm²'),(5,'64 - < 100 cm²'),(6,'>= 100 cm²')]
    opts_prof = [(0,'Piel intacta cicatrizada'),(1,'Afectacion dermis-epidermis'),(2,'Afectacion tejido subcutaneo'),(3,'Afectación músculo'),(4,'Afectacion hueso o tejidos anexos')]
    opts_bordes = [(0,'No distinguibles'),(1,'Difusos'),(2,'Delimitados'),(3,'Danados'),(4,'Engrosados')]
    opts_tejido = [(0,'Cerrada/cicatrizacion'),(1,'Tejido epitelial'),(2,'Tejido de granulacion'),(3,'Tejido necrotico o esfacelos'),(4,'Necrotico (escara negra)')]
    opts_exudado = [(3,'Seco (pje 3)'),(0,'Humedo (pje 0)'),(1,'Mojado (pje 1)'),(2,'Saturado (pje 2)'),(3,'Con fuga (pje 3)')]

    inf_keys = ['dolor','eritema','edema','temperatura','exudado_aumento','exudado_purulento','friable','estancada','biopelicula','olor','hipergranulacion','aumento_tamano','lesiones_satelite','palidez']
    inf_labels = ['6.1 Dolor que va en aumento','6.2 Eritema perilesional','6.3 Edema perilesional','6.4 Aumento de temperatura','6.5 Exudado que va en aumento','6.6 Exudado purulento','6.7 Tejido friable o sangra con facilidad','6.8 Herida estancada','6.9 Tejido compatible con biopelicula','6.10 Olor','6.11 Hipergranulacion','6.12 Aumento del tamaño','6.13 Lesiones satelite','6.14 Palidez del tejido']
    detalle_actual = (e.resvech_infeccion_detalle or '').split(',')
    inf_chk = ''
    for i, (k, lbl) in enumerate(zip(inf_keys, inf_labels)):
        checked = ' checked' if k in detalle_actual else ''
        inf_chk += f'<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="resvech_inf_{k}" value="1"{checked} onchange="calcResvech()"> {lbl}</label>'
        if i == 6: inf_chk += '<hr style="margin:4px 0">'

    ns_detalle_actual = (e.nerds_stonees_detalle or '').split(',')
    ns_nerds_chk = ''.join(f'<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_{k}" value="1"{(" checked" if k in ns_detalle_actual else "")} onchange="calcNS()"> {lbl}</label>' for k, lbl in NERDS_LABELS.items())
    ns_stonees_chk = ''.join(f'<label style="display:block;font-size:0.75rem;margin:1px 0"><input type="checkbox" name="ns_{k}" value="1"{(" checked" if k in ns_detalle_actual else "")} onchange="calcNS()"> {lbl}</label>' for k, lbl in STONEES_LABELS.items())
    _nc = '#2e7d32' if e.nerds_count == 0 else ('#f57f17' if e.nerds_count <= 2 else '#e65100')
    _sc = '#2e7d32' if e.stonees_count == 0 else ('#e65100' if e.stonees_count <= 2 else '#c62828')

    dim_s = sel('resvech_dimension', e.resvech_dimension, opts_dim)
    prof_s = sel('resvech_profundidad', e.resvech_profundidad, opts_prof)
    bord_s = sel('resvech_bordes', e.resvech_bordes, opts_bordes)
    tej_s = sel('resvech_tejido', e.resvech_tejido, opts_tejido)
    exud_s = sel('resvech_exudado', e.resvech_exudado, opts_exudado)

    html = '''{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Editar Evolucion</h1><div class="sub">'''+w.tipo+' - '+str(e.fecha)+'''</div></div>
<div class="card"><form method="POST" enctype="multipart/form-data"><div class="grid-2">
<div><label>Fecha</label><input type="date" name="fecha" value="'''+str(e.fecha)+'''"></div>
<div><label>Tamaño</label><input name="tamano" value="'''+str(e.tamano or '')+'''"></div>
<div><label>Exudado</label><select name="exudado"><option value="">-</option><option'''+(' selected' if e.exudado=='Leve' else '')+'''">Leve</option><option'''+(' selected' if e.exudado=='Moderado' else '')+'''">Moderado</option><option'''+(' selected' if e.exudado=='Abundante' else '')+'''">Abundante</option></select></div>
<div><label>Tipo de tejido prevalente</label><select name="color"><option value="">-</option><option value="Tejido granulacion"'''+(' selected' if e.color=='Tejido granulacion' else '')+'''">Tejido granulacion</option><option value="Fibrina"'''+(' selected' if e.color=='Fibrina' else '')+'''">Fibrina</option><option value="Necrotico"'''+(' selected' if e.color=='Necrotico' else '')+'''">Necrotico</option><option value="Mixto"'''+(' selected' if e.color=='Mixto' else '')+'''">Mixto</option></select></div>
</div>
<div><label>Descripción de la herida</label><textarea name="descripcion" rows="3" placeholder="Aspecto, tejido, exudado, bordes...">'''+str(e.descripcion or '')+'''</textarea></div>
<div><label>Manejo realizado</label><textarea name="manejo" rows="3" placeholder="Solucion, limpieza, desbridamiento, apelina, vendaje...">'''+str(e.manejo or '')+'''</textarea></div>
<div><label>Plan</label><textarea name="plan" rows="2" placeholder="Proxima curacion, cambio de terapia, referir...">'''+str(e.plan or '')+'''</textarea></div>

<h3 style="margin-top:1rem;color:#D6007A">📊 RESVECH 2.0 <small>(Restrepo-Medrano et al., 2011)</small></h3>
<div class="grid-2">
<div><label>1. Dimensiones <small>(0-6)</small></label><select name="resvech_dimension" onchange="actualizarLabel(this,'resvech_dimension_label')">'''+dim_s+'''</select><input type="hidden" name="resvech_dimension_label" id="resvech_dimension_label" value="'''+str(e.resvech_dimension_label or '')+'''"></div>
<div><label>2. Profundidad <small>(0-4)</small></label><select name="resvech_profundidad" onchange="actualizarLabel(this,'resvech_profundidad_label')">'''+prof_s+'''</select><input type="hidden" name="resvech_profundidad_label" id="resvech_profundidad_label" value="'''+str(e.resvech_profundidad_label or '')+'''"></div>
<div><label>3. Bordes <small>(0-4)</small></label><select name="resvech_bordes" onchange="actualizarLabel(this,'resvech_bordes_label')">'''+bord_s+'''</select><input type="hidden" name="resvech_bordes_label" id="resvech_bordes_label" value="'''+str(e.resvech_bordes_label or '')+'''"></div>
<div><label>4. Tejido <small>(0-4)</small></label><select name="resvech_tejido" onchange="actualizarLabel(this,'resvech_tejido_label')">'''+tej_s+'''</select><input type="hidden" name="resvech_tejido_label" id="resvech_tejido_label" value="'''+str(e.resvech_tejido_label or '')+'''"></div>
<div><label>5. Exudado <small>(Seco=3,Humedo=0,Mojado=1,Sat=2,Fuga=3)</small></label><select name="resvech_exudado" onchange="actualizarLabel(this,'resvech_exudado_label')">'''+exud_s+'''</select><input type="hidden" name="resvech_exudado_label" id="resvech_exudado_label" value="'''+str(e.resvech_exudado_label or '')+'''"></div>
<div><label>6. Infección</label><div style="font-size:0.7rem;color:#888">Marcar presentes</div><div style="border:1px solid #ddd;border-radius:6px;padding:6px;max-height:280px;overflow-y:auto">'''+inf_chk+'''</div>
<input type="hidden" name="resvech_infeccion" id="resvech_infeccion" value="'''+str(e.resvech_infeccion or 0)+'''">
<input type="hidden" name="resvech_infeccion_detalle" id="resvech_infeccion_detalle" value="'''+str(e.resvech_infeccion_detalle or '')+'''"></div>
</div>
<div style="margin-top:0.5rem;padding:8px;background:#f5f5f5;border-radius:6px;text-align:center">
  <strong>Puntaje RESVECH: <span id="resvech_preview_total" style="font-size:1.3rem;color:#D6007A">'''+str(e.resvech_total)+'''</span>/34</strong>
  — <span id="resvech_preview_nivel" style="color:'''+('#2e7d32' if e.resvech_total<=5 else '#f57f17' if e.resvech_total<=10 else '#e65100' if e.resvech_total<=15 else '#c62828')+'''">'''+str(e.resvech_nivel)+'''</span>
</div>
<h3 style="margin-top:1rem;color:#D6007A">🦠 NERDS / STONEES <small style="color:#888;font-weight:normal">(IWII — sospecha de infección)</small></h3>
<div class="grid-2">
<div><label>NERDS — Infección superficial / biofilm</label><div style="font-size:0.7rem;color:#888;margin-bottom:4px">Marcar signos presentes (max 5)</div><div style="border:1px solid #ddd;border-radius:6px;padding:6px">'''+ns_nerds_chk+'''</div></div>
<div><label>STONEES — Infección profunda</label><div style="font-size:0.7rem;color:#888;margin-bottom:4px">Marcar signos presentes (max 7)</div><div style="border:1px solid #ddd;border-radius:6px;padding:6px">'''+ns_stonees_chk+'''</div></div>
</div>
<input type="hidden" name="nerds_stonees_detalle" id="nerds_stonees_detalle" value="'''+str(e.nerds_stonees_detalle or '')+'''">
<div style="margin-top:0.5rem;padding:8px;background:#f5f5f5;border-radius:6px;text-align:center">
  <strong>NERDS: <span id="ns_preview_nerds" style="font-size:1.2rem;color:#e65100">'''+str(e.nerds_count)+'''</span>/5</strong>
  — <span id="ns_preview_nerds_nivel" style="color:'''+_nc+'''">'''+str(e.nerds_nivel)+'''</span>
  &nbsp;|&nbsp;
  <strong>STONEES: <span id="ns_preview_stonees" style="font-size:1.2rem;color:#c62828">'''+str(e.stonees_count)+'''</span>/7</strong>
  — <span id="ns_preview_stonees_nivel" style="color:'''+_sc+'''">'''+str(e.stonees_nivel)+'''</span>
</div>
<div><label>📷 Foto (dejar vacio para mantener actual)</label><input type="file" name="foto" accept="image/*"></div>
<div><label>Agregar mas fotos</label><input type="file" name="fotos" accept="image/*" multiple><br><small style="color:#888">Selecciona varias fotos para agregar</small></div>'''+(
    '<div style="margin-top:0.3rem"><strong>Fotos actuales:</strong><div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:4px">'+
    ''.join(f'<a href="/{ef.path.replace(str(BASE_DIR),"").lstrip("/")}" target="_blank"><img src="/{ef.path.replace(str(BASE_DIR),"").lstrip("/")}" style="width:64px;height:64px;object-fit:cover;border-radius:4px;border:1px solid #ccc" alt="Foto"></a>' for ef in (getattr(e,"fotos",[]) or []))
    +'</div></div>' if (getattr(e,"fotos",[]) or []) else ''
)+'''
<div class="flex" style="margin-top:1rem"><button class="btn btn-primary">Guardar Cambios</button><a href="/herida/'''+str(wound_id)+'''" class="btn btn-outline">Cancelar</a></div>
</form></div>

<div class="card"><h3>📈 Tendencia RESVECH</h3>'''
    evoluciones_resvech = WoundEvolution.query.filter_by(wound_id=wound_id).filter(WoundEvolution.resvech_dimension.isnot(None)).order_by(WoundEvolution.fecha).all()
    if len(evoluciones_resvech) > 1:
        pts = []
        for i, ev in enumerate(evoluciones_resvech):
            x = 30 + (i * (340 / (len(evoluciones_resvech)-1 or 1)))
            y = 85 - (ev.resvech_total * (70 / 34))
            pts.append(f'{x},{y}')
        html += f'''<div style="height:120px;position:relative">
<svg viewBox="0 0 400 100" style="width:100%;max-width:400px;height:100px">
<polyline fill="none" stroke="#D6007A" stroke-width="2" points="{" ".join(pts)}"/>
</svg>
<div style="display:flex;justify-content:space-between;font-size:0.6rem;color:#888">
{''.join(f'<span>{ev.fecha.strftime("%d/%m")}</span>' for ev in evoluciones_resvech)}
</div></div>'''
    else:
        html += '<p class="empty">Se necesitan al menos 2 evaluaciones con RESVECH para mostrar la tendencia.</p>'
    html += '</div>'
    html += '''<script>
function actualizarLabel(select, hiddenId) {
    var opt = select.options[select.selectedIndex];
    document.getElementById(hiddenId).value = opt.getAttribute("data-label") || opt.text;
    calcResvech();
}
function calcResvech() {
    var dim = parseInt(document.querySelector("[name=resvech_dimension]").value) || 0;
    var prof = parseInt(document.querySelector("[name=resvech_profundidad]").value) || 0;
    var bord = parseInt(document.querySelector("[name=resvech_bordes]").value) || 0;
    var tej = parseInt(document.querySelector("[name=resvech_tejido]").value) || 0;
    var exud = parseInt(document.querySelector("[name=resvech_exudado]").value) || 0;
    var inf = 0;
    var detalle = [];
    document.querySelectorAll("[name^=resvech_inf_]:checked").forEach(function(cb) {
        inf++;
        detalle.push(cb.name.replace("resvech_inf_",""));
    });
    document.getElementById("resvech_infeccion").value = inf;
    document.getElementById("resvech_infeccion_detalle").value = detalle.join(",");
    var total = dim + prof + bord + tej + exud + inf;
    document.getElementById("resvech_preview_total").textContent = total;
    var nivel = "", color = "";
    if (total <= 5) { nivel = "Cerca de la cicatrizacion"; color = "#2e7d32"; }
    else if (total <= 10) { nivel = "Retraso en la cicatrizacion"; color = "#f57f17"; }
    else if (total <= 15) { nivel = "Deterioro significativo"; color = "#e65100"; }
    else { nivel = "Herida critica"; color = "#c62828"; }
    document.getElementById("resvech_preview_nivel").textContent = nivel;
    document.getElementById("resvech_preview_nivel").style.color = color;
}
function calcNS() {
    var n = 0, s = 0, detalle = [];
    document.querySelectorAll("[name^=ns_]:checked").forEach(function(cb) {
        detalle.push(cb.name.replace("ns_",""));
        if (cb.name.indexOf("nerds_") > 0) n++; else s++;
    });
    document.getElementById("nerds_stonees_detalle").value = detalle.join(",");
    document.getElementById("ns_preview_nerds").textContent = n;
    document.getElementById("ns_preview_stonees").textContent = s;
    var nn = "", nc = "", sn = "", sc = "";
    if (n === 0) { nn = "Sin signos de infección superficial"; nc = "#2e7d32"; }
    else if (n <= 2) { nn = "Riesgo bajo — vigilar"; nc = "#f57f17"; }
    else { nn = "Infección superficial probable (biofilm)"; nc = "#e65100"; }
    if (s === 0) { sn = "Sin signos de infección profunda"; sc = "#2e7d32"; }
    else if (s <= 2) { sn = "Sospecha de infección profunda"; sc = "#e65100"; }
    else { sn = "Infección profunda probable"; sc = "#c62828"; }
    document.getElementById("ns_preview_nerds_nivel").textContent = nn;
    document.getElementById("ns_preview_nerds_nivel").style.color = nc;
    document.getElementById("ns_preview_stonees_nivel").textContent = sn;
    document.getElementById("ns_preview_stonees_nivel").style.color = sc;
}
calcResvech();
calcNS();
</script>'''
    return render(html)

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
        rows += '<a href="/paciente/' + str(p.id) + '/pdf" class="btn btn-pdf btn-sm">PDF</a>'
        rows += '<a href="#" onclick="if(confirm(\'¿Eliminar a ' + str(p.nombre) + ' ' + str(p.apellidos or '') + '? Esta acción no se puede deshacer.\'))window.location.href=\'/paciente/' + str(p.id) + '/eliminar\'" class="btn btn-danger btn-sm" style="background:#c62828;color:white;text-decoration:none;padding:0.15rem 0.4rem;border-radius:3px;font-size:0.7rem">Eliminar</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty"><a href="/nuevo-paciente">Crear primer paciente</a></td></tr>'
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Pacientes</h1><div class="flex">'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nuevo Paciente</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Nombre *</label><input name="nombre" required></div>'
    html += '<div><label>Apellidos</label><input name="apellidos"></div>'
    html += '<div><label>Fecha Nac</label><input type="date" name="fecha_nacimiento"></div>'
    html += '<div><label>Sexo</label><select name="sexo"><option value="">-</option><option>Masculino</option><option>Femenino</option></select></div>'
    html += '<div><label>Teléfono</label><input name="telefono"></div>'
    html += '<div><label>Email</label><input type="email" name="email"></div></div>'
    html += '<div><label>Direccion</label><textarea name="direccion" style="min-height:50px"></textarea></div>'
    html += '<div><label>Diagnósticos</label><textarea name="diagnosticos"></textarea></div>'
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
            # Foto de referencia thumbnail (primera foto si existe)
            foto_ref_thumb = ''
            if w.fotos_referencia:
                rf = w.fotos_referencia[0]
                if rf.path and os.path.exists(rf.path):
                    foto_rel = rf.path.replace(str(BASE_DIR), '').lstrip('/')
                    foto_ref_thumb = f'<a href="/{foto_rel}" target="_blank"><img src="/{foto_rel}" style="width:40px;height:40px;object-fit:cover;border-radius:4px;border:1px solid #ccc;vertical-align:middle;margin-right:0.3rem" title="Foto de referencia"></a>'
            wh += '<div style="border:1px solid #eee;border-radius:8px;padding:0.8rem;margin-bottom:0.5rem">'
            wh += foto_ref_thumb + '<strong>' + str(w.tipo) + '</strong> - ' + str(w.localizacion)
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
    
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><div><h1>' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</h1>'
    html += '<div class="sub">' + str(p.edad) + ' anios - ' + str(p.sexo or '-') + ' - ' + str(p.telefono or '-') + '</div></div>'
    has_hc = ClinicalHistory.query.filter_by(patient_id=p.id).first()
    hc_btn = '/ver" class="btn btn-warning">📋 Ver HC' if has_hc else '" class="btn" style="background:#1a237e;color:white">📋 Historia Clínica'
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
    html += '<a href="/paciente/' + str(p.id) + '/nota-evolucion" class="btn btn-sm" style="background:#1976d2;color:white">Evolución</a>'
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
    html += '<a href="/paciente/' + str(p.id) + '/nota-enfermeria" class="btn btn-sm" style="background:#2e7d32;color:white">Enfermería</a>'
    html += '<a href="/paciente/' + str(p.id) + '/lab-pdf" class="btn btn-sm" style="background:#6a1b9a;color:white">📄 Lab PDF</a>'
    html += '<a href="/paciente/' + str(p.id) + '/imagenes" class="btn btn-sm" style="background:#37474f;color:white">📷 Imagen</a>'
    html += '<a href="/paciente/' + str(p.id) + '/tarjeta-emergencia" class="btn btn-sm" style="background:#D6007A;color:white">🆘 Tarjeta Emergencia</a>'
    html += '<a href="/paciente/' + str(p.id) + '/reporte-diario" class="btn btn-sm" style="background:#0d3b66;color:white">📋 Reporte Diario</a></div></div>'
    html += '<div class="grid-2"><div class="card"><h2>Información</h2>'
    html += '<p><strong>Dx:</strong> ' + str(p.diagnosticos or '-') + '</p>'
    html += '<p><strong>Antecedentes:</strong> ' + str(p.antecedentes or '-') + '</p>'
    html += '<p><strong>Alergias:</strong> ' + str(p.alergias or '-') + '</p></div>'
    html += '<div class="card"><h2>Heridas activas</h2>' + wh + '</div></div>'
    html += '<div class="card"><h2>Medicamentos</h2><table><thead><tr><th>Medicamento</th><th>Dosis</th><th>Frecuencia</th><th>Via</th></tr></thead><tbody>' + mr + '</tbody></table></div>'
    # ── Pendientes ──
    pr = Pendiente.query.filter_by(patient_id=p.id).order_by(Pendiente.created_at.desc()).all()
    pend_html = ''
    for pe in pr:
        est_cls = 'pend-pend' if pe.estatus == 'Pendiente' else ('pend-ok' if pe.estatus == 'Completado' else 'pend-cancel')
        prioridad_tag = ''
        if pe.prioridad == 'Alta': prioridad_tag = ' <span style="background:#d32f2f;color:white;padding:0.1rem 0.4rem;border-radius:4px;font-size:0.65rem">ALTA</span>'
        lim = f" <span style='color:#888;font-size:0.75rem'>{pe.fecha_limite.strftime('%d/%m/%Y')}</span>" if pe.fecha_limite else ''
        pend_html += '<tr>'
        pend_html += f'<td><span class="{est_cls}">●</span> {pe.tipo}{prioridad_tag}</td>'
        pend_html += f'<td>{pe.descripcion[:60]}{lim}</td>'
        pend_html += f'<td>{pe.estatus}</td>'
        pend_html += '<td class="actions">'
        if pe.estatus == 'Pendiente':
            pend_html += f'<a href="/pendiente/{pe.id}/completar" class="btn btn-sm" style="background:#2e7d32;color:white">✓</a> '
        pend_html += f'<a href="/pendiente/{pe.id}/eliminar" onclick="return confirm(\'¿Eliminar?\')" style="color:#c62828">🗑️</a></td></tr>'
    if not pend_html:
        pend_html = '<tr><td colspan="4" class="empty">Sin pendientes</td></tr>'
    html += '<div class="card"><h2>⏳ Pendientes</h2>'
    html += '<form method="POST" action="/pendiente/agregar/' + str(p.id) + '" style="display:flex;gap:0.5rem;margin-bottom:1rem;flex-wrap:wrap">'
    html += '<input type="text" name="descripcion" placeholder="Ej: Glucosa en ayuno, Resonancia..." required style="flex:2;min-width:200px">'
    html += '<select name="tipo" style="flex:1;min-width:100px"><option>Estudio</option><option>Medicamento</option><option>Seguimiento</option><option>Cita</option><option>Otro</option></select>'
    html += '<select name="prioridad" style="flex:0;min-width:80px"><option value="Normal">Normal</option><option value="Alta">Alta</option><option value="Baja">Baja</option></select>'
    html += '<input type="date" name="fecha_limite" style="flex:1;min-width:120px">'
    html += '<button class="btn btn-sm" style="background:#D6007A;color:white">Agregar</button>'
    html += '</form>'
    html += '<table><thead><tr><th>Tipo</th><th>Descripción</th><th>Estatus</th><th></th></tr></thead><tbody>' + pend_html + '</tbody></table></div>'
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
        enfermeria_html = '<tr><td colspan="3" class="empty">Sin notas de enfermería</td></tr>'
    html += '<div class="card"><h2>Notas Clinicas</h2><table><thead><tr><th>Fecha</th><th>Tipo</th><th>Subjetivo</th><th>CIE-10</th><th></th></tr></thead><tbody>' + nr + '</tbody></table></div>'
    html += nom_sections
    html += '<div class="card"><h2>Consentimientos Informados</h2><table><thead><tr><th>Procedimiento</th><th>Fecha Firma</th><th>Estado</th><th></th></tr></thead><tbody>'+consents_html+'</tbody></table></div>'
    html += '<div class="card"><h2>Notas de Enfermería</h2><table><thead><tr><th>Fecha</th><th>Enfermero</th><th>Observaciones</th></tr></thead><tbody>'+enfermeria_html+'</tbody></table></div>'
    return render(html)

@app.route("/citas")
@login_required
def citas():
    now = datetime.now()
    year = request.args.get('year', now.year, type=int)
    month = request.args.get('month', now.month, type=int)
    try: month_start = datetime(year, month, 1)
    except: month_start = datetime(now.year, now.month, 1)
    if month == 12: month_end = datetime(year+1, 1, 1)
    else: month_end = datetime(year, month+1, 1)
    citas_mes = Appointment.query.filter(Appointment.fecha >= month_start, Appointment.fecha < month_end).order_by(Appointment.fecha).all()
    prox = Appointment.query.filter(Appointment.fecha >= now, Appointment.completed == False).order_by(Appointment.fecha).limit(10).all()
    prox_rows = ''
    for c in prox:
        pago_badge = '<span style="color:#2e7d32;font-weight:bold">Pagado</span>' if getattr(c, 'pagada', False) else '<a href="/cita/'+str(c.id)+'/marcar-pagada" class="btn btn-sm" style="background:#f57f17;color:white;font-size:0.6rem">Pendiente</a>'
        prox_rows += '<tr><td>'+c.fecha.strftime('%d/%m %H:%M')+'</td><td>'+str(c.patient.nombre)+' '+str(c.patient.apellidos or '')+'</td>'
        prox_rows += '<td>'+str(c.tipo or '-')+'</td><td>'+pago_badge+'</td>'
        prox_rows += '<td>'+('$'+str(c.monto) if getattr(c, 'monto', None) else '-')+'</td>'
        prox_rows += '<td class="actions"><a href="/cita/'+str(c.id)+'/completar" class="btn btn-success btn-sm">OK</a> <a href="/cita/'+str(c.id)+'/eliminar" onclick="return confirm(\'Eliminar cita?\')" class="btn btn-sm" style="background:#c62828;color:white;font-size:0.6rem">X</a></td></tr>'
    if not prox_rows: prox_rows = '<tr><td colspan="7" class="empty">Sin citas pendientes</td></tr>'
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Calendario</h1><div class="sub">'+str(len(citas_mes))+' citas este mes</div><div class="flex">'
    html += '<a href="/nueva-cita" class="btn btn-primary">+ Nueva Cita</a></div></div>'
    html += '<div class="card"><h2>Próximas Citas</h2><table><thead><tr><th>Fecha</th><th>Paciente</th><th>Tipo</th><th>Pago</th><th>Monto</th><th></th></tr></thead><tbody>'+prox_rows+'</tbody></table></div>'
    return render(html)

@app.route("/citas/hoy")
@login_required
def citas_hoy():
    hoy_dt = datetime.now().replace(hour=0, minute=0, second=0)
    manana = hoy_dt + timedelta(days=1)
    citas_hoy = Appointment.query.filter(Appointment.fecha >= hoy_dt, Appointment.fecha < manana).order_by(Appointment.fecha).all()
    rows = ''
    for c in citas_hoy:
        pago_badge = ' Pagado' if getattr(c, 'pagada', False) else ''
        rows += '<tr><td>' + c.fecha.strftime('%H:%M') + '</td><td><a href="/paciente/' + str(c.patient.id) + '">' + c.patient.nombre + ' ' + str(c.patient.apellidos or '') + '</a></td>'
        rows += '<td>' + str(c.tipo or '-') + '</td><td>' + str(c.lugar or '-') + '</td>'
        rows += '<td>' + ('Pendiente' if not c.completed else 'Hecho') + pago_badge + '</td>'
        rows += '<td><a href="/cita/' + str(c.id) + '/completar" class="btn btn-success btn-sm">OK</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty">Sin citas para hoy</td></tr>'
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Citas de Hoy</h1><div class="sub">' + str(len(citas_hoy)) + ' citas</div>'
    html += '<a href="/citas" class="btn btn-outline">← Calendario</a></div>'
    html += '<div class="card"><table><thead><tr><th>Hora</th><th>Paciente</th><th>Tipo</th><th>Lugar</th><th>Estado</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render(html)

@app.route("/citas/recordatorios")
@login_required
def citas_recordatorios():
    ahora = datetime.now()
    en_un_dia = ahora + timedelta(hours=24)
    prox = Appointment.query.filter(Appointment.fecha >= ahora, Appointment.fecha <= en_un_dia, Appointment.completed == False, Appointment.notificado == False).order_by(Appointment.fecha).all()
    rows = ''
    for c in prox:
        tel = str(c.patient.telefono or 'Sin telefono')
        time_to = c.fecha - ahora
        hours_left = int(time_to.total_seconds() / 3600)
        rows += '<tr><td>' + c.fecha.strftime('%d/%m %H:%M') + '</td><td><a href="/paciente/' + str(c.patient.id) + '">' + c.patient.nombre + ' ' + str(c.patient.apellidos or '') + '</a></td>'
        rows += '<td>' + str(c.tipo or '-') + '</td><td>' + tel + '</td><td><strong>' + str(hours_left) + 'h</strong></td>'
        rows += '<td><a href="/cita/' + str(c.id) + '/notificar" class="btn btn-sm btn-warning">Notificar</a></td></tr>'
    if not rows:
        rows = '<tr><td colspan="6" class="empty">Sin citas para recordatorio</td></tr>'
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Recordatorios</h1><div class="sub">Proximas 24 horas</div><a href="/citas" class="btn btn-outline">← Calendario</a></div>'
    html += '<div class="card"><table><thead><tr><th>Cita</th><th>Paciente</th><th>Tipo</th><th>Teléfono</th><th>Falta</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render(html)

@app.route("/nueva-cita", methods=["GET", "POST"])
@login_required
def nueva_cita():
    from models import Patient
    opts = ''.join('<option value="'+str(p.id)+'">'+str(p.nombre)+' '+str(p.apellidos or '')+'</option>' for p in Patient.query.order_by(Patient.nombre).all())
    if request.method == "POST":
        c = Appointment(patient_id=request.form['patient_id'],
            fecha=datetime.strptime(request.form['fecha']+' '+request.form['hora'], '%Y-%m-%d %H:%M'),
            tipo=request.form.get('tipo'), lugar=request.form.get('lugar'),
            notas=request.form.get('notas'), doctor=current_user.nombre,
            monto=request.form.get('monto', type=float))
        db.session.add(c)
        db.session.commit()
        flash('Cita creada', 'success')
        return redirect('/citas')
    tom = (date.today()+timedelta(days=7)).isoformat()
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nueva Cita</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>'+opts+'</select></div>'
    html += '<div><label>Tipo</label><select name="tipo"><option>Consulta</option><option>Curacion</option><option>Seguimiento</option><option>Procedimiento</option></select></div>'
    html += '<div><label>Fecha</label><input type="date" name="fecha" value="'+str(date.today())+'"></div>'
    html += '<div><label>Hora</label><input type="time" name="hora" value="10:00"></div>'
    html += '<div><label>Monto $</label><input type="number" name="monto" step="0.01" placeholder="0.00"></div>'
    html += '<div><label>Lugar</label><input name="lugar"></div></div>'
    html += '<div><label>Notas</label><textarea name="notas"></textarea></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/citas" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/cita/<int:id>/completar")
@login_required
def completar_cita(id):
    c = Appointment.query.get_or_404(id)
    c.completed = True
    db.session.commit()
    flash('Cita completada', 'success')
    return redirect('/citas')

@app.route("/cita/<int:id>/marcar-pagada")
@login_required
def marcar_pagada(id):
    c = Appointment.query.get_or_404(id)
    c.pagada = True
    db.session.commit()
    flash('Cita marcada como pagada', 'success')
    return redirect('/citas')

@app.route("/cita/<int:id>/notificar")
@login_required
def notificar_cita(id):
    c = Appointment.query.get_or_404(id)
    c.notificado = True
    db.session.commit()
    flash('Paciente notificado', 'success')
    return redirect('/citas/recordatorios')

@app.route("/cita/<int:id>/eliminar")
@login_required
def eliminar_cita(id):
    c = Appointment.query.get_or_404(id)
    p = c.patient
    db.session.delete(c)
    db.session.commit()
    flash(f'Cita de {p.nombre} {p.apellidos or ""} eliminada', 'success')
    return redirect('/citas')

# ── Recetas ────────────────────────────────────────────────────────────────


# ── Pendientes ─────────────────────────────────────────────────────────────────
@app.route("/pendiente/agregar/<int:patient_id>", methods=["POST"])
@login_required
def agregar_pendiente(patient_id):
    p = Patient.query.get_or_404(patient_id)
    pe = Pendiente(
        patient_id=patient_id,
        descripcion=request.form.get("descripcion", "").strip(),
        tipo=request.form.get("tipo", "Otro"),
        prioridad=request.form.get("prioridad", "Normal"),
        fecha_limite=datetime.strptime(request.form["fecha_limite"], "%Y-%m-%d").date() if request.form.get("fecha_limite") else None,
        created_by=current_user.id
    )
    db.session.add(pe)
    db.session.commit()
    flash("Pendiente agregado", "success")
    return redirect(url_for("ver_paciente", id=patient_id))

@app.route("/pendiente/<int:id>/completar")
@login_required
def completar_pendiente(id):
    pe = Pendiente.query.get_or_404(id)
    pe.estatus = "Completado"
    pe.fecha_completado = datetime.utcnow()
    db.session.commit()
    flash("Pendiente completado", "success")
    return redirect(url_for("ver_paciente", id=pe.patient_id))

@app.route("/pendiente/<int:id>/eliminar")
@login_required
def eliminar_pendiente(id):
    pe = Pendiente.query.get_or_404(id)
    pid = pe.patient_id
    db.session.delete(pe)
    db.session.commit()
    flash("Pendiente eliminado", "success")
    return redirect(url_for("ver_paciente", id=pid))


@app.route("/paciente/<int:id>/eliminar")
@login_required
def eliminar_paciente(id):
    from models import ClinicalNote, Wound, WoundEvolution, Prescription, PrescriptionItem, Appointment, Medication
    p = Patient.query.get_or_404(id)
    nombre = str(p.nombre) + ' ' + str(p.apellidos or '')
    # Eliminar registros relacionados
    for n in p.clinical_notes:
        db.session.delete(n)
    for w in p.wounds:
        for ev in w.evolutions:
            db.session.delete(ev)
        db.session.delete(w)
    for m in p.medications:
        db.session.delete(m)
    for r in p.prescriptions:
        for i in r.items:
            db.session.delete(i)
        db.session.delete(r)
    for c in p.appointments:
        db.session.delete(c)
    for c in p.consents:
        db.session.delete(c)
    for n in p.nursing_notes:
        db.session.delete(n)
    db.session.delete(p)
    db.session.commit()
    flash('Paciente ' + nombre + ' eliminado', 'success')
    return redirect('/pacientes')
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Recetas Digitales</h1><div class="sub">Con QR de validacion</div><a href="/nueva-receta" class="btn btn-primary">+ Nueva</a></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nueva Receta Electrónica</h1><div class="sub">Con QR de validacion</div></div><div class="card"><form method="POST"><div class="grid-2">'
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
    html += '<div class="card" style="background:#fff8e1;margin:1rem 0;padding:1rem;border:1px solid #ffe082"><h2>📋 Medidas No Farmacológicas</h2>'
    html += '<p style="font-size:0.8rem;color:#666">Recomendaciónes para el paciente (dieta, ejercicio, cuidados, etc.)</p>'
    html += '<div style="margin-bottom:0.5rem"><button type="button" class="btn btn-sm" style="background:#1565c0;color:white" onclick="sugerirRecomendaciones()">💡 Sugerir recomendaciones</button>'
    html += ' <span id="sugiriendo" style="font-size:0.8rem;color:#888;display:none">Generando...</span></div>'
    html += '<textarea name="recomendaciones_no_farmacologicas" id="recomendaciones" rows="4" style="width:100%" placeholder="Ej: Dieta baja en sodio, actividad física 30 min/día, control de glucosa capilar..."></textarea></div>'
    html += '<script>function sugerirRecomendaciones(){var p=document.querySelector("[name=patient_id]").value;if(!p){alert("Selecciona un paciente primero");return}document.getElementById("sugiriendo").style.display="inline";fetch("/sugerir-recomendaciones/"+p).then(r=>r.json()).then(d=>{if(d.recomendaciones){document.getElementById("recomendaciones").value=d.recomendaciones}}).finally(()=>{document.getElementById("sugiriendo").style.display="none"})}</script>'
    html += '<div class="flex"><button class="btn btn-primary">💊 Generar Receta con QR</button><a href="/recetas" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html)

@app.route("/sugerir-recomendaciones/<int:patient_id>")
@login_required
def sugerir_recomendaciones(patient_id):
    from models import Patient
    p = Patient.query.get_or_404(patient_id)
    dx = (p.diagnosticos or '').lower()

    # Mapa de recomendaciones por diagnóstico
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

@app.route("/receta/<int:id>/pdf")
@login_required
def receta_pdf(id):
    r = Prescription.query.get_or_404(id); p = r.patient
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
    logo_path = Path(__file__).parent / 'static' / 'img' / 'logo.png'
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
        """Una media receta en horizontal (apaisado, 8.5x5.2in)"""
        tel_med = str(r.doctor_rel.telefono or '')
        dir_med = str(r.doctor_rel.direccion_consultorio or '')
        email_med = str(r.doctor_rel.email or '')

        h = '<div style="width:100%;height:5.1in;overflow:hidden;position:relative;font-family:Helvetica,Arial,sans-serif;border-bottom:1px dashed #bbb;padding:0.16in 0.22in 1.1in 0.22in;box-sizing:border-box">'
        h += '<div style="position:absolute;top:0.04in;left:0.22in;font-size:6pt;color:#999;letter-spacing:1px">' + rotulo + '</div>'
        if logo_b64:
            h += '<div style="position:absolute;top:0.04in;right:0.22in"><img src="data:image/png;base64,' + logo_b64 + '" style="height:0.85in"></div>'

        # Titulo centrado
        h += '<div style="text-align:center;margin-bottom:0.06in">'
        h += '<div style="font-size:11pt;font-weight:bold;color:#1a1a2e;letter-spacing:2px">RECETA MÉDICA</div>'
        h += '<div style="font-size:6pt;color:#888">Electrónica — NOM-004-SSA3-2012</div></div>'

        h += '<table style="width:100%;font-size:7pt;border-collapse:collapse;margin-bottom:0.06in">'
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
        if items:
            h += '<table style="width:100%;border-collapse:collapse;font-size:7pt;margin-bottom:0.06in">'
            h += '<thead><tr style="background:#1a1a2e;color:white">'
            h += '<th style="padding:0.05in 0.08in;text-align:left;font-size:6.5pt">Medicamento</th>'
            h += '<th style="padding:0.05in 0.08in;text-align:center;font-size:6.5pt;width:10%">Dosis</th>'
            h += '<th style="padding:0.05in 0.08in;text-align:center;font-size:6.5pt;width:10%">Frec.</th>'
            h += '<th style="padding:0.05in 0.08in;text-align:center;font-size:6.5pt;width:8%">Vía</th>'
            h += '<th style="padding:0.05in 0.08in;text-align:center;font-size:6.5pt;width:10%">Dur.</th>'
            h += '<th style="padding:0.05in 0.08in;text-align:left;font-size:6.5pt">Indicaciones</th>'
            h += '</tr></thead><tbody>' + items + '</tbody></table>'
        if r.notas:
            h += '<div style="font-size:6.5pt;padding:0.04in 0.08in;background:#f5f5f5;border-radius:3px;margin-bottom:0.04in"><strong>Notas:</strong> ' + str(r.notas) + '</div>'
        if r.recomendaciones_no_farmacologicas:
            h += '<div style="font-size:6.5pt;padding:0.04in 0.08in;background:#e8f5e9;border-radius:3px;margin-bottom:0.04in;border:1px solid #a5d6a7">'
            h += '<div style="font-weight:bold;color:#2e7d32;margin-bottom:0.02in">Medidas No Farmacológicas</div>'
            h += r.recomendaciones_no_farmacologicas.replace('\n', '<br>')
            h += '</div>'

        # Footer fijo al fondo: firma + QR + contacto
        tel_med = str(r.doctor_rel.telefono or '')
        dir_med = str(r.doctor_rel.direccion_consultorio or '')
        email_med = str(r.doctor_rel.email or '')
        h += '<div style="position:absolute;bottom:0;left:0.22in;right:0.22in;font-family:Helvetica,Arial,sans-serif">'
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
    doc += '@page{size:letter;margin:0.12in}'
    doc += 'body{margin:0;padding:0;font-family:Helvetica,Arial,sans-serif}'
    doc += '.guia{text-align:center;font-size:5pt;color:#aaa;padding:0.02in 0;letter-spacing:3px}'
    doc += '</style></head><body>'
    doc += _half('ORIGINAL')
    doc += '<div class="guia">- - - - - - - - - - - - - - - - - - CORTE AQUÍ - - - - - - - - - - - - - - - - - -</div>'
    doc += _half('COPIA')
    doc += '</body></html>'

    fn = 'receta_'+str(r.folio).replace('/','-')+'.pdf'
    pdf_path = PDF_DIR / fn
    from weasyprint import HTML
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
    html += '<div class="footer">Validado por Integral Health</div></div></body></html>'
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


# ── Formatoteca ─────────────────────────────────────────────────────────
import uuid as _uuid

@app.route("/formatos", methods=["GET", "POST"])
@login_required
def formatos():
    FORMATOS_DIR = Path(__file__).parent / 'static' / 'formatos'
    FORMATOS_DIR.mkdir(parents=True, exist_ok=True)

    if request.method == "POST":
        file = request.files.get('pdf_file')
        nombre = request.form.get('nombre', '').strip()
        descripcion = request.form.get('descripcion', '').strip()
        if not file or not file.filename.lower().endswith('.pdf'):
            flash('Selecciona un archivo PDF valido', 'error')
            return redirect(request.path)
        if not nombre:
            nombre = file.filename.rsplit('.', 1)[0]
        safe_name = str(_uuid.uuid4())[:8] + '_' + file.filename
        file.save(str(FORMATOS_DIR / safe_name))
        from datetime import datetime as _dt
        meta_path = FORMATOS_DIR / 'formatos.json'
        meta = {}
        if meta_path.exists():
            import json as _json
            meta = _json.loads(meta_path.read_text())
        meta[safe_name] = {'nombre': nombre, 'descripcion': descripcion, 'subido': _dt.now().isoformat()}
        import json as _json2
        meta_path.write_text(_json2.dumps(meta, indent=2, ensure_ascii=False))
        flash('Formato agregado: ' + nombre, 'success')
        return redirect(url_for('formatos'))

    meta_path = FORMATOS_DIR / 'formatos.json'
    meta = {}
    if meta_path.exists():
        import json as _json3
        meta = _json3.loads(meta_path.read_text())
    rows = ''
    for fn, info in sorted(meta.items(), key=lambda x: x[1].get('subido', ''), reverse=True):
        rows += '<tr>'
        rows += '<td>' + info['nombre'] + '</td>'
        rows += '<td style="font-size:0.8rem;color:#666">' + (info.get('descripcion', '')[:60]) + '</td>'
        rows += '<td>' + (info.get('subido', '')[:10]) + '</td>'
        rows += '<td class="flex" style="gap:0.3rem">'
        rows += '<a href="/formato/' + fn + '/descargar" class="btn btn-sm btn-primary">Descargar</a>'
        rows += '<form method="POST" action="/formato/' + fn + '/eliminar" style="display:inline" onsubmit="return confirm(\'Eliminar este formato?\')">'
        rows += '<button class="btn btn-sm" style="background:#e53935;color:white">Eliminar</button></form>'
        rows += '</td></tr>'
    if not rows:
        rows = '<tr><td colspan="4" class="empty">Sin formatos todavia. Sube tu primer PDF.</td></tr>'

    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Formatoteca</h1><div class="sub">Formatos y formularios para pacientes</div></div>'
    html += '<div class="card"><form method="POST" enctype="multipart/form-data" class="flex" style="gap:0.5rem;flex-wrap:wrap;align-items:end">'
    html += '<div><label>Nombre</label><input name="nombre" placeholder="Ej: Control de Glucosa"></div>'
    html += '<div><label>PDF</label><input type="file" name="pdf_file" accept=".pdf" required></div>'
    html += '<div><label>Descripción</label><input name="descripcion" placeholder="Para que sirve"></div>'
    html += '<button class="btn btn-primary">Subir</button></form></div>'
    html += '<div class="card"><table><thead><tr><th>Nombre</th><th>Descripción</th><th>Subido</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render(html, 'Formatoteca')


@app.route("/formato/<fname>/descargar")
@login_required
def descargar_formato(fname):
    from flask import send_from_directory
    FORMATOS_DIR = Path(__file__).parent / 'static' / 'formatos'
    return send_from_directory(str(FORMATOS_DIR), fname, as_attachment=True)


@app.route("/formato/<fname>/eliminar", methods=["POST"])
@login_required
def eliminar_formato(fname):
    FORMATOS_DIR = Path(__file__).parent / 'static' / 'formatos'
    filepath = FORMATOS_DIR / fname
    if filepath.exists():
        filepath.unlink()
    meta_path = FORMATOS_DIR / 'formatos.json'
    if meta_path.exists():
        import json as _json
        meta = _json.loads(meta_path.read_text())
        meta.pop(fname, None)
        meta_path.write_text(_json.dumps(meta, indent=2, ensure_ascii=False))
    flash('Formato eliminado', 'success')
    return redirect('/formatos')


# ── Mi Perfil ──────────────────────────────────────────────────────────
@app.route("/mi-perfil", methods=["GET", "POST"])
@login_required
def mi_perfil():
    logo_msg = ''
    if request.method == "POST":
        current_user.nombre = request.form.get('nombre', current_user.nombre)
        current_user.cedula = request.form.get('cedula', current_user.cedula)
        current_user.telefono = request.form.get('telefono', '')
        current_user.direccion_consultorio = request.form.get('direccion', '')
        current_user.email = request.form.get('email', current_user.email)

        # Handle logo upload — antes del commit+redirect
        logo_file = request.files.get('logo')
        if logo_file and logo_file.filename:
            import re
            if re.search(r'\.(png|jpg|jpeg)$', logo_file.filename, re.I):
                logo_path = Path(__file__).parent / 'static' / 'img' / 'logo.png'
                logo_path.parent.mkdir(parents=True, exist_ok=True)
                logo_file.save(str(logo_path))
                logo_msg = '<div class="alert success">Logo actualizado</div>'

        db.session.commit()
        flash('Perfil actualizado', 'success')
        return redirect('/mi-perfil')

    tel = current_user.telefono or ''
    dir_ = current_user.direccion_consultorio or ''
    logo_path = Path(__file__).parent / 'static' / 'img' / 'logo.png'
    if logo_path.exists():
        logo_msg = '<div style="color:#888;font-size:0.8rem;margin-bottom:0.5rem">✓ Logo cargado</div>'
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Mi Perfil</h1></div>'
    html += logo_msg
    html += '<div class="card"><form method="POST" enctype="multipart/form-data">'
    html += '<div class="grid-2">'
    html += '<div><label>Nombre</label><input name="nombre" value="' + str(current_user.nombre or '') + '"></div>'
    html += '<div><label>Cedula Profesional</label><input name="cedula" value="' + str(current_user.cedula or '') + '"></div>'
    html += '<div><label>Teléfono</label><input name="telefono" value="' + tel + '"></div>'
    html += '<div><label>Email</label><input name="email" value="' + str(current_user.email or '') + '"></div>'
    html += '<div style="grid-column:span 2"><label>Direccion del consultorio</label><textarea name="direccion" rows="2">' + dir_ + '</textarea></div>'
    html += '<div style="grid-column:span 2"><label>Logo (PNG/JPG)</label><input type="file" name="logo" accept="image/png,image/jpeg"></div>'
    html += '</div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar cambios</button>'
    html += '<a href="/" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render(html, 'Mi Perfil')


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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Laboratorio</h1><a href="/nuevo-lab" class="btn btn-primary">Nueva orden</a></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nueva Orden de Laboratorio</h1></div><div class="card"><form method="POST"><div class="grid-2">'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><div><h1>Laboratorio</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+' - '+str(o.fecha_orden)+'</div></div><a href="/lab/'+str(o.id)+'/resultados" class="btn btn-success">Resultados</a><a href="/paciente/'+str(p.id)+'" class="btn btn-outline">Paciente</a></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Capturar Resultados</h1></div><div class="card"><form method="POST">'+form_html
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Vacunas</h1><a href="/nueva-vacuna" class="btn btn-primary">Aplicar</a></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Aplicar Vacuna</h1></div><div class="card"><form method="POST"><div class="grid-2">'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Farmacia</h1><a href="/farmacia/nuevo" class="btn btn-primary">Nuevo producto</a></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nuevo Producto</h1></div><div class="card"><form method="POST"><div class="grid-2">'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Movimiento - '+p.nombre+'</h1><div class="sub">Stock: '+str(p.stock)+'</div></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Facturacion</h1><a href="/nueva-factura" class="btn btn-primary">Nueva factura</a></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nueva Factura</h1></div><div class="card"><form method="POST"><div class="grid-2">'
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

# ── Asistentes (gestión del médico) ───────────────────────────────────────
@app.route("/asistentes")
@login_required
def asistentes():
    # Admin ve todos; doctor ve los que él creó; asistente no tiene acceso
    if not (current_user.has_permission('all') or current_user.has_permission('staff.gestionar')):
        flash('Sin permiso para gestionar personal', 'error')
        return redirect(url_for('dashboard'))
    rol_asist = Role.query.filter_by(name='asistente').first()
    q = User.query
    if not current_user.has_permission('all'):
        q = q.filter_by(creado_por_id=current_user.id)
    personal = q.order_by(User.id).all()
    rows = ''
    for u in personal:
        badge = '<span class="badge badge-active">✓</span>' if u.is_active else '<span class="badge">Inactivo</span>'
        rol = u.role.name if u.role else '—'
        cedula = u.cedula or '—'
        if u.cedula_verificada:
            cedula += ' <span class="badge badge-active" title="Verificada SEP">✓SEP</span>'
        elif u.cedula:
            cedula += ' <span class="badge badge-pending">Pendiente</span>'
        rows += '<tr><td>'+str(u.username)+'</td><td>'+str(u.nombre or '')+'</td>'
        rows += '<td>'+cedula+'</td><td>'+rol+'</td><td>'+badge+'</td></tr>'
    html = '<div class="header-bar"><h1>Personal</h1>'
    if current_user.has_permission('all') or current_user.has_permission('staff.gestionar'):
        html += '<a href="/asistente/nuevo" class="btn btn-primary">+ Agregar asistente</a>'
    html += '</div>'
    if current_user.has_permission('all'):
        html += '<div class="card"><p style="font-size:0.82rem;color:#666">Viendo todos los usuarios (admin).</p></div>'
    html += '<div class="card"><table><thead><tr><th>Usuario</th><th>Nombre</th><th>Cédula</th><th>Rol</th><th>Estado</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html)

@app.route("/asistente/nuevo", methods=["GET","POST"])
@login_required
def asistente_nuevo():
    if not (current_user.has_permission('all') or current_user.has_permission('staff.gestionar')):
        flash('Sin permiso para gestionar personal', 'error')
        return redirect(url_for('dashboard'))
    if request.method == "POST":
        username = (request.form.get('username') or '').strip()
        nombre = (request.form.get('nombre') or '').strip()
        telefono = (request.form.get('telefono') or '').strip()
        email = (request.form.get('email') or '').strip()
        password = request.form.get('password') or ''
        password2 = request.form.get('password2') or ''
        rol_nombre = (request.form.get('rol') or 'asistente').strip()

        errores = []
        if not username or not nombre or not password:
            errores.append("Nombre, usuario y contraseña son obligatorios.")
        if len(password) < 6:
            errores.append("La contraseña debe tener al menos 6 caracteres.")
        if password != password2:
            errores.append("Las contraseñas no coinciden.")
        if User.query.filter_by(username=username).first():
            errores.append("Ese nombre de usuario ya existe.")
        if email and User.query.filter_by(email=email).first():
            errores.append("Ese correo ya existe.")

        # El doctor solo puede crear asistentes (no admins ni otros doctores)
        rol = Role.query.filter_by(name=rol_nombre).first()
        if not current_user.has_permission('all') and rol and rol.name not in ('asistente','enfermera'):
            errores.append("Como médico solo puedes crear asistentes o enfermeras.")

        if errores:
            msgs = ''.join(f'<div class="alert-error">{e}</div>' for e in errores)
            return render('<div class="header-bar"><h1>Agregar asistente</h1></div>'+msgs+_form_asistente(username, nombre, telefono, email, rol_nombre))

        u = User(username=username, nombre=nombre, telefono=telefono,
                 email=email or None, role_id=rol.id if rol else None)
        u.set_password(password)
        if hasattr(User, 'creado_por_id'):
            u.creado_por_id = current_user.id
        db.session.add(u)
        db.session.commit()
        flash('Asistente creado con éxito.', 'success')
        return redirect(url_for('asistentes'))
    return render('<div class="header-bar"><h1>Agregar asistente</h1></div>'+_form_asistente('','','','','asistente'))

def _form_asistente(username, nombre, telefono, email, rol):
    roles_opts = ''
    for r in Role.query.filter(Role.name.in_(['asistente','enfermera'])).all():
        sel = ' selected' if r.name == rol else ''
        roles_opts += '<option value="'+r.name+'"'+sel+'>'+r.name.capitalize()+'</option>'
    return ('<div class="card"><form method="POST"><div class="grid-2">'
        '<div><label>Nombre completo</label><input name="nombre" value="'+nombre+'" required placeholder="Nombre del asistente"></div>'
        '<div><label>Usuario</label><input name="username" value="'+username+'" required placeholder="ej: asistente.laura"></div>'
        '<div><label>Rol</label><select name="rol">'+roles_opts+'</select></div>'
        '<div><label>Teléfono</label><input name="telefono" value="'+telefono+'" placeholder="81 0000 0000"></div>'
        '<div><label>Correo (opcional)</label><input type="email" name="email" value="'+email+'" placeholder="correo@ejemplo.com"></div>'
        '<div><label>Contraseña</label><input type="password" name="password" required placeholder="Mínimo 6 caracteres"></div>'
        '<div><label>Confirmar contraseña</label><input type="password" name="password2" required></div>'
        '</div><div class="flex"><button class="btn btn-primary">Guardar</button>'
        '<a href="/asistentes" class="btn btn-outline">Cancelar</a></div></form></div>')

# ── Admin ──────────────────────────────────────────────────────────────────
@app.route("/admin/usuarios")
@login_required
@require_permission('all')
def admin_usuarios():
    users = User.query.all(); rows = ''
    for u in users:
        rows += '<tr><td>'+str(u.username)+'</td><td>'+str(u.nombre or '')+'</td><td>'+str(u.cedula or '')+'</td><td>'+(u.role.name if u.role else '')+'</td><td>'+('Activo' if u.is_active else 'Inactivo')+'</td></tr>'
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Usuarios</h1><a href="/admin/usuario/nuevo" class="btn btn-primary">Nuevo</a></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nuevo Usuario</h1></div><div class="card"><form method="POST"><div class="grid-2">'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>CIE-10</h1><form method="GET" class="flex"><input type="text" name="q" value="'+q+'" placeholder="Buscar..." style="width:250px"><button class="btn btn-sm">Buscar</button></form></div>'
    html += '<div class="card"><p>'+str(len(codes))+' codigos</p><table><thead><tr><th>Codigo</th><th>Descripción</th><th>Categoria</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html)

# ── Reportes ───────────────────────────────────────────────────────────────
@app.route("/reportes")
@login_required
def reportes():
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Reportes</h1></div><div class="grid-3">'
    html += '<div class="card"><h2>Listado pacientes</h2><a href="/reporte/pacientes" class="btn btn-primary">PDF</a></div>'
    html += '<div class="card"><h2>Heridas activas</h2><a href="/reporte/heridas" class="btn btn-primary">PDF</a></div>'
    html += '<div class="card"><h2>Citas próximas</h2><a href="/reporte/citas" class="btn btn-primary">PDF</a></div>'
    html += '<div class="card"><h2>Farmacia</h2><a href="/reporte/farmacia" class="btn btn-primary">PDF</a></div></div>'
    return render(html)

@app.route("/reporte/pacientes")
@login_required
def reporte_pacientes():
    from weasyprint import HTML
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
    from weasyprint import HTML
    wounds = Wound.query.filter_by(activa=True).all(); rows = ''
    for w in wounds: rows += '<tr><td>'+w.patient.nombre+' '+str(w.patient.apellidos or '')+'</td><td>'+str(w.tipo)+'</td><td>'+str(w.localizacion)+'</td><td>'+str(w.tamano or '')+'</td></tr>'
    doc = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>body{font-family:Helvetica,sans-serif;padding:1cm}h1{color:#1a1a2e}table{width:100%;border-collapse:collapse;font-size:9pt}th,td{border:1px solid #ccc;padding:0.2cm;text-align:left}th{background:#f0f0f0}</style></head><body>'
    doc += '<h1>Heridas Activas</h1><p>Total: '+str(len(wounds))+'</p><table><thead><tr><th>Paciente</th><th>Tipo</th><th>Localización</th><th>Tamaño</th></tr></thead><tbody>'+rows+'</tbody></table></body></html>'
    fn = 'heridas_'+datetime.now().strftime('%Y%m%d')+'.pdf'
    pdf_path = PDF_DIR / fn; HTML(string=doc).write_pdf(str(pdf_path))
    return send_file(str(pdf_path), as_attachment=True, download_name=fn)

@app.route("/reporte/citas")
@login_required
def reporte_citas():
    from weasyprint import HTML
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
    from weasyprint import HTML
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
    content = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>NOM-004-SSA3-2012</h1><div class="sub">Del expediente clínico — '+str(total_reqs)+' requisitos en total</div></div>'
    content += _norma_nav('resumen')
    content += cards
    return render(content, 'NOM-004 - Integral Health')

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
    
    content = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Sección '+ft.apendice+': '+ft.name+'</h1><div class="sub">'+str(ft.description)+'</div></div>'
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


def _photo_div(b64):
    '''Return a photo container div with embedded image.'''
    return '<div class="photos-container"><div class="photo-fill"><img src="' + b64 + '"></div></div>'

def _bullets_to_html(text, fallback=''):
    """Convierte texto con guiones a <ul><li> HTML."""
    if not text:
        return fallback
    import re
    if re.search(r'^\s*[\-•*]\s', text, re.MULTILINE):
        items = []
        for line in text.split('\n'):
            line = line.strip()
            if not line: continue
            if re.match(r'^[\-•*]\s', line):
                items.append('<li>' + line[1:].strip() + '</li>')
            else:
                items.append('<li>' + line + '</li>')
        return '<ul style="margin:0.3rem 0;padding-left:1.2rem">' + ''.join(items) + '</ul>'
    return text.replace('\n', '<br>')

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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota de Urgencias (NU) - NOM-004 8.1</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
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

def generar_sugerencias_instrucciones(p):
    """Genera sugerencias de indicaciones para el paciente según su patología y heridas."""
    sugerencias = []
    dx = (p.diagnosticos or '').lower()

    # Según diagnósticos
    if 'diabetes' in dx or 'dm2' in dx:
        sugerencias.append('• Control glucémico: mantener glucemia en ayuno < 130 mg/dL y HbA1c < 7%.')
        sugerencias.append('• Revisión diaria de pies (incluir talones y espacios interdigitales).')
        sugerencias.append('• Evitar caminar descalzo. Usar calcetín de algodón sin costuras y calzado cerrado.')
    if 'hipertension' in dx or 'hta' in dx:
        sugerencias.append('• Mantener presión arterial < 130/80 mmHg. Tomar medicamento antihipertensivo según indicación.')
    if 'insuficiencia venosa' in dx or 'varices' in dx or 'edema' in dx:
        sugerencias.append('• Elevar extremidades inferiores por arriba del nivel del corazón (20-30 min, 3-4 veces al día).')
        sugerencias.append('• Usar media de compresión/venta de compresión durante el día. Retirar al dormir.')
    if 'obesidad' in dx or 'sobrepeso' in dx or 'imc' in dx:
        sugerencias.append('• Plan de alimentación hipocalórica (déficit de 300-500 kcal/día). Aumentar ingesta de proteína magra.')
    if 'insuficiencia arterial' in dx or 'enfermedad arterial' in dx:
        sugerencias.append('• Evitar el tabaco y la exposición al frío extremo.')
        sugerencias.append('• Mantener extremidad en posición de declive para mejorar perfusión.')

    # Recomendaciones generales para heridas
    heridas_activas = [w for w in p.wounds if w.activa]
    if heridas_activas:
        if any('pie' in (w.localizacion or '').lower() for w in heridas_activas):
            sugerencias.append('• Descarga de presión en el pie afectado. Usar calzado postquirúrgico o bota de descarga.')
        if any('sacro' in (w.localizacion or '').lower() or 'gluteo' in (w.localizacion or '').lower() or 'isquion' in (w.localizacion or '').lower() for w in heridas_activas):
            sugerencias.append('• Cambios de posición cada 2 horas. Uso de colchón/superficie antiescaras.')
        if any('infecc' in (w.tipo or '').lower() for w in heridas_activas):
            sugerencias.append('• Antibioticoterapia según cultivo y antibiograma. Vigilar signos de infección sistémica.')

    # Generales siempre
    sugerencias.append('• Lavado de manos antes y después de cada curación.')
    sugerencias.append('• Mantener el apósito limpio, seco y bien fijado. No mojar durante el baño.')
    sugerencias.append('• Acudir a control en la fecha indicada. En caso de datos de alarma, contactar al médico de inmediato.')

    return '\n'.join(sugerencias)

@app.route("/paciente/<int:id>/reporte-diario", methods=["GET", "POST"])
@login_required
def reporte_diario(id):
    """Reporte consolidado del dia: todas las heridas, evoluciones, fotos y RESVECH."""
    p = Patient.query.get_or_404(id)
    hoy = request.args.get('fecha', date.today().isoformat())
    try: fecha = datetime.strptime(hoy, '%Y-%m-%d').date()
    except: fecha = date.today()
    lugar = request.args.get('lugar', 'consultorio')

    # Guardar instrucciones por POST
    if request.method == "POST":
        instrucciones = request.form.get('instrucciones', '')
        inst_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'instrucciones')
        os.makedirs(inst_dir, exist_ok=True)
        with open(os.path.join(inst_dir, f'{id}_{hoy}.txt'), 'w') as f:
            f.write(instrucciones)
        flash('Indicaciones guardadas', 'success')
        return redirect(f'/paciente/{id}/reporte-diario?fecha={hoy}&lugar={lugar}')

    # Cargar instrucciones guardadas
    instrucciones_previas = ''
    inst_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'instrucciones')
    inst_file = os.path.join(inst_dir, f'{id}_{hoy}.txt')
    if os.path.exists(inst_file):
        with open(inst_file, 'r') as f:
            instrucciones_previas = f.read()

    # Generar sugerencias según tipo de herida y patología
    sugerencias = generar_sugerencias_instrucciones(p)

    heridas = Wound.query.filter_by(patient_id=id, activa=True).all()
    if not heridas:
        heridas = Wound.query.filter_by(patient_id=id).all()

    # Cada herida tiene su propio RESVECH individual — no se suman entre heridas
    secciones = ''
    for w in heridas:
        evo = WoundEvolution.query.filter(
            WoundEvolution.wound_id == w.id,
            WoundEvolution.fecha == fecha
        ).order_by(WoundEvolution.id.desc()).first()

        # Si no hay evolución hoy, buscar la más reciente
        if not evo:
            evo = WoundEvolution.query.filter_by(wound_id=w.id).order_by(WoundEvolution.fecha.desc()).first()

        # Foto ANTES y DESPUES
        foto_html = ''
        if evo and evo.foto_path and os.path.exists(evo.foto_path):
            foto_rel = evo.foto_path.replace(str(BASE_DIR), '').lstrip('/')
            foto_html = f'<div style="text-align:center;margin:0.3rem 0"><a href="/{foto_rel}" target="_blank"><img src="/{foto_rel}" style="max-width:280px;max-height:160px;border-radius:6px;border:1px solid #ddd" alt="Antes"></a><div style="font-size:7pt;color:#888">ANTES</div></div>'
        if evo and evo.foto_despues_path and os.path.exists(evo.foto_despues_path):
            foto_rel2 = evo.foto_despues_path.replace(str(BASE_DIR), '').lstrip('/')
            foto_html += f'<div style="text-align:center;margin:0.3rem 0"><a href="/{foto_rel2}" target="_blank"><img src="/{foto_rel2}" style="max-width:280px;max-height:160px;border-radius:6px;border:1px solid #ddd" alt="Despues"></a><div style="font-size:7pt;color:#888">DESPUES</div></div>'
        # Fotos adicionales (EvolucionFoto)
        if evo:
            for ef in getattr(evo, 'fotos', []) or []:
                if ef.path and os.path.exists(ef.path):
                    foto_rel3 = ef.path.replace(str(BASE_DIR), '').lstrip('/')
                    foto_html += f'<div style="text-align:center;margin:0.3rem 0"><a href="/{foto_rel3}" target="_blank"><img src="/{foto_rel3}" style="max-width:280px;max-height:160px;border-radius:6px;border:1px solid #ddd" alt="Foto"></a></div>'

        # RESVECH individual por herida (no se suman entre heridas)
        r_badge = ''
        if evo and evo.resvech_dimension is not None:
            clr = '#2e7d32' if evo.resvech_total <= 5 else '#f57f17' if evo.resvech_total <= 10 else '#e65100' if evo.resvech_total <= 15 else '#c62828'
            r_badge = f'<span style="background:{clr};color:white;padding:0.15rem 0.4rem;border-radius:3px;font-size:0.7rem">R{evo.resvech_total}</span>'
            r_detail = f'''
            <div class="r-grid">
              <div><span class="label">Dimensiones:</span> {evo.resvech_dimension}/6 — {evo.resvech_dimension_label or ""}</div>
              <div><span class="label">Profundidad:</span> {evo.resvech_profundidad}/4 — {evo.resvech_profundidad_label or ""}</div>
              <div><span class="label">Bordes:</span> {evo.resvech_bordes}/4 — {evo.resvech_bordes_label or ""}</div>
              <div><span class="label">Tejido:</span> {evo.resvech_tejido}/4 — {evo.resvech_tejido_label or ""}</div>
              <div><span class="label">Exudado:</span> {evo.resvech_exudado}/3 — {evo.resvech_exudado_label or ""}</div>
              <div><span class="label">Infección:</span> {evo.resvech_infeccion}/14</div>
            </div>'''

        # NERDS/STONEES (IWII) por herida
        ns_html = ''
        if evo and evo.nerds_stonees_detalle:
            ncnt, scnt = evo.nerds_count, evo.stonees_count
            nclr = '#2e7d32' if ncnt == 0 else '#f57f17' if ncnt <= 2 else '#e65100'
            sclr = '#2e7d32' if scnt == 0 else '#e65100' if scnt <= 2 else '#c62828'
            signos_html = ''
            for k, lbl in list(NERDS_LABELS.items()) + list(STONEES_LABELS.items()):
                if k in _ns_signos(evo):
                    signos_html += f'<span style="display:inline-block;background:#f0f4ff;border:1px solid #c5d5f0;color:#0d3b66;border-radius:10px;padding:0 6px;font-size:7.5pt;margin:1px 2px 0 0">{lbl}</span>'
            sugs = ' · '.join(sugerencias_nerds_stonees(evo))
            ns_html = f'''
            <div style="margin:4px 0;padding:6px 8px;border:1px solid #ddd;border-radius:4px;background:#fafafa">
              <strong style="color:#1565c0;font-size:8.5pt">NERDS/STONEES (IWII):</strong>
              <span style="background:{nclr};color:white;padding:1px 6px;border-radius:3px;font-size:8pt">NERDS {ncnt}/5</span>
              <span style="background:{sclr};color:white;padding:1px 6px;border-radius:3px;font-size:8pt">STONEES {scnt}/7</span>
              <div style="font-size:8.5pt;margin-top:2px;color:#333">{evo.nerds_nivel} · {evo.stonees_nivel}</div>
              <div style="margin-top:2px">{signos_html}</div>
              <div style="font-size:8pt;color:#555;margin-top:2px"><strong>Sugerencias:</strong> {sugs}</div>
            </div>'''

        estado = '<span style="color:#2e7d32">Activa</span>' if w.activa else '<span style="color:#999">Inactiva</span>'
        fecha_evo = f' ({evo.fecha})' if evo else ''
        desc = _bullets_to_html(evo.descripcion, 'Sin registro de evolucion hoy') if evo else 'Sin evolucion'
        manejo_html = _bullets_to_html(evo.manejo, 'Sin registro') if evo else ''
        plan_html = _bullets_to_html(evo.plan, 'Sin registro') if evo else ''
        tamano = evo.tamano if evo else (w.tamano or '-')
        secciones += f'''
<div class="r-wound">
  <div class="r-wound-header">
    <h3>{w.tipo} — {w.localizacion}</h3>
    {r_badge}
  </div>'''
        secciones += f'''
  <div class="r-meta"><strong>Estado:</strong> {estado} — <strong>Tamaño:</strong> {tamano}</div>
  {r_detail if r_badge else '<p style="color:#888;font-size:9pt">Sin evaluación RESVECH</p>'}
  {ns_html}
  <div class="r-evo">{"<strong>Evolucion" + fecha_evo + ":</strong> " + desc if not 'ul' in desc else "<strong>Evolucion" + fecha_evo + ":</strong>" + desc}</div>
  <div class="r-evo" style="margin-top:2px"><strong>Manejo:</strong> {manejo_html}</div>
  <div class="r-evo"><strong>Plan:</strong> {plan_html}</div>
  {foto_html}
</div>'''

    # Navegacion de fechas
    ayer = (fecha - timedelta(days=1)).isoformat()
    manana = (fecha + timedelta(days=1)).isoformat()

    html = f'''{{% with messages = get_flashed_messages(with_categories=true) %}}{{% if messages %}}{{% for category, message in messages %}}<div class="alert-{{{{category}}}}">{{{{message}}}}</div>{{% endfor %}}{{% endif %}}{{% endwith %}}
<style>
*{{margin:0;padding:0}}
body{{font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;font-size:10pt;color:#222;background:#f5f5f5;line-height:1.4}}
.main{{max-width:780px;margin:0 auto;padding:15px}}
h1{{font-size:14pt;margin:0 0 4px;color:#0d3b66}}
h2{{font-size:12pt;margin:0 0 6px;color:#333;border-bottom:1.5px solid #D6007A;padding-bottom:3px}}
.r-info{{font-size:9pt;color:#555;margin-bottom:12px}}
.r-wound{{background:white;border:1px solid #ddd;border-radius:4px;padding:10px 14px;margin-bottom:10px}}
.r-wound h3{{font-size:10.5pt;margin:0;display:inline}}
.r-meta{{font-size:8.5pt;color:#666;margin:3px 0}}
.r-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:2px 10px;font-size:8.5pt;margin:4px 0;color:#444}}
.r-grid .lb{{color:#999}}
.r-evo{{font-size:9pt;margin:4px 0;color:#333;line-height:1.45}}
.r-evo ul{{margin:1px 0 1px 14px;padding:0}}
.r-evo li{{margin:0}}

.r-photo{{text-align:center;margin:4px 0}}
.r-photo img{{max-width:200px;max-height:140px;border:1px solid #ddd;border-radius:3px}}
.r-instruc-box{{background:#f8fbff;border:1px solid #d0e0f0;border-radius:4px;padding:10px 14px;margin-bottom:10px;font-size:9pt;color:#333;line-height:1.5}}
.r-firma{{text-align:center;border-top:1.5px solid #0d3b66;padding-top:10px;margin-top:14px;font-size:9pt;color:#0d3b66}}
.r-firma .dr{{font-weight:bold;font-size:10pt}}
@media print{{body{{background:white}}body,.r-wound,.r-instruc-box{{font-size:9pt}}.main{{padding:0;max-width:none}}.no-print,.alert,.sidebar,.user-info,.header-bar .flex{{display:none!important}}.r-wound{{break-inside:avoid;page-break-inside:avoid}}.r-wound:last-child{{margin-bottom:6px}}.r-instruc-box{{page-break-inside:avoid}}}}
</style>
<div class="main">
<div class="no-print" style="display:flex;gap:6px;padding:6px 0;flex-wrap:wrap">
  <a href="/paciente/{id}/reporte-diario?fecha={ayer}" class="btn btn-sm btn-outline">← Día anterior</a>
  <a href="/paciente/{id}/reporte-diario?fecha={manana}" class="btn btn-sm btn-outline">Día siguiente →</a>
  <a href="?fecha={hoy}&lugar=consultorio" class="btn btn-sm {"btn-primary" if lugar=="consultorio" else "btn-outline"}">🏥 Consultorio</a>
  <a href="?fecha={hoy}&lugar=domicilio" class="btn btn-sm {"btn-primary" if lugar=="domicilio" else "btn-outline"}">🏠 Domicilio</a>
  <a href="/paciente/{id}" class="btn btn-outline">← Paciente</a>
</div>
<h1>Reporte Diario de Curaciones</h1>
<div class="r-info"><strong>{p.nombre} {p.apellidos or ""}</strong> — Edad: {p.edad} — Sexo: {p.sexo or "-"} — Fecha: {fecha.strftime("%d/%m/%Y")} — Lugar: {lugar.capitalize()}</div>
{secciones}
<div class="r-instruc-box"><strong>Indicaciones para el paciente:</strong><br>{instrucciones_previas or sugerencias}</div>
<div class="r-firma">
  <div class="dr">{current_user.nombre}</div>
  <div style="font-size:8.5pt;color:#0d3b66;font-weight:500">Médico Cirujano y Partero</div>
  <div style="font-size:8pt;color:#555">Cuidado Avanzado de Heridas</div>
  <div>{current_user.telefono or "---"}{(" — Cédula Profesional " + current_user.cedula) if current_user.cedula else ""}</div>
</div>
<div class="no-print" style="display:flex;gap:8px;justify-content:center;margin-top:12px">
  <button onclick="window.print()" class="btn btn-primary">🖨️ Imprimir</button>
  <a href="/paciente/{id}/reporte-diario/pdf?fecha={hoy}&lugar={lugar}" class="btn btn-info" target="_blank">📄 Descargar PDF</a>
  <a href="/paciente/{id}/nota-evolucion" class="btn btn-info">📝 Nueva Nota de Evolución</a>
</div>
</div>'''
    return render(html, f'Reporte Diario - {p.nombre}')


@app.route("/paciente/<int:id>/reporte-diario/pdf")
@login_required
def reporte_diario_pdf(id):
    """Genera un PDF profesional del Reporte Diario de Curaciones."""
    import base64
    p = Patient.query.get_or_404(id)
    hoy = request.args.get('fecha', date.today().isoformat())
    try: fecha = datetime.strptime(hoy, '%Y-%m-%d').date()
    except: fecha = date.today()
    lugar = request.args.get('lugar', 'consultorio')

    inst_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'instrucciones')
    inst_path = os.path.join(inst_dir, f'{id}_{hoy}.txt')
    instrucciones = ''
    if os.path.exists(inst_path):
        with open(inst_path) as f:
            instrucciones = f.read()

    heridas = Wound.query.filter_by(patient_id=id, activa=True).all()
    if not heridas:
        heridas = Wound.query.filter_by(patient_id=id).all()

    paginas_html = ''
    for i, w in enumerate(heridas):
        evo = WoundEvolution.query.filter(
            WoundEvolution.wound_id == w.id,
            WoundEvolution.fecha == fecha
        ).order_by(WoundEvolution.id.desc()).first()
        if not evo:
            evo = WoundEvolution.query.filter_by(wound_id=w.id).order_by(WoundEvolution.fecha.desc()).first()

        img_b64 = ''
        # Buscar primera foto disponible: foto_path -> foto_despues -> EvolucionFoto
        fotos_candidatas = []
        if evo and evo.foto_path:
            fotos_candidatas.append(evo.foto_path)
        if evo and evo.foto_despues_path:
            fotos_candidatas.append(evo.foto_despues_path)
        if evo:
            for ef in getattr(evo, 'fotos', []) or []:
                if ef.path:
                    fotos_candidatas.append(ef.path)
        for fp in fotos_candidatas:
            if os.path.exists(fp):
                try:
                    with open(fp, 'rb') as imgf:
                        raw = imgf.read()
                        ext = os.path.splitext(fp)[1].lower()
                        mime = 'image/png' if ext == '.png' else 'image/jpeg'
                        img_b64 = f'data:{mime};base64,{base64.b64encode(raw).decode()}'
                        break
                except Exception:
                    continue
        resvech_html = ''
        if evo and evo.resvech_dimension is not None:
            total = evo.resvech_total or 0
            clr = '#2e7d32' if total <= 5 else '#f57f17' if total <= 10 else '#e65100' if total <= 15 else '#c62828'
            bar_pct = min(100, int(total / 35 * 100))
            resvech_html = f'''
            <div class="resvech-box">
                <div class="resvech-header">
                    <span class="resvech-title">RESVECH 2.0</span>
                    <span class="resvech-badge" style="background:{clr}">Puntaje: {total}/35</span>
                </div>
                <div class="resvech-bar"><div class="resvech-fill" style="width:{bar_pct}%;background:{clr}"></div></div>
                <div class="resvech-grid">
                    <div><span class="label">Dimension:</span> {evo.resvech_dimension}/6 — {evo.resvech_dimension_label or ""}</div>
                    <div><span class="label">Profundidad:</span> {evo.resvech_profundidad}/4 — {evo.resvech_profundidad_label or ""}</div>
                    <div><span class="label">Bordes:</span> {evo.resvech_bordes}/4 — {evo.resvech_bordes_label or ""}</div>
                    <div><span class="label">Tejido prevalente:</span> {evo.resvech_tejido}/4 — {evo.resvech_tejido_label or ""}</div>
                    <div><span class="label">Exudado:</span> {evo.resvech_exudado}/3 — {evo.resvech_exudado_label or ""}</div>
                    <div><span class="label">Infeccion:</span> {evo.resvech_infeccion}/14</div>
                </div>
            </div>'''

        # NERDS/STONEES (IWII) — caja en PDF
        ns_pdf_html = ''
        if evo and evo.nerds_stonees_detalle:
            ncnt, scnt = evo.nerds_count, evo.stonees_count
            nclr = '#2e7d32' if ncnt == 0 else '#f57f17' if ncnt <= 2 else '#e65100'
            sclr = '#2e7d32' if scnt == 0 else '#e65100' if scnt <= 2 else '#c62828'
            signos_pdf = ''
            for k, lbl in list(NERDS_LABELS.items()) + list(STONEES_LABELS.items()):
                if k in _ns_signos(evo):
                    signos_pdf += f'<span class="ns-signos">{lbl}</span>'
            sugs_pdf = ' · '.join(sugerencias_nerds_stonees(evo))
            ns_pdf_html = f'''
            <div class="ns-box">
                <strong style="color:#1565c0">NERDS/STONEES (IWII):</strong>
                <span class="ns-badge" style="background:{nclr}">NERDS {ncnt}/5</span>
                <span class="ns-badge" style="background:{sclr}">STONEES {scnt}/7</span>
                <div style="margin-top:3px">{evo.nerds_nivel} · {evo.stonees_nivel}</div>
                <div style="margin-top:2px">{signos_pdf}</div>
                <div style="color:#555;margin-top:3px"><strong>Sugerencias:</strong> {sugs_pdf}</div>
            </div>'''

        desc_html = _bullets_to_html(evo.descripcion, 'Sin registro de evolucion') if evo else 'Sin evolucion'
        manejo_pdf = _bullets_to_html(evo.manejo, 'Sin registro') if evo else ''
        plan_pdf = _bullets_to_html(evo.plan, 'Sin registro') if evo else ''

        tamano = evo.tamano if evo else (w.tamano or '-')

        paginas_html += f'''
        <div class="page page-wound">
            <div class="magenta-bar"></div>
            <div class="header-content">
                <div class="header-left">
                    <div class="patient-name">{p.nombre} {p.apellidos or ""}</div>
                    <div class="patient-meta">Edad: {p.edad} — Sexo: {p.sexo or "-"} — Fecha: {fecha.strftime("%d/%m/%Y")} — Lugar: {lugar.capitalize()}</div>
                </div>
                <div class="header-right"><div class="report-title">Reporte Diario de Curaciones</div></div>
            </div>
            <div class="page-body">
                <div class="wound-section">
                    <div class="wound-title"><span class="wound-icon">●</span> {w.tipo} — {w.localizacion} <span class="wound-status {"active" if w.activa else "inactive"}">{"Activa" if w.activa else "Inactiva"}</span></div>
                    <div class="wound-meta"><strong>Tamaño:</strong> {tamano}</div>'''
        paginas_html += f'''
                    {resvech_html}
                    {ns_pdf_html}
                    <div class="evo-section">
                        <div class="evo-label">Evolucion{" (" + str(evo.fecha) + ")" if evo else ""}:</div>
                        <div class="evo-text">{desc_html}</div>
                    </div>
                    <div class="evo-section" style="margin-top:2px">
                        <div class="evo-label">Manejo:</div>
                        <div class="evo-text">{manejo_pdf}</div>
                    </div>
                    <div class="evo-section">
                        <div class="evo-label">Plan:</div>
                        <div class="evo-text">{plan_pdf}</div>
                    </div>
                </div>
                {("<div style='text-align:center;font-size:7.5pt;color:#D6007A;padding:2px 0;font-weight:bold'>Antes de la curación</div><div class='photos-container'><div class='photo-section' style='background-image:url(" + img_b64 + ")'></div></div>") if img_b64 else ""}
            </div>
        </div>'''
        # Paginas extra: una foto por pagina (foto_despues + EvolucionFoto)
        fotos_extra = []
        if evo and evo.foto_despues_path and os.path.exists(evo.foto_despues_path):
            fotos_extra.append(evo.foto_despues_path)
        if evo:
            for ef in getattr(evo, 'fotos', []) or []:
                if ef.path and os.path.exists(ef.path):
                    fotos_extra.append(ef.path)
        for fp in fotos_extra:
            try:
                with open(fp, 'rb') as imgf:
                    raw = imgf.read()
                    ext = os.path.splitext(fp)[1].lower()
                    mime = 'image/png' if ext == '.png' else 'image/jpeg'
                    fe_b64 = f'data:{mime};base64,{base64.b64encode(raw).decode()}'
                    # Determinar etiqueta segun el path
                    lbl = 'Foto adicional'
                    if evo and fp == evo.foto_path:
                        lbl = 'Antes de la curación'
                    elif evo and fp == evo.foto_despues_path:
                        lbl = 'Después de la curación'
                    elif os.path.basename(fp).startswith('a'):
                        lbl = 'Antes de la curación'
                    elif os.path.basename(fp).startswith('d'):
                        lbl = 'Después de la curación'
                    paginas_html += f'''
        <div class="page page-wound">
            <div class="magenta-bar"></div>
            <div style="text-align:center;font-size:8pt;color:#D6007A;padding:4px 0;font-weight:bold">{lbl}</div>
            <div class="page-body">
                <div class='photo-section' style='background-image:url({fe_b64})'></div>
            </div>
        </div>'''
            except Exception:
                pass

    paginas_html += f'''
    <div class="page last-page">
        <div class="magenta-bar"></div>
        <div class="header-content">
            <div class="header-left"><div class="patient-name">{p.nombre} {p.apellidos or ""}</div><div class="patient-meta">Fecha: {fecha.strftime("%d/%m/%Y")}</div></div>
            <div class="header-right"><div class="report-title">Indicaciones y Firma</div></div>
        </div>
        <div class="instrucciones-box">
            <div class="instrucciones-title">Indicaciones para el paciente</div>
            <div class="instrucciones-text">{instrucciones.replace(chr(10), "<br>") if instrucciones else "Sin indicaciones registradas."}</div>
        </div>
        <div class="firma-section">
            <div class="firma-line"></div>
            <div class="firma-name">{current_user.nombre}</div>
            <div class="firma-title">Médico Cirujano y Partero</div>
            <div class="firma-specialty">Cuidado Avanzado de Heridas</div>
            <div class="firma-contact">{current_user.telefono or "---"}{" — Cédula Profesional " + current_user.cedula if current_user.cedula else ""}</div>
        </div>
    </div>'''

    html_pdf = f'''<!DOCTYPE html>
<html lang="es">
<head><meta charset="UTF-8">
<style>
    @page {{ size: letter; margin: 0.6in 0.5in 0.8in; @bottom-center {{ content: counter(page); font: 8pt Helvetica; color: #999; }} }}
    * {{ margin:0; padding:0; box-sizing:border-box; }}
    body {{ font-family:Helvetica,Arial,sans-serif; color:#222; background:white; }}
    .page {{ page-break-after:always; }}
    .page-wound {{ display:flex; flex-direction:column; height:9.6in; }}
    .page-body {{ flex:1; display:flex; flex-direction:column; }}
    .photos-container {{ flex:1; display:flex; flex-direction:column; min-height:0; }}
    .photo-section {{ flex:1; background-size:contain; background-repeat:no-repeat; background-position:center; }}
    .magenta-bar {{ background:#D6007A; height:3px; margin-bottom:8px; }}
    .header-content {{ display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:14px; }}
    .patient-name {{ font-size:13pt; font-weight:bold; color:#0d3b66; }}
    .patient-meta {{ font-size:8pt; color:#666; margin-top:2px; }}
    .report-title {{ font-size:9pt; font-weight:600; color:#D6007A; }}
    .wound-title {{ font-size:11pt; font-weight:bold; color:#0d3b66; margin-bottom:4px; border-bottom:1.5px solid #D6007A; padding-bottom:3px; }}
    .wound-icon {{ color:#D6007A; }}
    .wound-status {{ font-size:7pt; padding:1px 6px; border-radius:3px; margin-left:6px; }}
    .wound-status.active {{ background:#e8f5e9; color:#2e7d32; }}
    .wound-status.inactive {{ background:#f5f5f5; color:#999; }}
    .wound-meta {{ font-size:8.5pt; color:#555; margin-bottom:8px; }}
    .resvech-box {{ background:#f8faff; border:1px solid #d0e0f0; border-radius:4px; padding:8px 12px; margin-bottom:10px; }}
    .ns-box {{ background:#fafafa; border:1px solid #ddd; border-radius:4px; padding:6px 10px; margin-bottom:8px; font-size:8pt; }}
    .ns-badge {{ color:white; padding:1px 6px; border-radius:3px; font-size:7.5pt; font-weight:bold; }}
    .ns-signos {{ display:inline-block; background:#f0f4ff; border:1px solid #c5d5f0; color:#0d3b66; border-radius:8px; padding:0 6px; font-size:7.5pt; margin:1px 2px 0 0; }}
    .resvech-header {{ display:flex; justify-content:space-between; align-items:center; margin-bottom:4px; }}
    .resvech-title {{ font-size:8.5pt; font-weight:bold; color:#0d3b66; }}
    .resvech-badge {{ font-size:7.5pt; font-weight:bold; color:white; padding:1px 6px; border-radius:3px; }}
    .resvech-bar {{ height:5px; background:#e0e0e0; border-radius:2px; margin-bottom:6px; overflow:hidden; }}
    .resvech-fill {{ height:100%; border-radius:2px; }}
    .resvech-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:1px 14px; font-size:8pt; color:#444; }}
    .resvech-grid .label {{ color:#999; }}
    .evo-label {{ font-size:8.5pt; font-weight:600; color:#0d3b66; margin-bottom:2px; }}
    .evo-text {{ font-size:8.5pt; color:#333; line-height:1.5; }}
    .evo-text ul {{ margin:1px 0 1px 16px; padding:0; }}
    .evo-text li {{ margin:0; }}
    .photo-section {{ flex:1; margin:2px 0; background-size:contain; background-repeat:no-repeat; background-position:center; border:1px solid #ddd; border-radius:4px; }}
    .photos-container {{ flex:1; display:flex; flex-direction:column; gap:2px; min-height:0; }}
    .instrucciones-box {{ background:#f8fbff; border:1px solid #d0e0f0; border-radius:4px; padding:12px 14px; margin:18px 0; }}
    .instrucciones-title {{ font-size:9.5pt; font-weight:bold; color:#0d3b66; margin-bottom:4px; }}
    .instrucciones-text {{ font-size:8.5pt; color:#333; line-height:1.6; }}
    .firma-section {{ text-align:center; margin-top:32px; }}
    .firma-line {{ border-top:1.5px solid #0d3b66; width:3in; margin:0 auto 6px; }}
    .firma-name {{ font-size:10pt; font-weight:bold; color:#0d3b66; }}
    .firma-title {{ font-size:8.5pt; color:#0d3b66; font-weight:500; margin-top:1px; }}
    .firma-contact {{ font-size:8pt; color:#555; margin-top:2px; }}
    .firma-specialty {{ font-size:7.5pt; color:#D6007A; }}
</style></head>
<body>
{paginas_html}
</body>
</html>'''

    try:
        from weasyprint import HTML
        pdf_bytes = HTML(string=html_pdf).write_pdf()
        from flask import Response as FlaskResponse
        return FlaskResponse(pdf_bytes, mimetype='application/pdf',
                            headers={'Content-Disposition': f'inline; filename=reporte_diario_{p.id}_{hoy}.pdf'})
    except Exception as e:
        flash('Error generando PDF: ' + str(e), 'error')
        return redirect(f'/paciente/{id}/reporte-diario?fecha={hoy}&lugar={lugar}')


def _form_cura_heridas_app(p):
    """Formulario de curacion de heridas para app.py (inline, sin depender del blueprint)."""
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
        flash('Nota de Curacion de Heridas guardada', 'success')
        return redirect('/paciente/' + str(id))

    active_wounds = Wound.query.filter_by(patient_id=id, activa=True).all()
    if not active_wounds:
        active_wounds = Wound.query.filter_by(patient_id=id).all()
    if not active_wounds:
        flash('Este paciente no tiene heridas. Registre una primero.', 'warning')
        return redirect('/paciente/' + str(id))

    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}'
    html += '<div class="header-bar"><h1>Nota de Heridas - Curacion</h1><div class="sub">' + p.nombre + ' ' + str(p.apellidos or '') + '</div></div>'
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
    html += '<div><label>CIE-10</label><select name="cie10_codes" multiple size="3">' + _cie_opts() + '</select></div>'
    html += '<div class="grid-2" style="margin-top:1rem"><div><label>Medico</label><input name="doctor" value="' + current_user.nombre + '"></div>'
    html += '<div><label>Lugar</label><input name="lugar" placeholder="Servicio / Area"></div></div>'
    html += '<div class="flex" style="margin-top:1rem"><button class="btn btn-primary">Guardar</button>'
    html += '<a href="/paciente/' + str(id) + '" class="btn btn-outline">Cancelar</a></div></div></form>'
    return render(html, 'Nota de Curacion de Heridas')

@app.route("/paciente/<int:id>/nota-evolucion", methods=["GET","POST"])
@login_required
def nota_evolucion(id):
    p = Patient.query.get_or_404(id)
    # Si es tipo=heridas, usar formulario de curacion de heridas
    tipo = request.args.get('tipo') or request.form.get('tipo_nota')
    if tipo == 'heridas':
        return _form_cura_heridas_app(p)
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota de Evolución (NE) - NOM-004 8.2</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Evolución</label><textarea name="evolucion" rows="5" required></textarea></div>'
    html += '<div><label>Exploracion Fisica</label><textarea name="exploracion" rows="5" required></textarea></div></div>'
    html += '<div class="grid-2"><div><label>Evaluación / Diagnostico</label><textarea name="assessment" rows="3"></textarea></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota de Referencia/Traslado (NT) - NOM-004 8.3</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota de Interconsulta - NOM-004 8.4</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota Pre-Operatoria (NPE-O) - NOM-004 8.5</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota Pre-Anestesica (NPE-A) - NOM-004 8.6</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota Post-Operatoria (NPO-Q) - NOM-004 8.7</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota Post-Anestesica (NPO-A) - NOM-004 8.8</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota de Egreso - NOM-004 8.9</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><div class="grid-2"><div><label>Fecha de Ingreso</label><input type="date" name="fecha_ingreso"></div>'
    html += '<div><label>Fecha de Egreso</label><input type="date" name="fecha_egreso" value="'+date.today().isoformat()+'"></div></div>'
    html += '<div class="grid-2"><div><label>Diagnostico de Ingreso</label><textarea name="dx_ingreso" rows="3"></textarea></div>'
    html += '<div><label>Diagnostico de Egreso</label><textarea name="dx_egreso" rows="3" required></textarea></div></div>'
    html += '<label>Resumen de Egreso</label><textarea name="resumen_egreso" rows="4" required></textarea>'
    html += '<div class="grid-2"><div><label>Recomendaciónes</label><textarea name="recomendaciones" rows="3"></textarea></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Carta de Consentimiento Informado - NOM-004 Sec.9</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<form method="POST"><label>Tipo de Procedimiento</label><select name="tipo_procedimiento" required>'+tipo_opts+'</select>'
    html += '<label>Descripción del Procedimiento</label><textarea name="descripcion" rows="3" required></textarea>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Consentimientos: '+p.nombre+' '+str(p.apellidos or '')+'</h1></div>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nota de Enfermeria - NOM-004 6.7</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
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
        if n.recomendaciones: details += '<p><strong>Recomendaciónes:</strong> '+n.recomendaciones+'</p>'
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>'+ntype+'</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div><a href="/paciente/'+str(p.id)+'" class="btn btn-outline">← Paciente</a></div>'
    html += details
    return render(html, ntype)

@app.route("/consentimiento/<int:cid>")
@login_required
def ver_consentimiento_detalle(cid):
    c = InformedConsent.query.get_or_404(cid)
    p = c.patient
    status = 'Firmado' if c.firmado else ('Revocado' if c.revocado else 'Pendiente')
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Consentimiento Informado</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div></div>'
    html += '<div class="card"><h2>'+str(c.tipo_procedimiento)+'</h2>'
    html += '<p><strong>Estado:</strong> '+status+'</p>'
    html += '<p><strong>Descripción:</strong> '+str(c.descripcion or '-')+'</p>'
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
        flash("Historia clínica guardada","success")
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
{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Historia Clínica</h1><div class="sub">'''+p.nombre+" "+str(p.apellidos or "")+'''</div><a href="/paciente/'''+str(pid)+'''" class="btn btn-outline">← Paciente</a></div>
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
<div><label>Cáncer</label>'''+inp("ahf_cancer")+'''</div></div>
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
<label>Diagnósticos</label>'''+ta("diagnosticos",3)+'''
<label>CIE-10</label><select name="cie10_codes" multiple size="3">'''+cie+'''</select>
<label>Plan de tratamiento</label>'''+ta("plan_tratamiento",3)+'''
<div class="grid-2"><div><label>Pronostico</label>'''+sel_opts("pronostico",{"bueno":"Bueno","reservado":"Reservado","grave":"Grave","fatal":"Fatal"})+'''</div>
<div><label>Lugar</label>'''+inp("lugar")+'''</div></div>
<div class="grid-2"><div><label>Medico</label><input name="medico" value="'''+(v("medico") or current_user.nombre)+'''"></div>
<div><label>Cedula</label><input name="cedula" value="'''+v("cedula")+'''"></div></div></div>
<div class="flex"><button class="btn btn-primary">Guardar Historia Clínica</button>
<a href="/paciente/'''+str(pid)+'''" class="btn btn-outline">Cancelar</a></div></form>
<script>document.getElementById("ef_peso")?.addEventListener("input",calcIMC);document.getElementById("ef_talla")?.addEventListener("input",calcIMC);function calcIMC(){var p=parseFloat(document.getElementById("ef_peso").value||0),t=parseFloat(document.getElementById("ef_talla").value||0)/100;if(p&&t)document.getElementById("ef_imc").value=(p/(t*t)).toFixed(1)}</script>'''
    return render(html, "Historia Clínica")

@app.route("/hc/<int:pid>/ver", endpoint="hc_view")
@login_required
def hc_view_fn(pid):
    p = Patient.query.get_or_404(pid)
    h = ClinicalHistory.query.filter_by(patient_id=pid).order_by(ClinicalHistory.created_at.desc()).first()
    if not h: return redirect("/hc/"+str(pid))
    def s(v,l=None):
        vv = str(v or "").strip()
        return (("<p><strong>"+l+":</strong> "+vv+"</p>") if l else "<p>"+vv+"</p>") if vv else ""
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Historia Clínica</h1><div class="sub">'+p.nombre+" "+str(p.apellidos or "")+'</div>'
    html += '<a href="/hc/'+str(pid)+'" class="btn btn-warning">Editar</a>'
    html += '<a href="/paciente/'+str(pid)+'" class="btn btn-outline">← Paciente</a></div>'
    html += '<div class="card"><h2>1. Padecimiento Actual</h2>'+s(h.padecimiento_actual)+s(h.tiempo_evolucion,"Evolucion")+s(h.forma_inicio,"Inicio")+s(h.sintomas_principales,"Sintomas")+'</div>'
    html += '<div class="card"><h2>2. Antecedentes Heredofamiliares</h2>'+s(h.ahf_diabetes,"Diabetes")+s(h.ahf_hipertension,"HTA")+s(h.ahf_cardiopatias,"Cardiopatias")+s(h.ahf_cancer,"Cáncer")+s(h.ahf_otros,"Otros")+'</div>'
    html += '<div class="card"><h2>3. APP</h2>'+s(h.app_diabetes,"Diabetes")+s(h.app_hipertension,"HTA")+s(h.app_cardiopatias,"Cardiopatias")+s(h.app_quirurgicos,"Cirugias")+s(h.app_alergias,"Alergias")+s(h.app_transfusiones,"Transfusiones")+s(h.app_traumatismos,"Traumatismos")+s(h.app_otros,"Otros")+'</div>'
    return render(html)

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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>🏥 Bariatria Clínica</h1><div class="sub">Seguimiento GLP-1 - '+str(total)+' pacientes</div><a href="/bariatria/nuevo" class="btn btn-primary">+ Nuevo</a></div>'
    html += '<div class="card"><table><thead><tr><th>Paciente</th><th>Medicamento</th><th>Dosis</th><th>Peso inicial</th><th>Perdida</th><th>Última medición</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    return render(html, 'Bariatria')

@app.route("/bariatria/nuevo", methods=["GET","POST"])
@login_required
def bariatria_nuevo():
    opts = ''.join('<option value="'+str(p.id)+'">'+str(p.nombre)+' '+str(p.apellidos or '')+'</option>' for p in Patient.query.order_by(Patient.nombre).all())
    if request.method == "POST":
        bp = BariatricPatient(patient_id=request.form['patient_id'],
            peso_inicial=min(max(float(request.form.get('peso_inicial',0) or 0), 20), 500),
            peso_objetivo=min(max(float(request.form.get('peso_objetivo',0) or 0), 20), 500),
            talla=min(max(float(request.form.get('talla',0) or 0), 0.5), 2.5),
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
    html = '''{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nuevo Paciente Bariatria</h1></div>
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
        metas += '<div class="stat-card"><div class="num" style="color:'+color+'">'+perdida_total+'</div><div class="label">Pérdida total</div></div>'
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
            soporte += '<p style="color:#2e7d32"><strong>✅ Respuesta adecuada:</strong> Pérdida del '+str(perdida_pct)+'% en '+str(semanas)+' mediciones. '
            if ult.tolerancia == 'buena':
                soporte += 'Considera mantener la dosis o incrementar segun esquema.</p>'
            else:
                soporte += 'Mantener dosis actual y reevaluar en proxima medicion.</p>'
        elif perdida_pct >= 3:
            soporte += '<p style="color:#e65100"><strong>⚠️ Respuesta moderada:</strong> Pérdida del '+str(perdida_pct)+'%. '
            if ult.tolerancia == 'buena':
                soporte += 'Puedes considerar incrementar la dosis al siguiente nivel.</p>'
            else:
                soporte += 'Evalua tolerancia antes de incrementar. Considerar mantener.</p>'
        else:
            soporte += '<p style="color:#c62828"><strong>🔴 Respuesta insuficiente:</strong> Pérdida del '+str(perdida_pct)+'% solamente. '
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
    
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>🏥 '+p.nombre+' '+str(p.apellidos or '')+'</h1><div class="sub">GLP-1: '+str(bp.medicamento or '-')+' - Dosis: '+str(bp.dosis_actual or '-')+'</div>'
    html += '<a href="/bariatria/'+str(bpid)+'/medir" class="btn btn-success">+ Medir</a>'
    html += '<a href="/bariatria/'+str(bpid)+'/editar" class="btn btn-outline">Editar</a>'
    html += '<a href="/bariatria/'+str(bpid)+'/evaluacion" class="btn btn-outline">Evaluación Inicial</a>'
    html += '<a href="/bariatria/'+str(bpid)+'/reporte" class="btn btn-pdf">📊 Reporte BIA</a>'
    html += '<a href="/bariatria/'+str(bpid)+'/laboratorios" class="btn btn-sm" style="background:#1565c0;color:white">🔬 Labs Bariatria</a>'
    html += '<a href="/bariatria/'+str(bpid)+'/reporte-labs" class="btn btn-sm btn-outline">📈 Gráficas Labs</a>'
    html += '<a href="/bariatria" class="btn btn-outline">←</a></div>'
    html += metas
    html += '<div class="card"><h2>Información</h2>'+info+'</div>'
    html += soporte
    html += soporte
    html += '<div class="card"><h2>Mediciónes</h2><table><thead><tr><th>Fecha</th><th>Peso</th><th>IMC</th><th>HbA1c</th><th>Glucosa</th><th>Dosis</th><th>Eficacia</th><th>Decisión</th></tr></thead><tbody>'+m_rows+'</tbody></table>'
    html += '<a href="/bariatria/'+str(bpid)+'/medir" class="btn btn-success">+ Nueva medición</a></div>'
    return render(html, 'Bariatria - '+str(p.nombre))

@app.route("/bariatria/<int:bpid>/reporte")
@login_required
def bariatria_reporte(bpid):
    """Reporte con graficas de bioimpedancia + analisis + recomendaciones."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from io import BytesIO
    import base64
    plt.rcParams['font.family'] = 'sans-serif'
    plt.rcParams['font.sans-serif'] = ['Helvetica', 'Arial', 'DejaVu Sans']
    
    bp = BariatricPatient.query.get_or_404(bpid)
    p = bp.patient
    mediciones = BariatricMeasurement.query.filter_by(bariatric_id=bpid).order_by(BariatricMeasurement.fecha).all()
    
    if not mediciones:
        html = '<div class="header-bar"><h1>Reporte BIA</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div><a href="/bariatria/'+str(bpid)+'" class="btn btn-outline">← Volver</a></div>'
        html += '<div class="card"><p class="empty">Sin mediciones registradas. Primero registra al menos una medicion con bioimpedancia.</p></div>'
        return render(html, 'Reporte BIA')
    
    # Extraer datos
    fechas = [m.fecha for m in mediciones]
    pesos = [m.peso for m in mediciones]
    imcs = [m.imc for m in mediciones]
    grasas = [m.bia_grasa_corporal for m in mediciones if m.bia_grasa_corporal]
    musculos = [m.bia_masa_muscular for m in mediciones if m.bia_masa_muscular]
    aguas = [m.bia_agua for m in mediciones if m.bia_agua]
    visceral = [m.bia_grasa_visceral for m in mediciones if m.bia_grasa_visceral]
    edad_meta = [m.bia_edad_metabolica for m in mediciones if m.bia_edad_metabolica]
    metab_basal = [m.bia_metabolismo_basal for m in mediciones if m.bia_metabolismo_basal]
    
    # Fechas para graficas (como indice)
    fechas_str = [m.fecha.strftime('%d/%m') for m in mediciones]
    idx = range(len(mediciones))
    
    graf_html = ''
    
    def make_chart(ylabel, datos, titulo, color, target=None, unidades=''):
        nonlocal graf_html
        fig, ax = plt.subplots(figsize=(6, 2.5))
        ax.fill_between(idx, datos, alpha=0.2, color=color)
        ax.plot(idx, datos, color=color, linewidth=2, marker='o', markersize=4)
        if target:
            ax.axhline(y=target, color='green', linestyle='--', linewidth=1, alpha=0.7, label=f'Objetivo: {target}{unidades}')
        ax.set_xticks(list(idx))
        ax.set_xticklabels(fechas_str, fontsize=8)
        ax.set_ylabel(ylabel, fontsize=9)
        ax.set_title(titulo, fontsize=10, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=7)
        plt.tight_layout()
        buf = BytesIO()
        fig.savefig(buf, format='png', dpi=100)
        buf.seek(0)
        b64 = base64.b64encode(buf.getvalue()).decode()
        plt.close(fig)
        graf_html += f'<img src="data:image/png;base64,{b64}" style="width:100%;max-width:650px;border:1px solid #eee;border-radius:6px;margin:0.3rem 0">'
    
    # Graficas
    if len(pesos) > 1:
        make_chart('Peso (kg)', pesos, 'Evolucion de Peso', '#0d3b66', target=bp.peso_objetivo)
    if imcs and len(imcs) > 1 and any(imcs):
        make_chart('IMC', imcs, 'Evolucion de IMC', '#1565c0', target=25)
    if grasas and len(grasas) > 1:
        make_chart('% Grasa corporal', grasas, 'Grasa Corporal', '#d32f2f',
                   target=25 if p.sexo == 'Femenino' else 18, unidades='%')
    if musculos and len(musculos) > 1:
        make_chart('% Masa muscular', musculos, 'Masa Muscular', '#2e7d32',
                   target=35 if p.sexo == 'Femenino' else 40, unidades='%')
    if aguas and len(aguas) > 1:
        make_chart('% Agua corporal', aguas, 'Hidratacion', '#0288d1', target=55, unidades='%')
    if visceral and len(visceral) > 1:
        make_chart('Nivel grasa visceral', visceral, 'Grasa Visceral (Riesgo cardiovascular)', '#e65100', target=10)
    if edad_meta and len(edad_meta) > 1:
        make_chart('Edad metabólica (anos)', edad_meta, 'Edad Metabolica vs Edad Real', '#7b1fa2',
                   target=p.edad, unidades=' años')
    if metab_basal and len(metab_basal) > 1:
        make_chart('TMB (kcal)', metab_basal, 'Metabolismo Basal en Reposo', '#00838f')
    
    # Última medición para analisis
    ult = mediciones[-1]
    
    # Analisis y recomendaciones
    analisis = ''
    def add_analysis(valor, label, unidad, rango_optimo, interpretacion, recomendacion):
        nonlocal analisis
        if valor is None or valor == 0:
            return
        color = '#2e7d32' if rango_optimo[0] <= valor <= rango_optimo[1] else '#e65100'
        status = '✅ Optimo' if rango_optimo[0] <= valor <= rango_optimo[1] else '⚠️ Requiere atencion'
        analisis += f'<div class="card" style="border-left:4px solid {color}"><h3>{label}: <span style="color:{color}">{valor}{unidad}</span> — {status}</h3>'
        analisis += f'<p><strong>Interpretación:</strong> {interpretacion}</p>'
        analisis += f'<p><strong>Recomendación:</strong> {recomendacion}</p></div>'
    
    # Interpretaciones por parametro
    add_analysis(ult.peso, 'Peso', ' kg', (45, 80) if p.sexo == 'Femenino' else (55, 90),
        f'Peso actual: {ult.peso} kg. ' + (f'Pérdida total: {round(bp.peso_inicial - ult.peso, 1)} kg ({round(((bp.peso_inicial - ult.peso)/bp.peso_inicial)*100, 1)}%)' if bp.peso_inicial else ''),
        'Mantener una dieta equilibrada (deficit calorico de 300-500 kcal/dia). ' +
        'Priorizar proteinas magras, verduras y fibra. ' +
        'Ejercicio aerobico 150 min/semana + entrenamiento de fuerza 2-3x/semana.')
    
    if ult.imc:
        add_analysis(ult.imc, 'IMC', '', (18.5, 24.9),
            f'IMC {ult.imc}. Clasificacion: ' + (
                'Bajo peso' if ult.imc < 18.5 else 'Normal' if ult.imc < 25 else
                'Sobrepeso' if ult.imc < 30 else 'Obesidad Grado I' if ult.imc < 35 else
                'Obesidad Grado II' if ult.imc < 40 else 'Obesidad Grado III'),
            'Objetivo: IMC < 25. Continuar deficit calorico. ' +
            'Considerar evaluacion de composicion corporal para distinguir pérdida de grasa vs musculo.')
    
    if ult.bia_grasa_corporal:
        rango = (22, 33) if p.sexo == 'Femenino' else (15, 25)
        add_analysis(ult.bia_grasa_corporal, 'Grasa corporal', '%', rango,
            f'Porcentaje de grasa corporal: {ult.bia_grasa_corporal}%. ' +
            (f'Reduccion vs medicion anterior.' if len(grasas) > 1 else 'Valor basal.'),
            'Combinar ejercicios HIIT 2x/semana con entrenamiento de fuerza. ' +
            'Aumentar ingesta de proteina a 1.6-2.0 g/kg de peso. ' +
            'Reducir azucares refinados y ultraprocesados.')
    
    if ult.bia_masa_muscular:
        rango = (30, 40) if p.sexo == 'Femenino' else (38, 50)
        add_analysis(ult.bia_masa_muscular, 'Masa muscular', '%', rango,
            f'Masa muscular: {ult.bia_masa_muscular}%. ' +
            ('Estable/ aumentando. Buen pronostico metabolico.' if ult.bia_masa_muscular >= 28 else 'Baja. Riesgo de sarcopenia.'),
            'Entrenamiento de fuerza 3-4x/semana (peso muerto, sentadillas, press). ' +
            'Consumir 1.6-2.2 g/kg de proteina al dia. ' +
            'Considerar suplementacion con vitamina D y magnesio.')
    
    if ult.bia_grasa_visceral:
        add_analysis(ult.bia_grasa_visceral, 'Grasa visceral', ' (nivel)', (1, 10),
            f'Grasa visceral nivel {ult.bia_grasa_visceral}. ' +
            ('Riesgo cardiovascular elevado si > 10.' if ult.bia_grasa_visceral > 10 else 'Dentro de parametros aceptables.'),
            'Ejercicio aerobico de intensidad moderada 5x/semana. ' +
            'Dieta Mediterranea: aceite de oliva, pescado, frutos secos, vegetales. ' +
            'Reducir consumo de alcohol y fructosa.')
    
    if ult.bia_edad_metabolica:
        diff_edad = ult.bia_edad_metabolica - p.edad
        add_analysis(ult.bia_edad_metabolica, 'Edad metabólica', ' años', (p.edad - 5, p.edad + 3),
            f'Edad metabólica: {ult.bia_edad_metabolica} anos (edad cronologica: {p.edad}). ' +
            (f'Metabólicamente {diff_edad} anos mayor.' if diff_edad > 0 else f'Metabólicamente {abs(diff_edad)} anos menor.') +
            (' Mejorable con cambios en composicion corporal.' if diff_edad > 0 else ' Excelente estado metabolico.'),
            'Mejorar calidad del sueno (7-9 h). ' +
            'Manejo del estres (meditacion, respiracion). ' +
            'Ejercicio regular consistente. ' +
            'Hidratacion adecuada (30-35 mL/kg/dia).')
    
    if ult.bia_metabolismo_basal:
        add_analysis(ult.bia_metabolismo_basal, 'Metabolismo basal (TMB)', ' kcal', (1200, 2000),
            f'TMB: {ult.bia_metabolismo_basal} kcal/dia. ' +
            'Cantidad de calorias que el cuerpo gasta en reposo absoluto. ' +
            'Factor clave para calcular deficit calorico.',
            'Para perder peso: consumo diario = TMB x 1.2 (sedentario) - 300-500 kcal. ' +
            'Aumentar masa muscular incrementa el TMB naturalmente. ' +
            'No bajar de TMB en consumo diario para evitar efecto rebote.')
    
    if ult.bia_agua:
        rango_agua = (50, 65) if p.sexo == 'Femenino' else (55, 70)
        add_analysis(ult.bia_agua, 'Agua corporal', '%', rango_agua,
            f'Hidratacion: {ult.bia_agua}%. ' + ('Adecuada.' if rango_agua[0] <= ult.bia_agua <= rango_agua[1] else 'Requiere ajuste.'),
            'Consumir 2-3 L de agua al dia. ' +
            'Aumentar consumo de frutas y verduras con alto contenido de agua. ' +
            'Reducir sodio y bebidas diureticas (cafe, alcohol).')
    
    html = '''{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>📊 Reporte de Bioimpedancia</h1><div class="sub">'''+p.nombre+' '+str(p.apellidos or '')+'''</div><a href="/bariatria/'''+str(bpid)+'''" class="btn btn-outline">← Volver</a></div>'''+graf_html+'''
<div class="card"><h2>📋 Análisis y Recomendaciones</h2></div>'''+analisis+'''
<div class="card" style="background:#f0f7ff"><h2>💡 Resumen General</h2>
<p>Interpretación basada en la última medición de '''+ult.fecha.strftime('%d/%m/%Y')+'''.</p>
<p style="margin-top:0.5rem">Los rangos de referencia son aproximados y pueden variar segun edad, sexo y contexto clinico. Este reporte es una herramienta de apoyo y no sustituye la evaluacion medica integral.</p>
</div>
<button onclick="window.print()" class="btn btn-primary">🖨️ Imprimir Reporte</button>
<style>
@media print{.sidebar,.header-bar a,.btn{display:none!important}.card{break-inside:avoid;page-break-inside:avoid}}
</style>'''
    return render(html, 'Reporte BIA - '+str(p.nombre))

# ── Laboratorios Bariatria ─────────────────────────────────────────────────
# 16 parámetros con unidades y rangos de referencia
PARAMS_LAB = {
    'glucosa_ayuno':   {'label':'Glucosa en ayuno',   'unidad':'mg/dL', 'min':70,  'max':100},
    'hba1c':           {'label':'HbA1c',               'unidad':'%',     'min':0,   'max':5.7},
    'colesterol_total':{'label':'Colesterol total',     'unidad':'mg/dL', 'min':0,   'max':200},
    'ldl':             {'label':'LDL',                  'unidad':'mg/dL', 'min':0,   'max':100},
    'hdl':             {'label':'HDL',                  'unidad':'mg/dL', 'min':40,  'max':99},
    'trigliceridos':   {'label':'Triglicéridos',         'unidad':'mg/dL', 'min':0,   'max':150},
    'creatinina':      {'label':'Creatinina sérica',     'unidad':'mg/dL', 'min':0.6, 'max':1.2},
    'alt_tgp':         {'label':'ALT (TGP)',             'unidad':'U/L',   'min':0,   'max':40},
    'ast_tgo':         {'label':'AST (TGO)',             'unidad':'U/L',   'min':0,   'max':40},
    'vitamina_b12':    {'label':'Vitamina B12',          'unidad':'pg/mL', 'min':200, 'max':900},
    'vitamina_d':      {'label':'Vitamina D',            'unidad':'ng/mL', 'min':30,  'max':100},
    'hierro_serico':   {'label':'Hierro sérico',         'unidad':'µg/dL', 'min':50,  'max':150},
    'ferritina':       {'label':'Ferritina',             'unidad':'ng/mL', 'min':20,  'max':200},
    'albumina':        {'label':'Albúmina',              'unidad':'g/dL',  'min':3.5, 'max':5.0},
    'acido_urico':     {'label':'Ácido úrico',           'unidad':'mg/dL', 'min':3.5, 'max':7.2},
    'tsh':             {'label':'TSH',                   'unidad':'mIU/L', 'min':0.5, 'max':4.5},
}

@app.route("/bariatria/<int:bpid>/laboratorios", methods=["GET","POST"])
@login_required
def bariatria_labs(bpid):
    """Listar y agregar resultados de laboratorio para bariatria."""
    bp = BariatricPatient.query.get_or_404(bpid)
    p = bp.patient

    if request.method == "POST":
        try: fecha = datetime.strptime(request.form['fecha'],'%Y-%m-%d').date()
        except: fecha = date.today()
        kw = {'bariatric_id':bpid, 'fecha':fecha}
        for param in PARAMS_LAB:
            v = request.form.get(param, '').strip()
            kw[param] = float(v) if v else None
        lab = BariatricLab(**kw)
        db.session.add(lab); db.session.commit()
        flash('Laboratorio registrado','success')
        return redirect(f'/bariatria/{bpid}/laboratorios')

    labs = BariatricLab.query.filter_by(bariatric_id=bpid).order_by(BariatricLab.fecha.desc()).all()
    rows = ''
    for l in labs:
        vals = ''.join(f'<td>{getattr(l, k) or "-"}</td>' for k in PARAMS_LAB)
        rows += f'<tr><td>{l.fecha}</td>{vals}<td><a href="/bariatria/{bpid}/laboratorios/{l.id}/eliminar" class="btn btn-sm btn-danger" style="font-size:0.6rem" onclick="return confirm(\'¿Eliminar este laboratorio?\')">X</a></td></tr>'
    if not rows:
        cols = len(PARAMS_LAB)+2
        rows = f'<tr><td colspan="{cols}" class="empty">Sin laboratorios registrados</td></tr>'

    # Input fields
    def _lab_input(k):
        info = PARAMS_LAB[k]
        return f'<div><label>{info["label"]} <small>({info["unidad"]})</small></label><input type="number" step="0.01" name="{k}" placeholder="{info["min"]}-{info["max"]}"></div>'
    inps = ''.join(_lab_input(k) for k in PARAMS_LAB)

    html = f'''{{% with messages = get_flashed_messages(with_categories=true) %}}{{% if messages %}}{{% for category, message in messages %}}<div class="alert-{{{{category}}}}">{{{{message}}}}</div>{{% endfor %}}{{% endif %}}{{% endwith %}}
<div class="header-bar"><h1>🔬 Laboratorios Bariatria</h1><div class="sub">{p.nombre} {p.apellidos or ""}</div><a href="/bariatria/{bpid}" class="btn btn-outline">← Volver</a></div>
<div class="card"><h2>Agregar laboratorio</h2>
<form method="POST"><div class="grid-2">
<div><label>Fecha</label><input type="date" name="fecha" value="{date.today().isoformat()}" required></div>
{inps}
</div>
<div class="flex" style="margin-top:0.5rem"><button class="btn btn-primary">Guardar Laboratorio</button></div>
</form></div>
<div class="card"><h2>Historial de laboratorios</h2>
<div style="overflow-x:auto"><table><thead><tr><th>Fecha</th>{"".join(f"<th>{PARAMS_LAB[k]['label']}<br><small>{PARAMS_LAB[k]['unidad']}</small></th>" for k in PARAMS_LAB)}<th></th></tr></thead><tbody>{rows}</tbody></table></div></div>'''
    return render(html, 'Labs Bariatria')

@app.route("/bariatria/<int:bpid>/laboratorios/<int:lab_id>/eliminar")
@login_required
def bariatria_lab_eliminar(bpid, lab_id):
    lab = BariatricLab.query.get_or_404(lab_id)
    db.session.delete(lab); db.session.commit()
    flash('Laboratorio eliminado','success')
    return redirect(f'/bariatria/{bpid}/laboratorios')

@app.route("/bariatria/<int:bpid>/reporte-labs")
@login_required
def bariatria_reporte_labs(bpid):
    """Gráficas de laboratorios con rangos de referencia."""
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import seaborn as sns
    from io import BytesIO; import base64

    # Seaborn style
    sns.set_theme(style="whitegrid", font_scale=0.8, palette="muted")
    sns.set_style({"axes.facecolor": "#f8f9fa", "grid.color": "#e9ecef"})

    bp = BariatricPatient.query.get_or_404(bpid)
    p = bp.patient
    labs = BariatricLab.query.filter_by(bariatric_id=bpid).order_by(BariatricLab.fecha).all()

    if not labs:
        return render(f'<div class="header-bar"><h1>📈 Gráficas Laboratorios</h1><div class="sub">{p.nombre}</div><a href="/bariatria/{bpid}" class="btn btn-outline">← Volver</a></div><div class="card"><p class="empty">Sin laboratorios registrados. <a href="/bariatria/{bpid}/laboratorios">Agrega uno primero</a>.</p></div>', 'Gráficas Labs')

    fechas = [l.fecha.strftime('%d/%m/%y') for l in labs]
    idx = range(len(labs))
    graf_html = ''

    for k, info in PARAMS_LAB.items():
        datos = [getattr(l, k) for l in labs]
        validos = [d for d in datos if d is not None]
        if len(validos) < 2:
            continue  # skip parameters with fewer than 2 measurements (need at least 2 for a trend)

        fig, ax = plt.subplots(figsize=(7, 2.8))
        ref_min, ref_max = info['min'], info['max']
        
        # Reference range band — subtle gradient
        ax.axhspan(ref_min, ref_max, alpha=0.08, color='#2e7d32', zorder=1)
        ax.axhline(y=ref_min, color='#2e7d32', linewidth=0.5, linestyle='--', alpha=0.3)
        ax.axhline(y=ref_max, color='#2e7d32', linewidth=0.5, linestyle='--', alpha=0.3,
                   label=f'Rango ref: {ref_min}-{ref_max} {info["unidad"]}')
        
        # Data line with gradient fill
        clean_datos = [d if d is not None else float('nan') for d in datos]
        ax.plot(idx, clean_datos, color='#0d3b66', linewidth=2.2, marker='o',
                markersize=6, zorder=4, markerfacecolor='white', markeredgecolor='#0d3b66',
                markeredgewidth=1.5)
        ax.fill_between(idx, clean_datos, alpha=0.08, color='#0d3b66', zorder=2)
        
        # Labels
        ax.set_xticks(list(idx))
        ax.set_xticklabels(fechas, fontsize=8)
        ax.set_title(f'{info["label"]} ({info["unidad"]})', fontsize=11, fontweight='bold', pad=8)
        ax.set_ylabel(info['unidad'], fontsize=8.5)
        ax.set_xlabel('Fecha', fontsize=8)
        ax.legend(fontsize=6.5, loc='upper right', framealpha=0.8, edgecolor='#ddd')
        
        # Annotate values — only for actual data points
        for i, v in enumerate(clean_datos):
            if not math.isnan(v):
                clr = '#2e7d32' if ref_min <= v <= ref_max else '#d32f2f'
                ax.annotate(f'{v:.1f}', (i, v), textcoords="offset points", xytext=(0,10),
                          fontsize=7, ha='center', color=clr, fontweight='bold',
                          bbox=dict(boxstyle='round,pad=0.15', facecolor='white',
                                   edgecolor=clr, alpha=0.7))
        
        plt.tight_layout()
        buf = BytesIO()
        fig.savefig(buf, format='png', dpi=120, bbox_inches='tight', facecolor='white')
        buf.seek(0)
        b64 = base64.b64encode(buf.getvalue()).decode()
        plt.close(fig)
        graf_html += f'<div class="card" style="padding:0.4rem;border:1px solid #e0e0e0"><img src="data:image/png;base64,{b64}" style="width:100%;max-width:680px;display:block;margin:0 auto"></div>'

    html = f'''{{% with messages = get_flashed_messages(with_categories=true) %}}{{% if messages %}}{{% for category, message in messages %}}<div class="alert-{{{{category}}}}">{{{{message}}}}</div>{{% endfor %}}{{% endif %}}{{% endwith %}}
<div class="header-bar"><h1>📈 Evolución de Laboratorios</h1><div class="sub">{p.nombre} {p.apellidos or ""}</div><a href="/bariatria/{bpid}" class="btn btn-outline">← Volver</a></div>
{graf_html}
<button onclick="window.print()" class="btn btn-primary">🖨️ Imprimir</button>'''
    return render(html, 'Gráficas Labs - '+str(p.nombre))

@app.route("/bariatria/<int:bpid>/medir", methods=["GET","POST"])
@login_required
def bariatria_medir(bpid):
    bp = BariatricPatient.query.get_or_404(bpid)
    p = bp.patient
    if request.method == "POST":
        m = BariatricMeasurement(bariatric_id=bpid,
            fecha=datetime.strptime(request.form['fecha'],'%Y-%m-%d') if request.form.get('fecha') else date.today(),
            peso=min(max(float(request.form.get('peso',0) or 0), 20), 500), imc=min(max(float(request.form.get('imc',0) or 0), 0), 100),
            circunferencia_cintura=float(request.form.get('circunferencia_cintura',0) or 0),
            presion_arterial=request.form.get('presion_arterial'),
            # Bioimpedancia
            bia_grasa_corporal=float(request.form.get('bia_grasa_corporal',0) or 0),
            bia_masa_muscular=float(request.form.get('bia_masa_muscular',0) or 0),
            bia_agua=float(request.form.get('bia_agua',0) or 0),
            bia_grasa_visceral=float(request.form.get('bia_grasa_visceral',0) or 0),
            bia_edad_metabolica=request.form.get('bia_edad_metabolica', type=int),
            bia_metabolismo_basal=request.form.get('bia_metabolismo_basal', type=int),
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
    
    html = '''{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nueva Medicion</h1><div class="sub">'''+p.nombre+' '+str(p.apellidos or '')+''' - '''+str(bp.medicamento or '')+'''</div></div>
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
</div>
<div class="card" style="margin-top:0.5rem"><h2>⚡ Bioimpedancia</h2>
<div class="grid-2">
<div><label>Grasa corporal (%)</label><input type="number" step="0.1" name="bia_grasa_corporal" placeholder="Ej: 35.2"></div>
<div><label>Masa muscular (%)</label><input type="number" step="0.1" name="bia_masa_muscular" placeholder="Ej: 28.5"></div>
<div><label>Agua corporal (%)</label><input type="number" step="0.1" name="bia_agua" placeholder="Ej: 45.0"></div>
<div><label>Grasa visceral (nivel)</label><input type="number" step="0.1" name="bia_grasa_visceral" placeholder="Ej: 11"></div>
<div><label>Edad metabólica</label><input type="number" name="bia_edad_metabolica" placeholder="Ej: 69"></div>
<div><label>Metabolismo basal (kcal)</label><input type="number" name="bia_metabolismo_basal" placeholder="Ej: 1649"></div>
</div></div>
<div><label>Dosis actual</label><input name="dosis" value="'''+str(bp.dosis_actual or '')+'''"></div>
<div><label>Cambio de dosis</label><select name="cambio_dosis"><option value="">Sin cambio</option><option value="subio">Subio</option><option value="mantuvo">Mantuvo</option><option value="bajo">Bajo</option></select></div>
</div>
<div class="card"><h2>Efectos secundarios</h2>
<div class="grid-3">
<div><label>Náuseas</label><select name="nauseas">'''+ef_opts+'''</select></div>
<div><label>Vómito</label><select name="vomito">'''+ef_opts+'''</select></div>
<div><label>Diarrea</label><select name="diarrea">'''+ef_opts+'''</select></div>
<div><label>Estreñimiento</label><select name="estreñimiento">'''+ef_opts+'''</select></div>
<div><label>Dolor abdominal</label><select name="dolor_abdominal">'''+ef_opts+'''</select></div>
<div><label>Cefalea</label><select name="cefalea">'''+ef_opts+'''</select></div>
<div><label>Fatiga</label><select name="fatiga">'''+ef_opts+'''</select></div></div>
<label>Otros efectos</label><textarea name="otros_efectos" rows="2"></textarea></div>
<div class="card"><h2>Evaluación</h2>
<div class="grid-2">
<div><label>Dosis perdidas</label><input type="number" name="dosis_perdidas" value="0" min="0"></div>
<div><label style="margin-top:1.5rem"><input type="checkbox" name="cumplio_esquema" checked> Cumplio esquema</label></div>
<div><label>Tolerancia</label><select name="tolerancia"><option value="buena">Buena</option><option value="aceptable">Aceptable</option><option value="mala">Mala</option></select></div>
<div><label>Decisión terapeutica</label><select name="decision"><option value="">--</option><option value="subir_dosis">Subir dosis</option><option value="mantener">Mantener dosis</option><option value="bajar_dosis">Bajar dosis</option><option value="suspender">Suspender</option><option value="cambiar">Cambiar de molecula</option></select></div></div>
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
        bp.peso_inicial = min(max(float(request.form.get('peso_inicial',0) or 0), 20), 500)
        bp.peso_objetivo = min(max(float(request.form.get('peso_objetivo',0) or 0), 20), 500)
        bp.talla = min(max(float(request.form.get('talla',0) or 0), 0.5), 2.5)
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
    html = '''{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Editar: '''+str(bp.patient.nombre)+'''</h1></div>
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

# ── Bariatria: Evaluación Inicial ──────────────────────────────────────────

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
    
    html = '''{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Evaluación Inicial Bariatria</h1><div class="sub">'''+p.nombre+' '+str(p.apellidos or '')+'''</div></div>
<div class="card"><form method="POST" style="max-width:600px">
<label>Historial de intentos previos para bajar de peso</label>
<textarea name="intentos_previos" rows="3">'''+str(bp.intentos_previos or '')+'''</textarea>
<label>Actividad fisica actual (tipo, frecuencia, duracion)</label>
<textarea name="actividad_fisica" rows="3">'''+str(bp.actividad_fisica or '')+'''</textarea>
<label>Habitos alimenticios (horarios, tipo de alimentos, ayunos)</label>
<textarea name="habitos_alimenticios" rows="3">'''+str(bp.habitos_alimenticios or '')+'''</textarea>
<label>Notas adicionales</label>
<textarea name="notas_generales" rows="3">'''+str(bp.notas_generales or '')+'''</textarea>
<div class="flex"><button class="btn btn-primary">Guardar Evaluación</button>
<a href="/bariatria/'''+str(bpid)+'''" class="btn btn-outline">Cancelar</a></div></form></div>'''
    return render(html, 'Evaluacion Bariatria')

# ── Lab PDF Scanner ───────────────────────────────────────────────────────

@app.route("/importar-laboratorio", methods=["GET","POST"])
@login_required
def importar_laboratorio():
    """Importa un PDF de laboratorio, extrae paciente y fecha, lo asigna o crea paciente."""
    import re, fitz, os
    from datetime import datetime
    
    if request.method == "POST":
        file = request.files.get('pdf_file')
        if not file or not file.filename.lower().endswith('.pdf'):
            flash('Sube un archivo PDF valido', 'error')
            return redirect(request.path)
        
        # Guardar PDF temporal
        pdf_dir = PDF_DIR / 'importados'
        os.makedirs(pdf_dir, exist_ok=True)
        pdf_path = pdf_dir / file.filename
        file.save(str(pdf_path))
        
        # Extraer texto
        texto = ''
        try:
            doc = fitz.open(str(pdf_path))
            for page in doc:
                texto += page.get_text()
            doc.close()
        except Exception as e:
            flash(f'Error al leer PDF: {e}', 'error')
            return redirect(request.path)
        
        # Extraer nombre del paciente
        nombre_encontrado = None
        for pattern in [
            r'(?:Paciente|Nombre\s*(?:del\s*)?(?:paciente\s*)?)[:\s]*([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑa-záéíóúñ\s]*(?:\s[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑa-záéíóúñ]+)+)',
            r'(?:Paciente|Nombre)[:\s]+([^\n\r,;]+)',
        ]:
            m = re.search(pattern, texto, re.IGNORECASE | re.MULTILINE)
            if m:
                nombre_encontrado = m.group(1).strip()
                # Limpiar: quitar cosas que no son nombre
                nombre_encontrado = re.sub(r'\s+', ' ', nombre_encontrado)
                nombre_encontrado = re.sub(r'[0-9]+.*', '', nombre_encontrado).strip()
                # Tomar máximo 3 palabras
                parts = nombre_encontrado.split()
                if len(parts) > 4:
                    nombre_encontrado = ' '.join(parts[:4])
                break
        
        # Extraer fecha del estudio
        fecha_encontrada = None
        for pattern in [
            r'(?:Fecha\s*(?:de\s*)?(?:toma|estudio|recepcion|resultado)?)[:\s]*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})',
            r'(\d{1,2}[/-]\d{1,2}[/-]\d{4})\s*(?:\\n|$)',
        ]:
            m = re.search(pattern, texto, re.IGNORECASE)
            if m:
                try:
                    for fmt in ['%d/%m/%Y', '%d-%m-%Y', '%d/%m/%y', '%d-%m-%y']:
                        try:
                            fecha_encontrada = datetime.strptime(m.group(1), fmt)
                            break
                        except: pass
                except: pass
                break
        if not fecha_encontrada:
            fecha_encontrada = date.today()
        
        # Buscar paciente existente
        paciente = None
        pacientes_parecidos = []
        if nombre_encontrado:
            # Buscar por nombre exacto o parcial
            q = Patient.query
            for part in nombre_encontrado.split():
                q = q.filter(
                    Patient.nombre.contains(part) | 
                    Patient.apellidos.contains(part)
                )
            candidatos = q.all()
            
            # Si hay exactamente 1, usarlo
            # Si hay varios, mostrar opciones
            if len(candidatos) == 1:
                paciente = candidatos[0]
            elif len(candidatos) > 1:
                pacientes_parecidos = candidatos
            else:
                # Buscar más flexible: solo primer nombre
                primer_nombre = nombre_encontrado.split()[0]
                q2 = Patient.query.filter(
                    Patient.nombre.contains(primer_nombre)
                ).all()
                if len(q2) == 1:
                    paciente = q2[0]
                elif len(q2) > 1:
                    pacientes_parecidos = q2
        
        # Si no se encontró paciente, crear uno nuevo
        if not paciente and not pacientes_parecidos:
            if nombre_encontrado:
                # Separar nombre y apellidos
                parts = nombre_encontrado.split()
                nombre_nuevo = parts[0]
                apellidos_nuevos = ' '.join(parts[1:]) if len(parts) > 1 else ''
                paciente = Patient(
                    nombre=nombre_nuevo,
                    apellidos=apellidos_nuevos,
                    created_at=datetime.utcnow()
                )
                db.session.add(paciente)
                db.session.flush()
                flash(f'Paciente nuevo creado: {nombre_nuevo} {apellidos_nuevos}. Completa sus datos en el expediente.', 'warning')
            else:
                paciente = Patient(
                    nombre=f'Paciente-{datetime.now().strftime("%d%m%Y_%H%M%S")}',
                    notas='Creado desde importacion de laboratorio - completar datos'
                )
                db.session.add(paciente)
                db.session.flush()
                flash('No se pudo extraer el nombre. Paciente temporal creado. Completa sus datos.', 'warning')
        
        # Guardar LabPDF
        if paciente:
            lpdf = LabPDF(
                patient_id=paciente.id,
                filename=file.filename,
                pdf_path=str(pdf_path),
                texto_extraido=texto,
                procesado=True,
                notas=f'Importado el {datetime.now().strftime("%d/%m/%Y %H:%M")}'
            )
            db.session.add(lpdf)
            
            # Intentar extraer valores de laboratorio
            try:
                lab_parsed = _parse_lab_text(texto)
                for test_name, result, unidad, ref in lab_parsed:
                    lo = LabOrder(
                        patient_id=paciente.id,
                        doctor=current_user.nombre,
                        notas=f'Auto-extraido de PDF: {file.filename}',
                        fecha_orden=fecha_encontrada or date.today()
                    )
                    db.session.add(lo)
                    db.session.flush()
                    lr = LabResult(
                        order_id=lo.id,
                        test_name=test_name,
                        resultado=str(result),
                        unidad=unidad or '',
                        valor_ref=ref or ''
                    )
                    db.session.add(lr)
            except Exception:
                pass
            
            db.session.commit()
            
            if pacientes_parecidos:
                return render(f'''
<div class="header-bar"><h1>📄 Importar Laboratorio</h1><div class="sub">Se encontraron varios pacientes similares</div></div>
<div class="card"><h2>Nombre extraido del PDF: <strong>{nombre_encontrado}</strong></h2>
<p style="color:#888">Se encontraron {len(pacientes_parecidos)} pacientes similares. Selecciona el correcto o confirma crear uno nuevo.</p>
<form method="GET" action="/importar-laboratorio/asignar" style="margin-top:1rem">
<input type="hidden" name="lpdf_id" value="{lpdf.id}">
{''.join(f'<label style="display:block;margin:0.3rem 0"><input type="radio" name="patient_id" value="{p.id}" required> {p.nombre} {p.apellidos or ""} - {p.edad} años</label>' for p in pacientes_parecidos)}
<label style="display:block;margin:0.3rem 0"><input type="radio" name="patient_id" value="nuevo" required> Crear nuevo paciente: <strong>{nombre_encontrado}</strong></label>
<button class="btn btn-primary" style="margin-top:0.5rem">Asignar</button>
</form></div>''', 'Asignar Laboratorio')
            
            return redirect(f'/paciente/{paciente.id}/lab-pdf')
    
    html = '''
<div class="header-bar"><h1>📄 Importar Laboratorio</h1><div class="sub">Sube un PDF de resultados y se asignara al paciente automaticamente</div></div>
<div class="card"><form method="POST" enctype="multipart/form-data">
<label>PDF de laboratorio</label>
<input type="file" name="pdf_file" accept=".pdf" required style="margin-bottom:0.5rem">
<p style="font-size:0.8rem;color:#888">El sistema extraera el nombre del paciente y la fecha del estudio. Si el paciente ya existe, se anexara a su expediente. Si no, se creara uno nuevo.</p>
<button class="btn btn-primary">📤 Subir y Procesar</button>
</form></div>'''
    return render(html, 'Importar Laboratorio')

@app.route("/importar-laboratorio/asignar", methods=["GET"])
@login_required
def importar_laboratorio_asignar():
    lpdf_id = request.args.get('lpdf_id', type=int)
    patient_id = request.args.get('patient_id')
    lpdf = LabPDF.query.get_or_404(lpdf_id)
    
    if patient_id == 'nuevo':
        # Crear nuevo paciente con el nombre extraido del PDF
        texto = lpdf.texto_extraido or ''
        nombre_encontrado = None
        import re
        for pattern in [
            r'(?:Paciente|Nombre\s*(?:del\s*)?(?:paciente\s*)?)[:\s]*([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑa-záéíóúñ\s]*(?:\s[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑa-záéíóúñ]+)+)',
        ]:
            m = re.search(pattern, texto, re.IGNORECASE | re.MULTILINE)
            if m:
                nombre_encontrado = m.group(1).strip()
                nombre_encontrado = re.sub(r'\s+', ' ', nombre_encontrado)
                break
        
        if nombre_encontrado:
            parts = nombre_encontrado.split()
            nombre_nuevo = parts[0]
            apellidos_nuevos = ' '.join(parts[1:]) if len(parts) > 1 else ''
        else:
            nombre_nuevo = f'Paciente-{datetime.now().strftime("%d%m%Y_%H%M%S")}'
            apellidos_nuevos = ''
        
        p = Patient(nombre=nombre_nuevo, apellidos=apellidos_nuevos)
        db.session.add(p)
        db.session.flush()
        lpdf.patient_id = p.id
        db.session.commit()
        flash(f'Paciente nuevo creado: {nombre_nuevo} {apellidos_nuevos}. Completa sus datos.', 'warning')
        return redirect(f'/paciente/{p.id}')
    else:
        lpdf.patient_id = int(patient_id)
        db.session.commit()
        flash('Laboratorio asignado al paciente existente', 'success')
        return redirect(f'/paciente/{int(patient_id)}/lab-pdf')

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
        rows += '<td><a href="/lab-pdf/'+str(lpdf.id)+'/file" class="btn btn-sm btn-outline" target="_blank">Ver PDF</a>'
        rows += '<a href="/lab-pdf/'+str(lpdf.id)+'" class="btn btn-sm btn-outline">Texto</a></td></tr>'
    if not rows: rows = '<tr><td colspan="4" class="empty">Sin PDFs subidos</td></tr>'
    
    html = '''{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>📄 Escanear Resultados PDF</h1><div class="sub">'''+p.nombre+' '+str(p.apellidos or '')+'''</div></div>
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

@app.route("/lab-pdf/<int:lpdf_id>/file")
@login_required
def lab_pdf_serve(lpdf_id):
    """Sirve el archivo PDF para verlo en el navegador."""
    lpdf = LabPDF.query.get_or_404(lpdf_id)
    if not os.path.exists(lpdf.pdf_path):
        flash('Archivo PDF no encontrado en el servidor','error')
        return redirect('/paciente/'+str(lpdf.patient_id)+'/lab-pdf')
    return send_file(lpdf.pdf_path, mimetype='application/pdf', as_attachment=False)

@app.route("/lab-pdf/<int:lpdf_id>")
@login_required
def lab_pdf_ver(lpdf_id):
    lpdf = LabPDF.query.get_or_404(lpdf_id)
    p = lpdf.patient
    # Show PDF viewer + extracted text
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>📄 '+str(lpdf.filename)+'</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div><a href="/paciente/'+str(p.id)+'/lab-pdf" class="btn btn-outline">← Volver</a></div>'
    html += '<div class="card" style="padding:0;overflow:hidden"><embed src="/lab-pdf/'+str(lpdf.id)+'/file" type="application/pdf" style="width:100%;height:600px;border:none"></div>'
    html += '<div class="card"><h2>Texto extraído</h2><pre style="white-space:pre-wrap;font-size:0.8rem;max-height:300px;overflow-y:auto;background:#f5f5f5;padding:0.5rem;border-radius:4px">'+str(lpdf.texto_extraido or 'Sin texto extraido')+'</pre></div>'
    html += '<div style="display:flex;gap:0.5rem;margin-top:0.5rem"><a href="/lab-pdf/'+str(lpdf.id)+'/file" class="btn btn-primary" download>📥 Descargar PDF</a><a href="/paciente/'+str(p.id)+'/lab-pdf" class="btn btn-outline">← Volver</a></div>'
    return render(html, 'Lab PDF')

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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>📷 Estudios de Imagen</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div>'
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
    html = '''{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>Nuevo Estudio de Imagen</h1><div class="sub">'''+p.nombre+' '+str(p.apellidos or '')+'''</div></div>
<div class="card"><form method="POST" enctype="multipart/form-data" style="max-width:600px">
<div class="grid-2"><div><label>Tipo de estudio</label><select name="tipo_estudio">
<option>Radiografia</option><option>Tomografia</option><option>Resonancia Magnetica</option>
<option>Ultrasonido</option><option>Mastografia</option><option>Densitometria</option>
<option>Angiografia</option><option>Medicina Nuclear</option><option>Otro</option></select></div>
<div><label>Region anatomica</label><select name="region">
<option>Torax</option><option>Abdomen</option><option>Columna</option><option>Extremidades</option>
<option>Pelvis</option><option>Cabeza</option><option>Cuello</option><option>Otra</option></select></div>
<div><label>Fecha del estudio</label><input type="date" name="fecha_estudio"></div>
<div><label>Institucion</label><input name="institucion" placeholder="Hospital o clínica"></div>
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
    html = '{% with messages = get_flashed_messages(with_categories=true) %}{% if messages %}{% for category, message in messages %}<div class="alert-{{category}}">{{message}}</div>{% endfor %}{% endif %}{% endwith %}<div class="header-bar"><h1>'+str(e.tipo_estudio or '')+' - '+str(e.region or '')+'</h1><div class="sub">'+p.nombre+' '+str(p.apellidos or '')+'</div>'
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

# ── Servir fotos de heridas ─────────────────────────────────────────────────
@app.route("/instance/wound_photos/<path:filename>")
@login_required
def wound_photo(filename):
    return send_file(str(WOUND_PHOTOS_DIR / filename))

# ─── Tarjeta de Emergencia ──────────────────────────────────────────────────
# Genera anverso (datos del paciente) + reverso (QR) tamaño tarjeta crédito
# incrustado directamente en el expediente del paciente

CARD_W = 1011  # ~85.6mm a 300 DPI
CARD_H = 637   # ~54mm a 300 DPI
MAGENTA = (214, 0, 122)
WHITE = (255, 255, 255)
DARK_GRAY = (35, 31, 32)
LIGHT_GRAY = (240, 240, 240)
RED_ALERT = (220, 50, 50)
BLUE_INFO = (30, 100, 180)
ORANGE = (230, 130, 30)

FONT_DIRS = ["/System/Library/Fonts", "/System/Library/Fonts/Supplemental",
             "/Library/Fonts", os.path.expanduser("~/Library/Fonts")]

def _find_font(name):
    for d in FONT_DIRS:
        p = os.path.join(d, name)
        if os.path.exists(p): return p
    for d in FONT_DIRS:
        for fname in os.listdir(d):
            if fname.lower().startswith("helvetica") and fname.lower().endswith(".ttc"):
                return os.path.join(d, fname)
    return None

def _load_font(size):
    path = _find_font("Helvetica.ttc")
    try:
        if path: return ImageFont.truetype(path, size)
    except: pass
    return ImageFont.load_default()

def _draw_wrap(draw, x, y, text, font, color, max_w, spacing=2):
    lines = []
    for para in text.split("\n"):
        words = para.split(" ")
        cur = ""
        for w in words:
            test = cur + (" " if cur else "") + w
            bb = draw.textbbox((0,0), test, font=font)
            if (bb[2]-bb[0]) <= max_w: cur = test
            else:
                if cur: lines.append(cur)
                cur = w
        if cur: lines.append(cur)
    for line in lines:
        bb = draw.textbbox((0,0), line, font=font)
        h = bb[3]-bb[1]
        draw.text((x,y), line, fill=color, font=font)
        y += h + spacing
    return y

def _fit_font(draw, text, size, max_w):
    fnt = _load_font(size)
    while size > 6:
        bb = draw.textbbox((0,0), text, font=fnt)
        if (bb[2]-bb[0]) <= max_w: return fnt
        size -= 1
        fnt = _load_font(size)
    return fnt

def _generar_anverso_bytes(p):
    """Anverso — auto-escala el texto para ocupar toda la tarjeta."""
    img = Image.new("RGB", (CARD_W, CARD_H), WHITE)
    draw = ImageDraw.Draw(img)

    # Banda magenta delgada
    draw.rectangle([(0,0),(CARD_W,56)], fill=MAGENTA)
    draw.text((12,8), "TARJETA DE EMERGENCIA", fill=WHITE, font=_load_font(17))
    draw.text((12,32), "Dr. Walter Garcia  |  Ced. 11466818", fill=WHITE, font=_load_font(10))
    y0 = 64

    # Nombre — tan grande como quepa en el ancho
    nombre = (p.nombre + " " + (p.apellidos or "")).upper()
    for sz in range(34, 16, -1):
        bb = draw.textbbox((0,0), nombre, font=_load_font(sz))
        if bb[2] - bb[0] <= CARD_W - 24:
            break
    draw.text((12, y0), nombre, fill=DARK_GRAY, font=_load_font(sz))
    nombre_h = draw.textbbox((0,0), nombre, font=_load_font(sz))[3] - draw.textbbox((0,0), nombre, font=_load_font(sz))[1]
    y = y0 + nombre_h + 6

    # Edad + Sangre
    linea = f"Edad: {p.edad} años"
    if hasattr(p,'tipo_sangre') and p.tipo_sangre:
        linea += "  |  " + str(p.tipo_sangre)
    draw.text((12, y), linea, fill=(80,80,80), font=_load_font(15))
    edad_h = draw.textbbox((0,0), linea, font=_load_font(15))[3] - draw.textbbox((0,0), linea, font=_load_font(15))[1]
    y += edad_h + 4

    # Preparar secciones
    secciones = []
    if p.alergias:
        secciones.append(("ALERGIAS", p.alergias, RED_ALERT))
    meds = [m for m in p.medications if m.activo]
    if meds:
        txt = " | ".join(f"{m.nombre}" for m in meds)
        secciones.append(("MEDICACION", txt, BLUE_INFO))
    if p.diagnosticos:
        secciones.append(("DX", p.diagnosticos, DARK_GRAY))

    if secciones:
        # Espacio disponible para todas las secciones + contacto
        espacio_total = CARD_H - y - 22  # 22px para contacto al fondo
        num_sec = len(secciones)
        
        # Cada sección: label_height + content_height
        # label usa font 15, approx 18px
        sec_label_h = 18
        espacio_contenido = espacio_total - num_sec * sec_label_h
        altura_content = max(30, espacio_contenido // num_sec)
        
        max_width = CARD_W - 24

        for label, texto, color in secciones:
            if y + sec_label_h + 10 > CARD_H - 22:
                break
            
            # Label
            draw.text((12, y), label, fill=color, font=_load_font(15))
            y += sec_label_h

            # Encontrar el font size óptimo que llene el espacio
            texto_plano = texto
            mejor_size = 10
            for sz in range(24, 10, -1):
                fnt = _load_font(sz)
                lh = draw.textbbox((0,0), "Ay", font=fnt)[3] - draw.textbbox((0,0), "Ay", font=fnt)[1]
                # Simular wrapping
                palabras = texto_plano.split()
                lineas = []
                cur = ""
                for w in palabras:
                    test = cur + (" " if cur else "") + w
                    bb = draw.textbbox((0,0), test, font=fnt)
                    if bb[2] - bb[0] <= max_width:
                        cur = test
                    else:
                        if cur:
                            lineas.append(cur)
                        cur = w
                if cur:
                    lineas.append(cur)
                
                total_h = len(lineas) * lh + (len(lineas) - 1) * 2
                if total_h <= altura_content:
                    mejor_size = sz
                    # Dibujar
                    for i, ln in enumerate(lineas):
                        draw.text((12, y + i * (lh + 2)), ln, fill=color, font=_load_font(sz))
                    break
            
            # Avanzar y
            y += altura_content + 2

    # Contacto pegado al borde inferior
    if p.telefono:
        y = CARD_H - 20
        draw.line([(12,y-2),(CARD_W-12,y-2)], fill=ORANGE, width=1)
        contacto = f"{p.nombre} {(p.apellidos or '')}: {p.telefono}"
        for sz in range(16, 9, -1):
            bb = draw.textbbox((0,0), contacto, font=_load_font(sz))
            if bb[2] - bb[0] <= CARD_W - 24:
                break
        draw.text((12, y), contacto, fill=ORANGE, font=_load_font(sz))

    draw.rectangle([(0,0),(CARD_W-1,CARD_H-1)], outline=(160,160,160), width=1)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return b64

def _generar_html_qr(p):
    """HTML ultra-compacto para el QR del reverso."""
    nombre = f"{p.nombre} {p.apellidos or ''}"
    edad = str(p.edad)
    tsangre = getattr(p,'tipo_sangre','') or ''
    alergias = (p.alergias or '').strip().replace(";","<br>")
    meds = "; ".join(f"{m.nombre} {m.dosis or ''}" for m in p.medications if m.activo)
    dx = (p.diagnosticos or '').strip().replace(";"," · ")
    contacto = f"{p.nombre}: {p.telefono}" if p.telefono else ""
    notas = (getattr(p,'antecedentes','') or '').strip()

    sec = ""
    if tsangre or edad:
        sec += f"<p>"
        if tsangre: sec += f"🩸{tsangre} "
        if edad: sec += f"🎂{edad}años"
        sec += "</p>"
    if alergias:
        sec += f"<div style=background:#fdd;border-left:4px solid red;padding:8px;margin:6px0;border-radius:6px><b style=color:red>🔴Alergias</b><br>{alergias}</div>"
    if meds:
        sec += f"<div style=background:#fff;padding:8px;margin:6px0;border-radius:6px><b style=color:#1E64B4>💊Medicación</b><br>{meds}</div>"
    if dx:
        sec += f"<div style=background:#fff;padding:8px;margin:6px0;border-radius:6px><b>🏥Diagnósticos</b><br>{dx}</div>"
    if contacto:
        sec += f"<div style=background:#fff;border-left:4px solid orange;padding:8px;margin:6px0;border-radius:6px><b style=color:orange>📞Contacto</b><br>{contacto}</div>"
    if notas:
        sec += f"<div style=background:#fff;padding:8px;margin:6px0;border-radius:6px><b>📋Notas</b><br><small>{notas[:200]}</small></div>"

    today = date.today().strftime("%B %Y")
    return f"<!DOCTYPE html><html lang=es><meta charset=UTF-8><meta name=viewport content=width=device-width,initial-scale=1><title>Emergencia</title><body style=font:-apple-system,sans-serif;padding:12px;background:#eee;color:#222;margin:0><div style=background:#D6007A;color:#fff;padding:10px;border-radius:8px;margin-bottom:10px><h1 style=margin:0;font-size:20px>🆘Emergencia</h1><p style=margin:3px0 0;font-size:11px;opacity:.9>Dr.Walter García · Céd.11466818</p></div><h2 style=font-size:17px;margin:0 0 6px>{nombre.upper()}</h2>{sec}<p style=text-align:center;font-size:9px;color:#999;margin-top:12px>Dr.Walter García · {today}</p>"

def _generar_reverso_bytes(p):
    """Genera el reverso con QR data URI y devuelve bytes PNG + base64."""
    img = Image.new("RGB", (CARD_W, CARD_H), WHITE)
    draw = ImageDraw.Draw(img)
    f_title = _load_font(12); f_small = _load_font(11)

    draw.text((14,12), "📱 ESCANEA CON TU CÁMARA", fill=MAGENTA, font=f_title)
    draw.text((14,32), "Abre la cámara del iPhone y apunta al código QR.", fill=DARK_GRAY, font=f_small)
    draw.text((14,48), "Se abrirá tu información médica automáticamente.", fill=DARK_GRAY, font=f_small)

    html = _generar_html_qr(p)
    b64_html = base64.b64encode(html.encode()).decode()
    data_uri = "data:text/html;base64," + b64_html

    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=4, border=1)
    qr.add_data(data_uri)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")

    qs = qr_img.width; qx = (CARD_W-qs)//2; qy = CARD_H-qs-14
    if qy < 70:
        qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=3, border=1)
        qr.add_data(data_uri); qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
        qs = qr_img.width; qx = (CARD_W-qs)//2; qy = CARD_H-qs-14
    img.paste(qr_img, (qx, qy))
    if qy+qs+14 < CARD_H:
        draw.text((qx, qy+qs+4), "Escanea con la cámara 📱", fill=(160,160,160), font=_load_font(8))
    draw.rectangle([(0,0),(CARD_W-1,CARD_H-1)], outline=(200,200,200), width=1)

    buf = io.BytesIO()
    img.save(buf, "PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    return b64

@app.route("/paciente/<int:id>/tarjeta-emergencia")
@login_required
def tarjeta_emergencia(id):
    """Muestra la tarjeta de emergencia del paciente (anverso + reverso)."""
    p = Patient.query.get_or_404(id)
    nombre = f"{p.nombre} {p.apellidos or ''}"
    try:
        anverso_b64 = _generar_anverso_bytes(p)
        reverso_b64 = _generar_reverso_bytes(p)
        front_src = "data:image/png;base64," + anverso_b64
        back_src = "data:image/png;base64," + reverso_b64
    except Exception as e:
        import traceback; traceback.print_exc()
        return f"<h2>Error generando tarjeta</h2><pre>{e}</pre>"

    html = f'''{{% with messages = get_flashed_messages(with_categories=true) %}}{{% if messages %}}{{% for category, message in messages %}}<div class="alert-{{{{category}}}}">{{{{message}}}}</div>{{% endfor %}}{{% endif %}}{{% endwith %}}
<div class="header-bar">
  <h1>🆘 Tarjeta de Emergencia</h1>
  <div class="sub">{nombre}</div>
  <a href="/paciente/{id}" class="btn btn-outline">← Volver al expediente</a>
</div>
<div style="display:flex;flex-wrap:wrap;gap:2rem;justify-content:center;align-items:flex-start">
  <div class="card" style="text-align:center;padding:1rem;flex:0 1 auto">
    <h2 style="margin-bottom:0.5rem">Anverso</h2>
    <img src="{front_src}" style="width:100%;max-width:1011px;border:1px solid #ccc;border-radius:8px" alt="Anverso tarjeta">
  </div>
  <div class="card" style="text-align:center;padding:1rem;flex:0 1 auto">
    <h2 style="margin-bottom:0.5rem">Reverso (QR)</h2>
    <img src="{back_src}" style="width:100%;max-width:1011px;border:1px solid #ccc;border-radius:8px" alt="Reverso QR">
  </div>
</div>
<div style="display:flex;gap:0.5rem;justify-content:center;margin-top:1rem;flex-wrap:wrap">
  <button onclick="window.print()" class="btn btn-primary">🖨️ Imprimir</button>
  <a href="{front_src}" download="tarjeta_{id}_anverso.png" class="btn btn-outline">⬇ Descargar Anverso</a>
  <a href="{back_src}" download="tarjeta_{id}_reverso.png" class="btn btn-outline">⬇ Descargar Reverso</a>
</div>
<style>
@media print{{.sidebar,.header-bar a:not([download]),button{{display:none!important}}.card{{break-inside:avoid}}}}
</style>'''
    return render(html, f"Tarjeta Emergencia - {nombre}")

if __name__ == "__main__":
    print("Integral Health v2.0 - Completo")
    print("http://0.0.0.0:5051")
    print("admin/admin123 - doctor/doctor123")
    app.run(host="0.0.0.0", port=5051, debug=True)
