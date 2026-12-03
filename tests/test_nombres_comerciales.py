import json

import pytest

from app.db import get_db
from app.services.nombres_comerciales import (
    ErrorNombresComerciales,
    cargar_indice,
    coincide_consulta,
    correspondencia,
    descripcion_visible,
    indice,
    marca_visible,
    textos_busqueda,
)
from app.services.venta import buscar, ordenar_busqueda

VERIFICADAS = json.loads(
    '{"7790070317452": "Lucchetti", "7790070431486": "Lucchetti", "7790070431509": "Lucchetti", '
    '"7790070433275": "Lucchetti", "7790070320940": "Lucchetti", "7790070431516": "Lucchetti", '
    '"7790070562074": "Lucchetti", "7790070318381": "Lucchetti", "7790070336118": "Lucchetti", '
    '"7790070336385": "Lucchetti", "7790070562067": "Lucchetti", "7790070562128": "Lucchetti", '
    '"7790070336149": "Lucchetti", "7790070336026": "Lucchetti", "7790070336361": "Lucchetti", '
    '"7790070036438": "Lucchetti", "7790070318398": "Lucchetti", "7790742335609": "La Serenísima", '
    '"7790742348005": "La Serenísima", "7790742222909": "La Serenísima", "7790742223104": "La Serenísima", '
    '"7790742625304": "La Serenísima", "7790742363008": "La Serenísima", "7790742363107": "La Serenísima", '
    '"7790742348302": "La Serenísima", "7790742335500": "La Serenísima", "7790742436207": "La Serenísima", '
    '"7790742223005": "La Serenísima", "7790742625205": "La Serenísima", "7790895000218": "Coca-Cola", '
    '"7790895067532": "Coca-Cola", "7790895012440": "Coca-Cola", "7790895067570": "Coca-Cola", '
    '"7790895067617": "Coca-Cola", "7790895000232": "Coca-Cola", "7790895642081": "Coca-Cola", '
    '"7790895650840": "Coca-Cola", "7790895000782": "Coca-Cola", "7790895650833": "Coca-Cola", '
    '"7790895005794": "Coca-Cola", "7790895000997": "Coca-Cola", "7790895067556": "Coca-Cola", '
    '"7790895001413": "Coca-Cola", "7790895650864": "Coca-Cola", "7790895012273": "Coca-Cola", '
    '"7790895068096": "Coca-Cola", "7790895012259": "Coca-Cola", "7790895006418": "Coca-Cola", '
    '"7790895650048": "Coca-Cola", "7790895001451": "Coca-Cola", "7790895651571": "Coca-Cola", '
    '"7790895007217": "Coca-Cola", "7790895001482": "Coca-Cola", "7790895000430": "Coca-Cola", '
    '"7790895642104": "Coca-Cola", "7791120098116": "Molinos Ala", "7791120098109": "Molinos Ala", '
    '"7791120100819": "Molinos Ala", "7791120031557": "Molinos Ala", "7791120031564": "Molinos Ala", '
    '"7791120098888": "Molinos Ala", "7791120103148": "Molinos Ala", "7791120102769": "Molinos Ala", '
    '"7791120103858": "Molinos Ala", "7791120104954": "Molinos Ala", "7791120037566": "Molinos Ala", '
    '"7791120037559": "Molinos Ala", "7791120098093": "Molinos Ala", "7794990880003": "La Paulina", '
    '"7794990879656": "La Paulina", "7790398100118": "La Paulina", "7790272001029": "Natura", '
    '"7791293051574": "Rexona"}'
)


def _desde_recurso(ean: str, **cambios) -> dict:
    registro = correspondencia(ean)
    assert registro is not None
    producto = {
        "producto_id": 1,
        "codigo_ean": ean,
        "descripcion": registro["descripcion_original"],
        "marca": registro["marca_original"],
        "cantidad_presentacion": registro["cantidad_presentacion"],
        "unidad_presentacion": registro["unidad_presentacion"],
        "tipo_venta": registro["tipo_venta"],
        "origen_catalogo": "SEPA_DIA_MERLO",
        "categoria": "",
        "precio_venta_actual": 100,
        "stock_actual": 4,
    }
    producto.update(cambios)
    return producto


def test_el_recurso_se_carga_una_vez_y_valida_la_estructura(tmp_path):
    primero = indice()
    assert indice() is primero
    assert "0000002674407" in primero
    assert correspondencia("0000002674407")["descripcion_original"] == "PRESERVATIVOS"

    vacio = tmp_path / "vacio.json"
    vacio.write_text("{}", encoding="utf-8")
    with pytest.raises(ErrorNombresComerciales):
        cargar_indice(vacio)

    repetido = tmp_path / "repetido.json"
    repetido.write_text(
        json.dumps({"registros": [{"codigo_ean": "1", "descripcion_original": "A",
            "marca_original": None, "cantidad_presentacion": 1, "unidad_presentacion": "UN",
            "tipo_venta": "UNIDAD"}, {"codigo_ean": "1", "descripcion_original": "B",
            "marca_original": None, "cantidad_presentacion": 1, "unidad_presentacion": "UN",
            "tipo_venta": "UNIDAD"}]}),
        encoding="utf-8",
    )
    with pytest.raises(ErrorNombresComerciales, match="repite el EAN"):
        cargar_indice(repetido)
    with pytest.raises(ErrorNombresComerciales, match="No se encontró"):
        cargar_indice(tmp_path / "ausente.json")


def test_conserva_las_73_correspondencias_verificadas():
    assert len(VERIFICADAS) == 73
    for ean, marca in VERIFICADAS.items():
        assert correspondencia(ean)["marca_propuesta"] == marca
        assert marca_visible(_desde_recurso(ean)) == marca


def test_resuelve_descripcion_y_marca_por_separado():
    producto = _desde_recurso("7790070336026")
    assert descripcion_visible(producto) == "Fideos tirabuzón"
    assert marca_visible(producto) == "Lucchetti"
    assert "ñ" in descripcion_visible(_desde_recurso("2406949000008"))


def test_sin_correspondencia_y_marca_nula():
    assert marca_visible({"codigo_ean": "7791234567890", "marca": "COCA",
                          "origen_catalogo": "SEPA_DIA_MERLO"}) == "COCA"
    ceros = _desde_recurso("0000002674407")
    assert ceros["codigo_ean"].startswith("0")
    assert descripcion_visible(ceros) == "Preservativos"
    assert marca_visible(ceros) == "PRIME"


def test_una_edicion_manual_anula_solo_ese_campo():
    editada = _desde_recurso("7790070336026", marca="Mi marca")
    assert marca_visible(editada) == "Mi marca"
    assert descripcion_visible(editada) == "Fideos tirabuzón"
    assert "Lucchetti" not in textos_busqueda(editada)

    borrada = _desde_recurso("7790070336026", marca=None)
    assert marca_visible(borrada) == ""
    assert not coincide_consulta(borrada, "lucchetti")

    otra_descripcion = _desde_recurso("7790070336026", descripcion="Mi fideo")
    assert descripcion_visible(otra_descripcion) == "Mi fideo"
    assert marca_visible(otra_descripcion) == "Lucchetti"

    solo_caja = _desde_recurso("7790070336026", marca="lucch")
    assert marca_visible(solo_caja) == "lucch"
    assert "Lucchetti" not in textos_busqueda(solo_caja)


def test_una_mayuscula_o_una_tilde_conservan_la_edicion():
    gaseosa = _desde_recurso("7790895000997", descripcion="Gaseo cola")
    assert descripcion_visible(gaseosa) == "Gaseo cola"
    assert marca_visible(gaseosa) == "Coca-Cola"
    assert not coincide_consulta(gaseosa, "gaseosa de cola")
    assert coincide_consulta(gaseosa, "gaseo cola")

    alfajor = _desde_recurso("0000077980229", descripcion="ALF DDL C/BAN REPOST")
    assert descripcion_visible(alfajor) == "ALF DDL C/BAN REPOST"
    assert "baño" not in descripcion_visible(alfajor)


def test_la_marca_nula_no_equivale_a_una_cadena_vacia(monkeypatch):
    sintetica = {
        "codigo_ean": "9990000000099",
        "descripcion_original": "PRODUCTO NULO",
        "descripcion_propuesta": "Producto nulo",
        "marca_original": None,
        "marca_propuesta": "Marca Ficticia",
        "cantidad_presentacion": 1,
        "unidad_presentacion": "UN",
        "tipo_venta": "UNIDAD",
    }
    real = correspondencia

    def falsa(codigo_ean):
        if codigo_ean == "9990000000099":
            return sintetica
        return real(codigo_ean)

    monkeypatch.setattr("app.services.nombres_comerciales.correspondencia", falsa)
    base = {
        "codigo_ean": "9990000000099",
        "descripcion": "PRODUCTO NULO",
        "marca": None,
        "cantidad_presentacion": 1,
        "unidad_presentacion": "UN",
        "tipo_venta": "UNIDAD",
        "origen_catalogo": "SEPA_DIA_MERLO",
    }
    assert marca_visible(base) == "Marca Ficticia"

    vacia = dict(base)
    vacia["marca"] = ""
    assert marca_visible(vacia) == ""
    assert "Marca Ficticia" not in textos_busqueda(vacia)
    assert not coincide_consulta(vacia, "marca ficticia")


def test_presentacion_o_tipo_bloquean_la_descripcion_y_el_manual_no_recibe_alias():
    otra_presentacion = _desde_recurso("7790070336026", cantidad_presentacion=250)
    assert descripcion_visible(otra_presentacion) == "FIDEO TIRABUZON"
    assert marca_visible(otra_presentacion) == "Lucchetti"

    otro_tipo = _desde_recurso("7790070336026", tipo_venta="PESO")
    assert descripcion_visible(otro_tipo) == "FIDEO TIRABUZON"

    manual = _desde_recurso("7790070336026", origen_catalogo="MANUAL")
    assert descripcion_visible(manual) == "FIDEO TIRABUZON"
    assert marca_visible(manual) == "LUCCH"
    assert not coincide_consulta(manual, "lucchetti")


def test_busca_por_nombre_original_y_comercial():
    fila = _desde_recurso("7790070336026")
    assert [item["producto_id"] for item in ordenar_busqueda([fila], "lucch")] == [1]
    assert [item["producto_id"] for item in ordenar_busqueda([fila], "lucchetti")] == [1]
    assert [item["producto_id"] for item in ordenar_busqueda([fila], "fideos")] == [1]
    assert [item["producto_id"] for item in ordenar_busqueda([fila], "fideos lucche")] == [1]
    assert coincide_consulta(fila, "La Serenisima") is False
    almohaditas = _desde_recurso("7791120101687", producto_id=2)
    assert marca_visible(almohaditas) == "MOLIN"
    assert ordenar_busqueda([almohaditas], "molinos ala") == []
    sin_ean = {
        "descripcion": "PRODUCTO",
        "marca": "LUCCH",
        "codigo_ean": None,
        "origen_catalogo": "SEPA_DIA_MERLO",
        "tipo_venta": "UNIDAD",
        "cantidad_presentacion": 1,
        "unidad_presentacion": "UN",
    }
    assert marca_visible(sin_ean) == "LUCCH"
    assert descripcion_visible(sin_ean) == "PRODUCTO"
    # Estas dos quedaron fuera de las 73 verificadas y se aprobaron recién en A.3.
    assert marca_visible(_desde_recurso("7790895002748")) == "Coca-Cola"
    assert marca_visible(_desde_recurso("7790742348203")) == "La Serenísima"
    assert descripcion_visible(_desde_recurso("7790742348203")) == "LECHE MULTIDEF 2%"
    assert marca_visible(_desde_recurso("2406298000001")) == "LA PA"
    serenisima = _desde_recurso("7790742222909")
    assert coincide_consulta(serenisima, "La Serenisima")
    assert coincide_consulta(serenisima, "colágeno") is False


def test_busqueda_paginada_incluye_el_alias_antes_de_recortar(client):
    registro = correspondencia("7790070336026")
    with client.application.app_context():
        cursor = get_db().execute(
            """
            INSERT INTO productos (
                codigo_ean, descripcion, marca, tipo_venta, unidad_stock,
                origen_catalogo, cantidad_presentacion, unidad_presentacion,
                precio_venta_actual, stock_actual, activo
            ) VALUES (?, ?, ?, ?, 'UNIDAD', 'SEPA_DIA_MERLO', ?, ?, 100, 4, 1)
            """,
            (
                "7790070336026",
                registro["descripcion_original"],
                registro["marca_original"],
                registro["tipo_venta"],
                registro["cantidad_presentacion"],
                registro["unidad_presentacion"],
            ),
        )
        producto_id = cursor.lastrowid
        get_db().commit()
    lista = client.get("/productos?q=lucchetti").get_data(as_text=True)
    assert "Fideos tirabuzón" in lista
    edicion = client.get(f"/productos/{producto_id}/editar").get_data(as_text=True)
    assert "FIDEO TIRABUZON" in edicion
    assert "Fideos tirabuzón" not in edicion
    inventario = client.get("/inventario?q=lucchetti").get_data(as_text=True)
    assert "Fideos tirabuzón" in inventario
    peso = client.get("/productos?q=lucchetti&tipo=PESO").get_data(as_text=True)
    assert "Fideos tirabuzón" not in peso
    inventario_peso = client.get("/inventario?q=lucchetti&tipo=PESO").get_data(as_text=True)
    assert "Fideos tirabuzón" not in inventario_peso
    with client.application.app_context():
        resultado = buscar("lucchetti")
    assert resultado["total"] == 1
    assert resultado["resultados"][0]["descripcion"] == "Fideos tirabuzón"
    assert resultado["resultados"][0]["marca"] == "Lucchetti"


def test_carrito_y_pendiente_muestran_el_nombre_comercial(client):
    registro = correspondencia("7790895000997")
    with client.application.app_context():
        cursor = get_db().execute(
            """
            INSERT INTO productos (
                codigo_ean, descripcion, marca, tipo_venta, unidad_stock,
                origen_catalogo, cantidad_presentacion, unidad_presentacion,
                precio_venta_actual, stock_actual, activo
            ) VALUES (?, ?, ?, ?, 'UNIDAD', 'SEPA_DIA_MERLO', ?, ?, 200, 5, 1)
            """,
            (
                "7790895000997",
                registro["descripcion_original"],
                registro["marca_original"],
                registro["tipo_venta"],
                registro["cantidad_presentacion"],
                registro["unidad_presentacion"],
            ),
        )
        producto_id = cursor.lastrowid
        get_db().commit()
    client.post("/venta/lineas", data={"producto_id": producto_id, "cantidad": "1"})
    actual = client.get("/venta").get_data(as_text=True)
    assert "Gaseosa de cola" in actual
    assert "Coca-Cola" in actual
    client.post("/venta/pendiente", data={})
    pendientes = client.get("/venta?vista=pendientes").get_data(as_text=True)
    assert "Gaseosa de cola" in pendientes


def test_la_resolucion_no_escribe_en_la_base(client):
    registro = correspondencia("7790070336026")
    with client.application.app_context():
        antes_manual = get_db().execute(
            "SELECT descripcion, marca FROM productos WHERE producto_id = 2"
        ).fetchone()
        manual = {
            "codigo_ean": "7791234567890",
            "descripcion": antes_manual["descripcion"],
            "marca": antes_manual["marca"],
            "origen_catalogo": "MANUAL",
        }
        descripcion_visible(manual)
        marca_visible(manual)
        coincide_consulta(manual, "lucchetti")
        despues_manual = get_db().execute(
            "SELECT descripcion, marca FROM productos WHERE producto_id = 2"
        ).fetchone()

        cursor = get_db().execute(
            """
            INSERT INTO productos (
                codigo_ean, descripcion, marca, tipo_venta, unidad_stock,
                origen_catalogo, cantidad_presentacion, unidad_presentacion,
                precio_venta_actual, stock_actual, activo
            ) VALUES (?, ?, ?, ?, 'UNIDAD', 'SEPA_DIA_MERLO', ?, ?, 100, 4, 1)
            """,
            (
                "7790070336026",
                registro["descripcion_original"],
                registro["marca_original"],
                registro["tipo_venta"],
                registro["cantidad_presentacion"],
                registro["unidad_presentacion"],
            ),
        )
        producto_id = cursor.lastrowid
        get_db().commit()
        antes = get_db().execute(
            """
            SELECT descripcion, marca, cantidad_presentacion, unidad_presentacion,
                   tipo_venta, origen_catalogo, stock_actual, precio_venta_actual
            FROM productos WHERE producto_id = ?
            """,
            (producto_id,),
        ).fetchone()
        sepa = {
            "producto_id": producto_id,
            "codigo_ean": "7790070336026",
            "descripcion": antes["descripcion"],
            "marca": antes["marca"],
            "cantidad_presentacion": antes["cantidad_presentacion"],
            "unidad_presentacion": antes["unidad_presentacion"],
            "tipo_venta": antes["tipo_venta"],
            "origen_catalogo": antes["origen_catalogo"],
            "precio_venta_actual": antes["precio_venta_actual"],
            "stock_actual": antes["stock_actual"],
        }
        assert descripcion_visible(sepa) == "Fideos tirabuzón"
        assert marca_visible(sepa) == "Lucchetti"
        assert coincide_consulta(sepa, "lucchetti")
        buscar("lucchetti")
        despues = get_db().execute(
            """
            SELECT descripcion, marca, cantidad_presentacion, unidad_presentacion,
                   tipo_venta, origen_catalogo, stock_actual, precio_venta_actual
            FROM productos WHERE producto_id = ?
            """,
            (producto_id,),
        ).fetchone()
    assert tuple(antes_manual) == tuple(despues_manual)
    assert tuple(antes) == tuple(despues)


def test_el_total_de_una_busqueda_textual_se_calcula_antes_de_paginar(client):
    with client.application.app_context():
        for numero in range(3):
            get_db().execute(
                """
                INSERT INTO productos (
                    codigo_ean, descripcion, marca, tipo_venta, unidad_stock, activo
                ) VALUES (?, ?, 'X', 'UNIDAD', 'UNIDAD', 1)
                """,
                (f"100000000000{numero}", f"BUSQUEDA PAGINA {numero}"),
            )
        get_db().commit()
    pagina = client.get("/productos?q=busqueda+pagina")
    html = pagina.get_data(as_text=True)
    assert html.count("BUSQUEDA PAGINA") == 2
    assert "3 resultados" in html
    assert "Página 1 de 2" in html

    with client.application.app_context():
        get_db().execute(
            """
            INSERT INTO productos (
                codigo_ean, descripcion, marca, tipo_venta, unidad_stock, activo
            ) VALUES ('1000000000099', '100% PURO', 'A_B!', 'UNIDAD', 'UNIDAD', 1)
            """
        )
        get_db().commit()
    literal = client.get("/productos?q=100%25").get_data(as_text=True)
    assert "100% PURO" in literal
    assert "BUSQUEDA PAGINA" not in literal
    guion = client.get("/productos?q=_").get_data(as_text=True)
    assert "100% PURO" in guion
    assert "BUSQUEDA PAGINA" not in guion
    admiracion = client.get("/productos?q=!").get_data(as_text=True)
    assert "100% PURO" in admiracion
    assert "BUSQUEDA PAGINA" not in admiracion
