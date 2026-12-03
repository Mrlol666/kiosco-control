# Auditoría de marcas comerciales

Consulta: 2 de diciembre de 2026.

Esta capa no modifica `data/seed/kiosco_merlo_sepa.sqlite` ni reescribe `productos.marca`. El nombre visible sale de `app/services/nombres_comerciales.py`, asociado al EAN verificado. Si no hay correspondencia, se muestra el valor original.

## Qué se revisó en la base

- `productos`: `codigo_ean`, `descripcion`, `marca`, presentación y tipo de venta.
- `precios_mayoristas`: `marca_mayorista` y `descripcion_mayorista` de NINI, Maxiconsumo, Makro y otros mayoristas del archivo SEPA.
- La descripción minorista no trae el nombre completo. En el catálogo, `LUCCHETTI`, `LA SERENISIMA`, `COCA COLA`, `MOLINOS` y `LA PAULINA` no aparecen en `productos.descripcion`.
- El nombre más completo está, cuando existe, en la oferta mayorista del mismo EAN.

## Correspondencias aceptadas

Se aceptó un EAN cuando coincidían el código, la marca, el tipo de producto y la presentación. No se expandió una abreviatura completa si algún producto de esa marca quedaba sin esa evidencia.

| Original | Visible | Productos | Evidencia |
| --- | --- | --- | --- |
| LUCCH | Lucchetti | 17 EAN, incluido el tirabuzón con stock `7790070336026` y el cappelletti `7790070317452` | Mayoristas NINI, Maxiconsumo y Makro coinciden en Lucchetti para cada EAN y presentación. En internet: [Pricely](https://pricely.ar/product/7790070336026) y comercios listan el tirabuzón de 500 g como Lucchetti. [Carrefour](https://www.carrefour.com.ar/lucchettinis-lucchetti-jamon-y-queso-500-g/p) y [Pricely](https://pricely.ar/product/7790070317452) identifican el `7790070317452` como Lucchettinis de la marca Lucchetti. |
| LA SE | La Serenísima | 12 EAN, incluido el rallado con stock `7790742222909` | NINI y Maxiconsumo escriben La Serenísima o L.SERENIS. en el mismo EAN. [Pricely](https://pricely.ar/product/7790742222909) y [Jumbo](https://www.jumbo.com.ar/queso-reggianito-rallado-la-serenisima-35gr/p) confirman el sobre de 35 g. |
| COCA | Coca-Cola | 26 EAN de gaseosa de cola, incluidos `7790895000997` (2,25 L) y `7790895000430` (1,5 L) | Catálogo de Carrefour (PDF de aniversario) lista esos EAN como Coca-Cola con el tamaño correspondiente. [XPallet](https://xpallet.com.ar/coca-cola-gaseosa-de-cola-original-2-25-l/) repite el `7790895000997` como Coca-Cola 2,25 L. El sitio [Coca-Cola Argentina](https://www.coca-cola.com/ar/es/brands/coca-cola/original) describe la bebida, pero no publica este EAN. |
| MOLIN | Molinos Ala | 13 EAN de arroz, polenta, tostadas y crackers, incluido el integral con stock `7791120098888` | NINI usa Molinos Ala y Maxiconsumo usa Ala para el mismo EAN y la misma presentación. [Open Food Facts](https://world.openfoodfacts.org/product/7791120098888/arroz-integral-molinos-ala) y [XPallet](https://xpallet.com.ar/molinos-ala-arroz-integral-1-kg/) confirman el arroz integral de 1 kg. |
| LA PA | La Paulina | `7790398100118`, `7794990879656`, `7794990880003` | NINI y Maxiconsumo usan La Paulina o L.PAULINA. [Pricely](https://pricely.ar/product/7790398100118), [Vea](https://www.vea.com.ar/queso-rallado-la-paulina-sobre-40-g/p) y [Carrefour](https://www.carrefour.com.ar/la-paulina-queso-reggianito-rallado-40-grs-250621/p) confirman el rallado de 40 g. |
| NATUR | Natura | Solo `7790272001029`, aceite de girasol 1,5 L con stock | Maxiconsumo y NINI lo describen como Natura. [ComePuro / Open Food Facts](https://comepuro.com/producto/7790272001029-aceite-puro-de-girasol/) y comercios lo venden como Natura 1,5 L. El resto de la marca NATUR no se expandió. |
| REXON | Rexona | Solo `7791293051574`, desodorante Ocean Rush con stock | El catálogo de Carrefour y los mayoristas lo nombran Rexona, 150 ml. [Rexona](https://www.rexona.com/br/p/desodorante-corporal-aerosol-all-body-deo-rexona-ocean-rush-150ml.html/27791293051578) publica esa variante. Los demás REXON quedan con la abreviatura. |

## Pendiente de revisión

Todo EAN que no está en la tabla de correspondencias aceptadas conserva la marca original. Eso incluye el resto de los productos `NATUR` y `REXON`: solo se verificaron los dos EAN citados arriba.

Estos registros también quedan pendientes y se muestran con la abreviatura guardada:

| EAN | Marca | Descripción | Motivo |
| --- | --- | --- | --- |
| 7790895002748 | COCA | GASEO COLA LATA 310 ml | No apareció en el catálogo de Carrefour consultado ni tiene marca mayorista. |
| 7790895063794 | COCA | GASEO COLA LIGHT RET 2 L | Sin marca mayorista y sin ficha pública encontrada en esta consulta. |
| 7790742348203 | LA SE | LECHE MULTIDEF 2% | Sin fila de marca mayorista. No se infirió por el prefijo del EAN. |
| 7791120101687 | MOLIN | ALMOHADI CACAO VAINI | Makro menciona Molinos, no Molinos Ala. Puede ser otra línea. |
| 7791120101663 | MOLIN | ALMOHADITAS FRUTILLA | Igual que la anterior. |
| 2406298000001 | LA PA | QUESO PARMESANO | Código de balanza, sin oferta mayorista. No se asumió La Paulina. |
| 2406937000003 | LASER | QUESO CREMOSO | Código de balanza. No hay nombre comercial verificado. |

Tampoco se reescribieron descripciones como `GASEO COLA` o `FIDEO TIRABUZON`. La denominación confiable que se pudo sostener es la marca, no una descripción nueva.

## Ejemplos visibles

| Antes | Después |
| --- | --- |
| Marca: LUCCH | Marca: Lucchetti |
| Marca: LA SE | Marca: La Serenísima |
| Marca: COCA, en los EAN confirmados | Marca: Coca-Cola |
| Marca: MOLIN, arroz integral | Marca: Molinos Ala |
| Marca: LA PA, rallado 40 g | Marca: La Paulina |
| Marca: MOLIN, almohaditas | Marca: MOLIN |

La búsqueda de Venta acepta la abreviatura y el nombre visible. En una búsqueda de una sola palabra, los resultados con stock positivo quedan antes que otros de coincidencia fuerte. En una búsqueda de dos o más palabras, una coincidencia clara sigue por encima de una coincidencia débil aunque esta tenga stock.

## Recurso aplicado desde la fase A.4

Las 73 correspondencias de esta auditoría siguen en `app/data/nombres_comerciales.json` y ya no viven en un diccionario aparte. El servicio `nombres_comerciales` las aplica junto con el resto de las propuestas aprobadas, solo cuando la marca guardada coincide con la original. Si el usuario la editó, se muestra la suya.

El recurso también incluye descripciones comerciales y marcas ampliadas después de esta auditoría. Una inferencia contextual no es lo mismo que una verificación anterior ni que una coincidencia directa del EAN. Ninguna de esas propuestas certifica al fabricante. La procedencia y las cifras están en `AUDITORIA_CATALOGO.md`.
