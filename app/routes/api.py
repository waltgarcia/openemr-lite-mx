"""API endpoints and prescription validation public page"""
from flask import Blueprint, request, jsonify
from flask_login import login_required
from app.models import Prescription, Patient, CIE10

api_bp = Blueprint('api', __name__, url_prefix='')


@api_bp.route("/validar/<folio>")
def validar_receta(folio):
    """Public page to validate a prescription by folio"""
    r = Prescription.query.filter_by(folio=folio).first()
    if not r:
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
        items += '<tr><td>' + str(i.medicamento) + '</td><td>' + str(i.dosis or '') + '</td><td>' + str(i.frecuencia or '') + '</td><td>' + str(i.via or '') + '</td><td>' + str(i.duracion or '') + '</td></tr>'
    from datetime import date
    vigente = '✅ VIGENTE' if (not r.valida_hasta or r.valida_hasta >= date.today()) else '❌ VENCIDA'
    color = '#2e7d32' if 'VIGENTE' in vigente else '#c62828'

    html = '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
    html += 'body{font-family:sans-serif;display:flex;justify-content:center;align-items:center;min-height:100vh;background:#f0f2f5;margin:0;padding:1rem}'
    html += '.card{background:white;border-radius:12px;padding:2rem;max-width:500px;width:100%;box-shadow:0 2px 10px rgba(0,0,0,.1)}'
    html += 'h1{color:#1a1a2e;margin:0 0 0.3rem 0;font-size:1.2rem}'
    html += '.badge{display:inline-block;padding:0.3rem 0.8rem;border-radius:20px;font-size:0.8rem;font-weight:600;margin-bottom:1rem}'
    html += 'table{width:100%;border-collapse:collapse;font-size:0.8rem;margin-top:0.5rem}'
    html += 'th{background:#1a1a2e;color:white;padding:0.2rem;text-align:left;font-size:0.65rem}'
    html += 'td{padding:0.2rem;border-bottom:1px solid #eee}'
    html += '.label{color:#888;font-size:0.7rem}.footer{text-align:center;font-size:0.6rem;color:#aaa;margin-top:1rem}'
    html += '</style></head><body>'
    html += '<div class="card"><div class="badge" style="background:' + color + '15;color:' + color + '">' + vigente + '</div>'
    html += '<h1>Receta: ' + str(r.folio) + '</h1>'
    html += '<p><span class="label">Paciente:</span> ' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</p>'
    html += '<p><span class="label">Medico:</span> ' + medico + ' (Ced. ' + cedula + ')</p>'
    html += '<p><span class="label">Emision:</span> ' + r.created_at.strftime('%d/%m/%Y') + ' | <span class="label">Valida hasta:</span> ' + str(r.valida_hasta or 'Indefinido') + '</p>'
    if items:
        html += '<table><thead><tr><th>Medicamento</th><th>Dosis</th><th>Frec</th><th>Via</th><th>Dur</th></tr></thead><tbody>' + items + '</tbody></table>'
    html += '<div class="footer">Validado por OpenEMR Lite</div></div></body></html>'
    return html
