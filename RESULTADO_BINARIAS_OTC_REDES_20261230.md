# Resultado: bot original, estrategias de redes, binarias reales y OTC — 2026-12-30

**Ninguna estrategia queda aprobada.** Se midieron 696 combinaciones más el bot original. Dos avanzaron y las dos cayeron en el examen final. No se habilitan órdenes ni se modifica ningún componente operativo.

Protocolos fijados antes de medir: `PROTOCOLO_BINARIAS_OTC_20261230.md`, `PROTOCOLO_BOT_ORIGINAL_BINARIAS_20261230.md` y `PROTOCOLO_ESTRATEGIAS_REDES_20261230.md`. Selección fijada en `5628b5ad`, antes de abrir FINAL.

## 1. Bot original en binarias reales, 1 minuto
18 activos fuera de OTC, tramos de 6 horas de los días laborables de enero de 2025 a junio de 2026. Equilibrio 54.05%.

| Etapa | 2025 | Enero a junio de 2026 |
|---|---|---|
| Todas las candidatas | 49.08% (n=12,519) | 49.20% (n=5,919) |
| Ganadora del ranking | 49.60% (n=10,432) | 49.30% (n=4,811) |
| Sesiones de 20 en ganancia (ganadora) | 35.6% | 35.5% |

Ninguna estrategia avanza, ni en su dirección ni en la contraria. La mejor de 2025 (reacción compradora en soporte, 53.83%) dio 48.81% en 2026. Sin memoria histórica, el Cerebro bloqueó todas las señales.

## 2. Reglas generales y modelo, de 1 a 60 minutos
408 combinaciones en OTC, forex, materias, índices y cripto. En OTC no avanza ninguna de 85. Avanzaron dos, ambas del modelo en forex (equilibrio 53.48%):

| Vencimiento | TRAIN | VALIDACIÓN | FINAL, julio a noviembre de 2026 | |
|---|---|---|---|---|
| 5 minutos | 57.69% | 57.74% (n=1,711) | **51.02%** (n=1,419; límite inferior 47.46%) | No confirmada |
| 15 minutos | 55.14% | 57.03% (n=740) | **51.72%** (n=669; límite inferior 47.09%) | No confirmada |

Sus aciertos no se concentraban en el cierre de Nueva York, así que parecían legítimos. FINAL evitó aprobar dos estrategias que habrían perdido dinero.

## 3. Estrategias publicadas en redes
16 estrategias en su dirección y en la contraria, a 1 y 5 minutos: 288 combinaciones, **ninguna avanza**. La mejor en VALIDACIÓN fue el puntaje de RSI y Bollinger anunciado con 71% de aciertos, a 5 minutos en cripto: 54.31%, por debajo del 54.95% necesario.

### De dónde sale el "87% de aciertos"
MHI a 1 minuto, con dos martingalas que buscan recuperar lo perdido:

| Mercado | Ciclos | Acierto directo | Acierto con 2 martingalas | Resultado por ciclo | Pérdida cuando falla |
|---|---|---|---|---|---|
| OTC | 124,249 | 49.9% | 87.4% | −0.255 | −7.9 |
| Forex | 997,321 | 50.2% | 88.0% | −0.166 | −7.8 |
| Materias | 219,133 | 50.3% | 88.1% | −0.161 | −7.8 |
| Índices | 533,000 | 49.6% | 87.6% | −0.203 | −7.8 |

Los resultados están en apuestas iniciales. El porcentaje sube y el resultado sigue siendo negativo.

## Límites
- WTI y ETXEUR se excluyeron porque HistData no entregó sus archivos.
- Algunas reglas de redes no están completas en su fuente; el protocolo indica cuáles se interpretaron.
- Las etiquetas son de velas de mercado, no liquidaciones del broker, y el pago es supuesto por grupo.
- En OTC los datos ya se habían usado para otras señales.
- FINAL de forex ya está abierto para 5 y 15 minutos: no sirve como examen independiente de ideas nuevas en esos vencimientos.

## Decisión
No operar ninguna de estas estrategias. No añadir más combinaciones sobre los mismos datos: con cientos de pruebas, siempre aparecerá alguna que parezca buena por azar.

## Pruebas
6 pruebas nuevas aprobadas. Suite completa: 2,570 pasan, 4 omitidas, 7 fallos en `test_registro_incremental_experimental_v2` y 1 error de recolección en `test_estrategia_geometria_contextual_v2`, todos previos a este trabajo.
