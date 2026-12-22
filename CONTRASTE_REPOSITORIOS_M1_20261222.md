# Contraste adicional de archivos M1 del repositorio — 2026-12-22

Estado: **desarrollo histórico, sin autorización de operaciones o aprendizaje**.

Regla de aproximación congelada, sin calibración posterior. Se inspeccionaron dos ZIP antiguos del repositorio, con 185 CSV en carpetas `data_backtest*` cada uno; solo se admitieron cinco carpetas originales/raw. Se identificaron 92 CSV distintos por bytes (238.500 velas); se excluyeron 15.100 velas por intersecciones entre candidatos y 156.748 por intersecciones con los cuatro archivos del contraste anterior. Quedaron 66.652 velas de 35 fuentes y 64.622 ventanas elegibles. Los ZIP eran archivos históricos usados en el proyecto: no constituyen OOS independiente. No se leyó configuración ni se ejecutó el bot.

| Regla | Aciertos/binarios (todos) | Aciertos/binarios (activos habituales) | Bloques únicos >=12/20 (todos) |
|---|---:|---:|---:|
| APPROACH_ACCEL_CONTINUATION | 509/1008 (50.50%) | 15/54 (27.78%) | 7/37 |
| APPROACH_DECEL_REVERSAL | 400/819 (48.84%) | 16/40 (40.00%) | 6/33 |

La aceleración no presenta evidencia histórica M1 de estabilidad; en los activos habituales tampoco supera el 60%. El contraste no reproduce las etiquetas intravela a 30 segundos, no evalúa la reversión contraria congelada ni la unión, ni demuestra PnL real. No modificar umbrales por estos resultados. La unión permanece en investigación; no promover a ejecución PRACTICE. Siguen pendientes las revisiones de inventario y las capturas intravela nuevas. Las 92 huellas se incorporan al inventario visible, sin certificación global.

## Reproducción

`python auditar_repositorios_m1_v1.py PLAN.json` con `purpose=HISTORICAL_M1_REPOSITORY_STRESS_ONLY` y los campos `previous_archives`, `repository_archives` (cada elemento `path`, `sha256`). Ajustar rutas relativas al plan local, conservando hashes:

### previous_archives

- `data_backtest_1m_actual_20260918_raw.zip`: `dd6ac5ebfdad68a1bd7363694c615a359ecc42bb9d55dc02aa22840c40daedec`
- `data_backtest_oos.zip`: `486ce8a9b39cd80ae22869228399f69a065fad9549b41606566026125139df60`
- `data_backtest_oos3_d6_raw.zip`: `70731ea5615edaeb9f6225a00944ef9227d702992572361bf6433d35e62a9892`
- `data_backtest_oos_d55 (2).zip`: `2b5c383d733fb74503c2da1f598114d624511de9bacda3fad542dfc4914601a8`
### repository_archives

- `bootIQ-bootiq-v3-auditoria (1).zip`: `a331b9c3088c995981f08fb9df10862c1074bab675407efa0f4981a949b8ed07`
- `bootIQ-bootiq-v3-auditoria.zip`: `9fffa14f15b39c87325f404c87fd236372a62120b29801a7b6d7b0cb8facd4c3`
