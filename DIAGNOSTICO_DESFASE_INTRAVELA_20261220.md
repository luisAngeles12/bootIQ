# Desfase temporal compartido — diagnóstico de desarrollo, 20-12-2026

## Captura prospectiva de 15 minutos

Fuente: salida de consola proporcionada por el operador, aún sin archivos crudos en este entorno.
Sesión pilot_e587edc3aafd4fb38ca5d55b07630f1b, hash de manifiesto informado
920396ff1ca93a2de48e25da9fc764a56b9312cefbb4ed19e114a88c09f39c4f.

PILOT_ACCEPTED, STARTUP_PROBE_UNCONFIRMED. 14615 registros en 899.719 s,
14620 aceptados = 5 ignorados + 14615 escritos. Cinco activos y timeSync,
cero duplicados, fuera de orden o timestamp sin resolver reportados.
Primera estabilidad a 180.235 s; 17 bloques con estabilidad observada,
7 consistentes, 5 inestables. Último bloque cerrado consistente, último
parcial sin alertas y sin streams obsoletos. No alcanzó la racha requerida
al final. No rebajar el criterio por este resultado. No hubo cambio de saldo.

Telemetría reportada: espera de cola media 1.895 ms, máxima 297 ms;
intervalo de callback máximo 3187.476 ms; CPU media 2.835% de un núcleo.
No hay evidencia de saturación sostenida local en estos agregados;
no excluyen retrasos previos al callback ni identifican el origen.

## Nuevo análisis offline

diagnosticar_desfase_intravela_v2.py verifica manifiesto completo y hash
explícito, mide diferencia firmada receive_ns - event_ns_candidate y
medianas inferiores por stream en intervalos de recepción de 5 s.
Al menos dos observaciones válidas por cada stream para comparar un intervalo;
la banda experimental sigue siendo ±2 s. Los intervalos vacíos y parciales
no se completan artificialmente. Se distinguen signos comunes, divergencia,
medianas dentro de banda, cobertura insuficiente, saltos relativos del reloj
local y gaps globales. Se cuentan individualmente registros fuera de banda
sin duplicar fronteras; las medianas pueden ocultar impulsos breves.
No se modifica captura, Quality, criterios de arranque, estrategias ni señales.

Dos capturas históricas completas, verificadas por sus manifiestos:

| Sesión | Registros | Signo positivo común | Signo negativo común | Medianas en banda | Divergente/parcial | Cobertura insuficiente |
|---|---:|---:|---:|---:|---:|---:|
| pilot_cc024bbb62914649bc163477aea1eb34 | 233533 | 80 | 0 | 2769 | 3 | 5 |
| pilot_f15d0cc15b414e229917e3169e9c69d6 | 233416 | 2864 | 0 | 0 | 0 | 13 |

16 y 3 intervalos vacíos omitidos, respectivamente. Cero saltos locales
detectados bajo la política de 100 ms en ambas, 3 y 4 gaps globales.
En la captura reciente, los 80 intervalos de signo positivo común tuvieron
medianas por stream cuya mediana entre esos intervalos fue 36.19–36.59 s.
La captura anterior tuvo todos sus registros fuera de banda en dirección positiva.
El patrón compartido es evidencia de desacuerdo temporal transversal, no de
latencia unidireccional ni de una causa específica (reloj local, origen remoto,
transporte anterior al callback y otros factores no separados). No ajustar
timestamps ni ignorar las alertas. No demuestra ventaja predictiva.

## Siguiente dato indispensable

Obtener los archivos originales de la sesión prospectiva existente, no repetir
otra captura, para verificar hash y aplicar el mismo análisis, localizar
episodios y comparar la recuperación sin contaminar evaluación independiente.

142 pruebas focalizadas offline aprobadas, 9 nuevas. Configuración privada
simulada mínima: CANDLE_TIME=60, MODO_CUENTA=PRACTICE, TIPOS_MERCADO=['turbo'].
No se ejecutó suite completa ni conexión al bróker desde este entorno.
evaluation_sealed=true, authorizes_learning=false, authorizes_trades=false.
