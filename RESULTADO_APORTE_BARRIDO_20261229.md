# Aporte incremental del barrido — 2026-12-29

Estado: EXPLORATORY_SWEEP_INCREMENT_NOT_ESTABLISHED. Solo desarrollo previamente consumido. Evaluación independiente sellada, sin autorización de operaciones/aprendizaje. Inventario global no certificado. No se cambió el bot operativo.

## Pregunta y diseño congelado

La dirección de la referencia GEO_FALSA_RUPTURA_2 coincide necesariamente con el cuerpo de la vela de confirmación: closing_strength ya exige eso. Por tanto, la contribución diferenciadora del barrido debe medirse frente a recuperaciones comparables, no solamente frente a una moneda al aire.

Ablación registrada en e345180 antes de calcular desenlaces de esta comparación. Referencia idéntica, con veto de colisiones previo a régimen/recepción, MIXTO y recepción estricta. Control: misma extensión del cierre de confirmación, closing_strength y room_near de los mismos niveles de 20 velas anteriores; la penúltima vela no barre ningún extremo. Emparejamiento determinista por fuente, activo, dirección y signo del desplazamiento de cierres anterior al patrón. Se usa el control disponible más reciente estrictamente anterior, sin reemplazo, sin consultar desenlaces. La selección no elimina las referencias sin pareja del conteo total. Controles pueden coincidir temporalmente entre activos: no son una cartera ni un backtest operativo. No se estima causalidad ni significación estadística.

## Tres sesiones intravela

| Sesión | Referencia completa | Referencia emparejada | Control emparejado | Sin pareja |
|---|---:|---:|---:|---:|
| f15d | 16/26 | 4/5 | 3/5 | 21 |
| cc024 | 9/12 | 5/5 | 2/5 | 7 |
| b5b7 | 11/15 | 2/4 | 1/4 | 11 |
| Total | 36/53 (67.92%) | 11/14 (78.57%) | 6/14 (42.86%) | 39 |

Brecha mediana entre oportunidades emparejadas 19 minutos, máxima 105 minutos. Solo 14/53 (26.42%) referencias tienen control. Ambos aciertan 5, solo referencia 6, solo control 1, ninguno 2. Diferencia descriptiva +35.71 puntos porcentuales; no generalizable. Los 39 sin pareja tienen 25 aciertos. Pool de controles completo 16/30 (53.33%).

## Histórico M1 consumido

Cuatro archivos verificados por hash, 77 fuentes, 13404 filas solapadas excluidas de ambas fuentes; 251232 ventanas. La referencia de los cinco activos reproduce exactamente 127/278 de la auditoría anterior.

| Universo | Referencia completa | Referencia emparejada | Control emparejado | Diferencia |
|---|---:|---:|---:|---:|
| Todos | 1124/2220 (50.63%) | 929/1825 (50.90%) | 920/1825 (50.41%) | +0.49 pp |
| Cinco activos originales | 127/278 (45.68%) | 60/131 (45.80%) | 62/131 (47.33%) | -1.53 pp |

Todos: 395 sin pareja; mediana de brecha 123 minutos, máxima 4655. Cinco activos: 147 sin pareja; mediana 38 minutos, máxima 556. Estas distancias pueden ocultar cambios de régimen. M1 usa apertura/cierre, no precio de entrada/expiración de la captura de alta resolución. No mezclar ni sumar porcentajes de ambos tipos.

## Decisión

No hay evidencia reproducible de aporte incremental estable del barrido sobre la confirmación y ubicación. La señal intravela depende de una muestra escasa y consumida; el contraste M1 no reproduce su magnitud. No ajustar filtros o seleccionar activos/sesiones retrospectivamente. Mantener la referencia congelada como hipótesis, no como estrategia validada.

Siguiente investigación: sustituir comparaciones de patrones repetidamente ajustadas por un diagnóstico de cobertura y consistencia de las características causales preentrada (cálculo separado de desenlaces) sobre los datos consumidos, con controles definidos por adelantado, sin tocar evaluación independiente.

120 pruebas focalizadas locales aprobadas (8 nuevas). CI integral no ejecutado aquí: configuración privada ausente y copia parcial del repositorio, problema de importación del inventario previo ya documentado.

Salidas completas: resultado_aporte_barrido_intravela.json y resultado_aporte_barrido_m1.json.
cd08fac73696a9bb7aa19afa662517c47ed0e670af3a516da60a05d307db2a85  resultado_aporte_barrido_intravela.json
c801f7c6116700778adf03b96821ea5e16c43022d733e96f4d2e1954325da4a9  resultado_aporte_barrido_m1.json
