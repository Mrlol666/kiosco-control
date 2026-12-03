# Auditoría del catálogo

Lectura realizada sobre `instance/kiosco_dev.sqlite`. No se modificó esa base ni `data/seed/kiosco_merlo_sepa.sqlite`.

Hasta la fase A.4, la pantalla de Venta mostraba la descripción guardada. Desde esa fase, el nombre visible sale del recurso de nombres comerciales cuando la correspondencia sigue vigente. Los valores guardados no se reescriben. El detalle está en la sección final de este documento.

## Cifras

| Dato | Cantidad |
|---|---|
| Productos | 4313 |
| Activos | 4313 |
| Inactivos | 0 |
| Por unidad | 4171 |
| Por peso | 142 |
| Sin marca | 184 |
| Sin categoría | 4312 |
| Categorías distintas con texto | 1 |
| Sin cantidad de presentación | 0 |
| Sin unidad de presentación | 0 |

Calidad del dato:

| calidad_dato | Productos |
|---|---|
| OK | 2299 |
| SIN_MATCH_MAYORISTA | 1717 |
| MAYORISTA_>=_MINORISTA | 276 |
| REVISAR_PRECIO_VENTA_BAJO\|SIN_MATCH_MAYORISTA | 21 |

## Qué está pasando

El buscador anterior solo comparaba la descripción. Por eso «coca» encontraba textos como GASEOSA DE COLA o no encontraba la Coca-Cola abreviada como GASEO COLA. El dato de marca y el tamaño están en otras columnas.

El catálogo de origen usa rótulos cortos de góndola. La misma descripción se repite para marcas y tamaños distintos. No son duplicados seguros para fusionar.

Ejemplos de descripciones repetidas:

| Repeticiones | Marcas distintas | Descripción |
|---|---|---|
| 43 | 40 | VINO MALBEC |
| 15 | 5 | GASEO COLA |
| 11 | 6 | ACEITE DE GIRASOL |
| 11 | 6 | GASEOSA LIMA LIMON |
| 12 | 5 | AGUA S/GAS |

Las marcas también vienen cortas: COCA, SPRIT, CUNNI, FANTA, DIA, H&S, P.TOR. Hay 758 productos con marca DIA.

Casi no hay categorías cargadas. El filtro existe, pero hoy solo aparece la categoría que tenga texto.

## Gaseosas: ejemplos reales

| producto_id | Descripción | Marca | Presentación | Problema | Nombre más claro, solo como propuesta | Evidencia |
|---|---|---|---|---|---|---|
| 1468 | GASEO COLA | COCA | 2,25 lt | El nombre no dice Coca-Cola ni el tamaño | Coca-Cola 2,25 L | Marca COCA. Mayorista NINI: «COCA COLA 2,25 L». Maxiconsumo: «GAS. COCA COLA 2.25 lt», marca mayorista COCA COLA. EAN 7790895000997 |
| 1465 | GASEO COLA | COCA | 0,5 lt | Misma descripción que otros tamaños y otras marcas | Coca-Cola 500 ml | Misma marca y familia de EAN 7790895000782. El tamaño está en cantidad_presentacion |
| 2122 | GASEO COLA | PEPSI | 1,5 lt | Comparte descripción con Coca-Cola | Pepsi 1,5 L | La marca guardada es PEPSI, no COCA. No hay que unificarlo con el 1468 |
| 3356 | GASEO COLA | DIA | 0,6 lt | Cola genérica de marca DIA | Gaseosa cola DIA 600 ml | Marca DIA. No hay evidencia para llamarla Coca-Cola |
| 1469 | SPRITE 2,25L | SPRIT | 2,25 lt | La marca está cortada | Sprite 2,25 L | Descripción SPRITE y marca SPRIT. EAN 7790895001000 |
| 1458 | GASEOSA LIMA LIMON | SPRIT | 354 ml | No dice Sprite en la descripción | Sprite lima-limón 354 ml | Marca SPRIT y EAN 7790895000270. Conviene revisarlo a mano antes de renombrar |
| 1507 | SPRITE S/ AZUCAR | SPZER | 1,5 lt | Variante zero con marca poco legible | Sprite sin azúcar 1,5 L | La descripción ya dice Sprite sin azúcar. EAN 7790895064173 |
| 1462 | GASEOSA NARANJA | FANTA | 1,5 lt | No dice Fanta | Fanta naranja 1,5 L | Marca FANTA. EAN 7790895000454 |

«coca» ahora usa la marca COCA y no trata una gaseosa DIA como Coca-Cola. «cola» sí puede mostrar varias colas, porque la palabra está en la descripción. «sprite» alcanza a la marca SPRIT. «gaseosa» y el error «gasosa» alcanzan GASEOSA y la abreviatura GASEO.

## Otras búsquedas pedidas

| Búsqueda | Qué hay en la base | Lectura |
|---|---|---|
| alfajor chocolate | 3557 ALFAJOR CHOCOLATE, marca DIA, 55 g | El nombre ya contiene las dos palabras |
| jamon | 861 JAMON COCIDO FET FIN, marca PALAD, entre otros | La tilde no está en el dato; la búsqueda igual la ignora |
| shampu | 297 SHAMPOO MANZANA FRES, marca HEAD&, y otros que empiezan con SHAMPOO | La palabra está abreviada en algunos rótulos, pero se reconoce |

## Recomendaciones

1. No corregir masivamente ni fusionar filas. Una descripción repetida suele ser otro tamaño u otra marca.
2. Si más adelante se muestra un nombre comercial, armarlo en pantalla con descripción, marca y presentación, y guardar el texto original.
3. Renombrar solo con una revisión puntual, usando la descripción mayorista y el EAN como evidencia. Empezar por las gaseosas de marca COCA, SPRIT y FANTA.
4. Completar categorías solo si van a servir para filtrar. Hoy están vacías.
5. Revisar las 184 marcas vacías y las 1717 filas sin coincidencia mayorista antes de inventar un nombre.

## Nombres comerciales desde la fase A.4

El recurso `app/data/nombres_comerciales.json` muestra una descripción y una marca comerciales sin reescribir el catálogo. Proviene de las correspondencias aprobadas en la fase A.3, derivadas del catálogo SEPA DIA Merlo. El hash SHA-256 de ese JSON aprobado es `01eb922ab772dac9dc474346a4492eba3fc3bdd7b69e365b888244b3c7174072`.

El archivo de la aplicación agrega metadatos de procedencia. Los 4251 registros conservan el EAN como texto, los valores originales y, por separado, la descripción o la marca propuestas cuando fueron aprobadas. Son 4201 descripciones y 2226 marcas. No certifican al fabricante.

La descripción y la marca se aceptan por separado. Una propuesta se aplica solo si el producto tiene origen `SEPA_DIA_MERLO`, el EAN coincide y el campo guardado es exactamente el original de la correspondencia. Una mayúscula, una tilde o una cadena vacía distinta de null se conservan como edición. Un producto `MANUAL` no recibe alias aunque repita un EAN. Si cambia la presentación o el tipo de venta, no se aplica la descripción comercial. Si el usuario borra una marca que existía, no se restaura.

La evidencia de cada campo distingue una coincidencia directa por EAN, una inferencia contextual, una correspondencia verificada antes y un ajuste de escritura. Hay 73 marcas verificadas anteriormente y 152 inferencias contextuales de marca. El resto de las marcas aprobadas son ampliaciones con evidencia del propio EAN o ajustes de presentación.

La búsqueda compara en minúsculas y sin tildes, pero el nombre visible conserva tildes y eñes. Productos e Inventario, cuando la consulta no es un EAN exacto, traen los candidatos que cumplen los filtros y recién ahí aplican el texto comercial, antes de paginar. Venta suma esos textos a la relevancia que ya existía. Un alias deja de buscarse si la edición manual invalidó esa propuesta.
