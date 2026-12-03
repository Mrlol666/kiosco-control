"""Presentación comercial legible, sin modificar los valores del catálogo."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from app.services.nombres_comerciales import descripcion_visible


UNIDADES = {
    "LT": "L",
    "ML": "ml",
    "CL": "cl",
    "KG": "kg",
    "GR": "g",
    "G": "g",
    "UD": "un.",
    "UN": "un.",
    "MT": "m",
    "M2": "m²",
}


def _numero(numero: Decimal) -> str:
    return format(numero, "f").rstrip("0").rstrip(".").replace(".", ",") if numero % 1 else str(int(numero))


def formatear_presentacion(producto: dict) -> str:
    """Devuelve '2,25 L', '500 ml', '250 g', etc. si hay datos reales.

    Convierte solo las fracciones de litro o kilogramo para facilitar
    identificación. No inventa variantes cuando la ficha carece de presentación.
    """
    cantidad = producto.get("cantidad_presentacion")
    if cantidad is None or cantidad == "":
        return ""
    try:
        numero = Decimal(str(cantidad))
    except (InvalidOperation, ValueError):
        return ""
    if not numero.is_finite() or numero <= 0:
        return ""
    unidad_original = str(producto.get("unidad_presentacion") or "").strip().upper()
    if not unidad_original:
        return _numero(numero)
    if unidad_original == "LT" and numero < 1:
        numero *= 1000
        unidad = "ml"
    elif unidad_original == "KG" and numero < 1:
        numero *= 1000
        unidad = "g"
    else:
        unidad = UNIDADES.get(unidad_original, unidad_original.lower())
    return f"{_numero(numero)} {unidad}"


def nombre_con_presentacion(producto: dict) -> str:
    """Nombre comercial y tamaño para identificar una variante en cualquier pantalla."""
    nombre = descripcion_visible(producto)
    presentacion = formatear_presentacion(producto)
    return f"{nombre} · {presentacion}" if presentacion else nombre
