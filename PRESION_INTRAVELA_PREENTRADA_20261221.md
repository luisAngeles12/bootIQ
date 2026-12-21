# Movimiento intravela antes de la señal (21-12-2026)

Desarrollo offline, mismas dos capturas de cuatro horas de
CONFLUENCIA_CONTEXTUAL_20261221.md, manifiestos respectivos
f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c
y 3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4.
No captura nueva. Se usa la unión no conflictiva de 20 detectores,
excluyendo el comparador IMP_REFERENCIA: 279 ventanas únicas,
142 anterior y 137 reciente. Las etiquetas de 100 ms se rederivan
de la captura verificada y se exige paridad de identidad y etiqueta
con informe de replay. No son resultados de órdenes.

## Método

Se contrasta la dirección de la señal con movimiento neto y balance
de cambios de cotización (número de incrementos menos decrementos)
de los últimos 5, 15 y 30 segundos antes del minuto objetivo.
Se usan N+1 cierres observados para N cambios, terminando en el
segundo anterior al minuto. Por segundo, se exige observación de
límite, sin conflicto y con consistencia de observaciones intrasegundo.
Se toman solo filas del mismo activo, secuencia anterior a primera
observación de entrada y normalización estrictamente anterior al
recibo de dicha observación. Nada de la vela objetivo interviene
en los rasgos previos. Se diagnostica por separado diferencia entre
primera cotización de objetivo (disponible al normalizar) y cierre
observado anterior. No es precio real de ejecución ni apertura oficial.
Movimiento y balance se clasifican por signo: a favor, contrario,
plano, no disponible. No se imputan segundos faltantes. Eficiencia
firmada = cambio neto dirigido / suma de cambios absolutos (0 si
recorrido nulo). No se calibra umbral. Balance de cotizaciones NO
representa órdenes, volumen, presión compradora o vendedora real.

## Resultados conjuntos (aciertos/binarios)

271/279 ventanas con cierre previo y las tres ventanas de rasgos
disponibles; ocho no disponibles en la sesión anterior (5/8 aciertos).
Se preservan todas. Unión completa: 145/276 (52.54%), 3 planos.

| Rasgo | A favor | Contrario | Plano | No disponible |
|---|---:|---:|---:|---:|
| Movimiento 5 s | 91/173 (52.60%) | 41/79 (51.90%) | 8/16 | 5/8 |
| Balance 5 s | 79/144 (54.86%) | 41/85 (48.24%) | 20/39 | 5/8 |
| Movimiento 15 s | 103/200 (51.50%) | 32/60 (53.33%) | 5/8 | 5/8 |
| Balance 15 s | 84/167 (50.30%) | 37/69 (53.62%) | 19/32 | 5/8 |
| Movimiento 30 s | 119/233 (51.07%) | 18/30 (60.00%) | 3/5 | 5/8 |
| Balance 30 s | 102/194 (52.58%) | 32/57 (56.14%) | 6/17 | 5/8 |
| Diferencia primera cotización | 57/113 (50.44%) | 75/144 (52.08%) | 8/11 | 5/8 |

Movimiento contrario de 30 s: 10/15 anterior (66.67%) y 8/15 reciente
(53.33%, un plano adicional), sin bloques completos de 20 por sesión.
No alcanza repetibilidad. Mediana de eficiencia dirigida 30 s:
0.165 en coincidencias frente a 0.202 en discrepancias; no separa
limpiamente aciertos de fallos.

### Diagnóstico adicional por mecanismo

| Mecanismo / movimiento 30 s | A favor | Contrario | Anterior contrario | Reciente contrario |
|---|---:|---:|---:|---:|
| Reversión | 71/141 (50.35%) | 17/22 (77.27%) | 10/11 (90.91%) | 7/11 (63.64%) |
| Compresión | 49/90 (54.44%) | 1/8 (12.50%) | 0/4 | 1/4 |
| Retroceso | 2/5 | 0/0 | 0/0 | 0/0 |

Los mecanismos pueden solaparse; no sumar sus totales. En reversión
el movimiento contrario tiene resultados descriptivos más altos
en ambas sesiones, pero solo 11 binarios en cada una (un plano
adicional reciente). Se observó tras examinar el desglose de estas
fuentes consumidas: hipótesis para congelar y contrastar prospectivamente,
NO filtro aprobado. En compresión ocurre el comportamiento contrario,
también con muestra demasiado pequeña. En histórico M1 no se puede
verificar ninguna de estas características de segundos, por lo que
no cabe afirmar generalización. No reoptimizar sobre las mismas etiquetas.

## Reproducción

    python auditar_presion_intravela.py CAPTURA --sha MANIFEST_SHA --replay REPORTE_IMP

221 pruebas focalizadas offline (8 nuevas) aprobadas con configuración
mínima simulada. No suite completa ni conexión al broker.
Operaciones y aprendizaje sellados. No se modifica el bot operativo.

Repetición de ambas auditorías tras optimizar índice de secuencias
y añadir desglose por mecanismo: paridad exacta de señales, rasgos
y resultados, 142 y 137 ventanas respectivamente.
