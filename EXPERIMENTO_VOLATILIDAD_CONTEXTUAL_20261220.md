# Contraste de espacio y volatilidad (desarrollo, 20-12-2026)

Cuatro hipótesis fijadas antes de ejecutar esta comparación; sin optimizar
umbrales tras observar etiquetas. No se modifica el bot operativo.
Padres: compresión alineada y rechazo de nivel. Todos los niveles y
rangos se calculan con las 20 barras previas al patrón (compresión) o
a la barra de rechazo. Escala: mediana del rango alto-bajo de esas 20.

- VOL_COMPRESION_ESPACIO: distancia desde cierre de disparo hasta extremo
  a favor >= una escala.
- VOL_COMPRESION_EXTREMO: cierre supera estrictamente ese extremo.
  La zona intermedia (0 <= espacio < 1) queda excluida de ambos contrastes.
- VOL_RECHAZO_CONTRACCION: mediana de rango de las últimas cinco barras
  de referencia <= mediana de las primeras quince.
- VOL_RECHAZO_EXPANSION: misma comparación estrictamente mayor.
  Si la escala o mediana anterior es cero, no se refinan candidatos.
  
Diagnósticos adicionales: espacio, volatilidad relativa, desplazamiento
neto previo en dirección de señal y tamaño de la barra disparadora,
todos relativos a escala (excepto ratio de volatilidad, que usa mediana
anterior). No usan OHLC de la vela objetivo. El precio de cierre de
disparo no es precio de ejecución.

## Histórico M1 (archivos ya utilizados en desarrollo)

Mismos 11.000 registros, SHA y fuentes consignados en
CONTRASTE_M1_ARCHIVOS_HISTORICOS_20261220.md. 10.780 ventanas evaluadas;
paridad exacta con anterior informe de las 13 familias en los tres CSV.
Etiquetas de apertura a cierre de vela, no resultado de broker.

| Hipótesis | AUDUSD aciertos/binarios | EURUSD | USDINR | Total binario | % | Planos |
|---|---:|---:|---:|---:|---:|---:|
| Compresión espacio | 12/19 | 1/4 | 2/10 | 15/33 | 45.45 | 1 |
| Compresión extremo | 23/49 | 20/32 | 12/23 | 55/104 | 52.88 | 4 |
| Rechazo contracción | 38/68 | 34/54 | 20/46 | 92/168 | 54.76 | 2 |
| Rechazo expansión | 34/60 | 23/42 | 21/40 | 78/142 | 54.93 | 2 |
| Padre compresión alineada | | | | 94/206 | 45.63 | 6 |
| Padre rechazo nivel | | | | 170/310 | 54.84 | 4 |

En compresión, los aciertos presentan descriptivamente una mediana de
espacio de -0.155 frente a +0.085 para discrepancias; desplazamiento
previo a favor 2.313 frente a 1.909. No son separadores validados.
En rechazo, mediana de volatilidad relativa 1.0 para ambos grupos,
espacio 4.194 frente a 4.330. Contracción y expansión prácticamente
iguales en el conjunto; no respaldan un filtro global por volatilidad.
Ninguna hipótesis supera 60% en el conjunto histórico. No seleccionar
EURUSD aislado ni AUDUSD aislado por su mejor resultado retrospectivo.

Reproducción (archivos explícitos verificados):

    python cribar_compresion_m1.py --csv CSV --sha SHA256 --asset ACTIVO --volatilidad
    python comparar_familias_intravela_desarrollo.py CAPTURA --development-sha SHA256 --volatilidad-contextual

194 pruebas focalizadas offline, cinco nuevas; todas aprobadas.
Configuración mínima simulada, no suite total ni conexión al broker.

## Replay causal en las dos sesiones previas de 4 h

Manifiestos f6e5d582e2b52f2d50f85abbd171a5bce955c55806412279bc075be6f829f52c
(anterior) y 3f737020f763fb95cdb93b5a8bf128450204ab03c9e844353c705ed715fd94a4
(reciente). 2092 ventanas elegibles de 24 M1; paridad exacta de
señales anteriores (todos los presupuestos), conteos por detector,
cobertura 24 e informe 181 completo con el experimento movimiento.

| Hipótesis | Anterior acierto/binario | Reciente | Total | % | Planos |
|---|---:|---:|---:|---:|---:|
| Compresión espacio | 0/2 | 2/3 | 2/5 | 40.00 | 0 |
| Compresión extremo | 8/12 | 11/19 | 19/31 | 61.29 | 1 |
| Rechazo contracción | 6/10 | 4/9 | 10/19 | 52.63 | 1 |
| Rechazo expansión | 6/12 | 9/13 | 15/25 | 60.00 | 0 |

Presupuesto 100 ms. Ningún resultado no verificado. Compresión extremo
no sostiene 60% en cada sesión (reciente 57.89%) y tiene menor cobertura
que su padre; histórico 52.88%. Rechazo expansión tampoco repite
(50% anterior, 69.23% reciente; histórico 54.93%). Auditoría de
repetibilidad: 25 detector/contextos; ninguno cumple los criterios.
Las cuatro variantes nuevas tienen cero bloques completos de 20
candidatos tras excluir simultaneidad y reiniciar por sesión.
No promover una regla en función del agregado. No cambiar umbrales
para ajustar estas mismas capturas. Todas las operaciones y el
aprendizaje siguen bloqueados; no se ha validado rentabilidad ni
resultados de broker. Estos datos no son evaluación independiente.
