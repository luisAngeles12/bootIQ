# Experimento de geometría contextual V1 — desarrollo

Cuatro hipótesis nuevas, no operativas, definidas antes de ejecutar este
contraste. Se usa el mismo universo causal de 24 barras M1 cerradas,
mismos precios observados, presupuestos 0/5/20/100 ms y veto existente.
No se altera el bot, Quality, memoria, selección, ni estrategia base.
Los umbrales son decisiones de diseño exploratorio, no calibrados con
resultados de esta ejecución. Las dos capturas ya fueron consumidas
para otros análisis; no son evaluación independiente.

- GEO_BASE_UBICACION: BASE existente, con recuperación direccional
  y cierre en mitad favorable, distancia al soporte/resistencia previo
  de hasta una mediana del rango de las 20 barras anteriores y espacio
  hasta el nivel opuesto de al menos una mediana.
- GEO_RECHAZO_NIVEL: barrido unilateral del extremo previo de 20 barras,
  mecha de rechazo al menos igual al cuerpo, cierre dentro de la banda
  cerca del nivel y con espacio hacia el opuesto. RANGO o MIXTO.
- GEO_FALSA_RUPTURA_2: barrido unilateral en la penúltima barra,
  recuperación direccional posterior, misma condición de ubicación y
  espacio. RANGO o MIXTO. Permite que la penetración cierre dentro o
  fuera del nivel, a diferencia de BASE.
- GEO_PULLBACK_TENDENCIA: tendencia definida antes de retroceso y
  confirmación, toque del SMA20 previo, estructura no invalidada,
  confirmación direccional cercana a la media y espacio de al menos
  media mediana de rango. Sin señal en estas capturas.

No se aplican filtros elegidos por resultados, ni se agregan estrategias
como si fueran observaciones independientes.

## Reproducción

CLI de comparación individual, explícitamente opcional:

    python comparar_familias_intravela_desarrollo.py SESSION --development-sha SHA --geometria-contextual

Se verificaron los manifiestos de ambas capturas largas:
pilot_f15d0cc15b414e229917e3169e9c69d6
(f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c);
pilot_cc024bbb62914649bc163477aea1eb34
(3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4).
2092 ventanas evaluadas de 24 barras; 1046 en cada sesión.
La captura corta no tiene contexto suficiente y no se usó para este
experimento. Los recálculos tomaron 37.65 y 31.13 segundos. Se verificó
paridad exacta de señales originales, cobertura y conteos originales
por detector/presupuesto en ambas ventanas 24 y 181, ambas sesiones.

## Resultados direccionales (100 ms)

| Detector | Sesión anterior: coincidencias/discrepancias/planos | Sesión reciente | Total binario | % |
|---|---|---|---|---:|
| BASE | 8/8/1 | 16/12/0 | 24/44 | 54.55 |
| GEO_BASE_UBICACION | 6/7/0 | 11/9/0 | 17/33 | 51.52 |
| GEO_RECHAZO_NIVEL | 12/10/0 | 13/9/1 | 25/44 | 56.82 |
| GEO_FALSA_RUPTURA_2 | 33/32/0 | 27/22/0 | 60/114 | 52.63 |
| GEO_PULLBACK_TENDENCIA | 0/0/0 | 0/0/0 | 0/0 | N/A |

Sin etiquetas no verificadas; ningún cambio de etiqueta por presupuesto.
Planos conservados, excluidos solo del cociente binario. El rechazo de
nivel aumenta la coincidencia descriptiva 2.27 puntos frente a BASE,
con diferente conjunto de candidatos (no efecto causal de un filtro).
La ubicación más estricta de BASE no mejora el resultado. La falsa
ruptura aumenta cobertura (114 vs 45 candidatos) pero no eficacia.
No se modifica la hipótesis de pullback por su ausencia de señales.

## Bloques de 20 sin seleccionar ganador de minutos simultáneos

Mismo diagnóstico anterior: eliminar todos los candidatos simultáneos
dentro de cada detector, no del resultado completo; ordenar por minuto.
Conservar planos y bloques parciales. No es diseño operativo ni prueba
de independencia.

| Detector | Bloques completos (coincidencias/discrepancias/planos) | Parcial |
|---|---|---|
| BASE | 11/8/1 (57.89% binario) | 10/9/0 |
| GEO_BASE_UBICACION | 11/9/0 (55%) | 4/7/0 |
| GEO_RECHAZO_NIVEL | 12/8/0 (60%) | 9/9/1 |
| GEO_FALSA_RUPTURA_2 | 10/10/0 (50%); 11/9/0 (55%); 13/7/0 (65%); 9/11/0 (45%) | 5/2/0 |
| GEO_PULLBACK_TENDENCIA | ninguno | ninguno |

Candidatos de minutos simultáneos excluidos del diagnóstico: 6 BASE,
2 BASE ubicación, 6 rechazo, 27 falsa ruptura. Dos de seis bloques
completos de las variantes alcanzaron >=60%; no repetición sostenida.

Desglose exploratorio del rechazo de nivel: MIXTO 15/21 binarios
(71.43%, un plano adicional), RANGO 10/23 (43.48%); PUT 17/26
(65.38%, un plano adicional), CALL 8/18 (44.44%). La falsa ruptura en
MIXTO 32/54 (59.26%), RANGO 28/60 (46.67%). El rechazo de nivel
durante estabilidad diagnóstica al recibo 13/21 binarios (61.90%).
Estas diferencias son post hoc, no criterios nuevos de selección;
no hay confirmación independiente. No usar estos subgrupos para
promover variantes. El estado temporal no certifica frescura.

## Pruebas

160 pruebas focalizadas offline aprobadas, siete nuevas: simetría,
barrido doble ambiguo, recuperación completa, ubicación/espacio,
hueco/veto/historia insuficiente, OHLC inválido y retroceso simétrico.
Configuración mínima simulada, no suite completa ni conexión.
evaluation_sealed=true, authorizes_trades=false, authorizes_learning=false.
No se demuestra rentabilidad o un 60% sostenido. Mantener experimentos
separados de producción.
