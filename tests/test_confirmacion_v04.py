"""v0.4: cierre transaccional, pagos, reintentos y protección de existencias."""

import shutil
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import create_app
from app.config import SEED_DB_PATH
from app.db import aplicar_estructura_v04, get_db
from app.repositories import venta as venta_repo
from app.services import inventario as inventario_service
from app.services import venta as venta_service
from app.services.venta import VentaError
from tests.db_fixture import crear_base_de_prueba


def _medio(app, nombre):
    with app.app_context():
        return next(
            fila["medio_pago_id"]
            for fila in venta_service.listar_medios_pago()
            if fila["nombre"] == nombre
        )


def _carrito(app, cantidad="2"):
    with app.app_context():
        carrito_id = venta_service.asegurar_activo(None)
        venta_service.agregar_producto(carrito_id, 2, cantidad)
        return carrito_id


def _valor(app, sql, params=()):
    with app.app_context():
        return get_db().execute(sql, params).fetchone()[0]


def _tabla(app, nombre):
    with app.app_context():
        return [dict(fila) for fila in get_db().execute(f"SELECT * FROM {nombre}")]


def test_migracion_usa_ids_de_seed_y_no_duplica_medios(tmp_path, hash_file):
    destino = tmp_path / "operacional.sqlite"
    shutil.copyfile(SEED_DB_PATH, destino)
    hash_seed = hash_file(SEED_DB_PATH)
    aplicar_estructura_v04(destino, SEED_DB_PATH)
    aplicar_estructura_v04(destino, SEED_DB_PATH)
    with sqlite3.connect(destino) as conn:
        medios = conn.execute(
            "SELECT medio_pago_id, nombre FROM medios_pago ORDER BY medio_pago_id"
        ).fetchall()
    assert medios == [
        (1, "EFECTIVO"), (2, "TRANSFERENCIA"), (3, "DEBITO"),
        (4, "CREDITO"), (5, "OTRO"),
    ]
    assert hash_file(SEED_DB_PATH) == hash_seed


def test_migracion_no_reactiva_ni_renombra_medios_existentes(app):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE medios_pago SET activo = 0 WHERE nombre = 'DEBITO'")
        db.commit()
        aplicar_estructura_v04(app.config["DATABASE_PATH"], SEED_DB_PATH)
        medios = db.execute(
            "SELECT nombre, activo FROM medios_pago WHERE nombre = 'DEBITO'"
        ).fetchone()
        assert tuple(medios) == ("DEBITO", 0)
    with app.app_context():
        assert "Débito" not in [m["nombre"] for m in venta_service.listar_medios_pago()]


def test_medios_pago_son_solo_los_cuatro_solicitados(app):
    with app.app_context():
        disponibles = venta_service.listar_medios_pago()
        assert [medio["nombre"] for medio in disponibles] == [
            "Efectivo", "Transferencia", "Débito", "Crédito",
        ]
        get_db().execute("INSERT INTO medios_pago (nombre, activo) VALUES ('OTRO', 1)")
        get_db().commit()
        assert len(venta_service.listar_medios_pago()) == 4


def test_confirmacion_simple_deja_registro_stock_y_movimiento(app):
    carrito_id = _carrito(app)
    with app.app_context():
        resultado = venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
        assert resultado["venta_id"] == 1
        assert resultado["medio_pago"] == "Efectivo"
        assert resultado["total"] == 5000
        assert resultado["total_mostrar"] == "$5.000"
        historial = inventario_service.listar_movimientos(2)
        assert historial["items"][0]["accion"] == "Venta"
        assert historial["items"][0]["cantidad_mostrar"] == "-2 unidades"
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id = 2") == 8
    assert _valor(app, "SELECT COUNT(*) FROM carritos") == 0
    assert _valor(app, "SELECT COUNT(*) FROM carrito_lineas") == 0
    ventas = _tabla(app, "ventas")
    detalle = _tabla(app, "detalle_venta")
    movimientos = _tabla(app, "movimientos_stock")
    assert ventas[0]["estado"] == "CONFIRMADA"
    assert ventas[0]["medio_pago_id"] == _medio(app, "Efectivo")
    assert ventas[0]["total"] == 5000
    assert detalle[0]["venta_id"] == ventas[0]["venta_id"]
    assert detalle[0]["cantidad"] == 2
    assert detalle[0]["unidad_cantidad"] == "UNIDAD"
    assert detalle[0]["precio_venta_unitario"] == 2500
    assert detalle[0]["costo_unitario"] == 1800
    assert detalle[0]["subtotal"] == 5000
    assert movimientos[0]["tipo"] == "VENTA"
    assert movimientos[0]["cantidad"] == -2
    assert movimientos[0]["unidad"] == "UNIDAD"
    assert movimientos[0]["venta_id"] == ventas[0]["venta_id"]
    assert movimientos[0]["fecha_hora"] == ventas[0]["fecha_hora"]


def test_varias_lineas_y_stock_hasta_cero(app):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE productos SET stock_actual = 3 WHERE producto_id = 6")
        db.commit()
        carrito_id = venta_service.asegurar_activo(None)
        venta_service.agregar_producto(carrito_id, 2, "10")
        venta_service.agregar_producto(carrito_id, 6, "3")
        resultado = venta_service.confirmar_venta(carrito_id, _medio(app, "Transferencia"))
        assert resultado["total"] == 27400
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id = 2") == 0
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id = 6") == 0
    assert _valor(app, "SELECT COUNT(*) FROM detalle_venta") == 2
    assert _valor(app, "SELECT COUNT(*) FROM movimientos_stock WHERE tipo='VENTA'") == 2
    assert sum(fila["subtotal"] for fila in _tabla(app, "detalle_venta")) == 27400


def test_precio_y_costo_historicos_no_cambian_con_el_producto(app):
    carrito_id = _carrito(app)
    with app.app_context():
        db = get_db()
        db.execute(
            "UPDATE productos SET precio_venta_actual=2600, precio_compra_actual=1900 "
            "WHERE producto_id=2"
        )
        db.commit()
        venta_service.confirmar_venta(carrito_id, _medio(app, "Débito"))
        db.execute(
            "UPDATE productos SET precio_venta_actual=3000, precio_compra_actual=2000 "
            "WHERE producto_id=2"
        )
        db.commit()
    linea = _tabla(app, "detalle_venta")[0]
    assert linea["precio_venta_unitario"] == 2600
    assert linea["costo_unitario"] == 1900
    assert linea["subtotal"] == 5200


def test_costo_sin_configurar_queda_null(app):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE productos SET stock_actual=3 WHERE producto_id=6")
        db.execute("UPDATE productos SET precio_compra_actual=NULL WHERE producto_id=6")
        db.commit()
        carrito_id = venta_service.asegurar_activo(None)
        venta_service.agregar_producto(carrito_id, 6, "1")
        venta_service.confirmar_venta(carrito_id, _medio(app, "Crédito"))
    assert _tabla(app, "detalle_venta")[0]["costo_unitario"] is None


def test_reintento_no_puede_confirmar_dos_veces(app):
    carrito_id = _carrito(app)
    with app.app_context():
        medio = _medio(app, "Efectivo")
        venta_service.confirmar_venta(carrito_id, medio)
        with pytest.raises(VentaError, match="en curso"):
            venta_service.confirmar_venta(carrito_id, medio)
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 1
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id=2") == 8


def test_carrito_vacio_no_se_confirma(app):
    with app.app_context():
        carrito_id = venta_service.asegurar_activo(None)
        with pytest.raises(VentaError, match="vacío"):
            venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0
    assert _valor(app, "SELECT COUNT(*) FROM carritos") == 1


@pytest.mark.parametrize("pago", [None, 9999, -1])
def test_pago_invalido_no_confirma(app, pago):
    carrito_id = _carrito(app)
    with app.app_context():
        with pytest.raises(VentaError, match="medio de pago"):
            venta_service.confirmar_venta(carrito_id, pago)
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id=2") == 10
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0


def test_pago_inactivo_y_otro_no_se_admiten(app):
    carrito_id = _carrito(app)
    with app.app_context():
        db = get_db()
        pago = _medio(app, "Efectivo")
        db.execute("UPDATE medios_pago SET activo=0 WHERE medio_pago_id=?", (pago,))
        db.execute("INSERT INTO medios_pago (nombre, activo) VALUES ('OTRO', 1)")
        otro = db.execute("SELECT medio_pago_id FROM medios_pago WHERE nombre='OTRO'").fetchone()[0]
        db.commit()
        with pytest.raises(VentaError, match="medio de pago"):
            venta_service.confirmar_venta(carrito_id, pago)
        with pytest.raises(VentaError, match="medio de pago"):
            venta_service.confirmar_venta(carrito_id, otro)
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0


def test_pendiente_no_se_confirma_y_no_se_pierde(app):
    carrito_id = _carrito(app)
    with app.app_context():
        nuevo_id = venta_service.dejar_pendiente(carrito_id, "Pedido de Juan")
        with pytest.raises(VentaError, match="en curso"):
            venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
        assert venta_service.leer(carrito_id)["etiqueta"] == "Pedido de Juan"
        assert venta_service.leer(nuevo_id)["lineas"] == []
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0


@pytest.mark.parametrize("nuevo_stock", [None, 0, 1])
def test_stock_cambiado_antes_de_cobrar_bloquea(app, nuevo_stock):
    carrito_id = _carrito(app)
    with app.app_context():
        db = get_db()
        db.execute("UPDATE productos SET stock_actual=? WHERE producto_id=2", (nuevo_stock,))
        db.commit()
        with pytest.raises(VentaError, match="Stock sin inicializar|Sin existencias|suficiente"):
            venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
        assert venta_service.leer(carrito_id)["lineas"][0]["cantidad"] == 2
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id=2") == nuevo_stock


@pytest.mark.parametrize("cambio, mensaje", [
    ("activo=0", "inactivo"),
    ("tipo_venta='PESO', unidad_stock='G'", "peso"),
    ("precio_venta_actual=NULL", "precio de venta"),
    ("precio_venta_actual=-50", "precio de venta"),
    ("precio_compra_actual=-2", "costo"),
])
def test_productos_invalidos_antes_de_cobrar_se_rechazan(app, cambio, mensaje):
    carrito_id = _carrito(app)
    with app.app_context():
        db = get_db()
        db.execute(f"UPDATE productos SET {cambio} WHERE producto_id=2")
        db.commit()
        with pytest.raises(VentaError, match=mensaje):
            venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0
    assert _valor(app, "SELECT COUNT(*) FROM carrito_lineas") == 1


def test_cantidad_decimal_de_unidad_en_base_no_se_confirma(app):
    carrito_id = _carrito(app)
    with app.app_context():
        db = get_db()
        db.execute("UPDATE carrito_lineas SET cantidad=1.5 WHERE carrito_id=?", (carrito_id,))
        db.commit()
        with pytest.raises(VentaError, match="entero"):
            venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0


def test_precio_con_mas_de_dos_decimales_no_se_cobra(app):
    carrito_id = _carrito(app)
    with app.app_context():
        db = get_db()
        db.execute("UPDATE productos SET precio_venta_actual=0.105 WHERE producto_id=2")
        db.commit()
        with pytest.raises(VentaError, match="dos decimales"):
            venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0


def test_dos_confirmaciones_simultaneas_solo_registran_una(app):
    carrito_id = _carrito(app)
    pago = _medio(app, "Efectivo")

    def cobrar():
        with app.app_context():
            try:
                return venta_service.confirmar_venta(carrito_id, pago)["venta_id"]
            except VentaError:
                return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(pool.map(lambda _: cobrar(), range(2)))
    assert sorted(str(resultado) for resultado in resultados) == ["1", "None"]
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 1
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id=2") == 8


def test_rollback_si_falla_el_movimiento(app, monkeypatch):
    carrito_id = _carrito(app)
    with app.app_context():
        def falla(**kwargs):
            raise sqlite3.OperationalError("Error simulado de movimiento")

        with monkeypatch.context() as mp:
            mp.setattr(venta_repo, "registrar_movimiento_venta", falla)
            with pytest.raises(VentaError, match="No se pudo confirmar"):
                venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
        assert venta_service.leer(carrito_id)["lineas"][0]["cantidad"] == 2
        venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 1
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id=2") == 8


def test_rollback_completo_si_falla_segunda_linea(app, monkeypatch):
    with app.app_context():
        db = get_db()
        db.execute("UPDATE productos SET stock_actual=5 WHERE producto_id=6")
        db.commit()
        carrito_id = venta_service.asegurar_activo(None)
        venta_service.agregar_producto(carrito_id, 2, "2")
        venta_service.agregar_producto(carrito_id, 6, "2")
        original = venta_repo.registrar_movimiento_venta

        def falla_segunda(**kwargs):
            if kwargs["producto_id"] == 2:
                raise sqlite3.OperationalError("fallo en segunda línea")
            return original(**kwargs)

        with monkeypatch.context() as mp:
            mp.setattr(venta_repo, "registrar_movimiento_venta", falla_segunda)
            with pytest.raises(VentaError, match="No se pudo confirmar"):
                venta_service.confirmar_venta(carrito_id, _medio(app, "Efectivo"))
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0
    assert _valor(app, "SELECT COUNT(*) FROM detalle_venta") == 0
    assert _valor(app, "SELECT COUNT(*) FROM movimientos_stock") == 0
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id=2") == 10
    assert _valor(app, "SELECT stock_actual FROM productos WHERE producto_id=6") == 5
    assert _valor(app, "SELECT COUNT(*) FROM carrito_lineas") == 2


def test_formulario_y_cobro_desde_navegador(client, app):
    client.get("/venta/")
    client.post("/venta/lineas", data={"producto_id": "2", "cantidad": "2"})
    pago = _medio(app, "Transferencia")
    with client.session_transaction() as session:
        carrito_id = session[venta_service.CLAVE_SESION]
    pagina = client.get("/venta/?confirmar=cierre")
    html = pagina.get_data(as_text=True)
    assert pagina.status_code == 200
    assert 'id="confirmar-venta"' in html
    assert "Total a cobrar" in html
    assert "Efectivo" in html and "Transferencia" in html
    assert "Débito" in html and "Crédito" in html
    assert "Otros medios, disponibles para más adelante" in html
    assert "OTRO" not in html
    datos = {"carrito_id": str(carrito_id), "medio_pago_id": str(pago)}
    respuesta = client.post("/venta/confirmar", data=datos, follow_redirects=True)
    assert "Venta N.º 1 confirmada" in respuesta.get_data(as_text=True)
    assert "Transferencia" in respuesta.get_data(as_text=True)
    assert "Todavía no agregaste productos" in respuesta.get_data(as_text=True)
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 1
    repetida = client.post("/venta/confirmar", data=datos, follow_redirects=True)
    assert "ya no es la venta actual" in repetida.get_data(as_text=True)
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 1


def test_no_se_puede_cobrar_otro_carrito_de_sesion(client, app):
    client.get("/venta/")
    with client.session_transaction() as sesion:
        actual = sesion[venta_service.CLAVE_SESION]
    with app.app_context():
        otro = venta_service.asegurar_activo(None)
        venta_service.agregar_producto(otro, 2, "1")
    respuesta = client.post(
        "/venta/confirmar",
        data={"carrito_id": otro, "medio_pago_id": _medio(app, "Efectivo")},
        follow_redirects=True,
    )
    assert "ya no es la venta actual" in respuesta.get_data(as_text=True)
    assert _valor(app, "SELECT COUNT(*) FROM ventas") == 0
    with client.session_transaction() as sesion:
        assert sesion[venta_service.CLAVE_SESION] == actual


def test_csrf_rechaza_confirmacion_sin_token(tmp_path):
    base = tmp_path / "prueba.sqlite"
    crear_base_de_prueba(base)
    app = create_app({
        "TESTING": True,
        "WTF_CSRF_ENABLED": True,
        "SECRET_KEY": "csrf-de-prueba",
        "DATABASE_PATH": base,
    })
    cliente = app.test_client()
    cliente.get("/venta/")
    with cliente.session_transaction() as sesion:
        carrito_id = sesion[venta_service.CLAVE_SESION]
    with app.app_context():
        venta_service.agregar_producto(carrito_id, 2, "1")
        pago = venta_service.listar_medios_pago()[0]["medio_pago_id"]
    respuesta = cliente.post(
        "/venta/confirmar",
        data={"carrito_id": carrito_id, "medio_pago_id": pago},
    )
    assert respuesta.status_code == 400
    with sqlite3.connect(base) as db:
        assert db.execute("SELECT COUNT(*) FROM ventas").fetchone()[0] == 0
