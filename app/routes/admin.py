"""Admin routes - Users, CIE-10 management & Cédula Profesional validation"""
import html
from flask import Blueprint, request, redirect, url_for, flash, jsonify, session
from app.utils import generate_csrf_token
from flask_login import login_required, current_user
from app.extensions import db
from app.models import User, Role, CIE10
from app.utils import render_content, require_permission, generate_csrf_token, validate_csrf
from app.telemetry import is_enabled, set_enabled, get_status
from app.cedula_validator import (
    validar_cedula,
    verificar_usuario,
    enlace_verificacion_sep,
    html_resultado_validacion,
)
from datetime import datetime

admin_bp = Blueprint('admin', __name__, url_prefix='')


@admin_bp.route("/admin/usuarios")
@login_required
@require_permission('all')
def admin_usuarios():
    users = User.query.all()
    rows = ''
    for u in users:
        badge = ''
        if u.cedula:
            if u.cedula_verificada:
                badge = '<span class="badge badge-active" title="Verificada SEP: ' + str(u.titulo_profesional or '') + '">✓</span>'
            else:
                badge = '<span class="badge badge-pending">Pendiente</span>'
        rows += '<tr>'
        rows += '<td>' + str(u.username) + '</td>'
        rows += '<td>' + str(u.nombre or '') + '</td>'
        rows += '<td>' + str(u.cedula or '') + ' ' + badge + '</td>'
        rows += '<td>' + (u.role.name if u.role else '') + '</td>'
        rows += '<td>' + ('Activo' if u.is_active else 'Inactivo') + '</td>'
        rows += '<td class="flex">'
        if u.cedula and not u.cedula_verificada:
            rows += '<a href="' + url_for('admin.admin_verificar_cedula', user_id=u.id) + '" class="btn btn-sm btn-info">Verificar</a>'
        elif u.cedula and u.cedula_verificada:
            rows += '<a href="' + url_for('admin.admin_verificar_cedula', user_id=u.id) + '" class="btn btn-sm btn-outline">Ver</a>'
        rows += '</td></tr>'
    html = '<div class="header-bar"><h1>Usuarios</h1><a href="' + url_for('admin.admin_usuario_nuevo') + '" class="btn btn-primary">+ Nuevo</a></div>'
    html += '<div class="card"><p style="font-size:0.82rem;color:#666;margin-bottom:0.5rem">Las cédulas se verifican contra el Registro Nacional de Profesionistas de la SEP.</p>'
    html += '<table><thead><tr><th>Usuario</th><th>Nombre</th><th>Cédula</th><th>Rol</th><th>Estado</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html)


@admin_bp.route("/admin/usuario/nuevo", methods=["GET", "POST"])
@login_required
@require_permission('all')
def admin_usuario_nuevo():
    roles_opts = ''.join('<option value="' + str(r.id) + '">' + r.name + '</option>' for r in Role.query.all())
    if request.method == "POST":
        if not validate_csrf():
            flash('Token de seguridad invalido', 'error')
            return redirect(url_for('admin.admin_usuarios'))
        u = User(username=request.form['username'], nombre=request.form.get('nombre'),
                 cedula=request.form.get('cedula'), role_id=request.form.get('role_id'))
        u.set_password(request.form['password'])

        # Auto-verificar cédula si se proporcionó
        cedula_val = request.form.get('cedula', '').strip()
        if cedula_val:
            resultado = validar_cedula(cedula_val)
            if resultado["valida"] and resultado["datos"]:
                datos = resultado["datos"]
                u.titulo_profesional = datos["titulo"]
                u.institucion_cedula = datos["institucion"]
                u.cedula_verificada = True
                u.fecha_verificacion = datetime.utcnow()

        db.session.add(u)
        db.session.commit()
        flash('Usuario creado' + (' con cédula verificada' if u.cedula_verificada else ''), 'success')
        return redirect(url_for('admin.admin_usuarios'))

    csrf = f'<input type="hidden" name="_csrf_token" value="{generate_csrf_token()}">'
    html = '<div class="header-bar"><h1>Nuevo Usuario</h1></div>'
    html += '<div class="card"><form method="POST">' + csrf + '<div class="grid-2">'
    html += '<div><label>Usuario</label><input name="username" required placeholder="ej: dr.perez"></div>'
    html += '<div><label>Nombre completo</label><input name="nombre" placeholder="Dr. Juan Pérez"></div>'
    html += '<div><label>Cédula Profesional</label><input name="cedula" id="cedula_input" placeholder="12345678 (se verificará contra SEP)">'
    html += '<div id="cedula_status" style="font-size:0.78rem;margin-top:-0.3rem"></div></div>'
    html += '<div><label>Rol</label><select name="role_id" required>' + roles_opts + '</select></div>'
    html += '<div><label>Contraseña</label><input type="password" name="password" required></div>'
    html += '</div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/admin/usuarios" class="btn btn-outline">Cancelar</a></div></form></div>'
    # Script para verificación AJAX de cédula en tiempo real
    html += '''<script>
let cedTimeout;
document.getElementById('cedula_input').addEventListener('input', function() {
    clearTimeout(cedTimeout);
    var val = this.value.trim();
    var status = document.getElementById('cedula_status');
    if (val.length < 5) { status.innerHTML = ''; return; }
    cedTimeout = setTimeout(function() {
        status.innerHTML = '<span style="color:#888">Verificando...</span>';
        fetch('/api/validar-cedula?cedula=' + encodeURIComponent(val))
            .then(r => r.json())
            .then(d => {
                if (d.valida) {
                    status.innerHTML = '<span style="color:#2e7d32">✓ ' + d.titulo + ' - ' + d.institucion + '</span>';
                } else {
                    status.innerHTML = '<span style="color:#c62828">' + (d.error || 'No encontrada') + '</span>';
                }
            })
            .catch(function() { status.innerHTML = '<span style="color:#888">No se pudo verificar automáticamente</span>'; });
    }, 800);
});
</script>'''
    return render_content(html)


@admin_bp.route("/admin/verificar-cedula/<int:user_id>")
@login_required
@require_permission('all')
def admin_verificar_cedula(user_id):
    u = User.query.get_or_404(user_id)

    # Si ya está verificada, mostrar info
    if u.cedula_verificada and u.titulo_profesional:
        html = '<div class="header-bar"><h1>Cédula: ' + str(u.nombre or u.username) + '</h1>'
        html += '<a href="/admin/usuarios" class="btn btn-outline">← Usuarios</a></div>'
        html += '<div class="card"><h2>Cedula Verificada</h2>'
        html += '<p><strong>Número:</strong> ' + str(u.cedula) + '</p>'
        html += '<p><strong>Título:</strong> ' + str(u.titulo_profesional) + '</p>'
        html += '<p><strong>Institución:</strong> ' + str(u.institucion_cedula or '—') + '</p>'
        html += '<p><strong>Verificada:</strong> ' + (u.fecha_verificacion.strftime('%d/%m/%Y %H:%M') if u.fecha_verificacion else '—') + '</p>'
        html += '</div>'
        return render_content(html)

    if not u.cedula:
        flash('El usuario no tiene cédula registrada', 'error')
        return redirect(url_for('admin.admin_usuarios'))

    # Verificar contra SEP
    resultado = verificar_usuario(u)

    html = '<div class="header-bar"><h1>Verificar Cédula: ' + str(u.nombre or u.username) + '</h1>'
    html += '<a href="/admin/usuarios" class="btn btn-outline">← Usuarios</a></div>'
    html += '<div class="card">'

    if resultado["valida"] and resultado["datos"]:
        # Verificación exitosa vía Solr
        html += html_resultado_validacion(resultado)
    else:
        # No se pudo verificar automáticamente
        msg = resultado.get("error", "No se pudo verificar la cédula")
        html += '<div class="flash flash-error">' + msg + '</div>'
        html += '<p style="margin-top:0.5rem">Opciones:</p>'
        html += '<ul style="margin-left:1.5rem;line-height:1.8">'
        html += '<li><a href="' + enlace_verificacion_sep(u.cedula) + '" target="_blank" class="btn btn-sm btn-outline" rel="noopener">🔍 Verificar en portal SEP</a> (abre nueva ventana)</li>'
        html += '<li>O marcar como verificada manualmente:</li>'
        html += '</ul>'
        html += '<form method="POST" action="' + url_for('admin.admin_marcar_verificada', user_id=u.id) + '" style="margin-top:0.5rem;border-top:1px solid #eee;padding-top:1rem">'
        html += '<div class="grid-2">'
        html += '<div><label>Título profesional</label><input name="titulo" placeholder="MEDICO CIRUJANO"></div>'
        html += '<div><label>Institución</label><input name="institucion" placeholder="UNIVERSIDAD ..."></div>'
        html += '</div>'
        html += '<button class="btn btn-primary">✓ Marcar como Verificada</button></form>'

    html += '</div>'
    return render_content(html)


@admin_bp.route("/admin/marcar-verificada/<int:user_id>", methods=["POST"])
@login_required
@require_permission('all')
def admin_marcar_verificada(user_id):
    u = User.query.get_or_404(user_id)
    u.titulo_profesional = request.form.get('titulo', u.titulo_profesional or 'Verificado manualmente')
    u.institucion_cedula = request.form.get('institucion', '')
    u.cedula_verificada = True
    u.fecha_verificacion = datetime.utcnow()
    db.session.commit()
    flash('Cédula marcada como verificada manualmente', 'success')
    return redirect(url_for('admin.admin_usuarios'))


# ── API endpoint para validación AJAX ──────────────────────────────────────
@admin_bp.route("/api/validar-cedula")
@login_required
def api_validar_cedula():
    """Endpoint JSON para validación en tiempo real desde formularios."""
    cedula = request.args.get('cedula', '').strip()
    if not cedula:
        return jsonify({"valida": False, "error": "Sin cédula"})

    resultado = validar_cedula(cedula)
    if resultado["valida"] and resultado["datos"]:
        return jsonify({
            "valida": True,
            "titulo": resultado["datos"]["titulo"],
            "institucion": resultado["datos"]["institucion"],
            "nombre": resultado["datos"]["nombre_completo"],
            "es_salud": resultado["datos"].get("es_salud", False),
        })
    else:
        return jsonify({
            "valida": False,
            "error": resultado.get("error", "No encontrada"),
        })


# ── Analytics / Telemetria ────────────────────────────────────────────────
@admin_bp.route("/admin/analytics")
@login_required
@require_permission('all')
def admin_analytics():
    status = get_status()
    enabled = is_enabled()

    html = '<div class="header-bar"><h1>Telemetria del sistema</h1></div>'
    html += '<div class="card">'
    html += '<p style="margin-bottom:1rem;font-size:0.9rem">'
    html += 'Este proyecto se mejora con la participacion de sus usuarios. '
    html += 'Las estadisticas de uso nos ayudan a entender que modulos son mas '
    html += 'utiles y a priorizar mejoras. '
    html += '<strong>Ningun dato de pacientes se comparte.</strong>'
    html += '</p>'
    html += '<form method="POST" action="' + url_for('admin.admin_analytics_toggle') + '">'
    html += '<input type="hidden" name="_csrf_token" value="' + generate_csrf_token() + '">'
    if enabled:
        html += '<p><span class="badge badge-active">Activado</span> Las estadisticas se envian una vez al dia.</p>'
        html += '<button class="btn btn-warning" name="action" value="disable">Desactivar telemetria</button>'
    else:
        html += '<p><span class="badge badge-pending">Desactivado</span> No se envian datos.</p>'
        html += '<button class="btn btn-success" name="action" value="enable">Activar telemetria y ayudar al proyecto</button>'
    html += '</form>'
    html += '</div>'

    # Que se recolecta
    html += '<div class="card"><h2>Datos que se recolectan (solo si activas la opcion)</h2><ul style="margin:0.5rem 0 0 1.5rem;line-height:1.8">'
    for item in status["data_collected"]:
        html += '<li>' + item + '</li>'
    html += '</ul></div>'

    html += '<div class="card"><h2>Datos que NO se recolectan</h2><ul style="margin:0.5rem 0 0 1.5rem;line-height:1.8">'
    for item in status["data_not_collected"]:
        html += '<li>' + item + '</li>'
    html += '</ul></div>'

    html += '<div class="card"><p style="font-size:0.78rem;color:#888">'
    html += 'ID de instalacion: <code>' + status["installation_id"][:8] + '...</code>'
    html += '</p></div>'

    return render_content(html)


@admin_bp.route("/admin/analytics/toggle", methods=["POST"])
@login_required
@require_permission('all')
def admin_analytics_toggle():
    if not validate_csrf():
        flash('Token de seguridad invalido', 'error')
        return redirect(url_for('admin.admin_analytics'))
    action = request.form.get('action')
    if action == 'enable':
        set_enabled(True)
        flash('Telemetria activada. Gracias por contribuir al proyecto.', 'success')
    else:
        set_enabled(False)
        flash('Telemetria desactivada.', 'success')
    return redirect(url_for('admin.admin_analytics'))


# ── CIE-10 ─────────────────────────────────────────────────────────────────
@admin_bp.route("/admin/cie10")
@login_required
def admin_cie10():
    q = request.args.get('q', '')
    codes = CIE10.query.filter(CIE10.codigo.contains(q) | CIE10.descripcion.contains(q)).order_by(CIE10.codigo).all() if q else CIE10.query.order_by(CIE10.codigo).all()
    rows = ''
    for c in codes:
        rows += '<tr><td>' + c.codigo + '</td><td>' + c.descripcion[:100] + '</td><td>' + str(c.categoria or '') + '</td></tr>'
    if not rows: rows = '<tr><td colspan="3" class="empty">Sin resultados</td></tr>'
    from html import escape as h_escape
    html_out = '<div class="header-bar"><h1>CIE-10</h1><form method="GET" class="flex"><input type="text" name="q" value="' + h_escape(q) + '" placeholder="Buscar..." style="width:250px"><button class="btn btn-sm">Buscar</button></form></div>'
    html_out += '<div class="card"><p>' + str(len(codes)) + ' codigos</p><table><thead><tr><th>Codigo</th><th>Descripcion</th><th>Categoria</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html_out)


# ── Mi Perfil ──────────────────────────────────────────────────────────
@admin_bp.route("/mi-perfil", methods=["GET", "POST"])
@login_required
def mi_perfil():
    if request.method == "POST":
        current_user.nombre = request.form.get('nombre', current_user.nombre)
        current_user.cedula = request.form.get('cedula', current_user.cedula)
        current_user.telefono = request.form.get('telefono', '')
        current_user.direccion_consultorio = request.form.get('direccion', '')
        current_user.email = request.form.get('email', current_user.email)
        db.session.commit()

        # Handle logo upload
        logo_file = request.files.get('logo')
        if logo_file and logo_file.filename:
            import re
            if re.search(r'\.(png|jpg|jpeg)$', logo_file.filename, re.I):
                from pathlib import Path
                logo_path = Path(__file__).resolve().parent.parent.parent / 'static' / 'img' / 'logo.png'
                logo_path.parent.mkdir(parents=True, exist_ok=True)
                logo_file.save(str(logo_path))
                flash('Logo actualizado', 'success')

        flash('Perfil actualizado', 'success')
        return redirect('/mi-perfil')

    tel = current_user.telefono or ''
    dir_ = current_user.direccion_consultorio or ''
    logo_msg = ''
    from pathlib import Path as _Path
    if (_Path(__file__).resolve().parent.parent.parent / 'static' / 'img' / 'logo.png').exists():
        logo_msg = '<div style="color:#888;font-size:0.8rem">Logo actual cargado</div>'

    html = '<div class="header-bar"><h1>Mi Perfil</h1></div>' + logo_msg
    html += '<div class="card"><form method="POST" enctype="multipart/form-data">'
    html += '<div class="grid-2">'
    html += '<div><label>Nombre</label><input name="nombre" value="' + str(current_user.nombre or '') + '"></div>'
    html += '<div><label>Cedula Profesional</label><input name="cedula" value="' + str(current_user.cedula or '') + '"></div>'
    html += '<div><label>Telefono</label><input name="telefono" value="' + tel + '"></div>'
    html += '<div><label>Email</label><input name="email" value="' + str(current_user.email or '') + '"></div>'
    html += '<div style="grid-column:span 2"><label>Direccion del consultorio</label><textarea name="direccion" rows="2">' + dir_ + '</textarea></div>'
    html += '<div style="grid-column:span 2"><label>Logo (PNG/JPG)</label><input type="file" name="logo" accept="image/png,image/jpeg"></div>'
    html += '</div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar cambios</button>'
    html += '<a href="/" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html, 'Mi Perfil')
