"""Pharmacy routes"""
from flask import Blueprint, request, redirect, url_for, flash
from flask_login import login_required
from app.extensions import db
from app.models import PharmacyProduct, PharmacyMovement
from app.utils import render_content

pharmacy_bp = Blueprint('pharmacy', __name__, url_prefix='')


@pharmacy_bp.route("/farmacia")
@login_required
def farmacia():
    prods = PharmacyProduct.query.order_by(PharmacyProduct.nombre).all()
    rows = ''
    for p in prods:
        rows += '<tr><td>' + str(p.codigo or '') + '</td><td>' + str(p.nombre) + '</td><td>' + str(p.presentacion or '') + '</td><td>' + str(p.stock) + '</td><td>$' + '{:.2f}'.format(p.precio) + '</td>'
        rows += '<td><a href="' + url_for('pharmacy.farmacia_movimiento', id=p.id) + '" class="btn btn-sm btn-outline">Mov</a></td></tr>'
    if not rows: rows = '<tr><td colspan="6" class="empty">Sin productos</td></tr>'
    html = '<div class="header-bar"><h1>Farmacia</h1><a href="' + url_for('pharmacy.farmacia_nuevo') + '" class="btn btn-primary">Nuevo producto</a></div>'
    html += '<div class="card"><table><thead><tr><th>Codigo</th><th>Producto</th><th>Presentacion</th><th>Stock</th><th>Precio</th><th></th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    return render_content(html)


@pharmacy_bp.route("/farmacia/nuevo", methods=["GET", "POST"])
@login_required
def farmacia_nuevo():
    if request.method == "POST":
        p = PharmacyProduct(codigo=request.form.get('codigo'), nombre=request.form['nombre'],
                            presentacion=request.form.get('presentacion'),
                            stock=int(request.form.get('stock', 0)),
                            stock_minimo=int(request.form.get('stock_minimo', 5)),
                            precio=float(request.form.get('precio', 0)))
        db.session.add(p)
        db.session.commit()
        flash('Producto agregado', 'success')
        return redirect(url_for('pharmacy.farmacia'))
    html = '<div class="header-bar"><h1>Nuevo Producto</h1></div><div class="card"><form method="POST"><div class="grid-2">'
    html += '<div><label>Codigo</label><input name="codigo"></div><div><label>Nombre</label><input name="nombre" required></div>'
    html += '<div><label>Presentacion</label><input name="presentacion"></div><div><label>Stock</label><input type="number" name="stock" value="0"></div>'
    html += '<div><label>Stock minimo</label><input type="number" name="stock_minimo" value="5"></div><div><label>Precio</label><input type="number" step="0.01" name="precio" value="0"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/farmacia" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)


@pharmacy_bp.route("/farmacia/<int:id>/movimiento", methods=["GET", "POST"])
@login_required
def farmacia_movimiento(id):
    p = PharmacyProduct.query.get_or_404(id)
    if request.method == "POST":
        tipo = request.form['tipo']
        cant = int(request.form['cantidad'])
        m = PharmacyMovement(product_id=id, tipo=tipo, cantidad=cant, referencia=request.form.get('referencia'))
        if tipo == 'entrada':
            p.stock += cant
        else:
            p.stock = max(0, p.stock - cant)
        db.session.add(m)
        db.session.commit()
        flash('Movimiento registrado', 'success')
        return redirect(url_for('pharmacy.farmacia'))
    html = '<div class="header-bar"><h1>Movimiento - ' + p.nombre + '</h1><div class="sub">Stock: ' + str(p.stock) + '</div></div>'
    html += '<div class="card"><form method="POST"><div class="grid-2"><div><label>Tipo</label><select name="tipo"><option value="entrada">Entrada</option><option value="salida">Salida</option></select></div>'
    html += '<div><label>Cantidad</label><input type="number" name="cantidad" required min="1"></div>'
    html += '<div><label>Referencia</label><input name="referencia"></div></div>'
    html += '<div class="flex"><button class="btn btn-primary">Guardar</button><a href="/farmacia" class="btn btn-outline">Cancelar</a></div></form></div>'
    return render_content(html)
