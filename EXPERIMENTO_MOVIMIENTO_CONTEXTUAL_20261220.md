# Compresión y agotamiento — experimento de desarrollo

Cuatro hipótesis de movimiento contextual, definidas antes de este replay
sobre 24 barras M1 cerradas; 20 de referencia, tres de patrón, una de
confirmación. La mediana de rango se calcula antes del patrón. Mismo
universo causal, veto y referencias de precio. No son reglas
operativas ni parámetros calibrados con los resultados de esta ejecución.

- MOV_COMPRESION_RUPTURA: tres barras con rango individual <= mediana
  previa y envolvente <= dos medianas; ruptura unilateral con cierre
  fuera de la envolvente y cuerpo >= mitad del rango de confirmación.
- MOV_COMPRESION_ALINEADA: anterior más alineación del sentido de
  ruptura con cambio neto de los cierres en las 20 barras previas.
- MOV_AGOTAMIENTO: tres movimientos de cierre seguidos en un sentido,
  recorrido neto >= una mediana, nuevo extremo local y recuperación
  opuesta más allá del punto medio de la barra anterior, cuerpo >=40%.
- MOV_AGOTAMIENTO_ZONA: anterior más nuevo extremo de las 20 barras
  de referencia. Todas limitan rango de confirmación a 2.5 medianas.

CLI:
    python comparar_familias_intravela_desarrollo.py SESSION --development-sha SHA --geometria-contextual-v2 --movimiento-contextual

Se verificaron y reprodujeron las dos capturas largas, hashes
f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c
(pilot_f15d0cc15b414e229917e3169e9c69d6) y
3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4
(pilot_cc024bbb62914649bc163477aea1eb34).
2092 ventanas elegibles de 24 M1; tiempos 40.66 y 32.60 s.
Paridad exacta de conteos y señales originales, V1 y V2, cobertura
24 y 181 en ambas sesiones, todos los presupuestos.

## Resultados a presupuesto de 100 ms

| Hipótesis | Anterior (coincidencias/discrepancias/planos) | Reciente | Total binario | % |
|---|---|---|---|---:|
| Compresión ruptura | 25/24/1 | 29/25/0 | 54/103 | 52.43 |
| Compresión alineada | 11/7/1 | 18/12/0 | 29/48 | 60.42 |
| Agotamiento | 8/11/0 | 10/10/0 | 18/39 | 46.15 |
| Agotamiento zona | 6/6/0 | 5/8/0 | 11/25 | 44.00 |

Sin etiquetas no verificadas. Una etiqueta de compresión ruptura cambia
entre presupuestos 0/5/20/100 ms; no cambios en alineada ni agotamiento.
Se comprobó correspondencia exacta de subconjuntos (dirección, activo,
minuto, secuencia y etiquetas). Compresión alineada retiene 29/48,
excluye 25/55 (45.45%), mejora descriptiva de 7.99 puntos frente a
ruptura sin alineación. En sesión anterior retuvo 11/18 (61.11%) vs
14/31 excluidos, reciente 18/30 (60%) vs 11/24 excluidos.
Intervalo Wilson descriptivo global 46.31–72.98%; sin independencia.
Estabilidad observada al recibo para alineada: 18/29 (62.07%), no
certifica frescura. No hay validación independiente ni retornos reales.

## Nuevo criterio descriptivo de repetibilidad

auditar_repetibilidad_contextual.py recibe informes derivados explícitos
(no sustituyen replay de manifiestos). Comprueba separación de sesiones,
universo común, duplicados, totales por detector/presupuesto y sellos.
Exige al menos dos sesiones elegibles con 20 resultados binarios cada
una y >=60% binario por sesión; mínimo tres bloques completos de 20
candidatos, cada uno con >=12 coincidencias (planos/no verificados no
cuentan como coincidencia). Reinicia bloques por sesión y excluye
todos los candidatos de minutos simultáneos solo de ese diagnóstico.
Conserva resultados completos y bloques parciales. Son criterios
exploratorios elegidos para esta etapa, no aceptación independiente.

    python auditar_repetibilidad_contextual.py REPORTE_1 REPORTE_2

21 detector/contextos (15 de 24 y seis de 181) contrastados; ninguno
cumple todos los criterios. Compresión alineada llega al porcentaje
en ambas sesiones, pero una contiene solo 18 resultados binarios y
solo existe un bloque completo único: 14/20 (70%) en la reciente,
seguido de parcial 3/6. Anterior: parcial 11/7/1. Se excluyeron cuatro
candidatos simultáneos en reciente. No promover por ese bloque.

Compresión ruptura: cuatro completos (13/20, 9/20 en reciente;
10/20, 9/20 en anterior, este último incluye un plano), dos parciales.
Agotamiento y agotamiento zona: ningún bloque completo después de
excluir simultaneidad y reiniciar sesiones. No se descartan del
registro experimental; no se habilita ninguna estrategia.

## Pruebas

182 pruebas focalizadas offline, 13 nuevas, todas aprobadas.
Simetría, ruptura cerrada, ambigüedad bilateral, agotamiento,
recuperación, veto y datos inválidos, sobredimensión, tres bloques
repetidos, tamaño insuficiente, reinicio de sesión, planos, bloques
fallidos y ausencia de ventanas. Configuración mínima simulada;
no suite completa ni conexión al bróker. Datos históricos consumidos,
no prometer 60% ni rentabilidad; evaluación y operaciones selladas.
