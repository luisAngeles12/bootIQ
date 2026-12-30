# Causa raíz de resultados alrededor de 50% — 2026-12-30

Estado: PARITY_GAP_CONFIRMED / NO_PREDICTIVE_EDGE_ESTABLISHED. Investigación con datos consumidos; evaluación independiente sellada, inventario global no certificado, sin órdenes ni aprendizaje oficial. No se modifica bot.py, config, estrategia, memoria ni umbral.

## 1. Alcance real del bot y de los experimentos

Se leyeron originales de la rama bootiq-v3-auditoria:
- bot.py, blob 176fe5776beaa8f8b07fc92b4c979ea0f0362234: filtro de buffers íntegros, ronda única, ranking oficial, autorización única y entrada directa/pendiente.
- mercado.py, blob 24f997d2023b7f48a83d0d343e7f835afdce802f: VELAS_CACHE_CERRADAS=181 y verificación de continuidad.
- estrategia.py, blob 20c706a2f314524d11f8387c7f8872d38d09d73e: leer_contexto_grafico usa 181 velas en paridad backtest/live, EMA9/21, regresión de 80, estructura 30, presión 8, volatilidad 14, zonas y Bollinger 20. Además analiza y evalúa todas las candidatas antes del ranking. No equivale a los modelos de 24 barras, EMA5/13, pivotes simples y predicción directa de dirección de los últimos experimentos.
- motor_candidatos.py, blob 65309726e59524e78c4a0e2890e5082a45c939b4: ordena decisiones del Cerebro, probabilidad histórica, tamaño de muestra y puntaje como desempate. Un puntaje alto no certifica probabilidad real.
- entrada.py, blob 66e7875b5460c7b0becfb14d8178ba385f39ed18: ruta directa o pendiente, confirmación de ruptura/rechazo.
- operaciones.py, blob a3a758ddfe30a1a8c5d4ee6b3e5447956480a528: valida cuenta PRACTICE, capacidad, paridad temporal, hace buy con TIEMPO_EXPIRACION de configuración privada y conserva tiempo de confirmación/envío/respuesta. La comparación reciente de cotizaciones +100 ms no es precio efectivo del broker ni expiración verificada.
- auditoria_candidatas_sombra_practice.py, blob 28b5c88916df8cc75b0832c55e82d3be8e286a9b: declara que sus resultados son apertura/cierre de vela posterior a señal y no fills ni autoridad de aprendizaje.

Conclusión: los experimentos anteriores prueban hipótesis de contexto fresco concretas; no son replay completo del pipeline operativo. Es una brecha real de representatividad, no prueba causal de que explique las pérdidas. Mi enfoque anterior insistió en variantes de contexto 24 sin cerrar esta brecha. La configuración histórica real y el historial_bot.csv no están accesibles en esta copia (ruta del historial en GitHub devolvió 404). No se presume que el bot operativo tuvo exactamente 50% en todas las sesiones ni se diagnostican sus fills a partir de proxies.

## 2. Cuantificación con datos existentes

Código 4afae8f, pruebas a9c0382. Se verificaron pares de caché de tres capturas consumidas y digests de segmentos y manifiestos; reconstrucción de velas de un minuto. 181 indica continuidad geométrica, no certifica disponibilidad por recepción de las 181 velas.

| Fuente | 24 cerradas + objetivo | 181 cerradas + objetivo |
|---|---:|---:|
| Intravela f15 | 1046 | 232 |
| Intravela cc024 | 1046 | 245 |
| Intravela b5b7 | 1075 | 290 |
| Total intravela | 3167 | 767 (24.22%) |
| M1 cinco activos | 10784 | 9371 (86.90%) |
| M1 todos los activos | 251232 | 210875 (83.94%) |

757/3167 cumplen geometría 181 y recepción estricta de las 24 velas (no de las 181). 77 fuentes M1 conocidas, excluidas 13404 filas solapadas. Hay datos históricos suficientes para el siguiente diagnóstico con mayor profundidad sin pedir otra captura.

En las mismas 3091 ventanas con recepción estricta de 24, se comparó dirección de OHLC M1 con el proxy existente +100 ms, no con órdenes:
- 3030 pares no planos/no faltantes; 41 direcciones opuestas (1.35%).
- 96/3091 (3.11%) etiquetas diferentes incluidas transiciones a/desde empate.
- En la intersección geométrica larga, 10/742 (1.35%) pares direccionales opuestos.
La diferencia completa en etiquetas observadas es pequeña en esa población; no explica por sí sola una brecha de 10 puntos porcentuales de acierto global. No generalizar a candidatos seleccionados ni a retrasos de órdenes por confirmación reales, que no se midieron.

## 3. Por qué el resultado experimental no ha pasado del azar

La dirección marginal observada era casi equilibrada (1534 alzas, 1519 bajas, 38 empates en 3091 ventanas previas). El modelo de 26 variables entrenó 167043 ejemplos y obtuvo 55.80% dentro de ajuste para cinco activos, 49.32% histórico posterior y 48.88% intravela. Memoria de contextos exactos: 102 combinaciones, 33 con soporte >=50, ninguna alcanzó puntuación estimada 60%. Falsa ruptura: 36/53 intravela, pero 127/278 M1 cinco activos, cobertura 1.67%. La evidencia favorece ausencia de ventaja reproducible de las hipótesis probadas y sobreajuste/inestabilidad de sus resultados de desarrollo; no demuestra que todos los enfoques sean imposibles ni que exista una ventaja oculta que se pueda garantizar. Se debe evitar continuar ensayando variantes sin paridad ni evaluación independiente.

## 4. Corrección del proceso de investigación

1. Inventariar los módulos originales del backtest completo y de live, sus parámetros y contratos, sin conectar al broker. Reproducir el pipeline de 181 velas, candidato, Cerebro, ranking y confirmación usando un adaptador offline de sólo lectura. No inventar valores de config privada ni usar memoria moderna sobre fechas anteriores. Registrar qué componentes son realmente reproducibles y cuáles faltan.
2. Construir una tabla de embudo por candidato y etapa: contexto, candidato bruto, autorización, ranking, confirmación, precio/horizonte de entrada y etiqueta. Atribuir diferencia de rendimiento por etapas sobre el mismo universo, controlando colisiones, purga de 181 minutos y separación cronológica. No confundir un filtro eficaz con un aumento casual de acierto por poca cobertura.
3. Solo después contrastar una modificación enfocada en el componente con pérdida demostrada; si la señal original no supera un control, estudiar su limitación antes de añadir filtros. Mantener intacto el protocolo final y no activar órdenes.
4. Verificación definitiva de rendimiento exige liquidaciones y ejecución verificables además de datos independientes; no se promete 60%. No se requiere nueva captura ahora.

234 pruebas focalizadas locales aprobadas (4 nuevas); un módulo existente que requiere config privada permanece excluido. No se ejecutó el replay operativo completo, CI integral local ni conexión al broker.

SHA-256:
28a2b410b7057d48a8cfd5475ea25019f3b28e485711ff776149d5db05c064ff  resultado_paridad_profundidad_objetivo_v1.json
