"""Armado del carrito. No descuenta stock ni confirma la venta."""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from app.db import begin_immediate, commit_transaccion, rollback_transaccion
from app.repositories import venta as venta_repo
from app.services.presentaciones import formatear_presentacion

from app.services.nombres_comerciales import (
    descripcion_visible,
    marca_visible,
    textos_busqueda,
)
from app.services.productos import ProductoError, actualizar_precio_venta, format_precio
from app.tiempo import ahora_local

CLAVE_SESION = "carrito_activo_id"
TAMANIO_BUSQUEDA = 12
SUSTITUCIONES = {
    "gasosa": "gaseosa",
    "gaseo": "gaseosa",
    "shampu": "champu",
    "shampoo": "champu",
    "shampo": "champu",
    "sprit": "sprite",
    "fideo": "fideos",
}
NOMBRES_MEDIOS_PAGO = {
    "efectivo": "Efectivo",
    "transferencia": "Transferencia",
    "debito": "Débito",
    "credito": "Crédito",
}


class VentaError(Exception):
    """Error del servicio de venta, con mensajes para mostrar al usuario.

    No revierte transacciones por sí misma. El rollback lo hace _ejecutar
    después de haber iniciado la transacción.

    Atributos:
        mensajes: textos para mostrar al usuario.
    """

    def __init__(self, mensajes: str | list[str]):
        if isinstance(mensajes, str):
            mensajes = [mensajes]
        self.mensajes = mensajes
        super().__init__(" ".join(mensajes))


def asegurar_activo(carrito_id) -> int:
    """Devuelve el carrito EN_CURSO indicado o crea uno nuevo.

    No guarda líneas, precios ni stock en la sesión. Si crea un carrito,
    confirma ese alta. No modifica existencias.

    Retorna:
        El identificador del carrito activo.
    """
    identificador = _identificador(carrito_id)
    if identificador is not None:
        carrito = venta_repo.obtener_carrito(identificador)
        if carrito is not None and carrito["estado"] == "EN_CURSO":
            return identificador
    nuevo = venta_repo.crear_carrito(ahora_local())
    commit_transaccion()
    return nuevo


def agregar_producto(carrito_id: int, producto_id: int, cantidad) -> None:
    """Suma unidades de un producto al carrito en curso.

    Solo admite productos activos, por unidad y con precio. La cantidad debe
    ser un entero mayor que cero y el total de la línea no puede superar el
    stock disponible. No descuenta existencias.

    Excepciones:
        VentaError: carrito inválido, producto no vendible o stock insuficiente.
    """
    pedida = _cantidad_unidad(cantidad)

    def operacion() -> None:
        _requerir_en_curso(carrito_id)
        producto = _producto_en_transaccion(producto_id)
        _validar_vendible(producto)
        actual = venta_repo.obtener_linea(carrito_id, producto_id)
        acumulada = pedida if actual is None else _entero(actual["cantidad"]) + pedida
        _validar_stock(producto, acumulada)
        venta_repo.guardar_cantidad(carrito_id, producto_id, acumulada)

    _ejecutar(operacion)


def editar_cantidad(carrito_id: int, producto_id: int, cantidad) -> str:
    """Reemplaza la cantidad de una línea o la elimina si el valor es cero.

    Una cantidad cero no se guarda: se quita la línea y el retorno es
    «quitado». Cualquier otra cantidad válida deja «actualizada». No modifica
    el stock.

    Excepciones:
        VentaError: la línea no existe, la cantidad no es un entero positivo
        dentro del stock o el producto ya no es vendible.
    """
    if _es_cero(cantidad):
        def quitar() -> None:
            _requerir_en_curso(carrito_id)
            if venta_repo.obtener_linea(carrito_id, producto_id) is None:
                raise VentaError("Ese producto no está en el carrito.")
            venta_repo.quitar_linea(carrito_id, producto_id)

        _ejecutar(quitar)
        return "quitado"

    pedida = _cantidad_unidad(cantidad)

    def operacion() -> None:
        _requerir_en_curso(carrito_id)
        if venta_repo.obtener_linea(carrito_id, producto_id) is None:
            raise VentaError("Ese producto no está en el carrito.")
        producto = _producto_en_transaccion(producto_id)
        _validar_vendible(producto)
        _validar_stock(producto, pedida)
        venta_repo.guardar_cantidad(carrito_id, producto_id, pedida)

    _ejecutar(operacion)
    return "actualizada"


def quitar_producto(carrito_id: int, producto_id: int) -> None:
    """Quita una línea del carrito en curso. No modifica el stock.

    Excepciones:
        VentaError: no hay una venta en curso válida.
    """
    def operacion() -> None:
        _requerir_en_curso(carrito_id)
        venta_repo.quitar_linea(carrito_id, producto_id)

    _ejecutar(operacion)


def cancelar_activo(carrito_id: int, *, confirmar: bool) -> None:
    """Vacía las líneas y borra la etiqueta, conservando el mismo carrito.

    No descuenta ni repone stock. Exige confirmación.

    Excepciones:
        VentaError: falta la confirmación o el carrito no está en curso.
    """
    if not confirmar:
        raise VentaError("Confirmá si querés cancelar la venta actual.")

    def operacion() -> None:
        _requerir_en_curso(carrito_id)
        venta_repo.vaciar_lineas(carrito_id)
        venta_repo.limpiar_etiqueta(carrito_id)

    _ejecutar(operacion)


def dejar_pendiente(carrito_id: int, etiqueta=None) -> int:
    """Pasa el carrito a PENDIENTE y abre otro EN_CURSO.

    Guarda la etiqueta enviada, incluso si queda vacía. El carrito pendiente
    conserva sus líneas. No modifica el stock.

    Retorna:
        El identificador del nuevo carrito en curso.

    Excepciones:
        VentaError: el carrito está vacío o no está en curso.
    """
    texto = _etiqueta(etiqueta)

    def operacion() -> int:
        _requerir_en_curso(carrito_id)
        if venta_repo.contar_lineas(carrito_id) == 0:
            raise VentaError("El carrito está vacío. No hay una venta para dejar pendiente.")
        venta_repo.marcar_pendiente(
            carrito_id,
            ahora_local(),
            texto,
            actualizar_etiqueta=True,
        )
        return venta_repo.crear_carrito(ahora_local())

    return _ejecutar(operacion)


def listar_pendientes() -> list[dict]:
    """Resume los carritos PENDIENTE con sus precios actuales. Solo lee."""
    return [_resumen_pendiente(fila) for fila in venta_repo.listar_pendientes()]


def retomar(carrito_actual_id: int, pendiente_id: int, *, confirmar: bool) -> int:
    """Vuelve a dejar un pendiente como carrito EN_CURSO.

    Si el carrito actual está vacío, se elimina. Si tiene productos, hace
    falta confirmar: pasa a PENDIENTE y conserva la etiqueta que ya tenía.
    No modifica el stock.

    Retorna:
        El identificador del carrito retomado.

    Excepciones:
        VentaError: el pendiente no existe o falta confirmar el reemplazo.
    """
    def operacion() -> int:
        _requerir_en_curso(carrito_actual_id)
        pendiente = venta_repo.obtener_carrito(pendiente_id)
        if pendiente is None or pendiente["estado"] != "PENDIENTE":
            raise VentaError("Ese carrito pendiente no existe.")
        if pendiente_id == carrito_actual_id:
            raise VentaError("Ese carrito ya es la venta actual.")
        vacio = venta_repo.contar_lineas(carrito_actual_id) == 0
        if not vacio and not confirmar:
            raise VentaError(
                "La venta actual tiene productos. "
                "Confirmá si querés dejarla pendiente y abrir la otra."
            )
        if vacio:
            venta_repo.eliminar_carrito(carrito_actual_id)
        else:
            venta_repo.marcar_pendiente(carrito_actual_id, ahora_local(), None)
        venta_repo.marcar_en_curso(pendiente_id)
        return pendiente_id

    return _ejecutar(operacion)


def descartar_pendiente(pendiente_id: int, *, confirmar: bool) -> None:
    """Elimina un carrito PENDIENTE y sus líneas. No modifica el stock.

    Excepciones:
        VentaError: falta la confirmación o el pendiente no existe.
    """
    if not confirmar:
        raise VentaError("Confirmá si querés descartar este pendiente.")

    def operacion() -> None:
        pendiente = venta_repo.obtener_carrito(pendiente_id)
        if pendiente is None or pendiente["estado"] != "PENDIENTE":
            raise VentaError("Ese carrito pendiente no existe.")
        venta_repo.eliminar_carrito(pendiente_id)

    _ejecutar(operacion)


def actualizar_precio(producto_id: int, precio) -> None:
    """Actualiza el precio de venta del producto y lo deja confirmado.

    No aplica un descuento a la línea ni cambia el stock. El carrito vuelve
    a leer ese precio al calcular subtotales.

    Excepciones:
        VentaError: el producto o el precio no se pudieron actualizar.
    """
    try:
        actualizar_precio_venta(producto_id, precio)
    except ProductoError as error:
        raise VentaError(error.mensajes) from None


def buscar(q=None, categoria=None, pagina=1, tamanio: int = TAMANIO_BUSQUEDA) -> dict:
    """Busca productos activos, ordena todo el resultado y después pagina.

    No escribe en la base ni descuenta stock. También admite una búsqueda solo
    por categoría. El resultado queda vacío cuando tanto la consulta textual
    como la categoría están vacías. La categoría, si viene informada, filtra
    por igualdad normalizada.

    Retorna:
        La página pedida, el total y los datos para seguir paginando.
    """
    consulta = (q or "").strip()
    categoria_texto = (categoria or "").strip()
    if not consulta and not categoria_texto:
        return _busqueda_vacia(consulta, categoria_texto)
    ordenados = ordenar_busqueda(
        venta_repo.listar_activos_busqueda(),
        consulta,
        categoria_texto,
    )
    tamanio = tamanio if tamanio > 0 else TAMANIO_BUSQUEDA
    pagina = pagina if isinstance(pagina, int) and pagina > 0 else 1
    total = len(ordenados)
    paginas = ceil_div(total, tamanio)
    if paginas and pagina > paginas:
        pagina = paginas
    inicio = (pagina - 1) * tamanio
    return {
        "resultados": [_presentar_busqueda(fila) for fila in ordenados[inicio : inicio + tamanio]],
        "total": total,
        "pagina": pagina if total else 0,
        "paginas": paginas,
        "tamanio": tamanio,
        "recortado": pagina < paginas,
        "q": consulta,
        "categoria": categoria_texto,
    }


def ordenar_busqueda(filas: list[dict], consulta: str, categoria: str = "") -> list[dict]:
    """Ordena coincidencias antes de paginar.

    La relevancia textual manda. En una consulta de una palabra, las
    coincidencias claras comparten banda y, dentro de ella, se prioriza un
    producto disponible. Disponible exige venta por unidad, precio de venta
    configurado y stock inicializado mayor que cero. Una coincidencia débil
    no queda delante de una clara. Con dos o más palabras, el nivel textual
    precede a esa disponibilidad. El orden es estable por nombre e
    identificador.
    """
    categoria_norm = _normalizar(categoria)
    consulta_norm = _normalizar(consulta)
    puntuados = []
    for fila in filas:
        if categoria_norm and _normalizar(fila.get("categoria")) != categoria_norm:
            continue
        nivel = _nivel_coincidencia(consulta_norm, fila)
        if consulta_norm and nivel is None:
            continue
        if not consulta_norm and not categoria_norm:
            continue
        if nivel is None:
            nivel = 300
        puntuados.append((*_clave_orden(nivel, fila, _tokens(consulta_norm)), fila))
    puntuados.sort()
    return [item[-1] for item in puntuados]


def listar_categorias() -> list[str]:
    """Devuelve las categorías cargadas en productos activos. Solo lee."""
    return venta_repo.listar_categorias()


def leer(carrito_id: int) -> dict:
    """Calcula líneas, subtotales y total con los precios actuales.

    No guarda esos importes ni modifica el stock. Avisa si una cantidad pedida
    ya no entra en el stock disponible, sin corregirla.

    Excepciones:
        VentaError: el carrito no existe.
    """
    carrito = venta_repo.obtener_carrito(carrito_id)
    if carrito is None:
        raise VentaError("El carrito no existe.")
    lineas = [_presentar_linea(fila) for fila in venta_repo.listar_lineas(carrito_id)]
    total = sum(linea["subtotal"] for linea in lineas)
    return {
        "carrito_id": carrito["carrito_id"],
        "estado": carrito["estado"],
        "creado_en": carrito["creado_en"],
        "pendiente_en": carrito["pendiente_en"],
        "etiqueta": carrito["etiqueta"],
        "lineas": lineas,
        "total": total,
        "total_mostrar": format_precio(total),
        "productos_distintos": len(lineas),
        "unidades": sum(linea["cantidad"] for linea in lineas),
        "requiere_correccion": any(linea["aviso_stock"] for linea in lineas),
    }


def listar_medios_pago() -> list[dict]:
    """Opciones habilitadas. El frontend no decide cuáles son válidas."""
    return [
        {"medio_pago_id": medio["medio_pago_id"], "nombre": _nombre_pago(medio["nombre"])}
        for medio in venta_repo.listar_medios_pago()
    ]


def confirmar_venta(carrito_id: int, medio_pago_id: int) -> dict:
    """Cierra una venta de UNIDAD con stock y detalle histórico atómicos.

    Vuelve a leer todas las líneas y los precios dentro de BEGIN IMMEDIATE.
    El carrito se elimina junto con sus líneas solo tras registrar la venta,
    siempre en la misma transacción: un reintento no puede venderlo dos veces.
    """
    try:
        begin_immediate()
        _requerir_en_curso(carrito_id)
        medio = venta_repo.obtener_medio_pago(medio_pago_id)
        if medio is None or medio["activo"] != 1 or _nombre_pago(medio["nombre"]) is None:
            raise VentaError("Elegí un medio de pago válido y habilitado.")

        lineas = venta_repo.listar_lineas(carrito_id)
        if not lineas:
            raise VentaError("El carrito está vacío. Agregá productos antes de confirmar.")

        detalles = []
        total = Decimal("0.00")
        for linea in lineas:
            if linea["activo"] != 1:
                raise VentaError("Un producto del carrito está inactivo. Revisá la venta.")
            if linea["tipo_venta"] != "UNIDAD" or linea["unidad_stock"] != "UNIDAD":
                raise VentaError("La venta por peso no está disponible en esta versión.")
            cantidad = _entero(linea["cantidad"])
            if cantidad <= 0:
                raise VentaError("La cantidad del carrito debe ser mayor que cero.")
            _validar_stock(linea, cantidad)
            precio = _importe_valido(linea["precio_venta_actual"], "precio de venta")
            if precio != precio.quantize(Decimal("0.01")):
                raise VentaError("El precio de venta debe tener como máximo dos decimales.")
            costo = _importe_valido(
                linea["precio_compra_actual"], "costo", opcional=True,
            )
            subtotal = (precio * cantidad).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP,
            )
            total += subtotal
            detalles.append((linea["producto_id"], cantidad, precio, costo, subtotal))

        total = total.quantize(Decimal("0.01"))
        fecha_hora = ahora_local()
        venta_id = venta_repo.crear_venta(fecha_hora, medio_pago_id, float(total))
        for producto_id, cantidad, precio, costo, subtotal in detalles:
            venta_repo.crear_detalle_venta(
                venta_id=venta_id,
                producto_id=producto_id,
                cantidad=cantidad,
                precio_unitario=float(precio),
                costo_unitario=None if costo is None else float(costo),
                subtotal=float(subtotal),
            )
            venta_repo.descontar_stock_venta(producto_id, cantidad)
            venta_repo.registrar_movimiento_venta(
                venta_id=venta_id,
                producto_id=producto_id,
                cantidad=cantidad,
                fecha_hora=fecha_hora,
            )
        venta_repo.eliminar_carrito(carrito_id)
        commit_transaccion()
        return {
            "venta_id": venta_id,
            "medio_pago": _nombre_pago(medio["nombre"]),
            "total": float(total),
            "total_mostrar": format_precio(total),
        }
    except VentaError:
        rollback_transaccion()
        raise
    except Exception:
        rollback_transaccion()
        raise VentaError(
            "No se pudo confirmar la venta. No se registraron cambios."
        ) from None


def _importe_valido(valor, etiqueta: str, *, opcional: bool = False) -> Decimal | None:
    if valor is None:
        if opcional:
            return None
        raise VentaError(f"Un producto no tiene {etiqueta} configurado.")
    try:
        importe = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        raise VentaError(f"Hay un {etiqueta} inválido. Revisá el producto.") from None
    if not importe.is_finite() or importe < 0:
        raise VentaError(f"Hay un {etiqueta} inválido. Revisá el producto.")
    return importe


def _nombre_pago(nombre: str) -> str | None:
    """Nombres amigables sin alterar los valores/IDs de la seed."""
    texto = unicodedata.normalize("NFD", nombre.casefold())
    clave = "".join(letra for letra in texto if unicodedata.category(letra) != "Mn")
    return NOMBRES_MEDIOS_PAGO.get(clave)


def _ejecutar(operacion):
    """Ejecuta un cambio del carrito dentro de una transacción inmediata.

    begin_immediate queda fuera del bloque que captura errores. Una vez
    iniciada la transacción, la operación y su confirmación están protegidas:
    VentaError u otro error revierten el carrito. No toca el stock.

    Excepciones:
        VentaError: el error original o un fallo genérico de guardado.
    """
    begin_immediate()
    try:
        resultado = operacion()
        commit_transaccion()
        return resultado
    except VentaError:
        rollback_transaccion()
        raise
    except Exception:
        rollback_transaccion()
        raise VentaError("No se pudo guardar el carrito.") from None


def _requerir_en_curso(carrito_id: int) -> dict:
    carrito = venta_repo.obtener_carrito(carrito_id)
    if carrito is None or carrito["estado"] != "EN_CURSO":
        raise VentaError("No hay una venta en curso válida.")
    return carrito


def _producto_en_transaccion(producto_id: int) -> dict:
    producto = venta_repo.obtener_producto_para_venta(producto_id)
    if producto is None:
        raise VentaError("El producto no existe.")
    return producto


def _validar_vendible(producto: dict) -> None:
    """Exige un producto activo, por unidad y con precio de venta.

    La venta por peso no está implementada y se rechaza. No consulta ni
    modifica el stock.

    Excepciones:
        VentaError: el producto no puede agregarse al carrito.
    """
    if producto["activo"] != 1:
        raise VentaError("Este producto está inactivo.")
    if producto["tipo_venta"] != "UNIDAD":
        raise VentaError("Venta por peso disponible en una próxima versión.")
    if producto["precio_venta_actual"] is None:
        raise VentaError("Este producto no tiene un precio de venta.")


def _validar_stock(producto: dict, cantidad: int) -> None:
    """Comprueba que la cantidad entre en el stock disponible.

    NULL no es cero: se informa como stock sin inicializar. No descuenta
    unidades.

    Excepciones:
        VentaError: stock ausente, sin existencias o insuficiente.
    """
    if producto["stock_actual"] is None:
        raise VentaError("Stock sin inicializar.")
    disponible = _entero(producto["stock_actual"])
    if disponible <= 0:
        raise VentaError("Sin existencias.")
    if cantidad > disponible:
        raise VentaError(f"No hay suficiente stock. Hay {disponible} y pediste {cantidad}.")


def _presentar_linea(fila: dict) -> dict:
    cantidad = _entero(fila["cantidad"])
    precio = fila["precio_venta_actual"]
    subtotal = 0.0 if precio is None else float(Decimal(str(precio)) * Decimal(cantidad))
    return {
        "producto_id": fila["producto_id"],
        "descripcion": descripcion_visible(fila),
        "marca": marca_visible(fila),
        "presentacion": _presentacion(fila),
        "detalle": _detalle_visible(fila),
        "cantidad": cantidad,
        "puede_aumentar": _puede_aumentar(cantidad, fila),
        "precio_venta_actual": None if precio is None else float(precio),
        "precio_mostrar": format_precio(precio),
        "stock_actual": None if fila["stock_actual"] is None else _entero(fila["stock_actual"]),
        "subtotal": subtotal,
        "subtotal_mostrar": format_precio(subtotal),
        "aviso_stock": _aviso_stock(cantidad, fila["stock_actual"]),
    }


def _aviso_stock(cantidad: int, stock_actual) -> str | None:
    if stock_actual is None:
        return f"Pediste {cantidad} y ahora el stock está sin inicializar."
    disponible = _entero(stock_actual)
    if cantidad > disponible:
        return f"Pediste {cantidad}. Ahora hay {disponible} disponible."
    return None


def _resumen_pendiente(carrito: dict) -> dict:
    lectura = leer(carrito["carrito_id"])
    return {
        "carrito_id": carrito["carrito_id"],
        "pendiente_en": carrito["pendiente_en"],
        "etiqueta": carrito["etiqueta"],
        "total": lectura["total"],
        "total_mostrar": lectura["total_mostrar"],
        "titulo": _titulo_pendiente(carrito.get("etiqueta"), carrito.get("pendiente_en")),
        "resumen": [_resumen_linea(linea) for linea in lectura["lineas"][:3]],
        "restantes": max(0, len(lectura["lineas"]) - 3),
        "lineas": lectura["lineas"],
        "requiere_correccion": lectura["requiere_correccion"],
    }


def _titulo_pendiente(etiqueta: str | None, pendiente_en: str | None) -> str:
    if etiqueta:
        return etiqueta
    if pendiente_en and len(pendiente_en) >= 16:
        return f"Pendiente {pendiente_en[11:16]}"
    return "Pendiente"


def _bloqueo_busqueda(producto: dict) -> str | None:
    if producto["tipo_venta"] != "UNIDAD":
        return "Venta por peso disponible en una próxima versión"
    if producto["precio_venta_actual"] is None:
        return "Producto sin precio de venta"
    if producto["stock_actual"] is None:
        return "Stock sin inicializar"
    if _entero(producto["stock_actual"]) <= 0:
        return "Sin existencias"
    return None


def _presentar_busqueda(fila: dict) -> dict:
    bloqueo = _bloqueo_busqueda(fila)
    stock = None if fila["stock_actual"] is None else _entero(fila["stock_actual"])
    return {
        "producto_id": fila["producto_id"],
        "descripcion": descripcion_visible(fila),
        "detalle": _detalle_visible(fila),
        "marca": marca_visible(fila),
        "presentacion": _presentacion(fila),
        "tipo_venta": fila.get("tipo_venta"),
        "precio_mostrar": format_precio(fila["precio_venta_actual"]),
        "stock_actual": stock,
        "puede_agregar": bloqueo is None,
        "bloqueo": bloqueo,
    }


def _busqueda_vacia(consulta: str, categoria: str) -> dict:
    return {
        "resultados": [],
        "total": 0,
        "pagina": 0,
        "paginas": 0,
        "tamanio": TAMANIO_BUSQUEDA,
        "recortado": False,
        "q": consulta,
        "categoria": categoria,
    }


def ceil_div(total: int, tamanio: int) -> int:
    if total <= 0:
        return 0
    return (total + tamanio - 1) // tamanio


def _normalizar(valor) -> str:
    """Minúsculas sin tildes, con decimales unificados y dígitos separados.

    No aplica sinónimos. None se convierte en texto vacío.
    """
    if valor is None:
        return ""
    texto = unicodedata.normalize("NFD", str(valor))
    texto = "".join(caracter for caracter in texto if unicodedata.category(caracter) != "Mn")
    texto = texto.lower().replace("\u00a0", " ")
    caracteres = []
    indice = 0
    while indice < len(texto):
        caracter = texto[indice]
        if caracter == "," and indice > 0 and indice + 1 < len(texto) and texto[indice - 1].isdigit() and texto[indice + 1].isdigit():
            caracteres.append(".")
        elif caracter.isalnum() or caracter == ".":
            caracteres.append(caracter)
        else:
            caracteres.append(" ")
        indice += 1
    texto = "".join(caracteres)
    texto = re.sub(r"(\d)([a-z])", r"\1 \2", texto)
    texto = re.sub(r"([a-z])(\d)", r"\1 \2", texto)
    return " ".join(texto.split())


def _marca_visible_de(fila: dict) -> str:
    return marca_visible(fila)


def _resumen_linea(linea: dict) -> str:
    marca = (linea.get("marca") or "").strip()
    if marca:
        return f"{linea['descripcion']} · {marca}"
    return linea["descripcion"]


def _puede_aumentar(cantidad: int, fila: dict) -> bool:
    if fila.get("activo") == 0 or fila.get("tipo_venta") not in (None, "UNIDAD"):
        return False
    if fila.get("precio_venta_actual") is None or fila.get("stock_actual") is None:
        return False
    disponible = _entero(fila["stock_actual"])
    return disponible > 0 and cantidad < disponible


def _clave_orden(nivel: int, fila: dict, consulta_tokens: list[str]) -> tuple:
    """Arma la clave de ordenamiento sin modificar la fila.

    La disponibilidad la define _esta_disponible: venta por unidad, precio
    configurado y stock inicializado mayor que cero. Con dos o más palabras,
    el nivel textual va antes que esa disponibilidad. Con una palabra, las
    coincidencias claras comparten banda y dentro de ella se prioriza el
    producto disponible.
    """
    disponible = 0 if _esta_disponible(fila) else 1
    nombre = _normalizar(fila.get("descripcion"))
    identificador = fila["producto_id"]
    if len(consulta_tokens) >= 2:
        return (nivel, disponible, nombre, identificador)
    banda = 0 if nivel <= 200 else 1
    return (banda, disponible, nivel, nombre, identificador)


def _detalle_visible(fila: dict) -> str:
    partes = []
    marca = _marca_visible_de(fila)
    if marca:
        partes.append(marca)
    presentacion = _presentacion(fila)
    if presentacion:
        partes.append(presentacion)
    return " · ".join(partes)


def _presentacion(fila: dict) -> str:
    return formatear_presentacion(fila)


def _texto_busqueda(fila: dict) -> str:
    presentacion = _presentacion(fila)
    return _normalizar(
        " ".join(
            parte
            for parte in (
                textos_busqueda(fila),
                fila.get("categoria"),
                presentacion,
            )
            if parte
        )
    )


def _marcas_normalizadas(fila: dict) -> set[str]:
    original = _normalizar(fila.get("marca"))
    visible = _normalizar(_marca_visible_de(fila))
    return {marca for marca in (original, visible) if marca}


def _es_cero(valor) -> bool:
    if valor is None or str(valor).strip() == "":
        return False
    limpio = str(valor).strip().replace(",", ".")
    if limpio.startswith("+"):
        limpio = limpio[1:]
    try:
        numero = Decimal(limpio)
    except InvalidOperation:
        return False
    return numero == 0


def _tokens(texto: str) -> list[str]:
    return [SUSTITUCIONES.get(token, token) for token in _normalizar(texto).split() if token]


def _esta_disponible(fila: dict) -> bool:
    """Exige venta por unidad, precio configurado y stock inicializado mayor que cero."""
    if fila.get("tipo_venta") != "UNIDAD" or fila.get("precio_venta_actual") is None:
        return False
    if fila.get("stock_actual") is None:
        return False
    return _entero(fila["stock_actual"]) > 0


def _nivel_coincidencia(consulta: str, fila: dict) -> int | None:
    """Mide la cercanía textual. Un número menor es una coincidencia mejor.

    Usa la descripción, la marca original, la marca comercial verificada y
    la presentación. 0 es el nombre exacto, 50 la marca exacta, 100 un
    prefijo, 200 todas las palabras y 400 un parecido de una letra. None
    significa que no coincide. No mira el stock.
    """
    if not consulta:
        return None
    nombres = {_normalizar(fila.get("descripcion")), _normalizar(descripcion_visible(fila))}
    nombres.discard("")
    marcas = _marcas_normalizadas(fila)
    texto = " ".join(_tokens(_texto_busqueda(fila)))
    consulta_tokens = _tokens(consulta)
    consulta_unida = " ".join(consulta_tokens)
    if consulta_unida in nombres:
        return 0
    if consulta_unida in marcas:
        return 50
    if any(candidato.startswith(consulta_unida) for candidato in nombres) or any(
        marca.startswith(consulta_unida) for marca in marcas
    ):
        return 100
    if _tokens_presentes(consulta_tokens, texto):
        return 200
    if _tokens_aproximados(consulta_tokens, texto):
        return 400
    return None


def _tokens_presentes(tokens: list[str], texto: str) -> bool:
    palabras = texto.split()
    return all(_token_en_texto(token, palabras) for token in tokens)


def _token_en_texto(token: str, palabras: list[str]) -> bool:
    if token in palabras:
        return True
    if len(token) >= 4 and any(token in palabra for palabra in palabras):
        return True
    if token == "zero" and "azucar" in palabras:
        return True
    return False


def _tokens_aproximados(tokens: list[str], texto: str) -> bool:
    palabras = texto.split()
    for token in tokens:
        if token in palabras:
            continue
        if len(token) < 5:
            return False
        if not any(_parecido(token, palabra) for palabra in palabras):
            return False
    return True


def _parecido(izquierdo: str, derecho: str) -> bool:
    if len(derecho) < 5 or izquierdo[:3] != derecho[:3]:
        return False
    return _distancia(izquierdo, derecho) == 1


def _distancia(izquierdo: str, derecho: str) -> int:
    if abs(len(izquierdo) - len(derecho)) > 1:
        return 2
    anterior = list(range(len(derecho) + 1))
    for i, letra_a in enumerate(izquierdo, start=1):
        actual = [i]
        for j, letra_b in enumerate(derecho, start=1):
            costo = 0 if letra_a == letra_b else 1
            actual.append(min(actual[j - 1] + 1, anterior[j] + 1, anterior[j - 1] + costo))
        anterior = actual
    return anterior[-1]


def _cantidad_unidad(valor) -> int:
    """Exige un entero de unidades mayor que cero.

    Cero, negativos y fracciones se rechazan. La eliminación de una línea en
    cero la resuelve editar_cantidad antes de llamar a esta función.

    Excepciones:
        VentaError: la cantidad está vacía o no es un entero positivo.
    """
    if valor is None or str(valor).strip() == "":
        raise VentaError("La cantidad es obligatoria.")
    limpio = str(valor).strip().replace(",", ".")
    if limpio.startswith("+"):
        limpio = limpio[1:]
    negativo = limpio.startswith("-")
    if negativo:
        limpio = limpio[1:]
    try:
        numero = Decimal(limpio)
    except InvalidOperation:
        raise VentaError("La cantidad no es válida.") from None
    if negativo or numero < 0:
        raise VentaError("La cantidad no puede ser negativa.")
    if numero == 0:
        raise VentaError("La cantidad debe ser mayor que cero.")
    if numero != numero.to_integral_value():
        raise VentaError("La cantidad debe ser un número entero de unidades.")
    return int(numero)


def _entero(valor) -> int:
    numero = Decimal(str(valor))
    if numero != numero.to_integral_value():
        raise VentaError("La cantidad registrada no es un número entero.")
    return int(numero)


def _identificador(valor) -> int | None:
    if valor is None or valor is False:
        return None
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        return None
    if numero <= 0:
        return None
    return numero


def _etiqueta(valor) -> str | None:
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None
