# Confluencia y redundancia contextual (21-12-2026)

Auditoría descriptiva, no estrategia operativa. Se usan los mismos
tres informes históricos M1 y dos informes de replay de
EXPERIMENTO_IMPULSO_RETROCESO_20261221.md. 21 detectores compartidos;
se excluye IMP_REFERENCIA por ser un comparador de impulso, no setup.
Se clasifican las 20 hipótesis restantes en tres familias de mecanismo
predeclaradas: reversión (incluye rechazos, barridos y agotamiento),
compresión/ruptura y retroceso. Las refinaciones heredan la familia
de su padre, por tanto no son votos independientes. La clasificación
es una decisión de diseño, no está calibrada ni prueba independencia.

Se identifica cada ventana por sesión, activo y minuto. Todos los votos
deben coincidir en régimen, secuencia de entrada (si existe) y etiquetas
orientadas a call (los put se invierten, planos/no verificados no).
Un conflicto de dirección se abstiene, nunca se escoge el ganador
según resultado. En cada cohorte se cuenta el evento una sola vez,
incluidos planos y no verificados. Los bloques por sesión excluyen
todas las colisiones de minuto y conservan los parciales.
Se contrasta universo causal completo y solo los tres activos del
histórico. Se registran todas las parejas coincidentes y combinaciones
de familias. No se suman muestras entre fuentes ni cohortes solapadas.

## Resultados (100 ms en replay, apertura-cierre en histórico)

| Cohorte | Histórico aciertos/binarios | Replay 5 activos | Replay 3 activos comunes |
|---|---:|---:|---:|
| UNANIMOUS_UNION | 721/1449 (49.76%) | 145/276 (52.54%) | 91/160 (56.88%) |
| ONE_GROUP | 718/1444 (49.72%) | 142/273 (52.01%) | 89/158 (56.33%) |
| MULTIPLE_GROUPS | 3/5 (60.00%) | 3/3 (100.00%) | 2/2 (100.00%) |
| MULTIPLE_RAW_VOTES | 477/957 (49.84%) | 98/180 (54.44%) | 62/105 (59.05%) |
| RAW_MULTIPLE_ONE_GROUP | 474/952 (49.79%) | 95/177 (53.67%) | 60/103 (58.25%) |

Histórico: 1472 ventanas únicas, de las cuales 971 con varios votos
brutos; 966/971 (99.49%) de estas pertenecen a una sola familia.
Replay: 279 ventanas únicas, 182 con varios votos brutos;
179/182 (98.35%) de estas pertenecen a una sola familia. Sin conflictos
en estas fuentes; no significa que nunca puedan ocurrir.
No hay mejora sostenida de varios votos brutos: 49.84% frente a 49.76%
en histórico y 54.44% frente a 52.54% en replay. 180 binarios del
último: 98 coincidencias, 82 discrepancias. La confluencia de familias
distintas solo existe en cinco ventanas históricas y tres causales;
en activos comunes solo dos causales, ambas de la sesión reciente.
No seleccionar esa confluencia por sus tres aciertos.

### Comprobación de redundancia estructural

- Compresión alineada se solapa con compresión ruptura en TODAS sus
  212 señales históricas y 49 de replay, con igual dirección.
- Contracción/expansión de rechazo son particiones de rechazo nivel:
  170+144=314 histórico, 20+25=45 replay. Cada señal coincide con
  su padre. Contar dos votos de ellas duplicaría evidencia.
- Los grupos simultáneos en replay son dos compresión+reversión y
  uno compresión+retroceso. No hay coincidencias de tres grupos.
- Por bloques únicos de minuto, el replay de varios votos brutos
  tiene seis bloques completos, solo dos con 12 o más coincidencias.
  La confluencia distinta no tiene ningún bloque completo.
  La unión no conflictiva tiene seis completos, solo uno con 12+.
  Los bloques reinician por sesión.

## Conclusión de desarrollo

No contar derivaciones de un mismo patrón como confirmaciones
independientes. La aparente confluencia no explica una ventaja
sostenida. No promover ningún resultado ni cambiar el bot.
El siguiente contraste debe explorar señales verdaderamente distintas
(observaciones intravela frente a estructura M1) y cuantificar cobertura
antes de probar nuevas combinaciones. No se puede acreditar 60%
sostenido retrospectivamente sobre estas fuentes consumidas.

## Reproducción

    python auditar_confluencia_contextual.py --historical HIST1 HIST2 HIST3 --causal REPLAY1 REPLAY2

Hashes de los informes derivados utilizados:

- imp-pilot_cc024bbb62914649bc163477aea1eb34.json: fffb8080bbac98feeeda7cae0759eb38e08db1216127892fbed15731dbaee063
- imp-pilot_f15d0cc15b414e229917e3169e9c69d6.json: 2c57540c942ed0f96a8913c8ef841adb9d36199486b6287650d3f62c9560db64
- imp-selected-data_backtest_1m_actual_20260918_raw-AUDUSD-OTC.json: 95daf65467c42831bb1458b8debe1da0b964500bdb654ad26fedb0b9f702a19a
- imp-selected-data_backtest_oos-EURUSD-OTC.json: b1aa8036db971c51338831b8ba2401757ed35e339ed38b009c138ce631712049
- imp-selected-data_backtest_oos3_d6_raw-USDINR-OTC.json: 5f3f4eb6191e3f0cc4435c5a15914dfae7a2b25f3010a68fbd62246138ed938c

213 pruebas focalizadas offline (7 nuevas), todas aprobadas con
configuración mínima simulada, no suite completa ni conexión al broker.
Evaluación, aprendizaje y órdenes sellados.
