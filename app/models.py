"""Modelos completos de Integral Health""" 
from datetime import datetime, date
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db

# ── Roles ──────────────────────────────────────────────────────────────────
class Role(db.Model):
    __tablename__ = 'roles'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(200))
    permissions = db.Column(db.Text)  # JSON list of permissions

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True)
    password_hash = db.Column(db.String(256))
    nombre = db.Column(db.String(200))
    cedula = db.Column(db.String(50))
    titulo_profesional = db.Column(db.String(300))
    institucion_cedula = db.Column(db.String(300))
    cedula_verificada = db.Column(db.Boolean, default=False)
    fecha_verificacion = db.Column(db.DateTime)
    telefono = db.Column(db.String(50))
    direccion_consultorio = db.Column(db.Text)
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'))
    role = db.relationship('Role', backref='users')
    creado_por_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    creado_por = db.relationship('User', remote_side=[id], backref='personal')
    consultorio_id = db.Column(db.Integer, db.ForeignKey('consultorios.id'))
    consultorio = db.relationship('Consultorio', backref='usuarios')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    def has_permission(self, perm):
        if self.role and self.role.permissions:
            import json
            return perm in json.loads(self.role.permissions)
        return False

# ── Pacientes ──────────────────────────────────────────────────────────────
class Patient(db.Model):
    __tablename__ = 'patients'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(200), nullable=False)
    apellidos = db.Column(db.String(200))
    fecha_nacimiento = db.Column(db.Date)
    sexo = db.Column(db.String(20))
    telefono = db.Column(db.String(50))
    email = db.Column(db.String(120))
    direccion = db.Column(db.Text)
    alergias = db.Column(db.Text)
    diagnosticos = db.Column(db.Text)
    antecedentes = db.Column(db.Text)
    notas_seguimiento = db.Column(db.Text)  # Running log of all follow-up notes, auto-populated
    telegram_id = db.Column(db.String(100))  # Telegram chat/user ID for messaging
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    clinical_notes = db.relationship('ClinicalNote', lazy=True, cascade='all,delete')
    wounds = db.relationship('Wound', backref='patient', lazy=True, cascade='all,delete')
    medications = db.relationship('Medication', backref='patient', lazy=True, cascade='all,delete')
    appointments = db.relationship('Appointment', lazy=True, cascade='all,delete')
    labs = db.relationship('LabOrder', backref='patient', lazy=True, cascade='all,delete')
    vaccines = db.relationship('Vaccine', backref='patient', lazy=True, cascade='all,delete')
    invoices = db.relationship('Invoice', backref='patient', lazy=True, cascade='all,delete')
    consents = db.relationship('InformedConsent', lazy=True, cascade='all,delete')
    nursing_notes = db.relationship('NursingNote', lazy=True, cascade='all,delete')
    clinical_histories = db.relationship('ClinicalHistory', lazy=True, cascade='all,delete')
    pendientes = db.relationship('PatientPendiente', backref='patient', lazy=True, cascade='all,delete')

    @property
    def edad(self):
        if not self.fecha_nacimiento: return 0
        today = date.today()
        return today.year - self.fecha_nacimiento.year - (
            (today.month, today.day) < (self.fecha_nacimiento.month, self.fecha_nacimiento.day)
        )

# ── CIE-10 ─────────────────────────────────────────────────────────────────
class CIE10(db.Model):
    __tablename__ = 'cie10'
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(10), unique=True, nullable=False, index=True)
    descripcion = db.Column(db.String(500), nullable=False)
    categoria = db.Column(db.String(100))
    capitulo = db.Column(db.String(200))

# ── Notas Clínicas (NOM-004) ───────────────────────────────────────────────
class ClinicalNote(db.Model):
    __tablename__ = 'clinical_notes'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # Tipo de nota según NOM-004 Sección 8
    nota_type = db.Column(db.String(50), default='consulta')
    # consulted, urgencias, evolucion, referencia, interconsulta,
    # preoperatoria, preanestésica, postoperatoria, postanestésica, egreso
    
    # Campos SOAP / básico (se usa en consulta y urgencias)
    subjetivo = db.Column(db.Text)
    objetivo = db.Column(db.Text)
    assessment = db.Column(db.Text)
    plan = db.Column(db.Text)
    
    # Campos comunes para todos los tipos de nota
    cie10_codes = db.Column(db.String(200))  # comma-separated
    doctor = db.Column(db.String(200))
    cedula = db.Column(db.String(50))
    lugar = db.Column(db.String(200))
    servicio = db.Column(db.String(100))  # urgencias, hospitalizacion, consulta
    destino = db.Column(db.String(200))  # destino del paciente
    
    # Nota de Urgencias (NU)
    hora_ingreso = db.Column(db.Time)
    motivo_ingreso = db.Column(db.Text)
    tratamiento_urgencias = db.Column(db.Text)
    
    # Nota de Referencia/Traslado (NT)
    establecimiento_origen = db.Column(db.String(300))
    establecimiento_destino = db.Column(db.String(300))
    resumen_clinico = db.Column(db.Text)
    
    # Nota de Interconsulta
    motivo_interconsulta = db.Column(db.Text)
    sugerencias = db.Column(db.Text)
    
    # Pre-Operatoria (NPE-O)
    dx_quirurgico = db.Column(db.Text)
    cirugia_propuesta = db.Column(db.String(300))
    hallazgos_relevantes = db.Column(db.Text)
    riesgos_quirurgicos = db.Column(db.Text)
    
    # Pre-Anestésica (NPE-A)
    evaluacion_via_aerea = db.Column(db.String(100))
    clasificacion_asa = db.Column(db.String(20))
    alergias = db.Column(db.Text)
    plan_anestesico = db.Column(db.Text)
    
    # Post-Operatoria (NPO-Q)
    procedimiento_realizado = db.Column(db.Text)
    sangrado_estimado = db.Column(db.String(50))
    complicaciones = db.Column(db.Text)
    
    # Post-Anestésica (NPO-A)
    tipo_anestesia = db.Column(db.String(100))
    medicamentos_anestesia = db.Column(db.Text)
    recuperacion = db.Column(db.Text)
    
    # Post-Quirúrgico campos
    vendaje = db.Column(db.String(200))
    drenajes = db.Column(db.String(200))
    indicaciones_post = db.Column(db.Text)
    
    # Nota de Egreso
    fecha_ingreso = db.Column(db.Date)
    fecha_egreso = db.Column(db.Date)
    dx_ingreso = db.Column(db.Text)
    dx_egreso = db.Column(db.Text)
    resumen_egreso = db.Column(db.Text)
    recomendaciones = db.Column(db.Text)
    
    # Signos vitales
    tension_arterial = db.Column(db.String(20))
    frecuencia_cardiaca = db.Column(db.String(10))
    frecuencia_respiratoria = db.Column(db.String(10))
    temperatura = db.Column(db.String(10))
    saturacion = db.Column(db.String(10))
    peso = db.Column(db.String(10))
    talla = db.Column(db.String(10))
    
    # Nota de Curacion de Heridas
    wound_data = db.Column(db.Text)  # JSON array: [{wound_id, aspecto, curacion, plan_herida}, ...]
    cura_materiales = db.Column(db.Text)  # Materiales generales usados en la curacion

    # Relacion
    patient = db.relationship('Patient', overlaps='clinical_notes')
    # Metadatos
    activa = db.Column(db.Boolean, default=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    



# ── Consentimiento Informado (NOM-004 Sección 9) ────────────────────────────
class InformedConsent(db.Model):
    __tablename__ = 'informed_consents'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    tipo_procedimiento = db.Column(db.String(300))
    descripcion = db.Column(db.Text)
    riesgos = db.Column(db.Text)
    beneficios = db.Column(db.Text)
    alternativas = db.Column(db.Text)
    medico = db.Column(db.String(200))
    cedula_medico = db.Column(db.String(50))
    testigo = db.Column(db.String(200))
    firmado = db.Column(db.Boolean, default=False)
    fecha_firma = db.Column(db.Date)
    revocado = db.Column(db.Boolean, default=False)
    notas = db.Column(db.Text)
    patient = db.relationship('Patient')


# ── Hoja de Enfermería (NOM-004 6.7) ───────────────────────────────────────
class NursingNote(db.Model):
    __tablename__ = 'nursing_notes'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    enfermero = db.Column(db.String(200))
    signos_vitales = db.Column(db.Text)
    medicamentos_administrados = db.Column(db.Text)
    observaciones = db.Column(db.Text)
    patient = db.relationship('Patient')

# ── Heridas ─────────────────────────────────────────────────────────────────
class Wound(db.Model):
    __tablename__ = 'wounds'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    tipo = db.Column(db.String(100))
    localizacion = db.Column(db.String(200))
    tamano = db.Column(db.String(100))
    profundidad = db.Column(db.String(50))
    exudado = db.Column(db.String(50))
    color = db.Column(db.String(100))
    infectada = db.Column(db.Boolean, default=False)
    descripcion = db.Column(db.Text)
    activa = db.Column(db.Boolean, default=True)
    foto_inicial_path = db.Column(db.String(500))   # Foto de la herida al recibir al paciente (referencia inicial)
    evoluciones = db.relationship('WoundEvolution', backref='wound', lazy=True, cascade='all,delete')
    fotos_referencia = db.relationship('ReferenciaFoto', backref='wound', lazy=True, cascade='all,delete')

class ReferenciaFoto(db.Model):
    """Fotos enviadas por el médico que refiere al paciente (antes de la primera consulta)."""
    __tablename__ = 'referencia_fotos'
    id = db.Column(db.Integer, primary_key=True)
    wound_id = db.Column(db.Integer, db.ForeignKey('wounds.id'), nullable=False)
    path = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class WoundEvolution(db.Model):
    __tablename__ = 'wound_evolutions'
    id = db.Column(db.Integer, primary_key=True)
    wound_id = db.Column(db.Integer, db.ForeignKey('wounds.id'), nullable=False)
    fecha = db.Column(db.Date, default=date.today)
    tamano = db.Column(db.String(100))       # legacy, ej: "3x2 cm"
    exudado = db.Column(db.String(50))       # legacy: Leve/Moderado/Abundante
    color = db.Column(db.String(100))        # legacy: tejido granulacion/fibrina/etc
    descripcion = db.Column(db.Text)       # Descripcion de la herida
    manejo = db.Column(db.Text)            # Manejo realizado durante la curacion
    plan = db.Column(db.Text)              # Plan para la siguiente curacion
    foto_path = db.Column(db.String(500))
    foto_despues_path = db.Column(db.String(500))
    fotos = db.relationship('EvolucionFoto', backref='evolution', lazy=True, cascade='all,delete')

    # ── RESVECH 2.0 ─────────────────────────────────────────────────────────
    # Basado en: Restrepo-Medrano JC, et al. Gerokomos 22(4), 176-183
    # 6 dimensiones, puntaje total 0-34
    resvech_dimension = db.Column(db.Integer, default=0)         # 0-6: superficie de la lesión
    resvech_profundidad = db.Column(db.Integer, default=0)       # 0-4: tejidos afectados
    resvech_bordes = db.Column(db.Integer, default=0)            # 0-4: estado de los bordes
    resvech_tejido = db.Column(db.Integer, default=0)            # 0-4: tipo de tejido en lecho
    resvech_exudado = db.Column(db.Integer, default=0)           # 0-3: cantidad de exudado
    resvech_infeccion = db.Column(db.Integer, default=0)         # 0-14: signos infeccion/inflamacion (suma checkboxes)
    resvech_infeccion_detalle = db.Column(db.String(200))
    resvech_dimension_label = db.Column(db.String(30))
    resvech_profundidad_label = db.Column(db.String(50))
    resvech_bordes_label = db.Column(db.String(50))
    resvech_tejido_label = db.Column(db.String(50))
    resvech_exudado_label = db.Column(db.String(30))

    # ── NERDS / STONEES (IWII 2022) ─────────────────────────────────────────
    # NERDS: infección superficial / biofilm. STONEES: infección profunda.
    nerds_stonees_detalle = db.Column(db.String(300))  # CSV de signos presentes

    @property
    def nerds_count(self):
        det = (self.nerds_stonees_detalle or '').split(',')
        return sum(1 for s in ['nerds_no_progresion','nerds_exudado','nerds_friable','nerds_detritus','nerds_olor'] if s in det)

    @property
    def stonees_count(self):
        det = (self.nerds_stonees_detalle or '').split(',')
        return sum(1 for s in ['stonees_tamano','stonees_temperatura','stonees_hueso','stonees_necrosis','stonees_edema','stonees_exudado','stonees_olor'] if s in det)

    @property
    def nerds_nivel(self):
        n = self.nerds_count
        if n == 0: return 'Sin signos de infección superficial'
        if n <= 2: return 'Riesgo bajo — vigilar'
        return 'Infección superficial probable (biofilm)'

    @property
    def stonees_nivel(self):
        s = self.stonees_count
        if s == 0: return 'Sin signos de infección profunda'
        if s <= 2: return 'Sospecha de infección profunda'
        return 'Infección profunda probable'

    @property
    def resvech_total(self):
        return (self.resvech_dimension or 0) + (self.resvech_profundidad or 0) + \
               (self.resvech_bordes or 0) + (self.resvech_tejido or 0) + \
               (self.resvech_exudado or 0) + (self.resvech_infeccion or 0)

    @property
    def resvech_nivel(self):
        t = self.resvech_total
        if t <= 5: return "Cerca de la cicatrización"
        if t <= 10: return "Retraso en la cicatrización"
        if t <= 15: return "Deterioro significativo"
        return "Herida crítica"

class EvolucionFoto(db.Model):
    """Fotos múltiples por evolución de herida."""
    __tablename__ = 'evolucion_fotos'
    id = db.Column(db.Integer, primary_key=True)
    evolution_id = db.Column(db.Integer, db.ForeignKey('wound_evolutions.id'), nullable=False)
    path = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ── Medicamentos ────────────────────────────────────────────────────────────
class Medication(db.Model):
    __tablename__ = 'medications'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    nombre = db.Column(db.String(200), nullable=False)
    dosis = db.Column(db.String(100))
    frecuencia = db.Column(db.String(100))
    via = db.Column(db.String(50))
    indicaciones = db.Column(db.Text)
    fecha_inicio = db.Column(db.Date, default=date.today)
    fecha_fin = db.Column(db.Date)
    activo = db.Column(db.Boolean, default=True)

# ── Receta Digital ─────────────────────────────────────────────────────────
class Prescription(db.Model):
    __tablename__ = 'prescriptions'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    valida_hasta = db.Column(db.Date)
    notas = db.Column(db.Text)
    recomendaciones_no_farmacologicas = db.Column(db.Text)
    folio = db.Column(db.String(50), unique=True)
    items = db.relationship('PrescriptionItem', backref='prescription', lazy=True, cascade='all,delete')
    patient = db.relationship('Patient', backref='prescriptions')
    doctor_rel = db.relationship('User', backref='prescriptions')

class PrescriptionItem(db.Model):
    __tablename__ = 'prescription_items'
    id = db.Column(db.Integer, primary_key=True)
    prescription_id = db.Column(db.Integer, db.ForeignKey('prescriptions.id'), nullable=False)
    medicamento = db.Column(db.String(200), nullable=False)
    dosis = db.Column(db.String(100))
    frecuencia = db.Column(db.String(100))
    via = db.Column(db.String(50))
    duracion = db.Column(db.String(100))
    indicaciones = db.Column(db.Text)

# ── Laboratorio ─────────────────────────────────────────────────────────────
class LabCategory(db.Model):
    __tablename__ = 'lab_categories'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    tests = db.relationship('LabTest', backref='category', lazy=True)

class LabTest(db.Model):
    __tablename__ = 'lab_tests'
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('lab_categories.id'))
    name = db.Column(db.String(200), nullable=False)
    unidad = db.Column(db.String(50))
    valor_ref_min = db.Column(db.String(50))
    valor_ref_max = db.Column(db.String(50))

class LabOrder(db.Model):
    __tablename__ = 'lab_orders'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    doctor = db.Column(db.String(200))
    fecha_orden = db.Column(db.Date, default=date.today)
    fecha_resultado = db.Column(db.Date)
    notas = db.Column(db.Text)
    completado = db.Column(db.Boolean, default=False)
    results = db.relationship('LabResult', backref='order', lazy=True, cascade='all,delete')

class LabResult(db.Model):
    __tablename__ = 'lab_results'
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('lab_orders.id'), nullable=False)
    test_name = db.Column(db.String(200), nullable=False)
    resultado = db.Column(db.String(200))
    unidad = db.Column(db.String(50))
    valor_ref = db.Column(db.String(100))
    flag = db.Column(db.String(20))  # normal, alto, bajo

# ── Vacunas ─────────────────────────────────────────────────────────────────
class Vaccine(db.Model):
    __tablename__ = 'vaccines'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    vacuna = db.Column(db.String(200), nullable=False)
    fecha_aplicacion = db.Column(db.Date, nullable=False)
    lote = db.Column(db.String(100))
    laboratorio = db.Column(db.String(100))
    dosis = db.Column(db.String(50))  # 1ra, 2da, refuerzo
    aplicador = db.Column(db.String(200))
    proxima_dosis = db.Column(db.Date)
    notas = db.Column(db.Text)

# ── Farmacia ────────────────────────────────────────────────────────────────
class PharmacyProduct(db.Model):
    __tablename__ = 'pharmacy_products'
    id = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(50), unique=True)
    nombre = db.Column(db.String(200), nullable=False)
    descripcion = db.Column(db.Text)
    presentacion = db.Column(db.String(100))  # caja, frasco, ampolla
    concentracion = db.Column(db.String(100))  # 500mg, 10ml
    via = db.Column(db.String(50))
    stock = db.Column(db.Integer, default=0)
    stock_minimo = db.Column(db.Integer, default=5)
    precio = db.Column(db.Float, default=0)
    proveedor = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class PharmacyMovement(db.Model):
    __tablename__ = 'pharmacy_movements'
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('pharmacy_products.id'), nullable=False)
    tipo = db.Column(db.String(20))  # entrada, salida
    cantidad = db.Column(db.Integer, nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    referencia = db.Column(db.String(200))  # receta, compra, ajuste
    notas = db.Column(db.Text)
    product = db.relationship('PharmacyProduct', backref='movements')

# ── Facturación ─────────────────────────────────────────────────────────────
class Invoice(db.Model):
    __tablename__ = 'invoices'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    folio = db.Column(db.String(50), unique=True)
    fecha = db.Column(db.Date, default=date.today)
    concepto = db.Column(db.String(300))
    subtotal = db.Column(db.Float, default=0)
    descuento = db.Column(db.Float, default=0)
    total = db.Column(db.Float, default=0)
    forma_pago = db.Column(db.String(50))  # efectivo, tarjeta, transferencia
    pagado = db.Column(db.Boolean, default=False)
    fecha_pago = db.Column(db.Date)
    notas = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('InvoiceItem', backref='invoice', lazy=True, cascade='all,delete')

class InvoiceItem(db.Model):
    __tablename__ = 'invoice_items'
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey('invoices.id'), nullable=False)
    descripcion = db.Column(db.String(300), nullable=False)
    cantidad = db.Column(db.Integer, default=1)
    precio_unitario = db.Column(db.Float, default=0)
    importe = db.Column(db.Float, default=0)

# ── Citas ───────────────────────────────────────────────────────────────────
class Appointment(db.Model):
    __tablename__ = 'appointments'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    doctor = db.Column(db.String(200))
    fecha = db.Column(db.DateTime, nullable=False)
    tipo = db.Column(db.String(100))
    lugar = db.Column(db.String(200))
    notas = db.Column(db.Text)
    completed = db.Column(db.Boolean, default=False)
    notificado = db.Column(db.Boolean, default=False)  # reminder sent
    recordatorio = db.Column(db.Integer, default=24)  # hours before to remind
    pagada = db.Column(db.Boolean, default=False)
    monto = db.Column(db.Float)
    metodo_pago = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    patient = db.relationship('Patient', overlaps='appointments')
    
    @property
    def telefono_paciente(self):
        return self.patient.telefono if self.patient else None


# ── NOM-005 Compliance ──────────────────────────────────────────────────────
class FacilityType(db.Model):
    __tablename__ = 'facility_types'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    apendice = db.Column(db.String(50))
    has_emergency_kit = db.Column(db.Boolean, default=True)
    requirements = db.relationship('NormRequirement', backref='facility_type', lazy=True)





class NormRequirement(db.Model):
    __tablename__ = 'norm_requirements'
    id = db.Column(db.Integer, primary_key=True)
    facility_type_id = db.Column(db.Integer, db.ForeignKey('facility_types.id'), nullable=False)
    category = db.Column(db.String(50))  # mobiliario, equipo, instrumental, varios, infraestructura
    code = db.Column(db.String(50), nullable=False)  # A.1.1.1, A.2.1, etc.
    description = db.Column(db.String(500), nullable=False)
    mandatory = db.Column(db.Boolean, default=True)
    apendice = db.Column(db.String(20))
    order_num = db.Column(db.Integer, default=0)





# ── Historia Clínica (NOM-004 Sección 6) ─────────────────────────────────────
class ClinicalHistory(db.Model):
    __tablename__ = 'clinical_histories'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # 1. Padecimiento actual
    padecimiento_actual = db.Column(db.Text)
    tiempo_evolucion = db.Column(db.String(100))
    forma_inicio = db.Column(db.String(100))  # súbito, gradual
    sintomas_principales = db.Column(db.Text)
    
    # 2. Antecedentes heredofamiliares
    ahf_diabetes = db.Column(db.String(100))
    ahf_hipertension = db.Column(db.String(100))
    ahf_cardiopatias = db.Column(db.String(100))
    ahf_cancer = db.Column(db.String(100))
    ahf_otros = db.Column(db.Text)
    
    # 3. Antecedentes personales patológicos
    app_diabetes = db.Column(db.String(20))
    app_hipertension = db.Column(db.String(20))
    app_cardiopatias = db.Column(db.Text)
    app_quirurgicos = db.Column(db.Text)
    app_alergias = db.Column(db.Text)
    app_transfusiones = db.Column(db.Text)
    app_traumatismos = db.Column(db.Text)
    app_otros = db.Column(db.Text)
    
    # 4. Antecedentes no patológicos
    anp_tabaquismo = db.Column(db.String(50))
    anp_alcoholismo = db.Column(db.String(50))
    anp_drogas = db.Column(db.String(50))
    anp_actividad_fisica = db.Column(db.String(100))
    anp_alimentacion = db.Column(db.Text)
    anp_vivienda = db.Column(db.String(100))
    anp_ocupacion = db.Column(db.String(200))
    
    # 5. Antecedentes gineco-obstétricos
    ago_menarca = db.Column(db.String(20))
    ago_gestaciones = db.Column(db.String(20))
    ago_partos = db.Column(db.String(20))
    ago_abortos = db.Column(db.String(20))
    ago_cesareas = db.Column(db.String(20))
    ago_fum = db.Column(db.String(20))  # fecha última menstruación
    ago_metodo_plan = db.Column(db.String(100))
    
    # 6. Interrogatorio por aparatos y sistemas
    ias_general = db.Column(db.Text)  # fiebre, astenia, adinamia, peso
    ias_cabeza = db.Column(db.Text)
    ias_respiratorio = db.Column(db.Text)
    ias_cardiovascular = db.Column(db.Text)
    ias_digestivo = db.Column(db.Text)
    ias_genitourinario = db.Column(db.Text)
    ias_muscular = db.Column(db.Text)
    ias_piel = db.Column(db.Text)
    
    # 7. Exploración física
    ef_tension_arterial = db.Column(db.String(20))
    ef_frecuencia_cardiaca = db.Column(db.String(10))
    ef_frecuencia_respiratoria = db.Column(db.String(10))
    ef_temperatura = db.Column(db.String(10))
    ef_saturacion = db.Column(db.String(10))
    ef_peso = db.Column(db.String(10))
    ef_talla = db.Column(db.String(10))
    ef_imc = db.Column(db.String(10))
    ef_cabeza_cuello = db.Column(db.Text)
    ef_torax = db.Column(db.Text)
    ef_abdomen = db.Column(db.Text)
    ef_extremidades = db.Column(db.Text)
    ef_neurologico = db.Column(db.Text)
    ef_piel = db.Column(db.Text)
    ef_otros = db.Column(db.Text)
    
    # 8. Diagnóstico y plan
    diagnosticos = db.Column(db.Text)
    cie10_codes = db.Column(db.String(300))
    plan_tratamiento = db.Column(db.Text)
    pronostico = db.Column(db.String(200))  # bueno, reservado, grave, fatal
    
    # Metadatos
    medico = db.Column(db.String(200))
    cedula = db.Column(db.String(50))
    lugar = db.Column(db.String(200))
    completo = db.Column(db.Boolean, default=False)
    paciente = db.relationship('Patient')


# ── Bariatría Clínica (GLP-1) ──────────────────────────────────────────────
class BariatricPatient(db.Model):
    __tablename__ = 'bariatric_patients'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    activo = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Datos baseline
    peso_inicial = db.Column(db.Float)
    peso_objetivo = db.Column(db.Float)
    talla = db.Column(db.Float)
    imc_inicial = db.Column(db.Float)
    circunferencia_cintura = db.Column(db.Float)
    
    # Medicación GLP-1
    medicamento = db.Column(db.String(100))  # Ozempic, Wegovy, Mounjaro, Saxenda, Rybelsus
    dosis_inicial = db.Column(db.String(50))
    dosis_actual = db.Column(db.String(50))
    frecuencia = db.Column(db.String(50))  # semanal, diario
    fecha_inicio = db.Column(db.Date)
    
    # Comorbilidades
    diabetes = db.Column(db.Boolean, default=False)
    hipertension = db.Column(db.Boolean, default=False)
    dislipidemia = db.Column(db.Boolean, default=False)
    otras_comorbilidades = db.Column(db.Text)
    
    # Evaluacion inicial
    intentos_previos = db.Column(db.Text)
    actividad_fisica = db.Column(db.Text)
    habitos_alimenticios = db.Column(db.Text)
    
    # Notas
    notas_generales = db.Column(db.Text)
    
    patient = db.relationship('Patient')
    mediciones = db.relationship('BariatricMeasurement', backref='bariatric', lazy=True, cascade='all,delete')


class BariatricMeasurement(db.Model):
    __tablename__ = 'bariatric_measurements'
    id = db.Column(db.Integer, primary_key=True)
    bariatric_id = db.Column(db.Integer, db.ForeignKey('bariatric_patients.id'), nullable=False)
    fecha = db.Column(db.Date, nullable=False, default=date.today)
    
    peso = db.Column(db.Float, nullable=False)
    imc = db.Column(db.Float)
    circunferencia_cintura = db.Column(db.Float)
    presion_arterial = db.Column(db.String(20))
    
    # Bioimpedancia
    bia_grasa_corporal = db.Column(db.Float)
    bia_masa_muscular = db.Column(db.Float)
    bia_agua = db.Column(db.Float)
    bia_grasa_visceral = db.Column(db.Float)
    bia_edad_metabolica = db.Column(db.Integer)
    bia_metabolismo_basal = db.Column(db.Integer)
    
    # Laboratorio
    hba1c = db.Column(db.Float)
    glucosa_ayuno = db.Column(db.Float)
    colesterol_total = db.Column(db.Float)
    trigliceridos = db.Column(db.Float)
    
    # Dosis actual en esta medicion
    dosis = db.Column(db.String(50))
    cambio_dosis = db.Column(db.String(20))  # subio, mantuvo, bajo
    
    # Efectos secundarios (checklist)
    nauseas = db.Column(db.String(20))  # ninguno, leve, moderado, severo
    vomito = db.Column(db.String(20))
    diarrea = db.Column(db.String(20))
    estreñimiento = db.Column(db.String(20))
    dolor_abdominal = db.Column(db.String(20))
    cefalea = db.Column(db.String(20))
    fatiga = db.Column(db.String(20))
    otros_efectos = db.Column(db.Text)
    
    # Cumplimiento
    dosis_perdidas = db.Column(db.Integer, default=0)
    cumplio_esquema = db.Column(db.Boolean, default=True)
    
    # Evaluación
    tolerancia = db.Column(db.String(50))  # buena, aceptable, mala
    decision = db.Column(db.String(200))  # subir dosis, mantener, bajar, suspender
    observaciones = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ── Lab PDF Scanner ─────────────────────────────────────────────────────────
class LabPDF(db.Model):
    __tablename__ = 'lab_pdfs'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    filename = db.Column(db.String(300))
    pdf_path = db.Column(db.String(500))
    texto_extraido = db.Column(db.Text)
    procesado = db.Column(db.Boolean, default=False)
    notas = db.Column(db.Text)
    patient = db.relationship('Patient')

# ── Estudios de Imagen ─────────────────────────────────────────────────────
class ImagingStudy(db.Model):
    __tablename__ = 'imaging_studies'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    tipo_estudio = db.Column(db.String(100))  # Radiografia, Tomografia, Resonancia, Ultrasonido, etc.
    region = db.Column(db.String(100))  # Torax, Abdomen, Columna, etc.
    fecha_estudio = db.Column(db.Date)
    institucion = db.Column(db.String(200))
    medico_solicitante = db.Column(db.String(200))
    hallazgos = db.Column(db.Text)
    conclusion = db.Column(db.Text)
    reporte_path = db.Column(db.String(500))  # Path to uploaded PDF/image
    filename = db.Column(db.String(300))
    notas = db.Column(db.Text)
    patient = db.relationship('Patient')


# ── Pendientes / Seguimiento ───────────────────────────────────────────────
PENDIENTE_TIPOS = ['analisis', 'estudio_imagen', 'referencia', 'cita_especialista',
                   'resultado_lab', 'documentacion', 'medicamento', 'otro']


class PatientPendiente(db.Model):
    __tablename__ = 'patient_pendientes'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    descripcion = db.Column(db.Text, nullable=False)
    tipo = db.Column(db.String(50), default='otro')
    fecha_limite = db.Column(db.Date)
    fecha_recordatorio = db.Column(db.DateTime)  # When to send the reminder
    completado = db.Column(db.Boolean, default=False)
    fecha_completado = db.Column(db.DateTime)
    notificado = db.Column(db.Boolean, default=False)  # Already messaged the patient
    notas = db.Column(db.Text)

    def completar(self):
        self.estatus = 'Completado'
        self.fecha_completado = datetime.utcnow()


class BariatricLab(db.Model):
    """Resultados de laboratorio para pacientes en bariatria."""
    __tablename__ = 'bariatric_labs'
    id = db.Column(db.Integer, primary_key=True)
    bariatric_id = db.Column(db.Integer, db.ForeignKey('bariatric_patients.id'), nullable=False)
    fecha = db.Column(db.Date, nullable=False, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Metabólicos
    glucosa_ayuno = db.Column(db.Float)
    hba1c = db.Column(db.Float)
    colesterol_total = db.Column(db.Float)
    ldl = db.Column(db.Float)
    hdl = db.Column(db.Float)
    trigliceridos = db.Column(db.Float)
    
    # Función hepática/renal
    creatinina = db.Column(db.Float)
    alt_tgp = db.Column(db.Float)
    ast_tgo = db.Column(db.Float)
    
    # Nutricionales
    vitamina_b12 = db.Column(db.Float)
    vitamina_d = db.Column(db.Float)
    hierro_serico = db.Column(db.Float)
    ferritina = db.Column(db.Float)
    albumina = db.Column(db.Float)
    
    # Otros
    acido_urico = db.Column(db.Float)
    tsh = db.Column(db.Float)
    
    bariatric = db.relationship('BariatricPatient', backref=db.backref('labs', lazy=True, cascade='all,delete'))


# ── Formatos / Formularios ──────────────────────────────────────────────
class Formato(db.Model):
    __tablename__ = 'formatos'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(300), nullable=False)
    filename = db.Column(db.String(300), nullable=False)
    descripcion = db.Column(db.Text)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


# ── Multi-tenant / Consultorios ──────────────────────────────────────────
class Consultorio(db.Model):
    __tablename__ = 'consultorios'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(200), nullable=False)
    direccion = db.Column(db.Text)
    telefono = db.Column(db.String(50))
    activo = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# ── Parche: columnas nuevas (migración manual) ──────────────────────────
# Ejecutar desde terminal:
#   ALTER TABLE users ADD COLUMN consultorio_id INTEGER REFERENCES consultorios(id);
#   ALTER TABLE users ADD COLUMN is_superadmin BOOLEAN DEFAULT 0;
#   ALTER TABLE users ADD COLUMN consultorio_nombre VARCHAR(200);
#   ALTER TABLE appointments ADD COLUMN pagada BOOLEAN DEFAULT 0;
#   ALTER TABLE appointments ADD COLUMN monto DECIMAL(10,2);
#   ALTER TABLE appointments ADD COLUMN metodo_pago VARCHAR(50);
#   CREATE TABLE consultorios (id INTEGER PRIMARY KEY, ...);
