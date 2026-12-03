"""Nombres comerciales para mostrar, sin modificar el catálogo.

El recurso `app/data/nombres_comerciales.json` se carga una vez por proceso.
La descripción y la marca se resuelven por separado. Una propuesta se aplica
solo si el producto pertenece al catálogo original y el campo guardado es
exactamente el valor original de la correspondencia. Una mayúscula, una tilde
o una cadena vacía distinta de null cuentan como edición y se conservan.

Una edición que vuelva a escribir exactamente el valor original no puede
distinguirse, con este mecanismo, de un campo que nunca se editó.
"""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path

ORIGEN_CATALOGO = "SEPA_DIA_MERLO"
_RUTA = Path(__file__).resolve().parent.parent / "data" / "nombres_comerciales.json"
_INDICE: dict[str, dict] | None = None

_CLAVES = (
    "codigo_ean",
    "descripcion_original",
    "marca_original",
    "cantidad_presentacion",
    "unidad_presentacion",
    "tipo_venta",
)


class ErrorNombresComerciales(RuntimeError):
    """El recurso de nombres comerciales falta o no tiene la estructura esperada."""


def ruta_recurso() -> Path:
    """Devuelve la ruta del JSON, anclada al archivo del módulo."""
    return _RUTA


def cargar_indice(ruta: Path | None = None) -> dict[str, dict]:
    """Lee y valida el recurso. No abre la seed ni la base operacional.

    Excepciones:
        ErrorNombresComerciales: el archivo no existe, no es JSON válido,
        no tiene la estructura esperada o repite un EAN.
    """
    origen = _RUTA if ruta is None else Path(ruta)
    if not origen.is_file():
        raise ErrorNombresComerciales(
            f"No se encontró el recurso de nombres comerciales: {origen}"
        )
    try:
        datos = json.loads(origen.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ErrorNombresComerciales(
            f"El recurso de nombres comerciales no es JSON válido: {origen}"
        ) from error
    if not isinstance(datos, dict) or not isinstance(datos.get("registros"), list):
        raise ErrorNombresComerciales(
            "El recurso de nombres comerciales debe incluir una lista 'registros'."
        )
    indice: dict[str, dict] = {}
    for registro in datos["registros"]:
        if not isinstance(registro, dict):
            raise ErrorNombresComerciales(
                "Cada correspondencia del recurso debe ser un objeto."
            )
        faltantes = [clave for clave in _CLAVES if clave not in registro]
        if faltantes:
            raise ErrorNombresComerciales(
                "Faltan campos en una correspondencia: " + ", ".join(faltantes)
            )
        ean = registro["codigo_ean"]
        if not isinstance(ean, str) or not ean:
            raise ErrorNombresComerciales(
                "codigo_ean debe ser texto y no puede estar vacío."
            )
        if ean in indice:
            raise ErrorNombresComerciales(
                f"El recurso repite el EAN {ean}."
            )
        indice[ean] = registro
    return indice


def indice() -> dict[str, dict]:
    """Devuelve el índice en memoria, cargándolo una sola vez."""
    global _INDICE
    if _INDICE is None:
        _INDICE = cargar_indice()
    return _INDICE


def correspondencia(codigo_ean: str | None) -> dict | None:
    """Busca la correspondencia por EAN. No consulta la base."""
    if codigo_ean is None:
        return None
    return indice().get(str(codigo_ean))


def descripcion_visible(producto: dict) -> str:
    """Elige la descripción comercial si la correspondencia sigue vigente."""
    guardada = _texto(producto.get("descripcion"))
    registro = _registro_aplicable(producto)
    if registro is None or "descripcion_propuesta" not in registro:
        return guardada
    if not _presentacion_vigente(producto, registro):
        return guardada
    if not _igual_exacto(producto.get("descripcion"), registro.get("descripcion_original")):
        return guardada
    return str(registro["descripcion_propuesta"])


def marca_visible(producto: dict) -> str:
    """Elige la marca comercial si la correspondencia sigue vigente.

    Si el usuario borró una marca que existía, no se restaura. Si la marca
    original era nula y sigue nula, sí puede aplicarse la propuesta. Una
    cadena vacía no equivale a null.
    """
    guardada = _texto(producto.get("marca"))
    registro = _registro_aplicable(producto)
    if registro is None or "marca_propuesta" not in registro:
        return guardada
    if not _igual_exacto(producto.get("marca"), registro.get("marca_original")):
        return guardada
    return str(registro["marca_propuesta"])


def textos_busqueda(producto: dict) -> str:
    """Junta los textos guardados y solo los alias que siguen vigentes.

    La normalización de mayúsculas y tildes queda para quien compara. Esta
    función no genera el nombre visible.
    """
    partes = [
        producto.get("codigo_ean"),
        producto.get("descripcion"),
        producto.get("marca"),
    ]
    descripcion = descripcion_visible(producto)
    marca = marca_visible(producto)
    if descripcion != _texto(producto.get("descripcion")):
        partes.append(descripcion)
    if marca != _texto(producto.get("marca")):
        partes.append(marca)
    cantidad = producto.get("cantidad_presentacion")
    unidad = producto.get("unidad_presentacion")
    if cantidad is not None and unidad:
        from decimal import Decimal, InvalidOperation

        try:
            numero = Decimal(str(cantidad))
        except (InvalidOperation, ValueError):
            numero = None
        if numero is not None and numero.is_finite() and numero > 0:
            decimal_texto = (
                str(int(numero)) if numero == numero.to_integral_value()
                else format(numero, "f").rstrip("0").rstrip(".")
            )
            partes.append(f"{decimal_texto} {unidad}")
            if str(unidad).upper() == "LT" and numero < 1:
                partes.append(f"{str(int(numero * 1000))} ml")
            elif str(unidad).upper() == "KG" and numero < 1:
                partes.append(f"{str(int(numero * 1000))} g")
    return " ".join(str(parte) for parte in partes if parte)


def normalizar_comparacion(valor) -> str:
    """Minúsculas y sin tildes, solo para comparar. No es un nombre visible."""
    if valor is None:
        return ""
    texto = unicodedata.normalize("NFD", str(valor))
    texto = "".join(caracter for caracter in texto if unicodedata.category(caracter) != "Mn")
    return " ".join(texto.casefold().replace(",", ".").split())


def coincide_consulta(producto: dict, consulta: str) -> bool:
    """Exige todos los términos en los textos vigentes, sin importar su orden.

    Cada término admite coincidencia parcial y conserva los signos literales.
    Los servicios de listado resuelven los EAN completos por separado.
    """
    terminos = normalizar_comparacion(consulta).split()
    if not terminos:
        return True
    texto = normalizar_comparacion(textos_busqueda(producto))
    return all(termino in texto for termino in terminos)


def _registro_aplicable(producto: dict) -> dict | None:
    if (producto.get("origen_catalogo") or "") != ORIGEN_CATALOGO:
        return None
    return correspondencia(producto.get("codigo_ean"))


def _texto(valor) -> str:
    if valor is None:
        return ""
    return str(valor)


def _igual_exacto(actual, original) -> bool:
    if actual is None or original is None:
        return actual is original
    return actual == original


def _numero(valor) -> float | None:
    if valor is None or valor == "":
        return None
    return float(valor)


def _presentacion_vigente(producto: dict, registro: dict) -> bool:
    if str(producto.get("tipo_venta") or "") != str(registro.get("tipo_venta") or ""):
        return False
    cantidad_actual = _numero(producto.get("cantidad_presentacion"))
    cantidad_original = _numero(registro.get("cantidad_presentacion"))
    if cantidad_actual is None or cantidad_original is None:
        if cantidad_actual != cantidad_original:
            return False
    elif abs(cantidad_actual - cantidad_original) > 1e-6:
        return False
    unidad_actual = str(producto.get("unidad_presentacion") or "").strip().casefold()
    unidad_original = str(registro.get("unidad_presentacion") or "").strip().casefold()
    return unidad_actual == unidad_original
