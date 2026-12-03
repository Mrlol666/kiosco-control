from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from app.forms import (
    ConfirmarVentaForm,
    LineaVentaForm,
    PendienteVentaForm,
    PrecioVentaForm,
)
from app.services import inventario as inventario_service
from app.services import venta as venta_service
from app.services.inventario import InventarioError
from app.services.venta import CLAVE_SESION, VentaError

bp = Blueprint("venta", __name__, url_prefix="/venta")


def _mensajes(error: VentaError) -> None:
    for mensaje in error.mensajes:
        flash(mensaje, "error")


def _activo() -> int:
    carrito_id = venta_service.asegurar_activo(session.get(CLAVE_SESION))
    session[CLAVE_SESION] = carrito_id
    return carrito_id


def _entero(valor) -> int | None:
    try:
        return int(valor)
    except (TypeError, ValueError):
        return None


def _confirmado(valor) -> bool:
    return str(valor or "").strip().lower() in {"1", "si", "sí", "true", "on"}


def _contexto_busqueda() -> dict:
    return {
        "q": (request.values.get("q") or "").strip(),
        "vista": "pendientes" if request.values.get("vista") == "pendientes" else "actual",
        "pagina": (request.values.get("pagina") or "").strip(),
    }


def _volver(**extra):
    datos = _contexto_busqueda()
    datos.update(extra)
    limpio = {clave: valor for clave, valor in datos.items() if valor not in (None, "")}
    return redirect(url_for("venta.inicio", **limpio))


@bp.get("/")
def inicio():
    carrito_id = _activo()
    contexto = _contexto_busqueda()
    try:
        carrito = venta_service.leer(carrito_id)
        pendientes = venta_service.listar_pendientes()
    except VentaError as error:
        _mensajes(error)
        carrito = None
        pendientes = []
    return render_template(
        "venta/index.html",
        carrito=carrito,
        pendientes=pendientes,
        busqueda=venta_service.buscar(contexto["q"], pagina=_pagina()),
        form_linea=LineaVentaForm(),
        form_pendiente=PendienteVentaForm(),
        form_precio=PrecioVentaForm(),
        form_confirmacion=ConfirmarVentaForm(),
        medios_pago=venta_service.listar_medios_pago(),
        confirmar=request.args.get("confirmar") or "",
        pendiente_id=_entero(request.args.get("pendiente")),
        precio_id=_entero(request.args.get("precio")),
        **contexto,
    )


@bp.get("/buscar")
def buscar():
    _activo()
    busqueda = venta_service.buscar(request.args.get("q"), pagina=_pagina())
    return render_template(
        "venta/_resultados.html",
        busqueda=busqueda,
        form_linea=LineaVentaForm(),
        q=busqueda["q"],
    )


@bp.post("/lineas")
def agregar():
    carrito_id = _activo()
    form = LineaVentaForm()
    if form.validate_on_submit():
        producto_id = _entero(form.producto_id.data)
        if producto_id is None:
            flash("El producto no existe.", "error")
        else:
            try:
                venta_service.agregar_producto(
                    carrito_id,
                    producto_id,
                    form.cantidad.data or "1",
                )
                flash("Producto agregado.", "ok")
                return _volver(vista="actual", q="")
            except VentaError as error:
                _mensajes(error)
    return _volver(vista="actual")


@bp.post("/confirmar")
def confirmar_venta():
    """El identificador enviado debe coincidir con el carrito de la sesión."""
    form = ConfirmarVentaForm()
    if not form.validate_on_submit():
        flash("No se pudo validar la confirmación de la venta.", "error")
        return _volver(vista="actual", confirmar="cierre")
    carrito_id = _entero(form.carrito_id.data)
    medio_pago_id = _entero(form.medio_pago_id.data)
    if carrito_id is None or carrito_id <= 0 or carrito_id != _entero(
        session.get(CLAVE_SESION)
    ):
        flash("El carrito ya no es la venta actual. Revisá la pantalla.", "error")
        return _volver(vista="actual")
    try:
        resultado = venta_service.confirmar_venta(carrito_id, medio_pago_id)
    except VentaError as error:
        _mensajes(error)
        return _volver(vista="actual", confirmar="cierre")

    session.pop(CLAVE_SESION, None)
    flash(
        f"Venta N.º {resultado['venta_id']} confirmada · "
        f"{resultado['medio_pago']} · {resultado['total_mostrar']}. "
        "Stock descontado y movimiento registrado.",
        "ok",
    )
    return _volver(vista="actual", q="")


def _pagina() -> int:
    try:
        return max(1, int(request.args.get("pagina", "1")))
    except (TypeError, ValueError):
        return 1


@bp.post("/stock-inicial/<int:producto_id>")
def stock_inicial(producto_id: int):
    _activo()
    form = LineaVentaForm()
    if form.validate_on_submit():
        try:
            inventario_service.registrar_stock_inicial(
                producto_id,
                {
                    "cantidad": request.form.get("cantidad"),
                    "unidad_entrada": request.form.get("unidad_entrada"),
                },
            )
            flash("Stock inicial registrado.", "ok")
        except InventarioError as error:
            for mensaje in error.mensajes:
                flash(mensaje, "error")
    return _volver(vista="actual")


@bp.post("/reposicion/<int:producto_id>")
def reposicion(producto_id: int):
    _activo()
    form = LineaVentaForm()
    if form.validate_on_submit():
        try:
            inventario_service.reponer(
                producto_id,
                {
                    "cantidad": request.form.get("cantidad"),
                    "unidad_entrada": request.form.get("unidad_entrada"),
                },
            )
            flash("Reposición registrada.", "ok")
        except InventarioError as error:
            for mensaje in error.mensajes:
                flash(mensaje, "error")
    return _volver(vista="actual")


@bp.post("/lineas/<int:producto_id>")
def editar(producto_id: int):
    carrito_id = _activo()
    form = LineaVentaForm()
    if form.validate_on_submit():
        try:
            accion = venta_service.editar_cantidad(
                carrito_id, producto_id, form.cantidad.data
            )
            flash(
                "Producto quitado." if accion == "quitado" else "Cantidad actualizada.",
                "ok",
            )
        except VentaError as error:
            _mensajes(error)
    return _volver(vista="actual")


@bp.post("/lineas/<int:producto_id>/quitar")
def quitar(producto_id: int):
    carrito_id = _activo()
    form = LineaVentaForm()
    if form.validate_on_submit():
        try:
            venta_service.quitar_producto(carrito_id, producto_id)
            flash("Producto quitado.", "ok")
        except VentaError as error:
            _mensajes(error)
    return _volver(vista="actual")


@bp.post("/pendiente")
def dejar_pendiente():
    carrito_id = _activo()
    form = PendienteVentaForm()
    if form.validate_on_submit():
        try:
            session[CLAVE_SESION] = venta_service.dejar_pendiente(
                carrito_id, form.etiqueta.data
            )
            flash("Venta guardada como pendiente.", "ok")
        except VentaError as error:
            _mensajes(error)
    return _volver(vista="actual", q="")


@bp.post("/pendientes/<int:carrito_id>/retomar")
def retomar(carrito_id: int):
    actual = _activo()
    form = PendienteVentaForm()
    if form.validate_on_submit():
        try:
            session[CLAVE_SESION] = venta_service.retomar(
                actual,
                carrito_id,
                confirmar=_confirmado(form.confirmar.data),
            )
            flash("Venta retomada.", "ok")
        except VentaError as error:
            _mensajes(error)
            return _volver(vista="pendientes")
    return _volver(vista="actual", q="")


@bp.post("/pendientes/<int:carrito_id>/descartar")
def descartar(carrito_id: int):
    _activo()
    form = PendienteVentaForm()
    if form.validate_on_submit():
        try:
            venta_service.descartar_pendiente(
                carrito_id, confirmar=_confirmado(form.confirmar.data)
            )
            flash("Pendiente descartado.", "ok")
        except VentaError as error:
            _mensajes(error)
    return _volver(vista="pendientes")


@bp.post("/cancelar")
def cancelar():
    carrito_id = _activo()
    form = PendienteVentaForm()
    if form.validate_on_submit():
        try:
            venta_service.cancelar_activo(
                carrito_id, confirmar=_confirmado(form.confirmar.data)
            )
            flash("Carrito cancelado.", "ok")
        except VentaError as error:
            _mensajes(error)
    return _volver(vista="actual")


@bp.post("/precio")
def precio():
    _activo()
    form = PrecioVentaForm()
    if form.validate_on_submit():
        producto_id = _entero(form.producto_id.data)
        if producto_id is None:
            flash("El producto no existe.", "error")
        else:
            try:
                venta_service.actualizar_precio(producto_id, form.precio.data)
                flash("El precio se actualizó.", "ok")
            except VentaError as error:
                _mensajes(error)
    return _volver(vista="actual")
