# Impulso previo, profundidad de retroceso y confirmación (21-12-2026)

Desarrollo offline. Se fija una hipótesis independiente de los filtros
de compresión, con comparador impulso-only en las mismas ventanas.
No se optimizan los parámetros al ver el resultado.

Contexto cerrado y contiguo de 24 barras; las primeras 20 forman el
impulso, las siguientes tres el retroceso, la última la confirmación.
IMP_REFERENCIA emite la dirección del desplazamiento neto de cierre
a cierre del impulso, si su módulo >= dos medianas de rango del
impulso y su eficiencia (desplazamiento absoluto / recorrido absoluto)
>= 0.5. Es comparador descriptivo, no estrategia operativa.

IMP_RETROCESO_CONFIRMADO exige que el retroceso tenga al menos dos
movimientos de cierre en sentido opuesto, termine detrás del cierre
final del impulso y no supere su extremo a favor. Profundidad: distancia
desde cierre final de impulso hasta extremo adverso del retroceso,
dividido por desplazamiento neto del impulso, estrictamente entre 0 y 1.
Confirmación: cierre supera extremo favorable de última barra de retroceso,
cuerpo a favor >= mitad del rango, rango <= 2.5 medianas previas y
extremo adverso no invalida el origen del impulso. Dos particiones
exhaustivas de los confirmados: SOMERO (profundidad <= 0.5) y PROFUNDO
(>0.5). El comparador no depende de confirmación. Estas decisiones
son hipótesis de diseño, no niveles calibrados.

## Histórico M1, mismos tres CSV previamente consumidos

11000 barras, 10780 ventanas evaluadas, mismas fuentes y hashes
de CONTRASTE_M1_ARCHIVOS_HISTORICOS_20261220.md.
Paridad exacta de cobertura, familias previas y diagnósticos de
volatilidad frente a EXPERIMENTO_VOLATILIDAD_CONTEXTUAL_20261220.md.
No son retornos de broker; las etiquetas son dirección apertura-cierre.

| Hipótesis | AUDUSD aciertos/binarios | EURUSD | USDINR | Total | % | Planos |
|---|---:|---:|---:|---:|---:|---:|
| Referencia impulso | 164/323 | 121/244 | 110/220 | 395/787 | 50.19 | 13 |
| Retroceso confirmado | 6/7 | 1/6 | 3/8 | 10/21 | 47.62 | 1 |
| Somero | 4/5 | 1/6 | 3/8 | 8/19 | 42.11 | 1 |
| Profundo | 2/2 | 0/0 | 0/0 | 2/2 | 100 | 0 |

El último porcentaje corresponde a solo dos observaciones del mismo
activo; no es evidencia de eficacia. Confirmación retiene 22/800
candidatos de la referencia, incluyendo planos, y su precisión binaria
no supera la referencia. Así, el filtro pierde cobertura sin demostrar
mejora. No relajar umbrales ni seleccionar AUDUSD retrospectivamente.

Reproducción:

    python cribar_compresion_m1.py --csv CSV --sha SHA256 --asset ACTIVO --impulso
    python comparar_familias_intravela_desarrollo.py CAPTURA --development-sha SHA256 --impulso-contextual

200 pruebas focalizadas offline (6 nuevas), todas aprobadas con
configuración mínima simulada. No suite completa ni conexión al broker.

## Replay causal de ambas sesiones anteriores de cuatro horas

Manifiestos f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c
y 3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4.
2092 ventanas de 24 barras. Paridad exacta de todas las señales
previas (todos los presupuestos), cobertura, conteos de detectores
anteriores e informe completo 181 contra VOL. Presupuesto 100 ms:

| Hipótesis | Anterior aciertos/binarios | Reciente | Total | % | Planos |
|---|---:|---:|---:|---:|---:|
| Referencia impulso | 56/93 | 18/47 | 74/140 | 52.86 | 2 |
| Retroceso confirmado | 2/3 | 0/2 | 2/5 | 40.00 | 0 |
| Somero | 2/3 | 0/2 | 2/5 | 40.00 | 0 |
| Profundo | 0/0 | 0/0 | 0/0 | N/A | 0 |

No resultados no verificados. Auditoría de repetibilidad: 29 combinaciones
detector/contexto (23 de 24 barras y 6 de 181), ninguna cumple. Referencia:
cuatro bloques completos de 20, dos con 12 o más coincidencias, dos
fallidos. Confirmados: ningún bloque completo. Ningún retroceso profundo
causal. No seleccionar esa partición por las dos coincidencias históricas.
Ninguna mejora sostenida con este diseño.

El comparador impulso aporta una advertencia: la misma lógica y
los mismos umbrales dan 60.22% en una sesión y 38.30% en otra,
por lo que una cifra aislada puede ocultar deriva.
El siguiente análisis debe priorizar cobertura, contraste de resultados
por régimen y estabilidad temporal antes de añadir más filtros.
No repetir búsqueda indefinida sobre etiquetas ya consumidas.
No se autoriza aprendizaje, órdenes ni modificación del bot operativo.

## Matriz acumulada de las 21 familias comunes (sin mezclar fuentes)

| Detector | Histórico M1 (binarios) | Replay causal 100 ms (binarios) |
|---|---:|---:|
| BASE | 131/250 (52.40%) | 24/44 (54.55%) |
| GEO_BASE_UBICACION | 97/184 (52.72%) | 17/33 (51.52%) |
| GEO_RECHAZO_NIVEL | 170/310 (54.84%) | 25/44 (56.82%) |
| GEO_FALSA_RUPTURA_2 | 290/599 (48.41%) | 60/114 (52.63%) |
| GEO_PULLBACK_TENDENCIA | Sin muestra | Sin muestra |
| GEO_RECHAZO_TESTADO | 56/102 (54.90%) | 3/8 (37.50%) |
| GEO_RECHAZO_APROXIMACION | 130/247 (52.63%) | 22/37 (59.46%) |
| GEO_FALSA_RUPTURA_TESTADA | 93/187 (49.73%) | 12/25 (48.00%) |
| GEO_FALSA_RUPTURA_CONFIRMACION | 106/219 (48.40%) | 19/40 (47.50%) |
| MOV_COMPRESION_RUPTURA | 212/449 (47.22%) | 54/103 (52.43%) |
| MOV_COMPRESION_ALINEADA | 94/206 (45.63%) | 29/48 (60.42%) |
| MOV_AGOTAMIENTO | 86/165 (52.12%) | 18/39 (46.15%) |
| MOV_AGOTAMIENTO_ZONA | 43/90 (47.78%) | 11/25 (44.00%) |
| VOL_COMPRESION_ESPACIO | 15/33 (45.45%) | 2/5 (40.00%) |
| VOL_COMPRESION_EXTREMO | 55/104 (52.88%) | 19/31 (61.29%) |
| VOL_RECHAZO_CONTRACCION | 92/168 (54.76%) | 10/19 (52.63%) |
| VOL_RECHAZO_EXPANSION | 78/142 (54.93%) | 15/25 (60.00%) |
| IMP_REFERENCIA | 395/787 (50.19%) | 74/140 (52.86%) |
| IMP_RETROCESO_CONFIRMADO | 10/21 (47.62%) | 2/5 (40.00%) |
| IMP_RETROCESO_SOMERO | 8/19 (42.11%) | 2/5 (40.00%) |
| IMP_RETROCESO_PROFUNDO | 2/2 (100.00%) | Sin muestra |

Ningún detector alcanza 60% en ambas fuentes. GEO_RECHAZO_NIVEL
queda como referencia de investigación por 170/310 y 25/44; no
como candidato aprobado ni selección independiente. No se suman
porcentajes ni observaciones correlacionadas de distintos detectores.
