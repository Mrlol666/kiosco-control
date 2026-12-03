"""Nombres comerciales verificados para mostrar, sin modificar el catálogo.

Los valores originales de `marca` siguen guardados. Esta capa solo elige
el texto visible cuando un EAN quedó corroborado. La fecha y las fuentes
están en docs/AUDITORIA_MARCAS.md.
"""

from __future__ import annotations

FECHA_CONSULTA = "2026-12-02"

_LUCCHETTI = {
    "7790070036438",
    "7790070317452",
    "7790070318381",
    "7790070318398",
    "7790070320940",
    "7790070336026",
    "7790070336118",
    "7790070336149",
    "7790070336361",
    "7790070336385",
    "7790070431486",
    "7790070431509",
    "7790070431516",
    "7790070433275",
    "7790070562067",
    "7790070562074",
    "7790070562128",
}

_LA_SERENISIMA = {
    "7790742222909",
    "7790742223005",
    "7790742223104",
    "7790742335500",
    "7790742335609",
    "7790742348005",
    "7790742348302",
    "7790742363008",
    "7790742363107",
    "7790742436207",
    "7790742625205",
    "7790742625304",
}

_COCA_COLA = {
    "7790895000218",
    "7790895000232",
    "7790895000430",
    "7790895000782",
    "7790895000997",
    "7790895001413",
    "7790895001451",
    "7790895001482",
    "7790895005794",
    "7790895006418",
    "7790895007217",
    "7790895012259",
    "7790895012273",
    "7790895012440",
    "7790895067532",
    "7790895067556",
    "7790895067570",
    "7790895067617",
    "7790895068096",
    "7790895642081",
    "7790895642104",
    "7790895650048",
    "7790895650833",
    "7790895650840",
    "7790895650864",
    "7790895651571",
}

_MOLINOS_ALA = {
    "7791120031557",
    "7791120031564",
    "7791120037559",
    "7791120037566",
    "7791120098093",
    "7791120098109",
    "7791120098116",
    "7791120098888",
    "7791120100819",
    "7791120102769",
    "7791120103148",
    "7791120103858",
    "7791120104954",
}

_LA_PAULINA = {
    "7790398100118",
    "7794990879656",
    "7794990880003",
}

POR_EAN = {
    **{ean: "Lucchetti" for ean in _LUCCHETTI},
    **{ean: "La Serenísima" for ean in _LA_SERENISIMA},
    **{ean: "Coca-Cola" for ean in _COCA_COLA},
    **{ean: "Molinos Ala" for ean in _MOLINOS_ALA},
    **{ean: "La Paulina" for ean in _LA_PAULINA},
    "7790272001029": "Natura",
    "7791293051574": "Rexona",
}


def marca_visible(marca, codigo_ean=None) -> str:
    """Devuelve el nombre comercial verificado para ese EAN.

    Una correspondencia verificada tiene prioridad sobre la marca original,
    aunque esa marca sea None o esté vacía. Si el EAN no tiene
    correspondencia, devuelve la marca original sin espacios laterales, o una
    cadena vacía cuando no hay marca. No escribe en el catálogo.
    """
    original = "" if marca is None else str(marca).strip()
    ean = "" if codigo_ean is None else str(codigo_ean).strip()
    return POR_EAN.get(ean, original)


def texto_marcas(marca, codigo_ean=None) -> str:
    """Junta la marca original y la visible para poder buscar por las dos.

    Si no hay correspondencia, o si el nombre visible solo cambia mayúsculas,
    devuelve la marca original. No modifica los datos guardados.
    """
    original = "" if marca is None else str(marca).strip()
    visible = marca_visible(original, codigo_ean)
    if not visible or visible.casefold() == original.casefold():
        return original
    return f"{original} {visible}"
