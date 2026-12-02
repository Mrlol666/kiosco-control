# Kiosco Control

Sistema web de gestión para kioscos, almacenes y pequeños comercios.

La aplicación busca facilitar la administración de productos, inventario, ventas y reportes mediante una interfaz sencilla para usuarios sin conocimientos técnicos.

## Tecnologías

- Python
- Flask
- SQLite
- HTML
- CSS
- JavaScript
- pytest

## Estado actual

Kiosco Control se encuentra actualmente en desarrollo.

- **Última versión estable:** `v0.3` — Carrito de ventas completado.
- **Próxima versión:** `v0.4` — Confirmación de ventas, medios de pago y descuento de stock.

### v0.1 — completada

Incluye:

- infraestructura Flask;
- base SQLite independiente de desarrollo;
- catálogo inicial de 4313 productos;
- datos de referencia SEPA minoristas y mayoristas;
- listado de productos;
- búsqueda por descripción, marca y código;
- filtros;
- productos por unidad y por peso;
- detalle de producto;
- creación de productos;
- edición;
- desactivación y reactivación;
- códigos internos;
- validaciones;
- protección CSRF;
- dashboard básico;
- interfaz inicial responsive;
- tests automáticos.

La versión v0.1 está marcada en Git con:

`v0.1`

### v0.2 — Inventario completada

La versión v0.2 está marcada en Git con:

`v0.2`

Incluye:

- listado operativo de inventario;
- búsqueda y filtros;
- stock inicial;
- reposiciones;
- ajuste por conteo;
- descuento de stock;
- productos por unidad;
- productos por peso en gramos/kg;
- historial de movimientos;
- conservación de filtros y de la navegación al volver a un listado;
- distinción entre stock sin inicializar, sin existencias y stock bajo;
- transacciones atómicas;
- trazabilidad de cada cambio de stock.


### v0.3 — Carrito de ventas completada

La versión v0.3 está completada y es la última versión estable, identificada con el tag v0.3 en Git.

Permite armar una venta sin modificar el stock. Incluye:

- búsqueda por nombre, marca o presentación, con sinónimos y tolerancia a errores;
- priorización de productos con stock cuando la coincidencia textual es equivalente;
- cantidades con `+` y `−`, límite según el stock disponible y validación en el servidor;
- carrito con subtotales y total;
- ventas pendientes, con conservación del nombre;
- registro rápido de stock inicial o reposición desde Venta;
- nombres comerciales verificados, sin modificar la marca original ni la seed.

Confirmar la venta, registrar el medio de pago y descontar el stock mediante esa venta siguen previstos para v0.4. Las ventas por peso también quedan para una versión posterior.

## Productos e Inventario

Productos administra el catálogo y los datos maestros: descripción, precios, forma de venta y stock mínimo.

Inventario administra las existencias: stock inicial, reposiciones, ajustes por conteo, descuentos e historial.

`stock_actual` no se edita directamente desde Productos. Solo cambia mediante una operación de inventario, y cada cambio queda registrado.

## Roadmap

- v0.1 — completada
- v0.2 — completada
- v0.3 — completada
- v0.4 — Confirmación de ventas, medios de pago y descuento transaccional de stock
- v0.5 — Ventas por peso
- v0.6 — Historial y anulación
- v0.7 — Gastos y medios de pago
- v0.8 — Dashboard analítico y PDF
- v0.9 — estabilización
- v1.0 — versión final

## Estado de desarrollo

El repositorio se publica durante el desarrollo para conservar el historial del proyecto y mostrar su evolución. Las versiones completadas son los hitos estables. El tag de Git se crea al cerrar cada hito.

## Base de datos

La base original se encuentra en:

data/seed/kiosco_merlo_sepa.sqlite

y no debe modificarse.

La aplicación trabaja con:

instance/kiosco_dev.sqlite

Esa base se crea con el paso de inicialización de la instalación. No hace falta ejecutar `docs/schema_kiosco.sql`.

## Instalación

### Requisitos previos

- Git.
- Python 3.12 (recomendado). El proyecto fue desarrollado y probado con Python 3.12.10. La compatibilidad con otras versiones todavía no fue verificada.

### Clonar el repositorio

```bash
git clone https://github.com/Mrlol666/kiosco-control.git
```

### Entrar al directorio del proyecto

```bash
cd kiosco-control
```

### Crear y activar el entorno en Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Si PowerShell rechaza el script, ejecutá esto solo para la ventana actual y volvé a activar el entorno:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

### Crear y activar el entorno en Linux o macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Algunas distribuciones de Linux necesitan el paquete `python3-venv` correspondiente a la versión de Python instalada.

### Instalar las dependencias

```bash
python -m pip install -r requirements.txt
```

### Inicializar la base operacional

Desde la raíz del proyecto, sin `--force`:

```bash
python scripts/init_dev_db.py
```

Si `instance/kiosco_dev.sqlite` todavía no existe, el script la copia desde la seed y agrega la estructura del carrito. Si ya existe, no reemplaza sus datos: solo asegura esa estructura.

`--force` sobrescribe `instance/kiosco_dev.sqlite` con una copia nueva de la seed. Eso borra los datos operativos de esa base. No modifica la seed. No se usa en una instalación habitual.

### Ejecutar la aplicación

```bash
python run.py
```

`run.py` abre el servidor de desarrollo de Flask, pensado para usar la aplicación en la misma computadora. No es un servidor de producción.

### Abrir en el navegador

http://127.0.0.1:5000

### Ejecutar los tests

Con el entorno virtual activado, desde la raíz del proyecto:

```bash
python -m pytest tests -q
```
