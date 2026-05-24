"""Seed data for OpenEMR Lite"""
import json
from app.extensions import db
from app.models import Role, User, CIE10, LabCategory, LabTest, PharmacyProduct, FacilityType, NormRequirement


def seed_all():
    seed_roles()
    seed_admin()
    seed_cie10()
    seed_lab_tests()
    seed_pharmacy()
    seed_nom004_categories()
    seed_nom004_requirements()


def seed_roles():
    if Role.query.first():
        return
    roles = [
        ('admin', 'Administrador del sistema', ['all']),
        ('doctor', 'Médico - acceso completo a pacientes',
         ['patients.view', 'patients.edit', 'patients.create', 'notes', 'wounds', 'meds',
          'labs.view', 'labs.create', 'prescriptions', 'vaccines', 'appointments', 'reports']),
        ('enfermera', 'Enfermera - notas y heridas',
         ['patients.view', 'notes.create', 'wounds.edit', 'vaccines.create', 'appointments.view']),
        ('paciente', 'Portal del paciente - solo lectura propia', ['portal.view']),
    ]
    for name, desc, perms in roles:
        r = Role(name=name, description=desc, permissions=json.dumps(perms))
        db.session.add(r)
    db.session.commit()
    print("✅ Roles seeded")


def seed_admin():
    if User.query.filter_by(username='admin').first():
        return
    admin_role = Role.query.filter_by(name='admin').first()
    admin = User(username='admin', nombre='Administrador', cedula='ADM-001', role=admin_role)
    admin.set_password('admin123')  # Cambiar en produccion
    db.session.add(admin)

    doc_role = Role.query.filter_by(name='doctor').first()
    doctor = User(username='doctor', nombre='Dr. Demo', cedula='DOC-001', role=doc_role)
    doctor.set_password('doctor123')  # Cambiar en produccion
    db.session.add(doctor)

    db.session.commit()
    print("✅ Users seeded (ver README para credenciales por defecto)")


def seed_cie10():
    if CIE10.query.first():
        return
    codes = [
        ('A49.9', 'Infección bacteriana, no especificada', 'Infecciones bacterianas', 'I. Enfermedades infecciosas'),
        ('E11.9', 'Diabetes mellitus tipo 2 sin complicaciones', 'Diabetes mellitus', 'IV. Endocrinas'),
        ('E11.62', 'Diabetes mellitus tipo 2 con complicaciones del pie', 'Diabetes mellitus', 'IV. Endocrinas'),
        ('I10', 'Hipertensión esencial (primaria)', 'Hipertensión', 'IX. Circulatorio'),
        ('I83.0', 'Várices de extremidades inferiores con úlcera', 'Várices', 'IX. Circulatorio'),
        ('I83.2', 'Várices de extremidades inferiores con úlcera e inflamación', 'Várices', 'IX. Circulatorio'),
        ('I70.2', 'Aterosclerosis de las arterias de los miembros', 'Aterosclerosis', 'IX. Circulatorio'),
        ('I73.9', 'Enfermedad vascular periférica, no especificada', 'Enf. vascular periférica', 'IX. Circulatorio'),
        ('L89.0', 'Úlcera por presión, estadio I', 'Úlceras por presión', 'XII. Piel'),
        ('L89.1', 'Úlcera por presión, estadio II', 'Úlceras por presión', 'XII. Piel'),
        ('L89.2', 'Úlcera por presión, estadio III', 'Úlceras por presión', 'XII. Piel'),
        ('L89.3', 'Úlcera por presión, estadio IV', 'Úlceras por presión', 'XII. Piel'),
        ('L97', 'Úlcera de miembro inferior, no clasificada en otra parte', 'Úlceras', 'XII. Piel'),
        ('L98.4', 'Úlcera cutánea crónica', 'Úlceras', 'XII. Piel'),
        ('L02.9', 'Absceso cutáneo, forúnculo y ántrax, no especificado', 'Infecciones piel', 'XII. Piel'),
        ('L03.0', 'Celulitis de dedos de la mano y del pie', 'Celulitis', 'XII. Piel'),
        ('L03.1', 'Celulitis de otras partes del miembro', 'Celulitis', 'XII. Piel'),
        ('T79.3', 'Infección postraumática de herida', 'Traumatismos', 'XIX. Traumatismos'),
        ('T81.4', 'Infección posterior a procedimiento', 'Complicaciones', 'XIX. Traumatismos'),
        ('T14.0', 'Traumatismo superficial de región corporal no especificada', 'Traumatismos', 'XIX. Traumatismos'),
        ('T30.0', 'Quemadura de grado no especificado', 'Quemaduras', 'XIX. Traumatismos'),
        ('T79.8', 'Otras complicaciones precoces de traumatismo', 'Complicaciones', 'XIX. Traumatismos'),
        ('S61.0', 'Herida abierta de dedo(s) de la mano', 'Heridas', 'XIX. Traumatismos'),
        ('S81.0', 'Herida abierta de la rodilla', 'Heridas', 'XIX. Traumatismos'),
        ('S81.8', 'Herida abierta de otras partes de la pierna', 'Heridas', 'XIX. Traumatismos'),
        ('Z48.0', 'Cuidado posterior de suturas quirúrgicas', 'Cuidados post-Qx', 'XXI. Contacto sanitario'),
        ('Z48.8', 'Otro cuidado posterior especificado a la cirugía', 'Cuidados post-Qx', 'XXI. Contacto sanitario'),
        ('Z48.9', 'Cuidado posterior no especificado a la cirugía', 'Cuidados post-Qx', 'XXI. Contacto sanitario'),
        ('Z98.8', 'Otros estados postquirúrgicos especificados', 'Postquirúrgicos', 'XXI. Contacto sanitario'),
    ]
    for codigo, descripcion, categoria, capitulo in codes:
        db.session.add(CIE10(codigo=codigo, descripcion=descripcion, categoria=categoria, capitulo=capitulo))
    db.session.commit()
    print(f"✅ {len(codes)} CIE-10 codes seeded")


def seed_lab_tests():
    if LabCategory.query.first():
        return
    cat_quimica = LabCategory(name='Química Sanguínea')
    cat_hematologia = LabCategory(name='Hematología')
    cat_urinálisis = LabCategory(name='Urianálisis')
    cat_micro = LabCategory(name='Microbiología')
    db.session.add_all([cat_quimica, cat_hematologia, cat_urinálisis, cat_micro])
    db.session.flush()
    tests = [
        (cat_quimica.id, 'Glucosa', 'mg/dL', '70', '110'),
        (cat_quimica.id, 'Creatinina', 'mg/dL', '0.6', '1.3'),
        (cat_quimica.id, 'Urea', 'mg/dL', '10', '50'),
        (cat_quimica.id, 'Ácido Úrico', 'mg/dL', '3.5', '7.2'),
        (cat_quimica.id, 'Colesterol Total', 'mg/dL', '100', '200'),
        (cat_quimica.id, 'Triglicéridos', 'mg/dL', '30', '150'),
        (cat_quimica.id, 'HDL', 'mg/dL', '35', '60'),
        (cat_quimica.id, 'LDL', 'mg/dL', '0', '130'),
        (cat_quimica.id, 'Hemoglobina Glucosilada HbA1c', '%', '4', '5.7'),
        (cat_quimica.id, 'Proteína C Reactiva', 'mg/L', '0', '5'),
        (cat_quimica.id, 'VSG', 'mm/h', '0', '20'),
        (cat_quimica.id, 'Albumina', 'g/dL', '3.5', '5.0'),
        (cat_hematologia.id, 'Hemoglobina', 'g/dL', '12', '16'),
        (cat_hematologia.id, 'Hematocrito', '%', '36', '48'),
        (cat_hematologia.id, 'Leucocitos', 'x10³/µL', '4.5', '11'),
        (cat_hematologia.id, 'Neutrófilos', '%', '40', '75'),
        (cat_hematologia.id, 'Linfocitos', '%', '20', '45'),
        (cat_hematologia.id, 'Plaquetas', 'x10³/µL', '150', '450'),
        (cat_hematologia.id, 'INR', '', '0.8', '1.2'),
        (cat_urinálisis.id, 'Densidad Urinaria', '', '1.005', '1.030'),
        (cat_urinálisis.id, 'pH Urinario', '', '5', '8'),
        (cat_urinálisis.id, 'Proteínas en Orina', 'mg/dL', '0', '15'),
        (cat_urinálisis.id, 'Glucosa en Orina', '', 'Negativo', 'Negativo'),
        (cat_micro.id, 'Cultivo de Herida', '', 'Negativo', 'Negativo'),
        (cat_micro.id, 'Gram de Herida', '', 'Negativo', 'Negativo'),
    ]
    for cat_id, name, unidad, ref_min, ref_max in tests:
        db.session.add(LabTest(category_id=cat_id, name=name, unidad=unidad, valor_ref_min=ref_min, valor_ref_max=ref_max))
    db.session.commit()
    print(f"✅ {len(tests)} lab tests seeded")


def seed_pharmacy():
    if PharmacyProduct.query.first():
        return
    products = [
        ('APO-001', 'Apósito hidrocelular espuma', 'Apósito de espuma hidrocelular 10x10cm', 'Caja 10 pzas', '10x10cm', 'Tópica', 50, 10, 85.00),
        ('APO-002', 'Apósito hidrocelular espuma', 'Apósito de espuma hidrocelular 15x15cm', 'Caja 10 pzas', '15x15cm', 'Tópica', 30, 10, 145.00),
        ('APO-003', 'Apósito de plata', 'Apósito con plata iónica 10x10cm', 'Caja 5 pzas', '10x10cm', 'Tópica', 25, 5, 220.00),
        ('APO-004', 'Apósito de alginato de calcio', 'Alginato de calcio en cinta 2x30cm', 'Caja 10 pzas', '2x30cm', 'Tópica', 40, 10, 180.00),
        ('APO-005', 'Apósito de hidrogel', 'Hidrogel en placa 10x10cm', 'Caja 5 pzas', '10x10cm', 'Tópica', 20, 5, 165.00),
        ('SOL-001', 'Solución Salina 0.9%', 'Solución salina estéril para irrigación', 'Frasco 500ml', '500ml', 'Tópica', 100, 20, 25.00),
        ('SOL-002', 'Clorhexidina 2%', 'Solución antiséptica', 'Frasco 250ml', '250ml', 'Tópica', 50, 10, 55.00),
        ('VEN-001', 'Venda elástica cohesiva', 'Venda elástica autoadherente 5cmx4.5m', 'Caja 1 pza', '5cmx4.5m', 'Tópica', 60, 15, 35.00),
        ('VEN-002', 'Venda de gasa', 'Venda de gasa 10cmx5m', 'Caja 1 pza', '10cmx5m', 'Tópica', 80, 20, 18.00),
        ('VEN-003', 'Compresión elástica', 'Media de compresión elástica', 'Par', 'M-L', 'Tópica', 15, 5, 280.00),
        ('CUR-001', 'Gasas estériles', 'Gasas estériles 10x10cm', 'Paquete 25', '10x10cm', 'Tópica', 200, 50, 12.00),
        ('CUR-002', 'Guantes estériles', 'Guantes de exploración estériles', 'Caja 100', '7.5-8', 'Protección', 10, 5, 150.00),
        ('CUR-003', 'Cinta microporosa', 'Cinta adhesiva microporosa', 'Rollo', '2.5cmx5m', 'Tópica', 50, 10, 22.00),
        ('MED-001', 'Mupirocina crema 2%', 'Antibiótico tópico', 'Tubo 15g', '2%', 'Tópica', 20, 5, 95.00),
        ('MED-002', 'Ácido Fusídico crema 2%', 'Antibiótico tópico', 'Tubo 15g', '2%', 'Tópica', 15, 5, 110.00),
        ('MED-003', 'Betametasona crema 0.1%', 'Corticosteroide tópico', 'Tubo 15g', '0.1%', 'Tópica', 20, 5, 85.00),
        ('MED-004', 'Lidocaína gel 2%', 'Anestésico local tópico', 'Tubo 30g', '2%', 'Tópica', 15, 5, 65.00),
        ('MED-005', 'Enzimas colagenasa', 'Ungüento enzimático para desbridamiento', 'Tubo 30g', '250 U/g', 'Tópica', 10, 5, 195.00),
    ]
    for cod, nombre, desc, pres, conc, via, stock, stock_min, precio in products:
        db.session.add(PharmacyProduct(codigo=cod, nombre=nombre, descripcion=desc, presentacion=pres,
                                       concentracion=conc, via=via, stock=stock, stock_minimo=stock_min, precio=precio))
    db.session.commit()
    print(f"✅ {len(products)} pharmacy products seeded")


def seed_nom004_categories():
    if FacilityType.query.first():
        return
    types = [
        ('INTEGRACION', 'Integración del Expediente', 'Documentos que integran el expediente clínico (Sección 6)', '6', False),
        ('NOTAS_MEDICAS', 'Notas Médicas', 'Tipos y formatos de notas médicas (Sección 8)', '8', False),
        ('CALIDAD', 'Criterios de Calidad', 'Criterios de legibilidad, contenido y estructura (Sección 7)', '7', False),
        ('CONSENTIMIENTO', 'Consentimiento Informado', 'Requisitos de cartas de consentimiento (Sección 9)', '9', False),
        ('FORMATO', 'Especificaciones de Formato', 'Formato de papel, tinta, márgenes (Sección 10)', '10', False),
        ('GUARDA', 'Guarda y Confidencialidad', 'Resguardo, conservación y confidencialidad (Sección 5)', '5', False),
    ]
    for code, name, desc, ap, kit in types:
        db.session.add(FacilityType(code=code, name=name, description=desc, apendice=ap, has_emergency_kit=kit))
    db.session.commit()
    print(f"✅ {len(types)} categorias NOM-004 seeded")


def _get_type_id(code):
    return FacilityType.query.filter_by(code=code).first().id


def seed_nom004_requirements():
    if NormRequirement.query.first():
        return
    guarda_id = _get_type_id('GUARDA')
    guarda_reqs = [
        (guarda_id, 'guarda', '5.1', 'Expediente clínico obligatorio para todo paciente que reciba atención médica', 1),
        (guarda_id, 'guarda', '5.2', 'Expediente único e integrado por documentos escritos, gráficos, imagenológicos, electrónicos, etc.', 2),
        (guarda_id, 'guarda', '5.3', 'El establecimiento es propietario y responsable del resguardo del expediente', 3),
        (guarda_id, 'guarda', '5.4', 'Paciente tiene derecho a obtener copia de su expediente (hasta 10 días hábiles)', 4),
        (guarda_id, 'guarda', '5.5', 'Manejo confidencial y medidas de seguridad física y técnica', 5),
        (guarda_id, 'guarda', '5.6', 'Archivo clínico con responsables de custodia, organización y resguardo', 6),
        (guarda_id, 'guarda', '5.7', 'Criterios y procedimientos para préstamo de expedientes', 7),
        (guarda_id, 'guarda', '5.8', 'Conservación mínima 5 años contados desde el último acto médico', 8),
        (guarda_id, 'guarda', '5.9', 'Procedimiento de baja documental o transferencia cuando corresponda', 9),
        (guarda_id, 'guarda', '5.10', 'Protección de datos personales de los pacientes', 10),
    ]
    for ft_id, cat, code, desc, order in guarda_reqs:
        db.session.add(NormRequirement(facility_type_id=ft_id, category=cat, code=code, description=desc, order_num=order))

    integ_id = _get_type_id('INTEGRACION')
    integ_reqs = [
        (integ_id, 'general', '6.1', 'Historia clínica completa (interrogatorio, exploración, diagnóstico, plan)', 1),
        (integ_id, 'general', '6.1.1', 'Interrogatorio: padecimiento actual, antecedentes, interrogatorio aparatos', 2),
        (integ_id, 'general', '6.1.2', 'Exploración física completa por sistemas', 3),
        (integ_id, 'general', '6.1.3', 'Diagnóstico(s) y plan de tratamiento', 4),
        (integ_id, 'general', '6.1.4', 'Resultados de estudios de laboratorio/gabinete', 5),
        (integ_id, 'general', '6.1.5', 'Tratamiento farmacológico y no farmacológico prescrito', 6),
        (integ_id, 'hospitalizacion', '6.2', 'NOTA DE INGRESO', 7),
        (integ_id, 'general', '6.3', 'NOTA DE URGENCIAS: hora de ingreso, motivo, exploración, tratamiento, destino', 8),
        (integ_id, 'consulta', '6.4', 'NOTA DE CONSULTA EXTERNA', 9),
        (integ_id, 'quirurgico', '6.5', 'NOTA PREOPERATORIA', 10),
        (integ_id, 'egreso', '6.6', 'NOTA DE EGRESO', 11),
        (integ_id, 'general', '6.7', 'HOJA DE ENFERMERÍA', 12),
    ]
    for ft_id, cat, code, desc, order in integ_reqs:
        db.session.add(NormRequirement(facility_type_id=ft_id, category=cat, code=code, description=desc, order_num=order))

    notas_id = _get_type_id('NOTAS_MEDICAS')
    notas_reqs = [
        (notas_id, 'urgencias', '8.1 NU', 'NOTA DE URGENCIAS', 1),
        (notas_id, 'evolucion', '8.2 NE', 'NOTA DE EVOLUCIÓN', 2),
        (notas_id, 'referencia', '8.3 NT', 'NOTA DE REFERENCIA/TRASLADO', 3),
        (notas_id, 'interconsulta', '8.4', 'NOTA DE INTERCONSULTA', 4),
        (notas_id, 'preoperatoria', '8.5 NPE-O', 'NOTA PREOPERATORIA', 5),
        (notas_id, 'preanestesica', '8.6 NPE-A', 'NOTA PREANESTÉSICA', 6),
        (notas_id, 'postoperatoria', '8.7 NPO-Q', 'NOTA POSTOPERATORIA', 7),
        (notas_id, 'postanestesica', '8.8 NPO-A', 'NOTA POSTANESTÉSICA', 8),
        (notas_id, 'egreso', '8.9', 'NOTA DE EGRESO', 9),
    ]
    for ft_id, cat, code, desc, order in notas_reqs:
        db.session.add(NormRequirement(facility_type_id=ft_id, category=cat, code=code, description=desc, order_num=order))

    db.session.commit()
    print("✅ NOM-004 requirements seeded")
