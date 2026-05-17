"""Invoicing routes"""
from datetime import datetime, date
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required
from app.extensions import db
from app.models import Patient, Invoice, InvoiceItem
from app.utils import render_content

invoices_bp = Blueprint('invoices', __name__, url_prefix='')


@invoices_bp.route("/facturacion")
@login_required
def facturacion():
    invs = Invoice.query.order_by(Invoice.fecha.desc()).all()
    total_p = sum(i.total for i in invs if not i.pagado)
    total_c = sum(i.total for i in invs if i.pagado)
    rows = ''
    for i in invs:
        rows += '<tr><td>' + str(i.folio) + '</td><td>' + str(i.fecha) + '</td><td><a href="/paciente/' + str(i.patient.id) + '">' + i.patient.nombre + ' ' + str(i.patient.apellidos or '') + '</a></td>'
        rows += '<td>$' + '{:.2f}'.format(i.total) + '</td><td>' + ('Pendiente' if not i.pagado else 'Pagado') + '</td>'
        rows += '<td><a href="' + url_for('invoices.pagar_factura', id=i.id) + '" class="btn btn-success btn-sm">Pagar</a></td></tr>'
    if not rows: rows = '<tr><td colspan="6" class="empty">Sin facturas</td></tr>'
    html = '<div class="header-bar"><h1>Facturacion</h1><a href="' + url_for('invoices.nueva_factura') + '" class="btn btn-primary">Nueva factura</a></div>'
    html += '<div class="stats"><div class="stat-card red"><div class="num">$' + '{:.2f}'.format(total_p) + '</div><div class="label">Pendiente</div></div>'
    html += '<div class="stat-card green"><div class="num">$' + '{:.2f}'.format(total_c) + '</div><div class="label">Cobrado</div></div></div>'
    html += '<div class="card"><table><thead><tr><th>Folio</th><th>Fecha</th><th>Paciente</th><th>Total</th><th>Estado</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html)


@invoices_bp.route("/nueva-factura", methods=["GET", "POST"])
@login_required
def nueva_factura():
    opts = ''.join('<option value="' + str(p.id) + '">' + str(p.nombre) + ' ' + str(p.apellidos or '') + '</option>'
                   for p in Patient.query.order_by(Patient.nombre).all())
    if request.method == "POST":
        folio = 'FAC-' + datetime.now().strftime('%Y%m%d-%H%M%S')
        total = 0
        inv = Invoice(patient_id=request.form['patient_id'], folio=folio,
                      concepto=request.form.get('concepto'),
                      forma_pago=request.form.get('forma_pago'),
                      descuento=float(request.form.get('descuento', 0)))
        db.session.add(inv)
        db.session.flush()
        for i in range(6):
            desc = request.form.get('desc_' + str(i))
            if desc:
                cant = int(request.form.get('cant_' + str(i), 1))
                pu = float(request.form.get('pu_' + str(i), 0))
                imp = cant * pu
                db.session.add(InvoiceItem(invoice_id=inv.id, descripcion=desc, cantidad=cant, precio_unitario=pu, importe=imp))
                total += imp
        inv.subtotal = total
        inv.total = total - inv.descuento
        db.session.commit()
        flash('Factura creada', 'success')
        return redirect(url_for('invoices.facturacion'))
    html = '<div class="header-bar"><h1>Nueva Factura</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Paciente</label><select name="patient_id" required>' + opts + '</select></div>'
    html += '<div><label>Concepto</label><input name="concepto"></div>'
    html += '<div><label>Pago</label><select name="forma_pago"><option>Efectivo</option><option>Tarjeta</option><option>Transferencia</option></select></div>'
    html += '<div><label>Descuento</label><input type="number" step="0.01" name="descuento" value="0"></div></div>'
    for i in range(6):
        html += '<div class="grid-3" style="border:1px solid #eee;border-radius:8px;padding:0.8rem;margin-bottom:0.3rem">'
        html += '<div><label>Item ' + str(i + 1) + '</label><input name="desc_' + str(i) + '"></div>'
        html += '<div><label>Cant</label><input type="number" name="cant_' + str(i) + '" value="1" min="1"></div>'
        html += '<div><label>P/U</label><input type="number" step="0.01" name="pu_' + str(i) + '" value="0"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Crear</button><a href="/facturacion" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)


@invoices_bp.route("/factura/<int:id>/pagar")
@login_required
def pagar_factura(id):
    i = Invoice.query.get_or_404(id)
    i.pagado = True
    i.fecha_pago = date.today()
    db.session.commit()
    flash('Factura pagada', 'success')
    return redirect(url_for('invoices.facturacion'))
