from __future__ import annotations

from app.db import get_db


def _fila(row) -> dict | None:
    if row is None:
        return None
    return dict(row)


def crear_carrito(creado_en: str) -> int:
    cursor = get_db().execute(
        """
        INSERT INTO carritos (estado, creado_en, pendiente_en, etiqueta)
        VALUES ('EN_CURSO', ?, NULL, NULL)
        """,
        (creado_en,),
    )
    return int(cursor.lastrowid)


def obtener_carrito(carrito_id: int) -> dict | None:
    return _fila(
        get_db()
        .execute(
            """
            SELECT carrito_id, estado, creado_en, pendiente_en, etiqueta
            FROM carritos
            WHERE carrito_id = ?
            """,
            (carrito_id,),
        )
        .fetchone()
    )


def contar_lineas(carrito_id: int) -> int:
    return int(
        get_db()
        .execute(
            "SELECT COUNT(*) AS total FROM carrito_lineas WHERE carrito_id = ?",
            (carrito_id,),
        )
        .fetchone()["total"]
    )


def obtener_linea(carrito_id: int, producto_id: int) -> dict | None:
    return _fila(
        get_db()
        .execute(
            """
            SELECT carrito_id, producto_id, cantidad
            FROM carrito_lineas
            WHERE carrito_id = ? AND producto_id = ?
            """,
            (carrito_id, producto_id),
        )
        .fetchone()
    )


def guardar_cantidad(carrito_id: int, producto_id: int, cantidad: float) -> None:
    get_db().execute(
        """
        INSERT INTO carrito_lineas (carrito_id, producto_id, cantidad)
        VALUES (?, ?, ?)
        ON CONFLICT(carrito_id, producto_id) DO UPDATE SET cantidad = excluded.cantidad
        """,
        (carrito_id, producto_id, cantidad),
    )


def quitar_linea(carrito_id: int, producto_id: int) -> None:
    get_db().execute(
        "DELETE FROM carrito_lineas WHERE carrito_id = ? AND producto_id = ?",
        (carrito_id, producto_id),
    )


def limpiar_etiqueta(carrito_id: int) -> None:
    get_db().execute(
        "UPDATE carritos SET etiqueta = NULL WHERE carrito_id = ?",
        (carrito_id,),
    )


def vaciar_lineas(carrito_id: int) -> None:
    get_db().execute(
        "DELETE FROM carrito_lineas WHERE carrito_id = ?",
        (carrito_id,),
    )


def listar_lineas(carrito_id: int) -> list[dict]:
    filas = get_db().execute(
        """
        SELECT
            lineas.producto_id,
            lineas.cantidad,
            productos.codigo_ean,
            productos.descripcion,
            productos.marca,
            productos.cantidad_presentacion,
            productos.unidad_presentacion,
            productos.tipo_venta,
            productos.origen_catalogo,
            productos.activo,
            productos.stock_actual,
            productos.precio_venta_actual,
            productos.precio_compra_actual,
            productos.unidad_stock
        FROM carrito_lineas AS lineas
        JOIN productos ON productos.producto_id = lineas.producto_id
        WHERE lineas.carrito_id = ?
        ORDER BY productos.descripcion COLLATE NOCASE, lineas.producto_id
        """,
        (carrito_id,),
    ).fetchall()
    return [dict(fila) for fila in filas]


def marcar_pendiente(
    carrito_id: int,
    pendiente_en: str,
    etiqueta: str | None,
    *,
    actualizar_etiqueta: bool = False,
) -> None:
    if actualizar_etiqueta:
        sql = """
            UPDATE carritos
            SET estado = 'PENDIENTE',
                pendiente_en = ?,
                etiqueta = ?
            WHERE carrito_id = ?
        """
    else:
        sql = """
            UPDATE carritos
            SET estado = 'PENDIENTE',
                pendiente_en = ?,
                etiqueta = COALESCE(?, etiqueta)
            WHERE carrito_id = ?
        """
    cursor = get_db().execute(sql, (pendiente_en, etiqueta, carrito_id))
    if cursor.rowcount != 1:
        raise LookupError("No se encontró el carrito.")


def marcar_en_curso(carrito_id: int) -> None:
    cursor = get_db().execute(
        """
        UPDATE carritos
        SET estado = 'EN_CURSO',
            pendiente_en = NULL
        WHERE carrito_id = ?
        """,
        (carrito_id,),
    )
    if cursor.rowcount != 1:
        raise LookupError("No se encontró el carrito.")


def listar_pendientes() -> list[dict]:
    filas = get_db().execute(
        """
        SELECT carrito_id, estado, creado_en, pendiente_en, etiqueta
        FROM carritos
        WHERE estado = 'PENDIENTE'
        ORDER BY pendiente_en, carrito_id
        """
    ).fetchall()
    return [dict(fila) for fila in filas]


def eliminar_carrito(carrito_id: int) -> None:
    get_db().execute("DELETE FROM carritos WHERE carrito_id = ?", (carrito_id,))


def listar_activos_busqueda() -> list[dict]:
    filas = get_db().execute(
        """
        SELECT
            producto_id,
            codigo_ean,
            descripcion,
            marca,
            categoria,
            cantidad_presentacion,
            unidad_presentacion,
            tipo_venta,
            origen_catalogo,
            precio_venta_actual,
            stock_actual
        FROM productos
        WHERE activo = 1
        """
    ).fetchall()
    return [dict(fila) for fila in filas]


def listar_categorias() -> list[str]:
    filas = get_db().execute(
        """
        SELECT DISTINCT categoria
        FROM productos
        WHERE activo = 1
          AND categoria IS NOT NULL
          AND TRIM(categoria) != ''
        ORDER BY categoria COLLATE NOCASE
        """
    ).fetchall()
    return [fila["categoria"] for fila in filas]


def obtener_producto_para_venta(producto_id: int) -> dict | None:
    return _fila(
        get_db()
        .execute(
            """
            SELECT
                producto_id,
                descripcion,
                tipo_venta,
                activo,
                stock_actual,
                precio_venta_actual,
                precio_venta_confirmado,
                precio_compra_actual,
                unidad_stock
            FROM productos
            WHERE producto_id = ?
            """,
            (producto_id,),
        )
        .fetchone()
    )


def listar_medios_pago() -> list[dict]:
    """Solo los cuatro medios habilitados para el kiosco, sin incluir OTRO."""
    filas = get_db().execute(
        """
        SELECT medio_pago_id, nombre
        FROM medios_pago
        WHERE activo = 1
          AND nombre COLLATE NOCASE IN (
              'EFECTIVO', 'TRANSFERENCIA', 'DEBITO', 'DÉBITO',
              'CREDITO', 'CRÉDITO'
          )
        ORDER BY CASE
            WHEN nombre COLLATE NOCASE = 'EFECTIVO' THEN 0
            WHEN nombre COLLATE NOCASE = 'TRANSFERENCIA' THEN 1
            WHEN nombre COLLATE NOCASE IN ('DEBITO', 'DÉBITO') THEN 2
            ELSE 3 END, medio_pago_id
        """
    ).fetchall()
    return [dict(fila) for fila in filas]


def obtener_medio_pago(medio_pago_id: int) -> dict | None:
    return _fila(
        get_db().execute(
            """
            SELECT medio_pago_id, nombre, activo
            FROM medios_pago
            WHERE medio_pago_id = ?
            """,
            (medio_pago_id,),
        ).fetchone()
    )


def crear_venta(fecha_hora: str, medio_pago_id: int, total: float) -> int:
    cursor = get_db().execute(
        """
        INSERT INTO ventas (fecha_hora, medio_pago_id, total, estado)
        VALUES (?, ?, ?, 'CONFIRMADA')
        """,
        (fecha_hora, medio_pago_id, total),
    )
    return int(cursor.lastrowid)


def crear_detalle_venta(
    *, venta_id: int, producto_id: int, cantidad: int,
    precio_unitario: float, costo_unitario: float | None, subtotal: float,
) -> None:
    get_db().execute(
        """
        INSERT INTO detalle_venta (
            venta_id, producto_id, cantidad, unidad_cantidad,
            precio_venta_unitario, costo_unitario, subtotal
        ) VALUES (?, ?, ?, 'UNIDAD', ?, ?, ?)
        """,
        (venta_id, producto_id, cantidad, precio_unitario, costo_unitario, subtotal),
    )


def descontar_stock_venta(producto_id: int, cantidad: int) -> None:
    """Descuento protegido: nunca admite stock NULL, negativo ni otro tipo."""
    cursor = get_db().execute(
        """
        UPDATE productos
        SET stock_actual = stock_actual - ?
        WHERE producto_id = ?
          AND activo = 1
          AND tipo_venta = 'UNIDAD'
          AND unidad_stock = 'UNIDAD'
          AND stock_actual IS NOT NULL
          AND stock_actual >= ?
        """,
        (cantidad, producto_id, cantidad),
    )
    if cursor.rowcount != 1:
        raise LookupError("No se pudo descontar el stock de la venta.")


def registrar_movimiento_venta(
    *, venta_id: int, producto_id: int, cantidad: int, fecha_hora: str,
) -> None:
    get_db().execute(
        """
        INSERT INTO movimientos_stock (
            producto_id, fecha_hora, tipo, cantidad, unidad, motivo, venta_id
        ) VALUES (?, ?, 'VENTA', ?, 'UNIDAD', NULL, ?)
        """,
        (producto_id, fecha_hora, -cantidad, venta_id),
    )
