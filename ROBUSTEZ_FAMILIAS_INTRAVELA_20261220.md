# Robustez descriptiva de las familias intravela — 20-12-2026

## Datos y alcance

Tres informes causales de desarrollo, recalculados y comparados con sus
versiones anteriores en el contraste precedente (commit 24adf0a).
Dos capturas de cuatro horas, una de quince minutos sin ventanas
elegibles; 2092 ventanas de 24 M1 y 477 de 181 M1 evaluadas.
No son datos independientes, no son resultados de operaciones.
No se modifica selección, estrategia, memoria, Quality, TOP20, órdenes
ni evaluación sellada.

Nuevo auditor: auditar_robustez_familias_intravela.py --batch-plan PLAN.
Reproduce las sesiones verificadas contra los hashes explícitos antes de
agregar. Valida identidad, separación temporal, señales duplicadas y
reconciliación exacta de totales por detector y presupuesto. La
comparación estadística utiliza presupuesto de 100 ms (ya utilizado
en el contraste previo) y presenta además 0/5/20 ms, desglose por
captura, activo, régimen y dirección. El intervalo Wilson 95% es
descriptivo y no una garantía ni inferencia independiente ante correlación.

Resultados obtenidos ejecutando la función de agregación sobre los tres
informes causales existentes, calculados en la etapa previa con los
manifiestos verificados. No se volvió a ejecutar el replay completo en
esta etapa.

## Resultados completos sin descartar simultaneidad

| Contexto | Detector | Coincidencias / binarias | % | Intervalo descriptivo 95% | Candidatos en minutos múltiples |
|---:|---|---:|---:|---:|---:|
| 24 | BASE | 24/44 | 54.55 | 40.07–68.29 | 6/45 |
| 24 | RUPTURA_RETEST | 4/6 | 66.67 | 30.00–90.32 | 0/6 |
| 24 | CONTINUACION_TENDENCIA | 0/0 | N/A | N/A | 0/0 |
| 181 | BASE | 6/9 | 66.67 | 35.42–87.94 | 0/9 |
| 181 | CHOCH_BASE | 33/72 | 45.83 | 34.83–57.26 | 29/73 |
| 181 | CHOCH_ESTRUCTURAL_V1 | 5/14 | 35.71 | 16.34–61.24 | 0/14 |
| 181 | EMA_BASE | 59/114 | 51.75 | 42.68–60.72 | 62/115 |
| 181 | EMA_ESTRUCTURAL_V1 | 0/1 | 0.00 | 0–79.35 | 0/1 |
| 181 | EMA_ESTRUCTURAL_V2 | 0/1 | 0.00 | 0–79.35 | 0/1 |

Ninguna etiqueta cambió entre presupuestos 0/5/20/100 ms en estas
familias y sesiones. Eso no certifica fills o latencia real. Los
denominadores binarios omiten planos y no verificados, conservados en
el reporte; no se agregan variantes como observaciones independientes.

## Diagnóstico de bloques cronológicos de 20 candidatos

Para cada detector/contexto individual, excluir enteramente los minutos
con varios candidatos (sin escoger por resultado), ordenar los restantes
por minuto y agrupar consecutivamente de 20; conservar bloques parciales,
planos y no verificados. No eliminar simultaneidad del reporte completo,
no usar tal subconjunto como regla operativa, ni afirmar independencia.
La decisión de excluir minutos múltiples aquí es exploratoria, no
congelada para evaluación. El orden cruza sesiones sin unir sus contextos.

| Detector | Bloques completos (coincidencias/discrepancias/planos) | Parcial |
|---|---|---|
| BASE 24 | 11/8/1 (57.89% binario) | 10/9/0 |
| BASE 181 | Ninguno | 6/3/0 |
| RUPTURA_RETEST | Ninguno | 4/2/0 |
| CHOCH_BASE | 7/12/1 (36.84%); 9/11/0 (45%) | 3/1/0 |
| EMA_BASE | 11/9/0 (55%); 9/11/0 (45%) | 8/5/0 |
| CHOCH_ESTRUCTURAL_V1 | Ninguno | 5/9/0 |
| EMA_ESTRUCTURAL_V1 / V2 | Ninguno | Cada una 0/1/0 |

Cero de cinco bloques completos alcanza 60%. Retest obtuvo 3/4 en
la primera captura y 1/2 en la segunda; BASE 181 1/2 y 5/7. No
hay repetición de bloques de 20 para tales detectores. EMA_BASE en
rango 52/90 binarios (57.78%, además un plano), mixto 7/24 (29.17%).
Los desgloses por activo y régimen son diagnósticos, no filtros a
seleccionar retrospectivamente. No candidato elegible para promoción.

## Pruebas y siguiente etapa

153 pruebas focalizadas offline aprobadas, ocho nuevas (bloques completos
y parciales, colisiones, denominador vacío, sensibilidad a presupuesto y
sesiones sin señales, duplicados, reconciliación, solapamiento y sellos).
Configuración mínima simulada; no suite completa ni acceso al bróker.
Necesaria nueva cobertura de contexto largo y evaluación independiente
posterior: no hay información de resultados en la captura corta para
estos detectores. Más pruebas de código no sustituyen observaciones.
