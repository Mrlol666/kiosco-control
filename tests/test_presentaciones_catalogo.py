"""La presentación evita confundir variantes en las pantallas operativas."""

import pytest

from app.db import get_db
from app.services import inventario, productos, venta
from app.services.nombres_comerciales import correspondencia
from app.services.presentaciones import (
    formatear_presentacion,
    nombre_con_presentacion,
)


@pytest.mark.parametrize(
    ("cantidad", "unidad", "esperado"),
    [
        (0.5, "LT", "500 ml"),
        (1, "LT", "1 L"),
        (1.5, "LT", "1,5 L"),
        (2.25, "LT", "2,25 L"),
        (0.5, "KG", "500 g"),
        (250, "GR", "250 g"),
        (1, "UD", "1 un."),
        (473, "ML", "473 ml"),
    ],
)
def test_formato_usable_sin_modificar_datos(cantidad, unidad, esperado):
    producto = {"cantidad_presentacion": cantidad, "unidad_presentacion": unidad}
    assert formatear_presentacion(producto) == esperado
    assert producto["cantidad_presentacion"] == cantidad
    assert producto["unidad_presentacion"] == unidad


def test_sin_presentacion_no_inventa_una():
    fila = {"descripcion": "Producto de prueba", "origen_catalogo": "MANUAL"}
    assert formatear_presentacion(fila) == ""
    assert nombre_con_presentacion(fila) == "Producto de prueba"


def _registrar_coca(app, ean: str, *, stock: int = 5) -> int:
    registro = correspondencia(ean)
    with app.app_context():
        cursor = get_db().execute(
            """
            INSERT INTO productos (
                codigo_ean, descripcion, marca, origen_catalogo,
                cantidad_presentacion, unidad_presentacion,
                tipo_venta, unidad_stock, precio_venta_actual,
                stock_actual, activo
            ) VALUES (?, ?, ?, 'SEPA_DIA_MERLO', ?, ?, 'UNIDAD', 'UNIDAD', 5900, ?, 1)
            """,
            (
                ean,
                registro["descripcion_original"],
                registro["marca_original"],
                registro["cantidad_presentacion"],
                registro["unidad_presentacion"],
                stock,
            ),
        )
        get_db().commit()
        return int(cursor.lastrowid)


def test_inventario_y_productos_identifican_cada_coca(client):
    eans = ("7790895000782", "7790895000430", "7790895000997")
    ids = [_registrar_coca(client.application, ean) for ean in eans]
    with client.application.app_context():
        for servicio in (productos, inventario):
            encontrado = servicio.listar(q="coca")
            identificados = {fila["producto_id"]: fila for fila in encontrado["items"]}
            assert [identificados[i]["presentacion_mostrar"] for i in ids] == [
                "500 ml", "1,5 L", "2,25 L"
            ]
            assert [identificados[i]["nombre_con_presentacion"] for i in ids] == [
                "Gaseosa de cola · 500 ml", "Gaseosa de cola · 1,5 L", "Gaseosa de cola · 2,25 L"
            ]
            assert servicio.listar(q="gaseosa 2,25")["total"] == 1
            assert servicio.listar(q="gaseosa 2.25")["total"] == 1
            assert servicio.listar(q="coca 500 ml")["total"] == 1

    for ruta in ("/inventario", "/productos"):
        html_500 = client.get(f"{ruta}?q=gaseosa%20500%20ml").get_data(as_text=True)
        html_225 = client.get(f"{ruta}?q=gaseosa%202%2C25").get_data(as_text=True)
        assert "Gaseosa de cola · 500 ml" in html_500
        assert "Gaseosa de cola · 2,25 L" in html_225

    html_mov = client.get(f"/inventario/{ids[-1]}/movimientos").get_data(as_text=True)
    assert "Gaseosa de cola · 2,25 L" in html_mov
    html_ajuste = client.get(f"/inventario/{ids[-1]}/ajuste").get_data(as_text=True)
    assert "Gaseosa de cola · 2,25 L" in html_ajuste
    html_det = client.get(f"/productos/{ids[-1]}").get_data(as_text=True)
    assert "Gaseosa de cola · 2,25 L" in html_det
    assert "(registro: GASEO COLA)" in html_det


def test_venta_sigue_mostrando_presentacion(client):
    producto_id = _registrar_coca(client.application, "7790895000997")
    with client.application.app_context():
        r = venta.buscar("coca")
    assert next(
        item["presentacion"] for item in r["resultados"]
        if item["producto_id"] == producto_id
    ) == "2,25 L"
