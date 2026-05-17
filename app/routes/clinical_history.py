"""Clinical History (HC) routes - NOM-004 Section 6"""
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required, current_user
from app.extensions import db
from app.models import Patient, ClinicalHistory, CIE10
from app.utils import render_content

clinical_history_bp = Blueprint('clinical_history', __name__, url_prefix='')


@clinical_history_bp.route("/hc/<int:pid>", methods=["GET", "POST"], endpoint="hc_new")
@login_required
def hc_new_fn(pid):
    p = Patient.query.get_or_404(pid)
    h = ClinicalHistory.query.filter_by(patient_id=pid).order_by(ClinicalHistory.created_at.desc()).first()
    if request.method == "POST":
        h = h or ClinicalHistory(patient_id=pid)
        fields = ["padecimiento_actual", "tiempo_evolucion", "forma_inicio", "sintomas_principales",
                   "ahf_diabetes", "ahf_hipertension", "ahf_cardiopatias", "ahf_cancer", "ahf_otros",
                   "app_diabetes", "app_hipertension", "app_cardiopatias", "app_quirurgicos", "app_alergias",
                   "app_transfusiones", "app_traumatismos", "app_otros",
                   "anp_tabaquismo", "anp_alcoholismo", "anp_drogas", "anp_actividad_fisica", "anp_alimentacion",
                   "anp_vivienda", "anp_ocupacion",
                   "ago_menarca", "ago_gestaciones", "ago_partos", "ago_abortos", "ago_cesareas", "ago_fum", "ago_metodo_plan",
                   "ias_general", "ias_cabeza", "ias_respiratorio", "ias_cardiovascular", "ias_digestivo",
                   "ias_genitourinario", "ias_muscular", "ias_piel",
                   "ef_tension_arterial", "ef_frecuencia_cardiaca", "ef_frecuencia_respiratoria", "ef_temperatura",
                   "ef_saturacion", "ef_peso", "ef_talla", "ef_imc",
                   "ef_cabeza_cuello", "ef_torax", "ef_abdomen", "ef_extremidades", "ef_neurologico", "ef_piel", "ef_otros",
                   "diagnosticos", "plan_tratamiento", "pronostico", "medico", "cedula", "lugar"]
        for f in fields:
            setattr(h, f, request.form.get(f, ""))
        h.cie10_codes = ",".join(request.form.getlist("cie10_codes"))
        h.completo = True
        if not h.id:
            db.session.add(h)
        db.session.commit()
        flash("Historia clinica guardada", "success")
        return redirect("/hc/" + str(pid) + "/ver")
    return _hc_form(p, h)


def _hc_form(p, h):
    pid = p.id

    def v(f):
        return str(getattr(h, f, "") or "") if h else ""

    sel = h.cie10_codes.split(",") if h and h.cie10_codes else []
    cie = ""
    for c in CIE10.query.order_by(CIE10.codigo).all():
        s = " selected" if c.codigo in sel else ""
        cie += '<option value="' + c.codigo + '"' + s + '>' + c.codigo + " - " + c.descripcion[:60] + "</option>"

    def inp(name, ph="", val=""):
        return '<input name="' + name + '" value="' + (v(name) or val) + '"' + (' placeholder="' + ph + '"' if ph else "") + '>'

    def sel_opts(name, opts, default=""):
        cur = v(name)
        return '<select name="' + name + '"><option value="">' + default + '</option>' + \
               ''.join('<option value="' + k + '"' + (" selected" if cur == k else "") + '>' + v + "</option>" for k, v in opts.items()) + '</select>'

    def ta(name, rows=3):
        return '<textarea name="' + name + '" rows="' + str(rows) + '">' + v(name) + '</textarea>'

    html = '<div class="header-bar"><h1>Historia Clinica</h1><div class="sub">' + p.nombre + " " + str(p.apellidos or "") + '</div><a href="/paciente/' + str(pid) + '" class="btn btn-outline">← Paciente</a></div>'
    html += '<form method="POST">'
    html += '<div class="card"><h2>1. Padecimiento Actual</h2><label>Padecimiento actual / Motivo de consulta</label>' + ta("padecimiento_actual")
    html += '<div class="grid-3"><div><label>Tiempo evolucion</label>' + inp("tiempo_evolucion", "Ej: 3 dias") + '</div>'
    html += '<div><label>Inicio</label>' + sel_opts("forma_inicio", {"subito": "Subito", "gradual": "Gradual"}) + '</div></div>'
    html += '<label>Sintomas principales</label>' + ta("sintomas_principales", 2) + '</div>'
    html += '<div class="card"><h2>2. Antecedentes Heredofamiliares</h2><div class="grid-3">'
    html += '<div><label>Diabetes</label>' + inp("ahf_diabetes") + '</div><div><label>Hipertension</label>' + inp("ahf_hipertension") + '</div>'
    html += '<div><label>Cardiopatias</label>' + inp("ahf_cardiopatias") + '</div><div><label>Cancer</label>' + inp("ahf_cancer") + '</div></div>'
    html += '<label>Otros</label>' + ta("ahf_otros", 2) + '</div>'
    html += '<div class="card"><h2>3. Antecedentes Personales Patologicos</h2><div class="grid-3">'
    html += '<div><label>Diabetes</label>' + sel_opts("app_diabetes", {"tipo1": "Tipo 1", "tipo2": "Tipo 2"}) + '</div>'
    html += '<div><label>Hipertension</label>' + sel_opts("app_hipertension", {"si": "Si", "controlada": "Controlada"}) + '</div>'
    html += '<div><label>Cardiopatias</label>' + inp("app_cardiopatias") + '</div>'
    html += '<div><label>Cirugias</label>' + inp("app_quirurgicos") + '</div><div><label>Alergias</label>' + inp("app_alergias") + '</div>'
    html += '<div><label>Transfusiones</label>' + inp("app_transfusiones") + '</div><div><label>Traumatismos</label>' + inp("app_traumatismos") + '</div></div>'
    html += '<label>Otros</label>' + ta("app_otros", 2) + '</div>'
    html += '<div class="card"><h2>4. Antecedentes No Patologicos</h2><div class="grid-3">'
    html += '<div><label>Tabaquismo</label>' + sel_opts("anp_tabaquismo", {"exfumador": "Exfumador", "fumador": "Fumador"}) + '</div>'
    html += '<div><label>Alcohol</label>' + sel_opts("anp_alcoholismo", {"ocasional": "Ocasional", "frecuente": "Frecuente"}) + '</div>'
    html += '<div><label>Drogas</label>' + sel_opts("anp_drogas", {"si": "Si"}) + '</div>'
    html += '<div><label>Actividad fisica</label>' + inp("anp_actividad_fisica") + '</div>'
    html += '<div><label>Ocupacion</label>' + inp("anp_ocupacion") + '</div><div><label>Vivienda</label>' + inp("anp_vivienda") + '</div></div>'
    html += '<label>Alimentacion</label>' + ta("anp_alimentacion", 2) + '</div>'
    html += '<div class="card"><h2>5. Antecedentes Gineco-Obstetricos</h2><div class="grid-3">'
    html += '<div><label>Menarca</label>' + inp("ago_menarca") + '</div>'
    html += '<div><label>G:</label> ' + inp("ago_gestaciones") + ' <label>P:</label> ' + inp("ago_partos") + '</div>'
    html += '<div><label>A:</label> ' + inp("ago_abortos") + ' <label>C:</label> ' + inp("ago_cesareas") + '</div>'
    html += '<div><label>FUM</label>' + inp("ago_fum") + '</div><div><label>Metodo planificacion</label>' + inp("ago_metodo_plan") + '</div></div></div>'
    html += '<div class="card"><h2>6. Interrogatorio por Aparatos y Sistemas</h2><div class="grid-2">'
    html += '<div><label>Estado general</label>' + ta("ias_general", 2) + '</div><div><label>Cabeza</label>' + ta("ias_cabeza", 2) + '</div>'
    html += '<div><label>Respiratorio</label>' + ta("ias_respiratorio", 2) + '</div><div><label>Cardiovascular</label>' + ta("ias_cardiovascular", 2) + '</div>'
    html += '<div><label>Digestivo</label>' + ta("ias_digestivo", 2) + '</div><div><label>Genitourinario</label>' + ta("ias_genitourinario", 2) + '</div>'
    html += '<div><label>Musculoesqueletico</label>' + ta("ias_muscular", 2) + '</div><div><label>Piel</label>' + ta("ias_piel", 2) + '</div></div></div>'
    html += '<div class="card"><h2>7. Exploracion Fisica</h2><div class="grid-3">'
    html += '<div><label>TA</label>' + inp("ef_tension_arterial", "120/80") + '</div><div><label>FC</label>' + inp("ef_frecuencia_cardiaca", "72") + '</div>'
    html += '<div><label>FR</label>' + inp("ef_frecuencia_respiratoria", "16") + '</div><div><label>T°</label>' + inp("ef_temperatura", "36.5") + '</div>'
    html += '<div><label>SpO2</label>' + inp("ef_saturacion", "98") + '</div><div><label>Peso</label>' + inp("ef_peso", "70") + '</div>'
    html += '<div><label>Talla</label>' + inp("ef_talla", "170") + '</div>'
    html += '<div><label>IMC</label><input name="ef_imc" id="ef_imc" value="' + v("ef_imc") + '" readonly></div></div>'
    html += '<div class="grid-2"><div><label>Cabeza y cuello</label>' + ta("ef_cabeza_cuello", 2) + '</div>'
    html += '<div><label>Torax</label>' + ta("ef_torax", 2) + '</div><div><label>Abdomen</label>' + ta("ef_abdomen", 2) + '</div>'
    html += '<div><label>Extremidades</label>' + ta("ef_extremidades", 2) + '</div><div><label>Neurologico</label>' + ta("ef_neurologico", 2) + '</div>'
    html += '<div><label>Piel</label>' + ta("ef_piel", 2) + '</div></div><label>Otros</label>' + ta("ef_otros", 2) + '</div>'
    html += '<div class="card"><h2>8. Diagnostico y Plan</h2>'
    html += '<label>Diagnosticos</label>' + ta("diagnosticos", 3)
    html += '<label>CIE-10</label><select name="cie10_codes" multiple size="3">' + cie + '</select>'
    html += '<label>Plan de tratamiento</label>' + ta("plan_tratamiento", 3)
    html += '<div class="grid-2"><div><label>Pronostico</label>' + sel_opts("pronostico", {"bueno": "Bueno", "reservado": "Reservado", "grave": "Grave", "fatal": "Fatal"}) + '</div>'
    html += '<div><label>Lugar</label>' + inp("lugar") + '</div></div>'
    html += '<div class="grid-2"><div><label>Medico</label><input name="medico" value="' + (v("medico") or current_user.nombre) + '"></div>'
    html += '<div><label>Cedula</label><input name="cedula" value="' + v("cedula") + '"></div></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar Historia Clinica</button><a href="/paciente/' + str(pid) + '" class="btn btn-outline">Cancelar</a></div></form>'
    html += '<script>document.getElementById("ef_peso")?.addEventListener("input",calcIMC);document.getElementById("ef_talla")?.addEventListener("input",calcIMC);function calcIMC(){var p=parseFloat(document.getElementById("ef_peso").value||0),t=parseFloat(document.getElementById("ef_talla").value||0)/100;if(p&&t)document.getElementById("ef_imc").value=(p/(t*t)).toFixed(1)}</script>'
    return render_content(html, "Historia Clinica")


@clinical_history_bp.route("/hc/<int:pid>/ver", endpoint="hc_view")
@login_required
def hc_view_fn(pid):
    p = Patient.query.get_or_404(pid)
    h = ClinicalHistory.query.filter_by(patient_id=pid).order_by(ClinicalHistory.created_at.desc()).first()
    if not h:
        return redirect("/hc/" + str(pid))

    def s(v, l=None):
        vv = str(v or "").strip()
        return (("<p><strong>" + l + ":</strong> " + vv + "</p>") if l else "<p>" + vv + "</p>") if vv else ""

    html = '<div class="header-bar"><h1>Historia Clinica</h1><div class="sub">' + p.nombre + " " + str(p.apellidos or "") + '</div>'
    html += '<a href="/hc/' + str(pid) + '" class="btn btn-warning">Editar</a>'
    html += '<a href="/paciente/' + str(pid) + '" class="btn btn-outline">← Paciente</a></div>'
    html += '<div class="card"><h2>1. Padecimiento Actual</h2>' + s(h.padecimiento_actual) + s(h.tiempo_evolucion, "Evolucion") + s(h.forma_inicio, "Inicio") + s(h.sintomas_principales, "Sintomas") + '</div>'
    html += '<div class="card"><h2>2. Antecedentes Heredofamiliares</h2>' + s(h.ahf_diabetes, "Diabetes") + s(h.ahf_hipertension, "HTA") + s(h.ahf_cardiopatias, "Cardiopatias") + s(h.ahf_cancer, "Cancer") + s(h.ahf_otros, "Otros") + '</div>'
    html += '<div class="card"><h2>3. APP</h2>' + s(h.app_diabetes, "Diabetes") + s(h.app_hipertension, "HTA") + s(h.app_cardiopatias, "Cardiopatias") + s(h.app_quirurgicos, "Cirugias") + s(h.app_alergias, "Alergias") + s(h.app_transfusiones, "Transfusiones") + s(h.app_traumatismos, "Traumatismos") + s(h.app_otros, "Otros") + '</div>'
    html += '<div class="card"><h2>4. Antecedentes No Patologicos</h2>' + s(h.anp_tabaquismo, "Tabaquismo") + s(h.anp_alcoholismo, "Alcohol") + s(h.anp_drogas, "Drogas") + s(h.anp_actividad_fisica, "Actividad") + s(h.anp_alimentacion, "Alimentacion") + s(h.anp_vivienda, "Vivienda") + s(h.anp_ocupacion, "Ocupacion") + '</div>'
    if h.ago_menarca or h.ago_gestaciones:
        html += '<div class="card"><h2>5. Antecedentes Gineco-Obstetricos</h2>' + s(h.ago_menarca, "Menarca") + s(h.ago_gestaciones, "G") + s(h.ago_partos, "P") + s(h.ago_abortos, "A") + s(h.ago_cesareas, "C") + s(h.ago_fum, "FUM") + s(h.ago_metodo_plan, "Metodo plan") + '</div>'
    html += '<div class="card"><h2>6. Interrogatorio por Aparatos</h2>' + s(h.ias_general, "General") + s(h.ias_cabeza, "Cabeza") + s(h.ias_respiratorio, "Respiratorio") + s(h.ias_cardiovascular, "CV") + s(h.ias_digestivo, "Digestivo") + s(h.ias_genitourinario, "GU") + s(h.ias_muscular, "Musculoesqueletico") + s(h.ias_piel, "Piel") + '</div>'
    html += '<div class="card"><h2>7. Exploracion Fisica</h2>' + s(h.ef_tension_arterial, "TA") + s(h.ef_frecuencia_cardiaca, "FC") + s(h.ef_frecuencia_respiratoria, "FR") + s(h.ef_temperatura, "T") + s(h.ef_saturacion, "SpO2") + s(h.ef_peso, "Peso") + s(h.ef_talla, "Talla") + s(h.ef_imc, "IMC") + s(h.ef_cabeza_cuello, "Cabeza/cuello") + s(h.ef_torax, "Torax") + s(h.ef_abdomen, "Abdomen") + s(h.ef_extremidades, "Extremidades") + s(h.ef_neurologico, "Neuro") + s(h.ef_piel, "Piel") + s(h.ef_otros, "Otros") + '</div>'
    html += '<div class="card"><h2>8. Diagnostico y Plan</h2>' + s(h.diagnosticos, "Diagnosticos") + s(h.cie10_codes, "CIE-10") + s(h.plan_tratamiento, "Plan") + s(h.pronostico, "Pronostico") + s(h.lugar, "Lugar") + s(h.medico, "Medico") + s(h.cedula, "Cedula") + '</div>'
    return render_content(html, "Historia Clinica")
