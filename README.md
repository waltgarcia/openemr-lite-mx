# OpenEMR Lite MX

Sistema de Expediente Clínico Electrónico ligero, diseñado para consultorios médicos en México.
Basado en OpenEMR pero mucho más fácil de instalar y configurar.

Desarrollado y actualizado por un médico mexicano que buscaba una solución que pudiera funcionar **offline** para consultar en consultorio o a domicilio.

![Login](screenshots/login.png)
![Dashboard](screenshots/dashboard.png)
![Pacientes](screenshots/pacientes.png)
![Ficha del paciente](screenshots/paciente.png)

## Por qué OpenEMR Lite y no OpenEMR

| Aspecto | OpenEMR | OpenEMR Lite MX |
|---------|---------|-----------------|
| Instalacion | Docker + MySQL + configuracion extensa | Python + pip, listo en minutos |
| Base de datos | MySQL/MariaDB | SQLite (portable, sin servidor) |
| Internet | Requiere servidor siempre conectado | **Funciona 100% offline** |
| Normativa | Enfoque general (EE.UU.) | NOM-004-SSA3-2012, CIE-10 |
| Infraestructura | Servidor web, cron jobs, cola de mensajes | Un solo proceso Flask |
| Complejidad | Curva de aprendizaje alta | Diseñada para el médico que no quiere perder tiempo con IT |

## Instalación modular

El sistema permite elegir qué módulos instalar según las necesidades del consultorio:

```bash
python setup.py
```

Esto abre un menú interactivo donde puedes activar o desactivar módulos opcionales:

| Módulo | Requerido | Descripción |
|--------|-----------|-------------|
| **core** | ✅ Siempre activo | Pacientes, citas, notas clínicas, recetas, laboratorio, dashboard — cumple NOM-004 |
| **heridas** | ❌ Opcional | Registro de heridas, evoluciones con fotos ANTES/DESPUES, RESVECH 2.0, reporte diario en PDF |
| **bariatria** | ❌ Opcional | Módulo de bariatría, laboratorios especializados, gráficas de evolución, mediciones GLP-1 |

También desde la terminal:

```bash
python setup.py --enable heridas
python setup.py --enable bariatria
python setup.py --status          # Ver estado actual
```

## Caracteristicas principales

### Core (siempre activo — cumple NOM-004)
- Gestion completa de pacientes con historia clinica digital
- Notas clinicas NOM-004: urgencias, evolucion, referencia, interconsulta, pre/post-operatorio, egreso
- Notas SOAP (subjetivo, objetivo, assessment, plan)
- Recetas digitales con codigo QR de validacion
- Calendario de citas con exportacion a Google Calendar (.ics)
- Recordatorios de citas
- Laboratorio con catalogo de estudios
- Escaneo inteligente de PDFs de laboratorio
- Control de vacunacion
- Farmacia con control de stock
- Facturacion basica
- Consentimientos informados (NOM-004, Seccion 9)
- Notas de enfermeria (NOM-004, Seccion 6.7)
- Auditoria de cumplimiento NOM-004
- Catalogo CIE-10 integrado
- Validacion de cedulas SEP
- Autenticacion por roles: admin, medico, enfermera
- Exportacion de expedientes a PDF

### Modulo: Cuidado de Heridas (opcional)
- Registro de heridas con clasificacion por tipo y localizacion
- **Fotografia ANTES y DESPUES** de cada curacion
- Evaluacion **RESVECH 2.0** con las 6 dimensiones (max 35 pts)
- **Reporte diario en PDF** con una pagina por herida, fotos, RESVECH y firma
- Grafica de tendencia del puntaje RESVECH

### Modulo: Bariatria Clinica (opcional)
- Registro de pacientes en programa de bariatria
- Laboratorios especializados con graficas comparativas
- Mediciones antropometricas seriadas
- Seguimiento de tratamiento GLP-1

## Requisitos del sistema

- Python 3.10 o superior
- pip
- Linux, macOS o Windows (con WSL)
- 100 MB de espacio en disco

## Instalacion rapida

```bash
git clone https://github.com/waltgarcia/openemr-lite-mx.git
cd openemr-lite-mx
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python setup.py          # Elegir modulos
python run.py            # Iniciar el sistema
```

El sistema estara disponible en `http://localhost:5051`.

## Acceso desde otros dispositivos

Funciona en la red local sin internet. Si usas Tailscale:

```
http://[IP-TAILSCALE]:5051
```

## Primeros pasos

1. Abre `http://localhost:5051`
2. Usuario: `admin` / Contrasena: `admin123`
3. Cambia la contrasena en el panel de administracion
4. Registra a los medicos con sus cedulas profesionales
5. Comienza a registrar pacientes

## Seguridad

- Proteccion CSRF en todos los formularios
- Cabeceras de seguridad HTTP
- Cookies de sesion con HttpOnly y SameSite=Lax
- Contrasenas con hash (Werkzeug)
- Validacion de archivos por contenido
- Sesiones con expiracion automatica (8 horas)

## Contacto

walter.garciaortiz@gmail.com

## Licencia

MIT. Este sistema apoya la gestion clinica pero no reemplaza el juicio medico.
