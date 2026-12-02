from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

from app.db import begin_immediate, commit_transaccion, rollback_transaccion
from app.repositories import venta as venta_repo
from app.services.nombres_comerciales import marca_visible, texto_marcas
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


class VentaError(Exception):
    def __init__(self, mensajes: str | list[str]):
        if isinstance(mensajes, str):
            mensajes = [mensajes]
        self.mensajes = mensajes
        super().__init__(" ".join(mensajes))


def asegurar_activo(carrito_id) -> int:
    identificador = _identificador(carrito_id)
    if identificador is not None:
        carrito = venta_repo.obtener_carrito(identificador)
        if carrito is not None and carrito["estado"] == "EN_CURSO":
            return identificador
    nuevo = venta_repo.crear_carrito(ahora_local())
    commit_transaccion()
    return nuevo


def agregar_producto(carrito_id: int, producto_id: int, cantidad) -> None:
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
    def operacion() -> None:
        _requerir_en_curso(carrito_id)
        venta_repo.quitar_linea(carrito_id, producto_id)

    _ejecutar(operacion)


def cancelar_activo(carrito_id: int, *, confirmar: bool) -> None:
    if not confirmar:
        raise VentaError("Confirmá si querés cancelar la venta actual.")

    def operacion() -> None:
        _requerir_en_curso(carrito_id)
        venta_repo.vaciar_lineas(carrito_id)
        venta_repo.limpiar_etiqueta(carrito_id)

    _ejecutar(operacion)


def dejar_pendiente(carrito_id: int, etiqueta=None) -> int:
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
    return [_resumen_pendiente(fila) for fila in venta_repo.listar_pendientes()]


def retomar(carrito_actual_id: int, pendiente_id: int, *, confirmar: bool) -> int:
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
    if not confirmar:
        raise VentaError("Confirmá si querés descartar este pendiente.")

    def operacion() -> None:
        pendiente = venta_repo.obtener_carrito(pendiente_id)
        if pendiente is None or pendiente["estado"] != "PENDIENTE":
            raise VentaError("Ese carrito pendiente no existe.")
        venta_repo.eliminar_carrito(pendiente_id)

    _ejecutar(operacion)


def actualizar_precio(producto_id: int, precio) -> None:
    try:
        actualizar_precio_venta(producto_id, precio)
    except ProductoError as error:
        raise VentaError(error.mensajes) from None


def buscar(q=None, categoria=None, pagina=1, tamanio: int = TAMANIO_BUSQUEDA) -> dict:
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
    return venta_repo.listar_categorias()


def leer(carrito_id: int) -> dict:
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


def _ejecutar(operacion):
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
    if producto["activo"] != 1:
        raise VentaError("Este producto está inactivo.")
    if producto["tipo_venta"] != "UNIDAD":
        raise VentaError("Venta por peso disponible en una próxima versión.")
    if producto["precio_venta_actual"] is None:
        raise VentaError("Este producto no tiene un precio de venta.")


def _validar_stock(producto: dict, cantidad: int) -> None:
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
        "descripcion": fila["descripcion"],
        "marca": _marca_visible_de(fila),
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
        "descripcion": fila["descripcion"],
        "detalle": _detalle_visible(fila),
        "marca": _marca_visible_de(fila),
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
    return marca_visible(fila.get("marca"), fila.get("codigo_ean"))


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
    cantidad = fila.get("cantidad_presentacion")
    if cantidad is None:
        return ""
    numero = Decimal(str(cantidad))
    if numero == numero.to_integral_value():
        texto = str(int(numero))
    else:
        texto = format(numero, "f").rstrip("0").rstrip(".").replace(".", ",")
    unidad = (fila.get("unidad_presentacion") or "").strip()
    if unidad:
        return f"{texto} {unidad.lower()}"
    return texto


def _texto_busqueda(fila: dict) -> str:
    presentacion = _presentacion(fila)
    return _normalizar(
        " ".join(
            parte
            for parte in (
                fila.get("descripcion"),
                texto_marcas(fila.get("marca"), fila.get("codigo_ean")),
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
    if fila.get("tipo_venta") != "UNIDAD" or fila.get("precio_venta_actual") is None:
        return False
    if fila.get("stock_actual") is None:
        return False
    return _entero(fila["stock_actual"]) > 0


def _nivel_coincidencia(consulta: str, fila: dict) -> int | None:
    if not consulta:
        return None
    nombre = _normalizar(fila.get("descripcion"))
    marcas = _marcas_normalizadas(fila)
    texto = " ".join(_tokens(_texto_busqueda(fila)))
    consulta_tokens = _tokens(consulta)
    consulta_unida = " ".join(consulta_tokens)
    if consulta_unida == nombre:
        return 0
    if consulta_unida in marcas:
        return 50
    if nombre.startswith(consulta_unida) or any(marca.startswith(consulta_unida) for marca in marcas):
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
