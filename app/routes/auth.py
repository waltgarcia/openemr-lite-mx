"""Authentication routes"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required
from app.models import User

auth_bp = Blueprint('auth', __name__, url_prefix='')


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        # CSRF validation
        from app.utils import validate_csrf
        if not validate_csrf():
            return render_template('login.html', error='Token de seguridad invalido')
        user = User.query.filter_by(username=request.form['username']).first()
        if user and user.check_password(request.form['password']):
            login_user(user)
            return redirect(url_for('dashboard.dashboard'))
        return render_template('login.html', error='Usuario o contraseña incorrectos')
    return render_template('login.html')


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    # Clear session
    session.clear()
    return redirect(url_for('auth.login'))
