# Refinamientos de geometría contextual V2 — desarrollo

Cuatro hipótesis de estructura, fijadas antes de ejecutar este contraste.
No son selección basada en resultados, ni cambios productivos. Todas
son subconjuntos de V1 (mismo activo, minuto, secuencia, dirección,
etiquetas por presupuesto); conservan el contexto causal de 24 M1,
niveles previos, veto, referencias y resultado original.

- GEO_RECHAZO_TESTADO: rechazo V1 con al menos dos toques previos
  dentro de 1/4 de rango mediano respecto al extremo, separados por
  al menos tres barras.
- GEO_RECHAZO_APROXIMACION: rechazo V1 con dos de tres variaciones de
  cierres anteriores al barrido dirigidas hacia el nivel, y recorrido
  neto en esa dirección >= 1/2 rango mediano.
- GEO_FALSA_RUPTURA_TESTADA: falsa ruptura V1 con la condición de
  toques separados aplicada antes de la penetración.
- GEO_FALSA_RUPTURA_CONFIRMACION: falsa ruptura V1 cuya mecha de
  penetración domina o iguala cuerpo y confirmación supera el punto
  medio del barrido sin barrer el nivel opuesto.

CLI opcional de replay:
    python comparar_familias_intravela_desarrollo.py SESSION --development-sha SHA --geometria-contextual-v2

Auditor de subconjuntos de informes explícitos:
    python auditar_refinamientos_geometria_v2.py REPORTE_1 REPORTE_2

El auditor verifica correspondencia exacta de etiquetas y pertenencia,
rechaza duplicados, solapamientos, discrepancias de conteo y sellos
inseguros; incluye todos los excluidos. Los informes derivados no
sustituyen verificación del origen. No autoriza operaciones.

## Ejecución

Los dos manifiestos completos previamente consumidos fueron verificados
y reproducidos: f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c
(pilot_f15d0cc15b414e229917e3169e9c69d6) y
3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4
(pilot_cc024bbb62914649bc163477aea1eb34).
2092 ventanas elegibles (1046 cada sesión); tiempo 37.18 y 31.84 s.
Regresión exacta de cobertura, conteos y señales originales y V1
en las dos sesiones, contextos 24 y 181, todos los presupuestos.

## Comparación emparejada, presupuesto 100 ms

| Refinamiento | Anterior (coincidencias/discrepancias/planos) | Reciente | Retenidos binarios | Excluidos binarios | % retenido |
|---|---|---|---|---|---:|
| Rechazo testado | 1/2/0 | 2/3/1 | 3/8 | 22/36 | 37.50 |
| Rechazo aproximación | 10/9/0 | 12/6/1 | 22/37 | 3/7 | 59.46 |
| Falsa ruptura testada | 7/4/0 | 5/9/0 | 12/25 | 48/89 | 48.00 |
| Falsa ruptura confirmación | 11/14/0 | 8/7/0 | 19/40 | 41/74 | 47.50 |

Rechazo V1: 25/44 (56.82%, un plano); falsa ruptura V1:
60/114 (52.63%). Ninguna etiqueta no verificada. Planos conservados
en el auditor. En aproximación se excluyeron 4 discrepancias y
3 coincidencias: mejora descriptiva de 2.64 puntos porcentuales,
pero 22/37 no alcanza 60%. Intervalo de Wilson descriptivo
43.49–73.65%, sin independencia demostrada. La mejora por sesión
no se repite: 52.63% en la anterior frente a 54.55% de su V1,
66.67% en la reciente frente a 59.09% de su V1.
Los otros tres filtros reducen el porcentaje global, no se promueven.

## Bloques de 20 candidatos

Mismo diagnóstico de minutos únicos: excluir todos los candidatos de
minutos múltiples dentro de cada detector para evitar elegir por
resultado, conservar los bloques parciales y los planos.

| Refinamiento | Bloques completos (coincidencias/discrepancias/planos) | Parcial |
|---|---|---|
| Rechazo testado | ninguno | 3/5/1 |
| Rechazo aproximación | 11/8/1 (57.89% binario) | 9/5/0 |
| Falsa ruptura testada | 11/9/0 (55%) | 1/4/0 |
| Falsa ruptura confirmación | 8/12/0 (40%); 11/9/0 (55%) | ninguno |

Ningún bloque completo nuevo alcanza 60%. El resultado reciente de
aproximación no justifica selección retrospectiva; mantener todas las
variantes registradas y no confundir resultado direccional con retorno.
No hay candidato validado de forma independiente.

## Pruebas

169 pruebas focalizadas offline aprobadas (nueve nuevas: toques
distintos/separados, aproximación y simetría, falso momentum, mecha y
confirmación, no crear señal sin V1, simetría de rechazo, partición,
dirección/secuencia y alteración/duplicidad de etiquetas). Auditor
ejecutado sobre ambos informes reales; comparaciones de subconjunto
exactas. Configuración privada mínima simulada; no suite completa,
ni conexión de bróker, ni nuevas operaciones. Sellos conservados.
