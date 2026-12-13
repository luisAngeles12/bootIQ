# Pullback EMA estructural V1

HEAD 5cbc1aa. Salida local del operador: 7 pruebas aprobadas. Detectores crudos, no circuito productivo, proxy siguiente minuto, conjuntos consumidos.

| Muestra | Base WIN/LOSS/FLAT | V1 WIN/LOSS/FLAT | V1 PnL .83 | V1 PnL .75 |
|---|---|---|---:|---:|
| Investigacion |6897/6701/174|119/123/5|-24.23|-33.75|
| Desarrollo V1 |2844/2884/79|64/49/1|4.12|-1.00|
| Total |9741/9585/253|183/172/6|-20.11|-34.75|

V1 WR 51.55%, N361, EV83 -20.11/361. No candidato rentable en ambos conjuntos. No seleccionar activos, direcciones ni dias retrospectivamente. El detector original admite proximidad EMA y patron/rechazo sin secuencia explicita; V1 impone retroceso de una vela y confirmacion inmediata. No se ha demostrado que esa duracion cause las perdidas. Preservar referencias. No cambiar produccion ni vetos; H sellada; sin ordenes ni aprendizaje.
