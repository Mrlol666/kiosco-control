# Kiosco Control

[![CI](https://github.com/Mrlol666/kiosco-control/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Mrlol666/kiosco-control/actions/workflows/ci.yml)

Kiosco Control es una aplicación web para administrar un kiosco o un pequeño comercio: el catálogo, las existencias y el armado de una venta.

Está pensada para quien atiende el local y no necesita conocer el sistema por dentro. Al mismo tiempo es un proyecto universitario en desarrollo: la versión estable actual es v0.4, que incorpora la confirmación definitiva de ventas con registro de pagos y descuento transaccional de stock.

Busca ordenar tres tareas que suelen quedar en papel o en planillas separadas:

- saber qué productos hay y cómo se venden;
- registrar el stock y cada cambio, sin editar el número a mano;
- armar una venta y dejarla pendiente, sin descontar mercadería hasta confirmarla.

- **Última versión estable:** `v0.4` — Confirmación de ventas. Tag `v0.4`.
- **Versiones anteriores:** `v0.1`, `v0.2` y `v0.3`, también etiquetadas en Git.
- **Alcance de v0.4:** medios de pago, registro de operaciones, descuento transaccional de stock y prevención de dobles confirmaciones.

## Tecnologías

- Python
- Flask
- SQLite
- HTML
- CSS
- JavaScript
- pytest

## Funcionalidades actuales

### Productos

Catálogo con el conjunto inicial de 4313 productos de referencia. Permite listar, buscar por descripción, marca o código, filtrar, ver el detalle, crear, editar, desactivar y reactivar. Cuando hay una correspondencia vigente, la pantalla muestra un nombre comercial y deja guardado el texto original. Distingue venta por unidad y por peso. Un producto nuevo sin código de barras recibe un código interno. El precio de venta y el stock mínimo se configuran en el producto. El stock actual no se edita desde este módulo.

El inicio muestra un resumen del catálogo y del inventario: activos, inactivos, unidad, peso, sin stock inicial y stock bajo. No incluye ventas ni reportes.

### Inventario

Stock inicial, reposición, ajuste por conteo y descuento por rotura, vencimiento, merma, consumo interno u otro motivo. Las cantidades de productos por peso se guardan en gramos. Cada cambio queda en un movimiento, dentro de una transacción, y el historial de movimientos de cada producto se puede consultar. El listado diferencia stock sin inicializar, sin existencias y stock bajo, y conserva los filtros al volver desde el detalle.

### Carrito de ventas

Permite armar una venta sin modificar el stock. Incluye búsqueda por nombre, marca o presentación, con sinónimos y tolerancia a errores; prioriza productos con stock cuando la coincidencia es equivalente; controla cantidades con `+` y `−`, con tope según el stock y validación en el servidor; calcula subtotales y total; guarda ventas pendientes con su nombre; y ofrece stock inicial o reposición rápida usando las mismas operaciones de Inventario.

Algunas marcas abreviadas se muestran con el nombre comercial verificado. El valor original no se reescribe. El detalle está en [docs/AUDITORIA_MARCAS.md](docs/AUDITORIA_MARCAS.md).

La venta por peso no entra al carrito. Queda para una versión posterior.

### Confirmación de ventas (v0.4)

Desde Venta, después de preparar el carrito, se puede pulsar **Cobrar / Confirmar venta** para revisar el total y elegir un medio de pago. La operación admite **Efectivo**, **Transferencia**, **Débito** y **Crédito**, en ese orden. La seed también trae `OTRO`, pero no se ofrece ni se admite en el cierre de v0.4. No se cambia el ID de ningún medio existente.

Confirmar ejecuta una única transacción SQLite: vuelve a comprobar el stock y los precios, inserta `ventas` y `detalle_venta`, descuenta existencias, registra movimientos negativos `VENTA` asociados al `venta_id` y consume el carrito. El precio y el costo vigentes quedan guardados en cada detalle, sin recalcular ventas anteriores. El costo se toma de `precio_compra_actual` si existe; puede ser provisional si aún no fue confirmado por el comerciante. Si falla cualquier paso, revierte todo y conserva el carrito. Volver a enviar una confirmación ya procesada no genera una segunda venta.

La venta por peso, los pagos divididos, el historial general de ventas y la anulación todavía no forman parte de v0.4. El historial de Inventario sí identifica los movimientos de tipo `VENTA`.

### Interfaz responsive

La misma aplicación se usa en una computadora y en un celular. Los formularios que modifican datos tienen protección CSRF.

## Todavía no está implementado

Según el roadmap, quedan después las ventas por peso, el historial general de ventas y la anulación, la administración ampliada de medios de pago, los gastos y el dashboard analítico con PDF.

## Arquitectura

Cada solicitud recorre cuatro capas. Las rutas no contienen SQL. Los repositorios no deciden reglas de negocio.

```mermaid
flowchart LR
    routes[Routes]
    services[Services]
    repositories[Repositories]
    sqlite[(SQLite)]
    routes --> services --> repositories --> sqlite
```

- **Routes.** Reciben la solicitud HTTP, validan el formulario y responden con una página o una redirección.
- **Services.** Aplican las reglas: cantidades, stock, estados del carrito y permisos de cada operación.
- **Repositories.** Leen y escriben SQLite con consultas parametrizadas.
- **SQLite.** Guarda el catálogo, el inventario, los movimientos y los carritos en la base operacional.

Las reglas obligatorias están en [PROJECT_RULES.md](PROJECT_RULES.md).

## Pruebas

La v0.4 cuenta con 263 pruebas automatizadas que incluyen las versiones anteriores y los casos nuevos de confirmación transaccional. Las pruebas que requieren acceso a la base de datos utilizan bases temporales aisladas y no escriben en la base de desarrollo ni en la seed. La integridad de `data/seed/kiosco_merlo_sepa.sqlite` se controla con su hash SHA-256.

La integración continua, definida en [`.github/workflows/ci.yml`](.github/workflows/ci.yml), comprueba automáticamente en Windows, Linux y macOS la instalación de dependencias, la inicialización de la base operacional, el funcionamiento de la página de inicio, la suite de tests y la integridad de la seed.

## Calidad del código

Ruff analiza el código de forma estática. Complementa a pytest y no lo reemplaza. No hace falta instalarlo para usar la aplicación. Su versión está fijada en `requirements-dev.txt` y la configuración está en `pyproject.toml`. Las reglas iniciales son E4, E7, E9 y F. No se aplican correcciones automáticas. El script de inicialización tiene una excepción E402 localizada, porque la raíz del proyecto debe estar en `sys.path` antes de importar la aplicación.

GitHub Actions ejecuta Ruff y pytest en Windows, Linux y macOS.

Con el entorno virtual ya activado:

```bash
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m pytest tests -q
```

El resultado esperado de Ruff es:

```text
All checks passed!
```

La instalación habitual de la aplicación sigue usando `requirements.txt`.

## Roadmap

- v0.1 — completada
- v0.2 — completada
- v0.3 — completada
- v0.4 — completada: confirmación de ventas, medios de pago y descuento transaccional de stock
- v0.5 — Ventas por peso
- v0.6 — Historial y anulación
- v0.7 — Gastos y medios de pago
- v0.8 — Dashboard analítico y PDF
- v0.9 — estabilización
- v1.0 — versión final

## Estado de desarrollo

El repositorio se publica durante el desarrollo para conservar el historial del proyecto y mostrar su evolución. Las versiones completadas son los hitos estables. El tag de Git se crea al cerrar cada hito.

## Documentación

- [PROJECT_RULES.md](PROJECT_RULES.md) — reglas obligatorias del proyecto.
- [docs/README_BASE_DATOS.md](docs/README_BASE_DATOS.md) — contenido de la base inicial y tablas de referencia.
- [docs/schema_kiosco.sql](docs/schema_kiosco.sql) — esquema de referencia. No ejecutarlo contra la seed ni contra una base con datos que deban conservarse.
- [docs/AUDITORIA_CATALOGO.md](docs/AUDITORIA_CATALOGO.md) — lectura del catálogo, sin modificar datos.
- [docs/AUDITORIA_MARCAS.md](docs/AUDITORIA_MARCAS.md) — marcas verificadas y casos pendientes.
- [docs/LICENCIAS_DATOS.md](docs/LICENCIAS_DATOS.md) — licencia del código propio y condiciones de los datos externos.
- [docs/METODOLOGIA_DESARROLLO.md](docs/METODOLOGIA_DESARROLLO.md) — proceso de desarrollo y supervisión del estudiante.

## Base de datos

`data/seed/kiosco_merlo_sepa.sqlite` se incluye en el repositorio, con un tamaño de aproximadamente 24 MB. Proporciona un catálogo común para desarrollo, instalación y evaluación, sin descargar los datasets originales. Los tests que necesitan una base usan copias temporales con datos de prueba: no ejecutan toda la suite sobre los 4313 productos de la seed. La integración continua también comprueba que la base operacional se inicialice desde la seed y que esa seed conserve su integridad. La seed permanece inmutable y separada de la base operacional:

instance/kiosco_dev.sqlite

Esa base se crea con el paso de inicialización de la instalación. Si ya existe, la inicialización conserva sus productos, stock, carritos y ventas y asegura los medios de pago faltantes de v0.4. No hace falta ejecutar `docs/schema_kiosco.sql`.

Con el tamaño y el alcance actuales, el archivo se conserva directamente en Git. Si creciera de forma considerable, se podrían evaluar Git LFS o un asset de una release.

La procedencia, las cifras y los límites de reproducción están en [docs/README_BASE_DATOS.md](docs/README_BASE_DATOS.md).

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

Si `instance/kiosco_dev.sqlite` todavía no existe, el script la copia desde la seed y agrega la estructura del carrito y de los medios de pago. Si ya existe, no reemplaza sus datos: solo asegura esa estructura de forma idempotente.

`--force` sobrescribe `instance/kiosco_dev.sqlite` con una copia nueva de la seed. Eso borra los datos operativos de esa base. No modifica la seed. No se usa en una instalación habitual.

### Ejecutar la aplicación

```bash
python run.py
```

`run.py` abre el servidor de desarrollo de Flask con el modo debug desactivado. Sirve para usar la aplicación en la misma computadora. No es un servidor de producción.

### Abrir en el navegador

http://127.0.0.1:5000

### Ejecutar los tests

Con el entorno virtual activado, desde la raíz del proyecto:

```bash
python -m pytest tests -q
```

## Configuración y seguridad

`KIOSCO_SECRET_KEY` es la clave que Flask usa para firmar la sesión y los formularios protegidos con CSRF. Hay que definirla en el entorno del sistema antes de iniciar la aplicación. El proyecto no carga archivos `.env`: [`.env.example`](.env.example) es solo una plantilla de referencia.

Si la variable no está definida, se usa una clave fija de desarrollo. Esa clave alcanza para probar el programa en esta computadora. No sirve para producción ni para publicar la aplicación en una red.

Para generar una clave aleatoria con la biblioteca estándar:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

En Windows PowerShell, para la ventana actual:

```powershell
$env:KIOSCO_SECRET_KEY = "pegar-aqui-la-clave-generada"
```

En Linux o macOS:

```bash
export KIOSCO_SECRET_KEY="pegar-aqui-la-clave-generada"
```

Cambiar la clave invalida las sesiones ya abiertas. Por eso el programa no genera una clave nueva en cada inicio.

`python run.py` deja el modo debug desactivado. Para activarlo durante el desarrollo local:

```bash
python -m flask --app run run --debug
```

Ese modo tampoco convierte al servidor de Flask en un servidor de producción. La aplicación sigue escuchando solo en esta computadora.

## Licencia

El código propio de Kiosco Control se distribuye bajo la licencia MIT. El aviso es `Copyright (c) 2026 Mrlol666`. El texto está en [LICENSE](LICENSE).

Los datos SEPA y los demás materiales de terceros se rigen por condiciones independientes. El detalle está en [docs/LICENCIAS_DATOS.md](docs/LICENCIAS_DATOS.md).

## Metodología de desarrollo

Es un proyecto universitario. Se desarrolla de forma incremental y con asistencia de inteligencia artificial. El estudiante supervisa las propuestas, toma las decisiones y aprueba los cambios. El proceso está descrito en [docs/METODOLOGIA_DESARROLLO.md](docs/METODOLOGIA_DESARROLLO.md).
