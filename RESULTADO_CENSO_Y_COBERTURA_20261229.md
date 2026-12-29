# Censo actualizado y límite de cobertura de falsa ruptura — 2026-12-29

Estado: FRESH_SCOPED_CENSUS_RECONCILED_ONLY / DEVELOPMENT_FEATURE_COVERAGE_ONLY. No se autoriza operación ni aprendizaje; evaluación independiente sellada y frontera global no certificada.

## Censo local recibido

Se concilió censo_pendiente_local_v1.json (SHA-256 90ce2c02953f5e9028aa1e9f38d8b8bb5660f27a756e27098e69e0370334758f) con los seis informes de entrada, fórmulas de diferencia del inventario, perfiles de esquema y observaciones de colas. El alcance local es el enumerado, no un censo global certificado.

- 261 fuentes conocidas antes y después; cero nuevas.
- 99 lecturas de fuentes locales reportadas, todas ya registradas en el seed. No implica 99 conjuntos nuevos.
- 192 incidencias formales, ninguna nueva o desaparecida de la lista.
- 97 documentos con dictamen semántico reportado/verificado, 95 pendientes. De éstos, 71 tienen perfiles de esquema vinculados al digest anterior; los perfiles no verifican semántica. 24 requieren revisión separada.
- 5 observaciones de colas reexaminadas, todas reportadas idénticas; 21236 filas observadas en conjunto. 12618 coincidencias exactas previas y 8618 filas sin coincidencia exacta: ninguna se rehabilita ni se convierte en evidencia independiente.
- 80 artefactos diversos y 15 bloqueos de captura/fecha restantes; límite conocido de mercado sin cambio (22-dic-2026 20:41 UTC).

El reporte de censo se verificó por consistencia y hashes de los informes, no por acceso directo remoto a todos los originales. No se certifica la independencia.

## Diagnóstico adicional de cobertura sin etiquetas

Se ejecutó el detector congelado GEO_FALSA_RUPTURA_2 sobre características de las tres sesiones consumidas. El cómputo del embudo no emplea desenlaces ni modifica filtros. Los archivos de caché están vinculados por digest. Se cuenta el máximo hipotético de un candidato por minuto solo como cota optimista, sin seleccionar un activo ni una dirección.

| Etapa | f15d | cc024 | b5b7 | Total |
|---|---:|---:|---:|---:|
| Ventanas | 1046 | 1046 | 1075 | 3167 |
| Candidatos brutos | 65 | 49 | 47 | 161 |
| Minutos distintos con algún candidato (cota) | 58 | 42 | 43 | 143 |
| Tras veto de todas las colisiones | 52 | 35 | 39 | 126 |
| Tras exigir MIXTO | 28 | 12 | 15 | 55 |
| Tras exigir recepción idéntica | 26 | 12 | 15 | 53 |

Se requieren 159 candidatos para 5% en estas 3167 ventanas. Actualmente 53 (1.67%), faltan 106 en el mismo universo. Incluso el máximo optimista 143 minutos distintos (4.52%) no alcanzaría 5% sin cambiar la unidad de selección o el mecanismo generador. Los 161 candidatos brutos (5.08%) incluyen candidatos simultáneos; no son equivalentes a 161 oportunidades cronológicas admisibles. Se excluyen 35 por colisión, 71 por régimen y 2 por recepción. No se sacrifica la protección causal ni se elige arbitrariamente un activo para ganar cobertura. No se extrapola esta cota a mercados futuros.

## Decisión

Dos bloqueos diferenciados: documentación/trazabilidad y densidad de la hipótesis. Aunque se certificase el inventario, el resultado retrospectivo actual no satisface el requisito de cobertura; el contraste histórico ya mostró 127/278 (45.68%) para cinco activos. Repetir censos no resuelve ese problema de investigación. Mantener protocolo congelado sin promoción, no recortar exigencias. Priorizar desarrollo de mecanismos con densidad suficiente y controles direccionales causales en datos consumidos, sin apertura de evaluación independiente. No se exige otro comando local en esta ronda.

188 pruebas focalizadas locales aprobadas (10 nuevas); no equivale a CI integral ni evidencia de rendimiento. No se cambió bot.py ni se lanzaron capturas u operaciones.
12ce85a22f86cbc1940aec8ddf8dc1fcafbffadf391b45ce712663f5abad8838  resultado_conciliacion_censo_v1.json
4a224d03dfec4eeff46a77889d2e294f1c9bbf2949e87aa9e6afd92d280aeeaa  resultado_embudo_falsa_ruptura_v1.json
