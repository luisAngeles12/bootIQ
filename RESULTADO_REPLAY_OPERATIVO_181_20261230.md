# Replay del bot operativo con 181 velas y búsqueda de ventaja — 2026-12-30

Estado: OPERATIVE_REPLAY_BUILT / NO_PREDICTIVE_EDGE_FOUND. Sin conexión al broker, sin órdenes. No se modificó ningún archivo operativo, umbral ni memoria.

## Conclusión

El objetivo del 60% no es alcanzable con el enfoque actual (velas M1, señales técnicas, expiración corta). El problema no está en el Cerebro, el ranking, la confirmación ni la entrada: **las señales de origen aciertan 50%, y ninguna etapa posterior puede extraer una ventaja que no existe en ellas**. No hay ninguna estrategia que se pueda aprobar.

- Con pago del 85% hace falta 54.05% solo para no perder.
- Órdenes PRACTICE reales recuperadas: 51.57% (477/925), neto −872.10. IC95 48.35–54.78%: el 60% queda descartado (p = 1.3e-7).

## 1. Problema y causa de la brecha anterior

El informe `DIAGNOSTICO_CAUSA_RAIZ_BOOTIQ_20261230.md` señaló que los experimentos no reproducían el bot y que el historial de operaciones no era accesible. Los CSV fueron borrados de la rama, pero siguen en el historial de git. Se recuperaron:

- 896,007 velas M1 únicas, 180 activos, del 19-jun al 2-oct-2026 (163 minutos con cierres contradictorios, excluidos).
- 929 órdenes PRACTICE cerradas, del 4-jun al 18-sep-2026 (4 empates).

## 2. Replay construido

`replay_operativo_offline_v1.py` ejecuta el código original sin modificarlo: selección TOP20 causal, `analizar_activo` con 181 velas, Cerebro Único, ranking V3, protocolos y capacidad. Sustituye en memoria `conexion` y `credenciales_local`; cualquier llamada al broker falla.

Partición fijada antes de ver resultados: TRAIN 19-jun a 3-jul; TEST 15-jul a 2-oct. Hay 11 días sin datos entre ambos. Estos datos ya fueron consumidos por trabajos anteriores del proyecto, por lo que TEST es posterior a TRAIN pero no es evidencia independiente certificada.

## 3. Embudo sobre las mismas señales

Etiqueta: cierre siguiente contra cierre de la señal; no es liquidación del broker.

| Etapa | n | Acierto | IC95 |
|---|---:|---:|---:|
| Candidatas brutas, TRAIN, cada minuto | 17,293 | 50.22% | 49.47–50.96 |
| Ganadora del ranking, TRAIN | 12,448 | 49.76% | 48.88–50.64 |
| Candidatas brutas, TEST, cada minuto | 21,835 | 50.65% | 49.98–51.31 |
| Ganadora del ranking, TEST | 15,592 | 50.47% | 49.68–51.25 |
| Memoria causal de TRAIN, probabilidad ≥52.5, TEST | 685 | 49.93% | 46.2–53.7 |
| Memoria oficial F4_CC2, probabilidad ≥50, 28-ago en adelante | 2,429 | 49.73% | 47.75–51.72 |
| Memoria oficial F4_CC2, probabilidad ≥55 | 635 | 47.87% | 44.01–51.76 |
| Todas las señales por protocolo (cada 5 min), entrada confirmada | 1,330 | 51.05% | 48.37–53.73 |

- **Estrategias**: ninguna de las 10 familias con señales se sostiene. `liquidity sweep alcista` dio 53.65% en TRAIN y 49.95% en TEST.
- **Memoria y calibración**: una probabilidad estimada mayor no produjo más aciertos. En una primera muestra (cada 5 minutos) la banda ≥50 parecía dar ~54% (n≈626). Se fijó como hipótesis y se midió en minutos no usados: 49.73%.
- **Cerebro**: bloquea el 99.9%. Con memoria causal autorizó 27 señales en TEST: 17 aciertos, 62.96%, IC95 44.23–78.47. **No es una estrategia validada**: la muestra es mínima, su único bloque completo de 20 no llegó a 12, y no concuerda con las muestras mayores:
  - Órdenes reales que autorizó el Cerebro: 50.14% (n=351).
  - Todas proceden de reacción en zona con `ZONA_RECHAZO_CONFIRMADO`. Ese contexto completo dio 52.17% en TRAIN (n=368) y 51.38% en TEST (n=617).
  - Validación cruzada (memoria construida con TEST, evaluada en TRAIN): 46.67% (n=15). Unidas, 57.14% (n=42), IC95 42.21–70.88.
- **Zonas**: CALL bajo resistencia sin ruptura, 49.58% TRAIN y 50.24% TEST (señales finales); PUT sobre soporte sin ruptura, 48.23% y 51.28%. Son entradas incoherentes con la teoría, pero prohibirlas no mejora el resultado.

### Error de medición que aparenta un 77%

Las señales que el protocolo confirma aciertan **77.62%** si se miden desde la vela de la señal y **51.05%** desde la entrada confirmada. La primera cifra mira el futuro: el protocolo confirma porque la vela siguiente ya fue a favor. `resumen_por_campo` y otros reportes de `backtest_bot_real.py` usan por defecto `resultado_hipotetico`; con operaciones de protocolo no debe interpretarse como acierto.

## 4. Techo predictivo de los datos

| Prueba | Resultado fuera de TRAIN |
|---|---|
| Modelo de árboles, contexto hasta 180 velas, expiración 1, 2, 3, 5 y 15 min | 49.89–50.07% (140 mil y 238 mil ventanas por expiración en dos tramos); el 1% más confiado, 47.2–52.2% |
| Adelanto entre 593 pares de activos | desviación de z = 0.999 (azar puro = 1); correlación TRAIN/TEST 0.04 |
| Continuación por activo, 60 activos | dispersión 0.82–0.89 pp; 0.78 esperada por azar |
| 13 patrones clásicos (martillo, envolvente, ruptura, falsa ruptura, pullback, Bollinger), 1 y 5 min | 49.7–51.4% |
| 3,039 subgrupos de contexto, muestra cada 5 min | 89 elegidos: 57.85% TRAIN, 47.56% TEST; ninguno ≥60% con n≥50 |
| 3,926 subgrupos, muestra cada minuto, soporte ≥400 | ninguno llega a 56% ya en TRAIN |

El mejor patrón, martillo en soporte tras caída (y su espejo), dio 53.05% TRAIN (n=2,068) y 51.36% TEST (n=2,356): por debajo del equilibrio.

**Control positivo**: insertando una ventaja artificial en el 3.7% de las ventanas, el mismo método mide 53.58% cuando es del 55% y 59.46% cuando es del 60%. Si hubiera una ventaja de ese tamaño y frecuencia en variables de precio similares, se habría visto. No se descarta una ventaja mucho menor, más rara o basada en información ajena a las velas.

## 5. El criterio de bloques de 20 no distingue habilidad de azar

| Acierto real | Bloque ≥12/20 | 3 seguidos en 46 bloques | 4 seguidos en 46 bloques |
|---|---:|---:|---:|
| 50% (moneda) | 25.2% | 43% | 12% |
| 60% | 59.6% | 100% | 95% |

Ocurrió aquí: la hipótesis de probabilidad ≥50 acertó 49.73% y aun así tuvo 3 bloques seguidos satisfactorios. Propuesta: exigir al menos **430 operaciones** consecutivas, sin selección, con el límite inferior unilateral del 95% sobre 54.05%. Es el tamaño que detecta un 60% real con potencia del 80%.

## 6. Ejecución

En 474 órdenes con detalle del broker: pago mediano 85%, envío mediano 0.52 s, apertura típica en el segundo 3–9 y duración mediana 54 s. No se aprecia un tramo de entrada que alcance el equilibrio con muestra suficiente. La entrada tardía cuesta algo, pero no explica la falta de ventaja: el replay con entrada ideal también da 50%.

Rendimiento: el Cerebro relee el CSV de memoria completo en cada candidata (17 de 25 s en el perfil). El replay lo lee una vez, con salida idéntica en el tramo comparado. El bot operativo no se cambió.

## 7. Límites

- Las etiquetas del replay son de velas M1, no liquidaciones.
- La búsqueda de subgrupos por minuto y el contraste de zonas usaron 7,729 y 15,456 señales de TEST, antes de completarse los 80 tramos; no se repitieron porque ningún subgrupo pasó ya el filtro de TRAIN.
- La configuración es la versionada hoy; las órdenes reales se hicieron con versiones anteriores del bot.
- Las ventanas de minutos contiguos están correlacionadas: los intervalos reales son algo más anchos.

## 8. Pruebas

5 pruebas nuevas aprobadas. Suite completa local: 2,544 aprobadas, 4 omitidas, 7 fallidas y 1 error de recolección. Los 7 fallos (`test_registro_incremental_experimental_v2`) se repiten en una copia limpia de `876ed99`; el error es de pytest al tomar una función auxiliar como prueba. Son calidad técnica, no capacidad predictiva.

## 9. Decisión

No promover ninguna estrategia, no bajar umbrales y no activar órdenes. No seguir combinando indicadores sobre estas velas: cada combinación nueva solo aumenta la probabilidad de un falso hallazgo.

Reproducción: `investigacion_replay_20261230/` (requiere la variable `BOOTIQ_TRABAJO`), `analizar_embudo_replay_v1.py` y `buscar_subgrupos_replay_v1.py`.
