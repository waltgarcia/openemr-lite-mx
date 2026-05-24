# OpenEMR Lite MX

Sistema de Expediente Clínico Electrónico ligero, diseñado para consultorios médicos en México con cumplimiento de la NOM-004-SSA3-2012.

Inspirado en OpenEMR pero simplificado: sin Docker, sin servidores web dedicados, sin bases de datos complejas. Un solo comando y el sistema está funcionando.

## Diferencias con OpenEMR estándar

| Aspecto | OpenEMR | OpenEMR Lite MX |
|---------|---------|-----------------|
| Instalacion | Docker + MySQL + configuracion extensa | Python + pip, listo en minutos |
| Base de datos | MySQL/MariaDB | SQLite (portable, sin servidor) |
| Normativa | Enfoque general (EE.UU.) | NOM-004-SSA3-2012, CIE-10, validacion SEP |
| Infraestructura | Servidor web, cron jobs, cola de mensajes | Un solo proceso Flask |
| Respaldo | Exportacion manual o plugins | Integracion directa con Obsidian vault |
| Complejidad | Curva de aprendizaje alta | Disenada para el medico que no quiere perder tiempo con IT |

## Caracteristicas principales

- Gestion completa de pacientes con historia clinica digital
- Notas clinicas conforme a la NOM-004-SSA3-2012:
  - Nota de urgencias
  - Nota de evolucion
  - Nota de referencia/traslado
  - Nota de interconsulta
  - Nota preoperatoria y preanestesica
  - Nota postoperatoria y postanestesica
  - Nota de egreso
- Notas SOAP (subjetivo, objetivo, assessment, plan)
- Control de heridas con registro fotografico y evolucion
- Recetas digitales con codigo QR de validacion y envio por WhatsApp
- Calendario de citas con exportacion a Google Calendar (.ics)
- Recordatorios de citas proximas con numero telefonico
- Modulo de laboratorio con catalogo de estudios y captura de resultados
- Escaneo inteligente de PDFs de laboratorio con extraccion automatica de valores
- Control de vacunacion con seguimiento de dosis
- Farmacia con control de stock, lotes y movimientos
- Facturacion basica con folios automaticos
- Consentimientos informados (NOM-004, Seccion 9)
- Notas de enfermeria (NOM-004, Seccion 6.7)
- Modulo de bariatria con seguimiento GLP-1
- Auditoria de cumplimiento NOM-004 con checklist por tipo de consultorio
- Catalogo CIE-10 integrado con busqueda
- Validacion de cedulas profesionales contra el registro de la SEP
- Autenticacion por roles: administrador, medico, enfermera
- Exportacion de expedientes a PDF
- Integracion con Obsidian vault para respaldo local
- Interfaz accesible desde cualquier dispositivo en la red local (via Tailscale o LAN)

## Stack tecnologico

- Backend: Python 3 + Flask
- ORM: SQLAlchemy
- Base de datos: SQLite (portable, sin configuracion)
- Autenticacion: Flask-Login con proteccion CSRF integrada
- Generacion de PDF: WeasyPrint
- Codigos QR: qrcode + Pillow
- Procesamiento de PDFs: PyMuPDF (fitz)
- Exportacion de calendario: formato iCalendar (.ics)
- Validacion de cedulas: consulta directa al registro publico de la SEP

## Requisitos del sistema

- Python 3.10 o superior
- pip (gestor de paquetes de Python)
- Sistema operativo: Linux, macOS o Windows (con WSL)
- Espacio en disco: minimo 100 MB (mas espacio para PDFs y archivos subidos)

## Instalacion

```bash
# Clonar el repositorio
git clone https://github.com/waltgarcia/openemr-lite-mx.git
cd openemr-lite-mx

# Crear y activar entorno virtual (recomendado)
python3 -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows

# Instalar dependencias
pip install -r requirements.txt

# (Opcional) Configurar variables de entorno
cp .env.example .env
# Edita .env con tu SECRET_KEY propia

# Iniciar el sistema
python run.py
```

El sistema estara disponible en `http://localhost:5051`.

## Primeros pasos

1. Abre `http://localhost:5051` en tu navegador
2. Inicia sesion con las credenciales por defecto:
   - Usuario: `admin`
   - Contrasena: `admin123`
3. Cambia la contrasena en el panel de administracion
4. Registra a los medicos de tu consultorio con sus cedulas profesionales
5. Comienza a registrar pacientes

## Acceso desde otros dispositivos

Si utilizas Tailscale, puedes acceder al sistema desde cualquier dispositivo en tu red:

```
http://[IP-TAILSCALE]:5051
```

## Funcionalidades futuras

- API FHIR R4 para interoperabilidad con otros sistemas de salud
- Exportacion de expedientes en formato CDA (Clinical Document Architecture)
- Integracion con receta electronica valida ante COFEPRIS
- Modulo de telemedicina con videoconsulta integrada
- Aplicacion movil para pacientes (consulta de citas, resultados)
- Soporte multi-idioma (ingles)
- Migracion opcional a MySQL o PostgreSQL para consultorios con alto volumen
- Plantillas de notas personalizables por especialidad
- Modulo de inventario de insumos medicos
- Dashboard con indicadores clave de productividad

## Seguridad

- Proteccion CSRF en todos los formularios
- Cabeceras de seguridad HTTP (X-Frame-Options, X-Content-Type-Options, XSS-Protection)
- Cookies de sesion con HttpOnly y SameSite=Lax
- Contrasenas almacenadas con hash (Werkzeug)
- Validacion de archivos PDF por contenido (magic bytes)
- Validacion de cedulas profesionales contra el registro oficial de la SEP
- Sesiones con expiracion automatica (8 horas)

## Contribucion y contacto

Para reportar errores, sugerencias o contribuciones:

- Abre un issue en el repositorio: https://github.com/waltgarcia/openemr-lite-mx/issues
- Envia un Pull Request con tus mejoras
- O escribe a: walter.garciaortiz@gmail.com

## Licencia

Este proyecto se distribuye bajo la licencia MIT. Consulta el archivo LICENSE para mas detalles.

**Nota importante:** Este sistema esta disenado para apoyar la gestion clinica, pero no reemplaza el juicio medico. El profesional de la salud es el unico responsable de las decisiones clinicas y del contenido del expediente.
