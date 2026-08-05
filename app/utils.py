"""Utility functions for Integral Health"""
import os
import secrets
from flask import render_template, session, request, flash, redirect, url_for, current_app
from flask_login import current_user
from datetime import datetime


def render_content(content_block, title="Integral Health"):
    """Render a content block wrapped in the base template.

    Allows inline HTML routes to work without having to create a template
    file for every single route. The content_block is inserted into
    base.html's {% block content %}.
    """
    return render_template("base.html", content=content_block, title=title)


def require_permission(perm):
    """Decorator: require a specific permission to access a route."""
    from functools import wraps
    from flask import redirect, url_for, flash

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('auth.login'))
            if current_user.has_permission('all'):
                return f(*args, **kwargs)
            if not current_user.has_permission(perm):
                flash('Sin permiso', 'error')
                return redirect(url_for('dashboard.dashboard'))
            return f(*args, **kwargs)
        return wrapper
    return decorator


# ── CSRF Protection (lightweight, no Flask-WTF) ────────────────────────────

def generate_csrf_token() -> str:
    """Generate a CSRF token and store it in the session."""
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']


def validate_csrf() -> bool:
    """Validate the CSRF token from the request form."""
    token = request.form.get('_csrf_token')
    if not token:
        return False
    stored = session.get('_csrf_token')
    if not stored:
        return False
    return secrets.compare_digest(stored, token)


def csrf_input() -> str:
    """Return a hidden input HTML element with the CSRF token."""
    token = generate_csrf_token()
    return f'<input type="hidden" name="_csrf_token" value="{token}">'


def csrf_protect():
    """Decorator to protect a POST route with CSRF validation."""
    from functools import wraps

    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if request.method == "POST":
                if not validate_csrf():
                    flash('Token de seguridad invalido. Intenta de nuevo.', 'error')
                    return redirect(request.url)
            return f(*args, **kwargs)
        return wrapper
    return decorator


# ── Seguimiento: auto-log helper ─────────────────────────────────────

def append_seguimiento(patient, texto):
    """Append a timestamped line to a patient's notas_seguimiento log."""
    from datetime import datetime
    now = datetime.now().strftime('%d/%m/%Y %H:%M')
    entry = '\n[' + now + '] ' + texto
    current = patient.notas_seguimiento or ''
    patient.notas_seguimiento = (current + entry).strip()
