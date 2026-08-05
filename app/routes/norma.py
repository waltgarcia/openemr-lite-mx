"""NOM-004 Compliance module routes"""
from flask import Blueprint, request
from flask_login import login_required
from app.extensions import db
from app.models import FacilityType, NormRequirement
from app.utils import render_content

norma_bp = Blueprint('norma', __name__, url_prefix='')


def _norma_nav(active):
    types = FacilityType.query.order_by(FacilityType.id).all()
    nav = '<div class="flex" style="margin-bottom:1rem;flex-wrap:wrap;gap:0.3rem">'
    nav += '<a href="/norma" class="btn ' + ('btn-primary' if active == 'resumen' else 'btn-outline') + '">Resumen</a>'
    for t in types:
        nav += '<a href="/norma/' + t.code + '" class="btn ' + ('btn-primary' if active == t.code else 'btn-outline') + ' btn-sm">' + t.name + '</a>'
    nav += '</div>'
    return nav


def _cat_badge(cat):
    colors = {'guarda': '#1565c0', 'general': '#2e7d32', 'hospitalizacion': '#e65100', 'consulta': '#6a1b9a',
              'quirurgico': '#c62828', 'egreso': '#00838f', 'contenido': '#4a148c', 'criterios': '#37474f',
              'urgencias': '#d32f2f', 'evolucion': '#1976d2', 'referencia': '#f57c00', 'interconsulta': '#388e3c',
              'preoperatoria': '#7b1fa2', 'preanestesica': '#0097a7', 'postoperatoria': '#c2185b',
              'postanestesica': '#455a64', 'papel': '#1565c0', 'generales': '#2e7d32', 'mobiliario': '#1565c0',
              'equipo': '#2e7d32', 'instrumental': '#e65100', 'varios': '#6a1b9a', 'infraestructura': '#c62828'}
    c = colors.get(cat, '#888')
    return '<span style="background:' + c + ';color:white;padding:0.1rem 0.4rem;border-radius:4px;font-size:0.6rem;font-weight:600">' + cat + '</span>'


@norma_bp.route("/norma")
@login_required
def norma_resumen():
    types = FacilityType.query.order_by(FacilityType.id).all()
    cards = ''
    for t in types:
        req_count = NormRequirement.query.filter_by(facility_type_id=t.id).count()
        cards += '<div class="card"><h2>Sección ' + t.apendice + ' — ' + t.name + '</h2>'
        cards += '<p style="color:#666;font-size:0.8rem;margin-bottom:0.5rem">' + str(t.description) + '</p>'
        cards += '<div class="flex"><span class="badge badge-info">' + str(req_count) + ' requisitos</span></div></div>'
    total_reqs = NormRequirement.query.count()
    content = '<div class="header-bar"><h1>NOM-004-SSA3-2012</h1><div class="sub">Del expediente clínico — ' + str(total_reqs) + ' requisitos en total</div></div>'
    content += _norma_nav('resumen')
    content += cards
    return render_content(content, 'NOM-004 - Integral Health')


@norma_bp.route("/norma/<type_code>")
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
            rows += '<tr><td>' + r.code + '</td><td>' + r.description + '</td></tr>'
        blocks += '<div class="card"><h2>' + _cat_badge(cat) + ' ' + cat.capitalize() + '</h2>'
        blocks += '<table><thead><tr><th>Codigo</th><th>Requisito</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    content = '<div class="header-bar"><h1>Sección ' + ft.apendice + ': ' + ft.name + '</h1><div class="sub">' + str(ft.description) + '</div></div>'
    content += _norma_nav(ft.code)
    content += blocks
    return render_content(content, ft.name + ' - NOM-004')
