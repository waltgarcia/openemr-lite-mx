"""Seed data for Integral Health"""
import json
import sys


def seed_all():
    """Import lazy to avoid cross-package SQLAlchemy conflicts."""
    # Detect who's calling us: app.py uses root models, run.py uses app.models
    is_app_py = bool(sys.modules.get('__main__') and
                     getattr(sys.modules['__main__'], '__file__', '').endswith('app.py'))

    if is_app_py:
        from models import db, Role, User, CIE10, LabCategory, LabTest, PharmacyProduct, FacilityType, NormRequirement
    else:
        from app.extensions import db
        from app.models import Role, User, CIE10, LabCategory, LabTest, PharmacyProduct, FacilityType, NormRequirement

    _seed_roles(db, Role)
    _seed_admin(db, Role, User)
    _seed_cie10(db, CIE10)
    _seed_lab_tests(db, LabCategory, LabTest)
    _seed_pharmacy(db, PharmacyProduct)
    _seed_nom004_categories(db, FacilityType)
    _seed_nom004_requirements(db, NormRequirement)


def _seed_roles(db, Role):
    if Role.query.first():
        return
    roles_data = [
        ('admin', 'Administrador del sistema', ['all']),
        ('doctor', 'Médico - acceso completo a pacientes',
         ['patients.view', 'patients.edit', 'patients.create', 'notes', 'wounds', 'meds',
          'labs.view', 'labs.create', 'prescriptions', 'vaccines', 'appointments', 'reports',
          'staff.gestionar']),
        ('enfermera', 'Enfermera - notas y heridas',
         ['patients.view', 'notes.create', 'wounds.edit', 'vaccines.create', 'appointments.view']),
        ('asistente', 'Asistente - agenda, pacientes y notas de apoyo',
         ['patients.view', 'patients.create', 'patients.edit',
          'appointments.view', 'appointments.create', 'appointments.edit',
          'notes.create', 'notes.view', 'labs.view', 'labs.create', 'reports']),
        ('paciente', 'Portal del paciente - solo lectura propia', ['portal.view']),
    ]
    for name, desc, perms in roles_data:
        db.session.add(Role(name=name, description=desc, permissions=json.dumps(perms)))
    db.session.commit()
    print('Roles seeded')


def _seed_admin(db, Role, User):
    if User.query.first():
        return
    admin_role = Role.query.filter_by(name='admin').first()
    doctor_role = Role.query.filter_by(name='doctor').first()
    admin = User(username='admin', nombre='Administrador', role=admin_role)
    admin.set_password('admin123')
    doctor = User(username='doctor', nombre='Dr. Walter García', cedula='12345678',
                  role=doctor_role, telefono='999 767 91 82',
                  direccion_consultorio='General Plutarco Elías Calles, Valle Hermoso 609-Sector 2, 67160 Guadalupe, N.L.')
    doctor.set_password('doctor123')
    db.session.add(admin)
    db.session.add(doctor)
    db.session.commit()
    print('Users seeded')


def _seed_cie10(db, CIE10):
    if CIE10.query.first():
        return
    codes = [
        ('L89', 'Úlcera por presión', 'Enfermedades de la piel'),
        ('L97', 'Úlcera de pierna no clasificada', 'Enfermedades de la piel'),
        ('L98.4', 'Úlcera cutánea crónica', 'Enfermedades de la piel'),
        ('E11', 'Diabetes mellitus tipo 2', 'Endócrinas'),
        ('E10', 'Diabetes mellitus tipo 1', 'Endócrinas'),
        ('I70', 'Aterosclerosis', 'Circulatorias'),
        ('I73', 'Enfermedad vascular periférica', 'Circulatorias'),
        ('I83', 'Venas varicosas', 'Circulatorias'),
        ('A41', 'Sepsis', 'Infecciosas'),
        ('M72', 'Fascitis', 'Músculo-esqueléticas'),
    ]
    for code, desc, cat in codes:
        db.session.add(CIE10(codigo=code, descripcion=desc, categoria=cat))
    db.session.commit()
    print('CIE-10 seeded')


def _seed_lab_tests(db, LabCategory, LabTest):
    if LabCategory.query.first():
        return
    cats = {
        'Biometría Hemática': ['Hemoglobina', 'Hematocrito', 'Leucocitos', 'Plaquetas', 'Neutrófilos'],
        'Química Sanguínea': ['Glucosa', 'Urea', 'Creatinina', 'Ácido Úrico', 'Colesterol Total', 'Triglicéridos'],
        'Perfil Hepático': ['TGO/AST', 'TGP/ALT', 'GGT', 'Bilirrubina Total', 'Proteínas Totales'],
        'Perfil Tiroideo': ['TSH', 'T4 Libre', 'T3 Total'],
        'Electrolitos': ['Sodio', 'Potasio', 'Cloro', 'Calcio', 'Magnesio'],
    }
    for cat_name, tests in cats.items():
        c = LabCategory(name=cat_name)
        db.session.add(c)
        db.session.flush()
        for t in tests:
            db.session.add(LabTest(category_id=c.id, name=t))
    db.session.commit()
    print('Lab tests seeded')


def _seed_pharmacy(db, PharmacyProduct):
    if PharmacyProduct.query.first():
        return
    prods = [
        ('AP-001', 'Apósito hidrocoloide 10x10', 50, 10, 'Curaciones'),
        ('AP-002', 'Gasas estériles 10x10', 200, 50, 'Curaciones'),
        ('AP-003', 'Vendas elásticas 5cm', 30, 10, 'Curaciones'),
        ('AP-004', 'Solución salina 250ml', 20, 5, 'Curaciones'),
        ('AP-005', 'Jeringas 5ml', 100, 20, 'Inyectables'),
        ('AP-006', 'Agujas 21G', 100, 20, 'Inyectables'),
        ('AP-007', 'Guantes estériles #7', 50, 10, 'Protección'),
        ('AP-008', 'Mascarillas KN95', 100, 20, 'Protección'),
    ]
    for cod, nom, stock, min_, cat in prods:
        db.session.add(PharmacyProduct(codigo=cod, nombre=nom, stock=stock, stock_minimo=min_, categoria=cat))
    db.session.commit()
    print('Pharmacy seeded')


def _seed_nom004_categories(db, FacilityType):
    if FacilityType.query.first():
        return
    for code, name, desc in [('1', 'Consultorio', 'Consultorio de medicina general'),
                              ('2', 'Hospital', 'Hospitalización general'),
                              ('3', 'Urgencias', 'Servicio de urgencias')]:
        db.session.add(FacilityType(codigo=code, name=name, description=desc))
    db.session.commit()
    print('NOM-004 categories seeded')


def _seed_nom004_requirements(db, NormRequirement):
    if NormRequirement.query.first():
        return
    reqs = [
        ('CR-01', 'Cédula Profesional', 'Copia de cédula profesional visible', True, '1'),
        ('CR-02', 'Título', 'Título universitario', True, '1'),
        ('CR-03', 'CURP', 'CURP del médico', True, '1'),
        ('CR-04', 'Comprobante Domicilio', 'Comprobante reciente del consultorio', True, '2'),
        ('CR-05', 'Aviso Funcionamiento', 'Aviso de funcionamiento COFEPRIS', True, '2'),
        ('CR-06', 'Bitácora', 'Bitácora de expedientes', True, '2'),
        ('CR-07', 'Cartel Derechos', 'Cartel de derechos del paciente visible', True, '2'),
        ('CR-08', 'Recetario', 'Recetario impreso con datos del médico', True, '1'),
        ('CR-09', 'Expedientes', 'Expedientes clínicos ordenados', True, '2'),
        ('CR-10', 'Hoja Consentimiento', 'Formato de consentimiento informado', True, '2'),
    ]
    for code, name, desc, req, fac in reqs:
        db.session.add(NormRequirement(codigo=code, name=name, description=desc, requerido=req, facility_type_codigo=fac))
    db.session.commit()
    print('NOM-004 requirements seeded')
