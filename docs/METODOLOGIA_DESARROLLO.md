# Metodología de desarrollo

Kiosco Control es un proyecto universitario. Se desarrolla de forma incremental y con asistencia de inteligencia artificial. Este documento describe el proceso que se está usando. No afirma que todas las etapas anteriores del repositorio hayan seguido exactamente estos pasos.

## Responsabilidad del estudiante

El estudiante define los objetivos y los requisitos funcionales. Decide las prioridades y el alcance de cada versión. Participa en la definición de las reglas de negocio. Evalúa el funcionamiento de la aplicación. Supervisa las propuestas generadas mediante inteligencia artificial y decide qué cambios se aceptan o se rechazan. También ejecuta y aprueba la publicación de los commits y de las versiones.

No se afirma que el estudiante haya escrito manualmente todo el código.

## Herramientas utilizadas

ChatGPT se usa para analizar requisitos, planificar versiones, discutir decisiones de arquitectura, elaborar instrucciones técnicas y revisar informes, diffs y archivos publicados.

Cursor y Grok asisten en la implementación local: editan los archivos autorizados, ejecutan comprobaciones e informan los cambios y los resultados.

Git se usa para el control de versiones, la revisión de diferencias, los commits, los tags y la trazabilidad de los cambios.

GitHub publica el repositorio, conserva el historial y ejecuta la integración continua.

pytest valida el comportamiento. Ruff hace el análisis estático. Ninguno de los dos reemplaza la revisión de los cambios.

## Flujo de trabajo

El ciclo que se está usando es este:

1. Definir el objetivo y el alcance.
2. Analizar los requisitos y el código existente.
3. Preparar las instrucciones de implementación.
4. Realizar cambios locales controlados.
5. Ejecutar validaciones y pruebas.
6. Revisar el informe y el diff.
7. Corregir las observaciones, si corresponde.
8. Aprobar los cambios.
9. Registrar el commit y publicar en GitHub.
10. Comprobar los resultados de la integración continua.

## Decisiones técnicas

El proyecto separa rutas, servicios y repositorios, y guarda los datos en SQLite. El EAN se almacena como TEXT. La seed original se conserva y permanece separada de la base operacional. Las operaciones de inventario que cambian el stock se hacen en una transacción. El trabajo avanza por versiones. Los tests usan bases aisladas. Ruff revisa el código y GitHub Actions ejecuta esas comprobaciones en Windows, Linux y macOS.

## Control de calidad y limitaciones de la IA

Las propuestas de la inteligencia artificial pueden contener errores, suposiciones o inconsistencias. Por eso hacen falta la revisión, las pruebas y la supervisión de quien decide aceptar el cambio. Los tests reducen el riesgo de regresiones. No garantizan la ausencia absoluta de errores.

No se informa un porcentaje de código escrito mediante IA ni una medida de productividad.

## Política de commits

Se busca que cada commit tenga un alcance acotado, un mensaje descriptivo y cambios relacionados entre sí. Los tags marcan hitos estables. No se reescribe el historial existente. No se afirma que todos los commits anteriores hayan sido pequeños. Esa forma de commitear es una práctica que se está aplicando y, a la vez, un objetivo de mejora respecto del historial ya publicado.
