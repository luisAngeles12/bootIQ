# Rechazo en tercios de rango — contraste de desarrollo, 2026-12-29

**Resultado: NO PROMOVER.** Hipótesis nueva de desarrollo, no validación
independiente. No se cambia la falsa ruptura MIXTO congelada, bot.py,
el selector, los umbrales operativos o la memoria. Sin órdenes, aprendizaje
ni conexión al broker.

## Definición anterior a los resultados

REJECTION_OUTER_THIRD_V1, publicada antes de ejecutar replay en
cbc245ad8138b8bb83fe8c6a548f15ee9a413901; SHA256 de
auditar_rechazo_tercios_v1.py:
de0476ee33cdfd7c7d4c6c1858c269ee88703952a4fb9d7181cedb6769029690.

En cada ventana de 24 M1 cerradas y contiguas, fijar extremos y mediana de
rango en las primeras 23. Exigir ancho >=3 rangos típicos. La última vela
toca solo uno de los tercios externos, cierra dentro del rango y en dirección
contraria al extremo (con cierre en su mitad correspondiente) y dispone de
al menos un rango típico hasta el nivel contrario. Solo RANGO/MIXTO.
Abstenerse ante doble toque. No se consultan valores de la vela objetivo
para decidir la dirección. Veto de colisiones por minuto antes de filtrar
recepción; contexto idéntico disponible antes de recibir la entrada.
Etiqueta de desarrollo direccional con primera observación válida posterior
a normalización +100 ms y cierre observado; no es resultado de liquidación.

## Reproducción con capturas completas consumidas

Se verificaron manifiestos, segmentos y hashes de las dos capturas completas
disponibles en biblioteca (467023 registros); se excluyó toda captura
incompleta. La tercera sesión consumida de diciembre no se incluyó por
falta de sus datos originales en este ejecutor. El comparador MIXTO coincide
exactamente con los resultados anteriores para S1 y S3, sin seleccionar
la mejor sesión. Denominador: todas las ventanas contiguas de 24+1.

| Fuente | Ventanas | Nueva: coincidencias/candidatos | Cobertura | PnL hipotético 0.75 | Bloques >=12/20 | MIXTO referencia |
|---|---:|---:|---:|---:|---:|---:|
| S1 f15d0cc | 1046 | 44/83 (53.01%) | 7.93% | -6.00 | 1/4 | 16/26 (61.54%) |
| S3 b5b7ea3 | 1075 | 28/66 (42.42%) | 6.14% | -17.00 | 0/3 | 11/15 (73.33%) |
| Total | 2121 | 72/149 (48.32%) | 7.02% | -23.00 | 1/7 | 27/41 (65.85%) |

Referencia en las dos mismas sesiones: cobertura 41/2121 (1.93%);
PnL hipotético +6.25, sin inferencia de rentabilidad. El patrón nuevo
aumenta candidatos de 41 a 149, pero 1/7 bloques completos alcanza 12/20
y ambas sesiones quedan por debajo de 60%. Un empate y ningún candidato no
verificado en las 149 señales. Las 139 señales no compartidas por
activo/minuto/dirección con la referencia suman 67 coincidencias (48.20%).
No seleccionar subgrupos: RANGO 52/103; MIXTO 20/46. Antes del veto,
la nueva regla detecta 335 y 358 candidatos; se eliminan 252 y 287 por
colisión, respectivamente. No se elige un activo por resultados.

## Contraste histórico M1

Cuatro ZIP originales previamente consumidos, hashes de los 77 CSV
coincidentes con el inventario histórico. Se excluyeron 13404 filas por
intervalos de solapamiento del mismo activo en ambos orígenes. No se
mezclaron historiales ni se aceptaron huecos. Etiqueta OHLC apertura/cierre
de la vela objetivo; no reproduce el precio causal de entrada de intravela.
Bloques cronológicos descriptivos pueden cruzar archivos y días; no
equivalen a bloques de operaciones reales.

| Universo | Ventanas contiguas (todos regímenes) | Nueva: coincidencias/candidatos | Cobertura | PnL hipotético 0.75 | Bloques >=12/20 | MIXTO referencia |
|---|---:|---:|---:|---:|---:|---:|
| Todos | 251232 | 680/1394 (48.78%) | 0.55% | -204.00 | 13/69 | 1124/2220 (50.63%) |
| Cinco activos | 10784 | 1683/3542 (47.52%) | 32.84% | -596.75 | 36/177 | 127/278 (45.68%) |

En el universo amplio el veto de todos los minutos simultáneos elimina más
candidatos que en cinco activos; no comparar esa cobertura como si fuera
el mismo universo. Para los cinco activos, por archivo: 758/1601,
476/971, 449/970 y 0/0; tres archivos con señales, todos por debajo de 60%.
La referencia histórica coincide exactamente con el contraste previo de
falsa ruptura MIXTO. No hay evidencia de que esta nueva hipótesis tenga ventaja.

## Verificación y decisión

89/89 pruebas locales focalizadas acumuladas; 15 nuevas para regla de velas cerradas, separación
de entrada, veto, validación de OHLC, rechazo de huecos y solapamientos,
y rechazo de archivos no declarados o modificados. No son 89 operaciones.
Los informes completos locales tienen SHA256:
- resultado_rechazo_tercios.json:
  21d0c8b367929577e809766cc70801645ca116a46504446e1be931e4fabf9c0a
- resultado_rechazo_tercios_m1.json:
  10a3598a5e929bf1a59cf44e1c91c48776ae871a638bce0f5e82aafda2ca69cc

Próxima dirección: separar causalmente rechazo de nivel de continuación
tras una aproximación sostenida y contrastar su estabilidad por contexto y
sesión; buscar otra hipótesis de desarrollo, sin ajustar el tercio o escoger
el mejor régimen en estos resultados. Sigue sin certificarse el inventario
global y la evaluación independiente continúa sellada.
