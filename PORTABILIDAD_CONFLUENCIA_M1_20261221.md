# Portabilidad histórica M1 y confluencia por mecanismos — 21-12-2026

Desarrollo exclusivamente, sin aprobación, aprendizaje ni operaciones.
Se retoman cuatro archivos ZIP históricos ya consumidos y se contrastan
las 21 hipótesis fijas (20 detectores más IMP_REFERENCIA). Los 69 activos
no constituyen un nuevo universo operativo. En los cinco activos previamente
definidos solo existen tres aquí; los otros son estrés de portabilidad.

## Fuente y método

- data_backtest_1m_actual_20260918_raw.zip: dd6ac5ebfdad68a1bd7363694c615a359ecc42bb9d55dc02aa22840c40daedec
- data_backtest_oos.zip: 486ce8a9b39cd80ae22869228399f69a065fad9549b41606566026125139df60
- data_backtest_oos3_d6_raw.zip: 70731ea5615edaeb9f6225a00944ef9227d702972572361bf6433d35e62a9892
- data_backtest_oos_d55 (2).zip: 2b5c383d733fb74503c2da1f598114d624511de9bacda3fad542dfc4914601a8

77 CSV, 69 activos, 271000 velas originales. Se descartan 13404 filas
en intervalos intersectados del mismo activo (de ambos orígenes).
No se concatenan historiales. Ventanas evaluadas: 250604; 10780 de los
tres activos comunes y 239824 de los restantes. 4516 saltos de huecos,
628 bloqueos de régimen. Etiqueta apertura-cierre de M1; no fill,
retorno, disponibilidad de recibos ni intravela de 30 segundos.

Se reutiliza clasificación de mecanismos y veto de conflicto existentes.
Se elimina toda colisión de minuto dentro de cada cohorte, incluidos
activos distintos. Por ello las cohortes son universos diferentes y
sus retenciones no son aditivas: una subcohorte puede conservar más
minutos al tener menos colisiones. No elegir activos, horas o umbrales
después de ver sus etiquetas. Bloques cronológicos de 20; planos cuentan
como no acierto. Racha es cantidad de bloques completos consecutivos
con >=12 coincidencias, no criterio de aceptación.

## Resultado amplio sin colisión (todos los activos)

| Cohorte | Aciertos / candidatos | % conservador | Bloques >=12 / completos | Racha máxima | Cobertura |
|---|---:|---:|---:|---:|---:|
| Unión | 1198/2426 | 49.38% | 24/121 | 3 | 0.968% |
| Reversión | 1822/3665 | 49.71% | 46/183 | 5 | 1.462% |
| Compresión | 2280/4561 | 49.99% | 59/228 | 4 | 1.820% |
| Retroceso | 379/749 | 50.60% | 10/37 | 3 | 0.299% |
| Confluencia de mecanismos | 92/175 | 52.57% | 2/8 | 1 | 0.070% |
| Votos brutos múltiples | 1836/3632 | 50.55% | 46/181 | 3 | 1.449% |

Unión antes de quitar colisiones: 17534/34971 binarias, 235 planos.
Ninguno de los 21 detectores individuales con >=200 binarias alcanza
60% bruto (resultado de la prueba de portabilidad anterior recuperada).
No seleccionar rachas ganadoras en retrospectiva. Confluencia de
mecanismos por archivo antes de quitar colisiones: 37/78, 16/32,
20/29, 19/34 binarias. El 20/29 aislado no se reproduce.

Activos comunes: unión 721/1472 conservador, 14/73 bloques >=12;
reversión 502/998, 13/49; compresión 212/457, 3/22; retroceso
10/22, 0/1; confluencia 3/5 y cero bloques completos. No extrapolar
resultados de otros activos al universo de producción.

## Reproducción y límites

Se añadió contrastar_archivos_m1.py con plan JSON de purpose
ALL_ARCHIVE_PORTABILITY_STRESS_ONLY y archives (lista de path,
sha256). El cribador M1 acepta research_scope explícito solo en
llamadas offline; el conjunto normal y el CLI no cambian. Esto
modifica el hash de un archivo del fingerprint prospectivo, por
lo que cualquier plan futuro debe calcular el fingerprint de nuevo;
no hay plan real registrado. No cambian detectores, filtros, umbrales,
operaciones ni la candidata congelada de reversión intravela.

21 pruebas focalizadas aprobadas (7 del nuevo comparador, 7 del
cribador, 7 de confluencia). La ejecución de los cuatro archivos
se completó con un driver local que reutiliza las mismas funciones
y cálculos; se verificó también el nuevo módulo directamente sobre
los tres CSV comunes, 10780 ventanas, BASE 131 aciertos y unión
721/1472, paridad exacta con el estudio anterior. No suite completa.
Ninguna conexión al broker.

La candidata REVERSAL_OPPOSED_30S_V1 no puede verificarse en M1;
conservar su protocolo y resultados separados. No aumentar
frecuencia relajando reglas con estas etiquetas. No hay evidencia
para habilitar órdenes PRACTICE. El siguiente contraste necesita
una hipótesis distinta, justificada causalmente, y datos nuevos
fuera de las fuentes utilizadas en el descubrimiento.
