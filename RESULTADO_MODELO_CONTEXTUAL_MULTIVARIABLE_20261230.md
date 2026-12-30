# Modelo multivariable de contexto — 2026-12-30

Estado: DEVELOPMENT_MODEL_REJECTED. Evaluación independiente sellada, sin operaciones ni actualización de memoria oficial. No se cambió bot.py ni el umbral operativo.

## Diseño

Código congelado 1fafa23 y pruebas 7706ff0 antes del replay. Se compara una familia de modelos HistGradientBoostingClassifier multiclase, hiperparámetros fijos, sin ajuste posterior ni refit, con 9 variables básicas de precio frente a 26 variables incluyendo EMA5/EMA13 calculadas a partir del inicio de cada ventana de 24 velas (no equivalentes a EMA de largo calentamiento), banda de Bollinger 20, eficiencia direccional, volatilidad relativa, soporte/resistencia por pivote confirmado, distancia, edad, toques y barridos. Todas las variables solo usan velas cerradas anteriores, sin identidad de activo ni desenlace en entradas. Modelo base y completo se entrenan sobre los mismos datos. Umbral diagnóstico de probabilidad direccional 0.60, con veto de simultáneas y empates/desenlaces no verificados en denominador. No se interpreta probabilidad del modelo como tasa real calibrada.

77 fuentes en cuatro archivos históricos ya consumidos; 13404 filas solapadas excluidas. 251232 ventanas totales, 167059 TRAIN, 960 purgadas, 41511 LATER_1, 41702 LATER_2 en todos los activos. Se excluyen 16 ventanas TRAIN por escala nula: ajuste con 167043 (83186 alza, 82760 baja, 1097 planas). Cortes temporales globales fijos del experimento anterior y purga de 24 minutos. La evaluación primaria posterior se limita a cinco activos: 2133 ventanas en cada tramo, más 3091 ventanas intravela con recepción estricta de 3167. No se afirma independencia de tramos ya consumidos. M1 apertura/cierre y proxy intravela +100 ms son distintos. Software NumPy 2.3.5, scikit-learn 1.8.0, sin serializar modelos ni publicar precios.

## Resultados

| Tramo | Precio básico (dirección asignada) | Contexto completo (dirección asignada) | Elegibles únicos contexto completo |
|---|---:|---:|---:|
| TRAIN cinco activos (dentro del ajuste) | 3568/6470 (55.15%) | 3610/6470 (55.80%) | 0 |
| LATER_1 | 1044/2133 (48.95%) | 1077/2133 (50.49%) | 0 |
| LATER_2 | 1050/2133 (49.23%) | 1027/2133 (48.15%) | 1/1 |
| Histórico posterior combinado | 2094/4266 (49.09%) | 2104/4266 (49.32%) | 1/1 |
| Intravela f15 | 526/1021 (51.52%) | 494/1021 (48.38%) | 0 |
| Intravela cc024 | 523/1039 (50.34%) | 499/1039 (48.03%) | 1/1 |
| Intravela b5b7 | 531/1031 (51.50%) | 518/1031 (50.24%) | 0 |
| Intravela combinado | 1580/3091 (51.12%) | 1511/3091 (48.88%) | 1/1 |

Dirección asignada incluye simultáneas y puntuaciones por debajo de umbral; no es selección operativa. El modelo completo aporta +0.23 pp en M1 posterior, -2.23 pp en intravela frente al básico. Modelo básico tuvo dos candidatos históricos posteriores (0/2) y uno intravela (0/1). Completo 1/4266 histórico (0.0234% cobertura) y 1/3167 intravela (0.0316%), sin bloque de 20; no combinar ambos dominios para inferir tasa ni rescatar 1/1. No hay evidencia de mejora estable. El resultado de TRAIN no es rendimiento fuera de ajuste.

## Decisión y límites

No promover ninguno, no reducir el umbral ni ajustar parámetros tras los resultados. El experimento descarta esta representación de 26 variables y modelo fijo bajo el criterio, no todos los modelos o indicadores posibles. Continuar usando datos existentes solo para preguntas estructurales nuevas; no fingir que más combinaciones retrospectivas generan evidencia independiente. No se ha solicitado ni iniciado nueva captura ni operación.

230 pruebas focalizadas locales aprobadas (8 nuevas), un módulo existente dependiente de config privada sigue excluido. No se ejecutó CI integral local. Código de auditoría usa scikit-learn únicamente en ejecución offline, no agrega dependencia al bot operativo.

SHA-256:
ee98dea2339c7e094b876786afab153faeebe104c3f237a2ca0615ec0cfd7dd6  resultado_modelo_contextual_multivariable_v1.json
da154861750fa2d86e5c34fbcfcac94044b6d0f7c21870cdacefd9cbe73a278e  resultado_modelo_contextual_multivariable_v1_compacto.json
