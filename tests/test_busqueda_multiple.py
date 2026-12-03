"""Regresiones de búsqueda por múltiples términos en Productos e Inventario."""

import pytest

from app.db import get_db
from app.services import inventario, productos
from app.services.nombres_comerciales import coincide_consulta, correspondencia


@pytest.mark.parametrize(
    "consulta, esperado",
    [
        ("chocolate", True),
        ("milka", True),
        ("chocolate milka", True),
        ("milka chocolate", True),
        ("  MÍLKA   chocolate ALMENDRAS  ", True),
        ("choc milk", True),
        ("chocolate milka frutilla", False),
        ("chocolate %", False),
        ("", True),
    ],
)
def test_todos_los_terminos_deben_coincidir(consulta, esperado):
    producto = {
        "codigo_ean": "1234567890123",
        "descripcion": "Chocolate con almendras",
        "marca": "Milka",
        "origen_catalogo": "MANUAL",
    }
    assert coincide_consulta(producto, consulta) is esperado


def test_busqueda_multiple_respeta_alias_y_personalizaciones(client):
    ean = "7790070336026"
    registro = correspondencia(ean)
    with client.application.app_context():
        db = get_db()
        db.execute(
            """
            INSERT INTO productos (
                codigo_ean, descripcion, marca, tipo_venta, unidad_stock,
                origen_catalogo, cantidad_presentacion, unidad_presentacion,
                precio_venta_actual, stock_actual, activo
            ) VALUES (?, ?, ?, ?, 'UNIDAD', 'SEPA_DIA_MERLO', ?, ?, 100, 4, 1)
            """,
            (ean, registro["descripcion_original"], registro["marca_original"],
             registro["tipo_venta"], registro["cantidad_presentacion"],
             registro["unidad_presentacion"]),
        )
        db.commit()
        for listar in (productos.listar, inventario.listar):
            for consulta in ("fideos lucchetti", "LUCCHE tirabuzon", "lucchetti fideos"):
                resultado = listar(q=consulta)
                assert resultado["total"] == 1
                assert resultado["items"][0]["codigo_ean"] == ean
            assert listar(q="lucchetti fideos", tipo="PESO")["total"] == 0
            assert listar(q="fideos lucchetti frutilla")["total"] == 0
            assert listar(q=ean)["total"] == 1
        db.execute("UPDATE productos SET marca = 'Mi marca' WHERE codigo_ean = ?", (ean,))
        db.commit()
        for listar in (productos.listar, inventario.listar):
            assert listar(q="fideos lucchetti")["total"] == 0
            assert listar(q="fideos mi marca")["total"] == 1


def test_busqueda_multiple_pagina_despues_de_filtrar(client):
    with client.application.app_context():
        db = get_db()
        for numero in range(3):
            db.execute(
                """
                INSERT INTO productos (
                    codigo_ean, descripcion, marca, tipo_venta, unidad_stock, activo
                ) VALUES (?, ?, 'Marca Especial', 'UNIDAD', 'UNIDAD', 1)
                """,
                (f"100000000001{numero}", f"Chocolate de prueba {numero}"),
            )
        db.commit()
        for listar in (productos.listar, inventario.listar):
            primera = listar(q="especial chocolate", page=1, page_size=2)
            segunda = listar(q="chocolate especial", page=2, page_size=2)
            assert primera["total"] == segunda["total"] == 3
            assert primera["total_pages"] == segunda["total_pages"] == 2
            assert len(primera["items"]) == 2
            assert len(segunda["items"]) == 1
            assert segunda["items"][0]["codigo_ean"] not in {
                item["codigo_ean"] for item in primera["items"]
            }
