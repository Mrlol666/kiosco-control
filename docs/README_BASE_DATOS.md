# Base inicial Kiosco Control — DIA Merlo + SEPA Mayorista

Las cifras de este documento salen de la seed `data/seed/kiosco_merlo_sepa.sqlite`, consultada en modo de solo lectura. Describen esa base original, no una base operacional después de usar la aplicación.

Las fechas que siguen están guardadas en `metadata_fuentes` y en las columnas de fecha de la seed. No se confunden con la fecha del archivo, la del commit que lo incorporó ni la de las auditorías posteriores: esas otras fechas no se usan aquí como fecha del dato.

## Procedencia

- Fuente minorista: SEPA Precios Claros, Supermercados DIA Merlo.
- Fecha minorista registrada: 11 de septiembre de 2026. Está en el valor de la clave `fecha_minorista` de `metadata_fuentes`, en la columna `productos.fecha_minorista` y en `precios_minoristas.fecha_dato`.
- Fuente mayorista: SEPA Precios Claros, mayorista.
- Fecha mayorista registrada: 13 de septiembre de 2026. Está en el valor de la clave `fecha_mayorista` de `metadata_fuentes`, en la columna `productos.fecha_mayorista` y en `precios_mayoristas.fecha_dato`.
- Las sucursales DIA 28 y 64 fueron las utilizadas para construir el catálogo. Cada una aporta los mismos 4313 códigos.
- Las sucursales 5371, 5376 y 5539 están en `sucursales_dia_merlo`, con `usada_en_catalogo = 0`. No tienen filas en `precios_minoristas`.
- `fecha_mayorista` también está cargada en los productos sin coincidencia mayorista. No demuestra que esos productos tengan una oferta mayorista.
- No se recuperaron las URLs exactas ni las versiones de los archivos originales de SEPA.

Los precios SEPA son históricos y referenciales. No son precios actuales ni costos contables confirmados de un kiosco. `precio_compra_referencia` no demuestra cuánto pagó un comerciante.

## Composición verificada

| Dato | Cantidad |
| --- | ---: |
| Productos únicos | 4313 |
| Registros minoristas | 8626 |
| Registros mayoristas | 93376 |
| Productos por unidad | 4171 |
| Productos por peso | 142 |
| Coincidencia exacta por EAN | 2575 (59,7 % de 4313) |
| Coincidencias cercanas | 2383 |
| Coincidencias nacionales adicionales | 192 |
| Productos sin coincidencia mayorista | 1738 |
| Productos con diferencia de precio entre DIA 28 y DIA 64 | 29 |
| Productos con `precio_compra_actual` precargado | 2299 |
| Productos con referencia mayorista y sin `precio_compra_actual` | 276 |
| Productos con `stock_actual` y `stock_minimo` en NULL | 4313 |

2383 + 192 = 2575. 4313 − 2575 = 1738. 2299 + 276 = 2575. En los 29 productos, difieren tanto el precio de lista como el precio de referencia entre las dos sucursales usadas.

Todos los productos tienen `origen_catalogo = SEPA_DIA_MERLO` y `activo = 1`. No hay stock en cero: el stock desconocido está representado por NULL. `precio_venta_confirmado` y `precio_compra_confirmado` empiezan en 0.

## Transformaciones

Reglas que la seed permite verificar:

- La coincidencia entre minorista y mayorista es por igualdad exacta de `codigo_ean`.
- `codigo_ean` se conserva como TEXT.
- `precio_venta_actual` coincide, en los 4313 productos, con `precio_lista` de la sucursal DIA 64.
- `alcance_precio_compra = LOCAL` corresponde a los 2383 productos con al menos una oferta marcada como cercana. `NACIONAL` corresponde a los 192 que solo tienen ofertas no cercanas. NULL corresponde a los 1738 sin oferta.
- Cada `precio_compra_referencia` cargada coincide con algún `precio_unitario_con_iva` mayorista del mismo EAN. En el grupo local, esa oferta es cercana.
- `precio_compra_actual` solo está precargado cuando la referencia es menor que el precio de venta. En esos 2299 casos es igual a la referencia. Si la referencia no es menor, el costo inicial queda NULL y la oferta sigue en `precios_mayoristas`.
- `stock_actual` y `stock_minimo` quedan NULL. SEPA no trae el inventario del kiosco.
- Los 142 productos `PESO` usan `unidad_stock = G`. La aplicación guarda esas cantidades en gramos.

La documentación original también describe reglas cuyo procedimiento exacto no pudo recuperarse:

- El orden de prioridad entre varias ofertas cercanas: Maxiconsumo Merlo, NINI Moreno / Paso del Rey, Yaguar Moreno y Makro Ituzaingó, y después el resto del país. La seed no incluye el programa que eligió una oferta cuando había varias. No se afirma que ese algoritmo haya sido reproducido.
- La clasificación `PESO` se documentó como productos de código de circulación variable informados a 1 kg. Los 142 registros tienen presentación `1 KG`. El prefijo EAN `2` no alcanza para clasificarlos: también hay productos `UNIDAD` cuyo código empieza con 2.
- El aviso `REVISAR_PRECIO_VENTA_BAJO` no conserva el umbral que lo disparó.

La venta por peso en el carrito corresponde a una versión posterior. En v0.3 el stock por peso se administra en Inventario; no se vende por peso.

## Calidad y limitaciones

| `calidad_dato` | Productos |
| --- | ---: |
| OK | 2299 |
| SIN_MATCH_MAYORISTA | 1717 |
| MAYORISTA_>=_MINORISTA | 276 |
| REVISAR_PRECIO_VENTA_BAJO\|SIN_MATCH_MAYORISTA | 21 |

1717 + 21 = 1738 productos sin coincidencia. No se recuperó el umbral original de `REVISAR_PRECIO_VENTA_BAJO`.

El catálogo trae marcas abreviadas y categorías casi vacías. Esos límites, y las correspondencias de marca que sí se pudieron verificar después, están en [AUDITORIA_CATALOGO.md](AUDITORIA_CATALOGO.md) y [AUDITORIA_MARCAS.md](AUDITORIA_MARCAS.md). Esas auditorías no corrigieron la seed.

La localidad de Makro quedó guardada como `ituzaing?`. La documentación inicial escribía Ituzaingó. El valor de la base no se modificó.

## Tablas

`sqlite_master` muestra 11 tablas del proyecto y la tabla interna `sqlite_sequence`. Las del proyecto son:

- `productos`
- `precios_minoristas`
- `precios_mayoristas`
- `sucursales_dia_merlo`
- `sucursales_mayoristas_cercanas`
- `metadata_fuentes`
- `medios_pago`
- `ventas`
- `detalle_venta`
- `movimientos_stock`
- `gastos`

También hay dos vistas: `vw_productos_margen` y `vw_stock_bajo`.

`medios_pago` no está vacía. La seed trae cinco medios:

- Efectivo
- Transferencia
- Débito
- Crédito
- Otro

`ventas`, `detalle_venta`, `movimientos_stock` y `gastos` sí están vacías. Confirmar una venta y usar un medio de pago al cobrar corresponde a v0.4. La seed no incluye las tablas del carrito: `scripts/init_dev_db.py` las agrega a la base operacional.

## Integridad de la seed auditada

| Comprobación | Resultado |
| --- | --- |
| Ruta | `data/seed/kiosco_merlo_sepa.sqlite` |
| Tamaño | 24.121.344 bytes |
| SHA-256 | `501160fc205daaf64ccb1fe6a769e348664eb31465b7ca8a9e1ffb954866037f` |
| `PRAGMA integrity_check` | ok |
| `PRAGMA foreign_key_check` | sin filas |

Esos resultados corresponden a la auditoría de solo lectura de esta seed. No describen la base operacional.

## Archivos y reproducibilidad

En el repositorio están la seed, este documento y [schema_kiosco.sql](schema_kiosco.sql).

La documentación original mencionaba estos CSV. No están en el repositorio ni aparecieron en su historial de Git:

- `productos_dia_merlo_combinado.csv`
- `precios_minoristas_dia_merlo.csv`
- `precios_mayoristas_match.csv`

Tampoco hay un script o un notebook que haya construido la seed.

El 2 de diciembre de 2026 se identificaron las licencias publicadas en las fichas oficiales de los datasets minorista y mayorista. Ese hallazgo no permite comprobar las condiciones específicas de las copias originales utilizadas, porque esos archivos no fueron recuperados. El detalle está en [LICENCIAS_DATOS.md](LICENCIAS_DATOS.md).

| Proceso | Situación |
| --- | --- |
| Inicializar la base operacional desde esta seed | Disponible. `scripts/init_dev_db.py` copia la seed y agrega la estructura del carrito. Sin `--force` no reemplaza una base operacional ya existente. |
| Exportar los datos que ya contiene la seed | Posible con SQLite, porque los datos están en el archivo. El repositorio no incluye un exportador. |
| Reconstruir la seed desde DIA y SEPA | No disponible. Faltan los archivos originales, el criterio exacto de elección entre varias ofertas, el umbral de `REVISAR_PRECIO_VENTA_BAJO` y el procedimiento que generó el SQLite. |
| Reproducir el archivo SQLite original byte a byte con un proceso independiente | No demostrado. Conservar esta copia conserva estos bytes. No hay un generador que vuelva a producirlos. |

`schema_kiosco.sql` permite conocer la estructura. No trae los 4313 productos ni las ofertas. Empieza con `DROP TABLE` y no debe ejecutarse contra la seed ni contra una base que tenga datos que deban conservarse.

## Ejemplos SQL

### Buscar producto

```sql
SELECT producto_id, codigo_ean, descripcion, marca, precio_venta_actual, stock_actual
FROM productos
WHERE activo = 1
  AND descripcion LIKE '%COCA%';
```

### Ver productos con costo mayorista utilizable

```sql
SELECT descripcion, precio_compra_actual, precio_venta_actual,
       ROUND(precio_venta_actual - precio_compra_actual, 2) AS margen
FROM productos
WHERE precio_compra_actual IS NOT NULL
ORDER BY margen DESC;
```

### Productos por peso

```sql
SELECT producto_id, codigo_ean, descripcion, precio_venta_actual
FROM productos
WHERE tipo_venta = 'PESO' AND activo = 1;
```

## Reglas de desarrollo

El documento principal de las reglas obligatorias es [PROJECT_RULES.md](../PROJECT_RULES.md). Aquí solo se resume lo que afecta a esta base.

Ya implementado:

- No cambiar `codigo_ean` a INTEGER.
- No borrar físicamente productos con ventas históricas: usar `activo = 0`.
- El stock solo se modifica mediante operaciones autorizadas y registradas de inventario.
- Para productos `PESO`, almacenar el stock y las cantidades en gramos.
- `precio_compra_referencia` no es un costo contable confirmado.
- El armado del carrito no descuenta stock.

Previsto para versiones futuras:

- La confirmación y la anulación de una venta también podrán modificar el stock, siempre mediante una operación registrada.
- Una venta confirmada debe guardarse dentro de una transacción SQLite.
- `detalle_venta` debe conservar el precio y el costo utilizados en el momento de la venta.
- No se recalculan las ventas históricas con los precios actuales.
