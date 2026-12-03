# Licencias y atribución de los datos

Este documento no es una certificación jurídica. Distingue la licencia del código propio de Kiosco Control de las condiciones publicadas para los datos y materiales externos.

La consulta de las fichas oficiales que se citan se hizo el 2 de diciembre de 2026. Si esas fuentes se vuelven a consultar en otra fecha, esa verificación debe registrarse por separado.

## Código propio

El código propio de Kiosco Control se distribuye bajo la licencia MIT. El aviso es `Copyright (c) 2026 Mrlol666`. El texto completo está en [LICENSE](../LICENSE).

Ese alcance comprende los aportes propios del proyecto sobre los que su titular tiene facultad para conceder derechos. No alcanza a las dependencias ni a los materiales de terceros, que conservan sus licencias.

## Fuentes de datos

Las fichas oficiales consultadas el 2 de diciembre de 2026 son:

- SEPA Minorista, Precios Claros - Base SEPA: <https://www.datos.gob.ar/bg/dataset/produccion-precios-claros---base-sepa>
- SEPA Mayorista, Precios Claros - SEPA Mayorista: <https://www.datos.gob.ar/dataset/produccion-precios-claros---sepa-mayorista>

El organismo publicado en el catálogo de ambas fichas es la Subsecretaría de Defensa del Consumidor y Lealtad Comercial.

Esas dos fichas indican Creative Commons Attribution 4.0:

- <https://creativecommons.org/licenses/by/4.0/>
- <https://creativecommons.org/licenses/by/4.0/legalcode>

Los términos y condiciones generales de Precios Claros están en <https://www.preciosclaros.gob.ar/terminos_y_condiciones.html>. Esos términos generales indican Creative Commons Atribución 2.5 Argentina para los contenidos gubernamentales y distinguen las marcas, imágenes y logotipos, que pertenecen a sus respectivos titulares.

Las condiciones generales del portal no se confunden con las licencias publicadas en las fichas específicas de los datasets.

## Datos utilizados por Kiosco Control

La seed `data/seed/kiosco_merlo_sepa.sqlite` es una base transformada para este proyecto. No es una publicación oficial de SEPA.

`app/data/nombres_comerciales.json` es un derivado de ese catálogo: nombres de presentación aprobados en la fase A.3. Usa la misma atribución. No es una certificación de los fabricantes ni una publicación oficial de SEPA.

Según [README_BASE_DATOS.md](README_BASE_DATOS.md), la seed registra:

- fecha minorista: 11 de septiembre de 2026;
- fecha mayorista: 13 de septiembre de 2026;
- catálogo minorista de DIA Merlo, sucursales 28 y 64;
- 4313 productos únicos;
- 8626 registros minoristas;
- 93376 registros mayoristas;
- 2575 coincidencias exactas por EAN.

Las transformaciones documentadas y verificadas en ese archivo son:

- selección del catálogo minorista;
- coincidencia mediante EAN;
- incorporación de referencias mayoristas;
- inicialización de precios operativos;
- clasificación de productos por unidad y por peso;
- organización de los datos en SQLite.

## Atribución

Los datos de precios provienen de Datos Argentina, del sistema SEPA y de Precios Claros. El organismo indicado en las fichas oficiales es la Subsecretaría de Defensa del Consumidor y Lealtad Comercial.

Las fuentes y sus licencias son las citadas arriba. Kiosco Control organizó y transformó una selección de esos datos para usarla como catálogo de desarrollo. El Gobierno Nacional, DIA y los demás comercios que aparecen en los datos no patrocinan, no avalan y no mantienen este proyecto.

## Limitaciones

- Los archivos originales descargados no fueron recuperados.
- No se conocen las URLs exactas ni las versiones de aquellas descargas.
- No se conserva el procedimiento ETL completo.
- Las licencias publicadas actualmente en las fichas oficiales fueron identificadas el 2 de diciembre de 2026, pero no se verificaron retrospectivamente las condiciones específicas de las copias utilizadas.
- No se concede una licencia MIT sobre los datos externos.
- No se atribuye al proyecto la titularidad de las marcas comerciales.
- No se garantiza que todos los materiales externos estén cubiertos por una misma licencia.
- Las dependencias de terceros conservan sus licencias originales.

Este documento describe lo que se pudo identificar. No certifica el cumplimiento jurídico de la redistribución.
