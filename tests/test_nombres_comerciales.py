from app.services.nombres_comerciales import marca_visible
from app.services.venta import ordenar_busqueda


def _fila(**datos):
    base = {
        "producto_id": 1,
        "descripcion": "PRODUCTO",
        "marca": "LUCCH",
        "codigo_ean": "7790070336026",
        "categoria": "",
        "cantidad_presentacion": 500,
        "unidad_presentacion": "GR",
        "tipo_venta": "UNIDAD",
        "precio_venta_actual": 100,
        "stock_actual": 4,
    }
    base.update(datos)
    return base


def test_muestra_marcas_verificadas_y_conserva_las_ambiguas():
    assert marca_visible("LUCCH", "7790070336026") == "Lucchetti"
    assert marca_visible("LA SE", "7790742222909") == "La Serenísima"
    assert marca_visible("COCA", "7790895000997") == "Coca-Cola"
    assert marca_visible("MOLIN", "7791120098888") == "Molinos Ala"
    assert marca_visible("LA PA", "7790398100118") == "La Paulina"
    assert marca_visible("NATUR", "7790272001029") == "Natura"
    assert marca_visible("REXON", "7791293051574") == "Rexona"

    assert marca_visible("COCA", "7790895002748") == "COCA"
    assert marca_visible("MOLIN", "7791120101687") == "MOLIN"
    assert marca_visible("LA PA", "2406298000001") == "LA PA"
    assert marca_visible("LA SE", "7790742348203") == "LA SE"
    assert marca_visible("LUCCH", None) == "LUCCH"
    assert marca_visible("LUCCH", "7791234567890") == "LUCCH"


def test_busca_por_abreviatura_y_por_nombre_comercial():
    fila = _fila()
    assert [item["producto_id"] for item in ordenar_busqueda([fila], "lucch")] == [1]
    assert [item["producto_id"] for item in ordenar_busqueda([fila], "lucchetti")] == [1]
    fideo = _fila(descripcion="FIDEO TIRABUZON")
    assert [item["producto_id"] for item in ordenar_busqueda([fideo], "fideos lucche")] == [1]
    assert [item["producto_id"] for item in ordenar_busqueda([fideo], "fideos")] == [1]

    ambigua = _fila(producto_id=2, codigo_ean="7791120101687", marca="MOLIN", descripcion="ALMOHADITAS")
    assert marca_visible(ambigua["marca"], ambigua["codigo_ean"]) == "MOLIN"
    assert ordenar_busqueda([ambigua], "molinos ala") == []
