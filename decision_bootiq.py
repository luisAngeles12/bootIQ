def _lista_segura(valor):
    return valor if isinstance(valor, list) else []


def _texto_lista(valor):
    if isinstance(valor, list):
        return " | ".join(str(x) for x in valor if str(x).strip())
    if valor is None:
        return ""
    return str(valor)

def validar_contrato_cerebro(decision_cerebro):
    """
    Verifica que la respuesta del Cerebro Único cumpla el contrato
    estructural y que sus campos sean coherentes entre sí.

    No modifica la decisión.
    No recalcula confianza.
    No crea bloqueos nuevos.
    """

    if not isinstance(decision_cerebro, dict):
        raise TypeError(
            "El Cerebro Único no devolvió un diccionario."
        )

    campos_obligatorios = (
        "decision",
        "operar",
        "confianza",
        "requiere_protocolo",
        "modo_ejecucion",
        "bloquear_por_riesgo",
    )

    campos_faltantes = [
        campo
        for campo in campos_obligatorios
        if campo not in decision_cerebro
    ]

    if campos_faltantes:
        raise KeyError(
            "Respuesta incompleta del Cerebro Único. "
            f"Faltan campos: {', '.join(campos_faltantes)}"
        )

    decision = str(
        decision_cerebro.get("decision", "")
    ).upper().strip()

    operar = bool(decision_cerebro.get("operar", False))

    requiere_protocolo = bool(
        decision_cerebro.get("requiere_protocolo", False)
    )

    modo_ejecucion = str(
        decision_cerebro.get("modo_ejecucion", "")
    ).upper().strip()

    contratos_validos = {
        "OPERAR": {
            "operar": True,
            "requiere_protocolo": False,
            "modo_ejecucion": "DIRECTA",
        },
        "OPERAR_CON_PROTOCOLO": {
            "operar": True,
            "requiere_protocolo": True,
            "modo_ejecucion": "PROTOCOLO",
        },
        "NO_OPERAR": {
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
        },
    }

    if decision not in contratos_validos:
        raise ValueError(
            f"Decisión oficial desconocida: {decision}"
        )

    esperado = contratos_validos[decision]

    if operar != esperado["operar"]:
        raise ValueError(
            f"Contrato incoherente: {decision} tiene "
            f"operar={operar}."
        )

    if (
        requiere_protocolo
        != esperado["requiere_protocolo"]
    ):
        raise ValueError(
            f"Contrato incoherente: {decision} tiene "
            f"requiere_protocolo={requiere_protocolo}."
        )

    if modo_ejecucion != esperado["modo_ejecucion"]:
        raise ValueError(
            f"Contrato incoherente: {decision} tiene "
            f"modo_ejecucion={modo_ejecucion}."
        )

    try:
        confianza = float(
            decision_cerebro.get("confianza", 0)
        )
    except (TypeError, ValueError):
        raise TypeError(
            "La confianza del Cerebro Único no es numérica."
        )

    if not 0 <= confianza <= 100:
        raise ValueError(
            f"Confianza fuera de rango: {confianza}"
        )

    return True
def crear_decision_bootiq(senal=None, ctx=None):
    """
    Contrato central de decisión BootIQ.

    Este módulo no decide, no recalcula confianza y no crea bloqueos.
    Solo organiza la información ya producida por el Cerebro Único.
    """

    senal = senal or {}
    ctx = ctx or {}

    return {
        "identidad": {
            "activo": senal.get("activo", ctx.get("activo", "")),
            "tipo": senal.get("tipo", ""),
            "direccion": senal.get("direccion", ""),
            "patron": senal.get("patron", ""),
            "fecha": senal.get("fecha", ""),
        },
        "estrategia": {
            "puntaje": senal.get("puntaje", 0),
            "prioridad": senal.get("prioridad", 0),
            "score_final": senal.get("score_final", 0),
            "calidad": senal.get("calidad", ""),
            "razon": senal.get("razon", ""),
        },
        "mercado": {
            "tipo_mercado": senal.get(
                "tipo_mercado", ctx.get("tipo_mercado", "")
            ),
            "calidad_mercado": senal.get(
                "calidad_mercado", ctx.get("calidad_mercado", "")
            ),
            "score_mercado": senal.get(
                "score_mercado", ctx.get("score_mercado", 0)
            ),
            "estado_tendencia": senal.get(
                "estado_tendencia", ctx.get("estado_tendencia", "")
            ),
            "fuerza_tendencia": senal.get(
                "fuerza_tendencia", ctx.get("fuerza_tendencia", 0)
            ),
            "direccion_tendencia": senal.get(
                "direccion_tendencia", ctx.get("direccion_tendencia", "")
            ),
        },
        "price_action": {
            "accion_precio": senal.get(
                "accion_precio", ctx.get("accion_precio", "")
            ),
            "razon_accion_precio": senal.get(
                "razon_accion_precio", ctx.get("razon_accion_precio", "")
            ),
            "pa_tipo": senal.get("pa_tipo", ctx.get("pa_tipo", "")),
            "pa_direccion": senal.get(
                "pa_direccion", ctx.get("pa_direccion", "")
            ),
            "pa_fuerza": senal.get("pa_fuerza", ctx.get("pa_fuerza", 0)),
            "pa_razon": senal.get("pa_razon", ctx.get("pa_razon", "")),
        },
        "evidencias": {
            "price_action": senal.get(
                "pa_evidencias", ctx.get("pa_evidencias", [])
            ),
            "mercado": senal.get(
                "mercado_evidencias", ctx.get("mercado_evidencias", [])
            ),
            "setup": senal.get("setup_evidencias", []),
            "riesgo": senal.get("riesgo_evidencias", []),
            "historial": senal.get("historial_evidencias", []),
        },
        "setup": {
            "tipo_setup": senal.get("tipo_setup", ""),
            "calidad_setup": senal.get("calidad_setup", ""),
            "modo_entrada_setup": senal.get("modo_entrada_setup", ""),
            "puntaje_extra_setup": senal.get("puntaje_extra_setup", 0),
            "riesgo_extra_setup": senal.get("riesgo_extra_setup", 0),
            "balance_setup": senal.get("balance_setup", 0),
            "familia_setup": senal.get("familia_setup", ""),
            "subtipo_setup": senal.get("subtipo_setup", ""),
            "nivel_setup": senal.get("nivel_setup", ""),
            "estado_setup": senal.get("estado_setup", ""),
            "confianza_setup": senal.get("confianza_setup", 0),
            "razones_setup": senal.get("razones_setup", ""),
            "razones_clasificador_setup": senal.get(
                "razones_clasificador_setup", ""
            ),
        },
        "consenso": {
            "consenso": senal.get("consenso", 0),
            "nivel_consenso": senal.get("nivel_consenso", ""),
            "ajuste_consenso": senal.get("ajuste_consenso", 0),
            "razones_consenso": senal.get("razones_consenso", ""),
        },
        "protocolo": {
            "protocolo_sugerido": senal.get("protocolo_sugerido", ""),
            "riesgo_protocolo": senal.get("riesgo_protocolo", 0),
            "nivel_riesgo_protocolo": senal.get(
                "nivel_riesgo_protocolo", ""
            ),
            "razon_riesgo_protocolo": senal.get(
                "razon_riesgo_protocolo", ""
            ),
            "indice_confirmacion_ia": senal.get("indice_confirmacion_ia", 0),
            "nivel_confirmacion_ia": senal.get("nivel_confirmacion_ia", ""),
            "accion_confirmacion_ia": senal.get(
                "accion_confirmacion_ia", ""
            ),
            "razon_confirmacion_ia": senal.get(
                "razon_confirmacion_ia", ""
            ),
            "requiere_protocolo": senal.get(
                "cerebro_unico_requiere_protocolo", False
            ),
            "modo_ejecucion": senal.get(
                "cerebro_unico_modo_ejecucion", "BLOQUEADA"
            ),
        },
        "fase4": {
            "fase4_evaluada": senal.get("fase4_evaluada", False),
            "fase4_permitir_operacion": senal.get(
                "fase4_permitir_operacion", False
            ),
            "fase4_modo": senal.get("fase4_modo", ""),
            "fase4_confianza": senal.get("fase4_confianza", 50.0),
            "fase4_decision": senal.get("fase4_decision", ""),
            "fase4_debe_bloquear": senal.get(
                "fase4_debe_bloquear", False
            ),
            "fase4_motivo": senal.get("fase4_motivo", ""),
        },
        "decision_unificada": {
            "accion": senal.get("cerebro_unico_decision", ""),
            "accion_legacy": senal.get("decision_unificada_accion_legacy", ""),
            "score": senal.get("cerebro_unico_confianza", 0),
            "confianza": senal.get("cerebro_unico_confianza", 0),
            "razones": senal.get("decision_unificada_razones", ""),
            "advertencias": senal.get(
                "decision_unificada_advertencias", ""
            ),
            "bloqueos": senal.get("decision_unificada_bloqueos", ""),
            "operar": senal.get("cerebro_unico_operar", False),
            "requiere_protocolo": senal.get(
                "cerebro_unico_requiere_protocolo", False
            ),
            "modo_ejecucion": senal.get(
                "cerebro_unico_modo_ejecucion", "BLOQUEADA"
            ),
            "bloquear_por_riesgo": senal.get(
                "cerebro_unico_bloquear_por_riesgo", False
            ),
            "riesgo_nivel": senal.get("cerebro_unico_riesgo", ""),
            "riesgo_puntos": senal.get("cerebro_unico_riesgo_puntos", 0),
            "ajuste_ponderacion": senal.get("ajuste_ponderacion", 0),
            "motivos_ponderacion": senal.get("motivos_ponderacion", ""),
            "pesos_aplicados": senal.get("pesos_aplicados", ""),
            "confianza_final_cerebro": senal.get(
                "confianza_final_cerebro", 0
            ),
        },
        "veto_tecnico_sombra": {
            "detectado": senal.get(
                "veto_tecnico_sombra",
                False,
            ),
            "cantidad": senal.get(
                "cantidad_vetos_tecnicos_sombra",
                0,
            ),
            "tipos": _texto_lista(
                senal.get(
                    "vetos_tecnicos_sombra",
                    [],
                )
            ),
            "modo": senal.get(
                "modo_veto_tecnico",
                "DIAGNOSTICO",
            ),
        },
        "estadistica_sombra": {
            "modo_probabilidad": senal.get(
                "modo_probabilidad", "SOMBRA"
            ),
            "probabilidad_estimada": senal.get(
                "probabilidad_estimada", 0
            ),
            "intervalo_probabilidad_inferior": senal.get(
                "intervalo_probabilidad_inferior", 0
            ),
            "intervalo_probabilidad_superior": senal.get(
                "intervalo_probabilidad_superior", 0
            ),
            "muestra_probabilidad": senal.get(
                "muestra_probabilidad", 0
            ),
            "wins_probabilidad": senal.get(
                "wins_probabilidad", 0
            ),
            "losses_probabilidad": senal.get(
                "losses_probabilidad", 0
            ),
            "confiabilidad_probabilidad": senal.get(
                "confiabilidad_probabilidad", "SIN_DATOS"
            ),
            "fuente_probabilidad_principal": senal.get(
                "fuente_probabilidad_principal", {}
            ),
            "fuente_probabilidad_respaldo": senal.get(
                "fuente_probabilidad_respaldo", {}
            ),
            "nivel_probabilidad_principal": senal.get(
                "nivel_probabilidad_principal", ""
            ),
            "clave_probabilidad_principal": senal.get(
                "clave_probabilidad_principal", ""
            ),
            "decision_estadistica_sombra": senal.get(
                "decision_estadistica_sombra", "SIN_DATOS"
            ),
            "operar_estadistico_sombra": senal.get(
                "operar_estadistico_sombra", False
            ),
            "requiere_protocolo_estadistico_sombra": senal.get(
                "requiere_protocolo_estadistico_sombra", False
            ),
            "motivo_decision_estadistica_sombra": senal.get(
                "motivo_decision_estadistica_sombra", ""
            ),
        },
        "riesgos": {
            "riesgos_base": senal.get("riesgos_base", ""),
            "riesgo_extra_setup": senal.get("riesgo_extra_setup", 0),
            "riesgo_protocolo": senal.get("riesgo_protocolo", 0),
            "nivel_riesgo_protocolo": senal.get(
                "nivel_riesgo_protocolo", ""
            ),
            "razon_riesgo_protocolo": senal.get(
                "razon_riesgo_protocolo", ""
            ),
            "riesgo_nivel_cerebro": senal.get("cerebro_unico_riesgo", ""),
            "riesgo_puntos_cerebro": senal.get(
                "cerebro_unico_riesgo_puntos", 0
            ),
            "bloquear_por_riesgo": senal.get(
                "cerebro_unico_bloquear_por_riesgo", False
            ),
        },
        "fortalezas": {
            "fortalezas_base": senal.get("fortalezas_base", ""),
            "a_favor_tendencia": senal.get("a_favor_tendencia", False),
            "balance_setup": senal.get("balance_setup", 0),
            "confianza_setup": senal.get("confianza_setup", 0),
        },
        "historial": {
            "fase4_confianza": senal.get("fase4_confianza", 50),
            "fase4_decision": senal.get("fase4_decision", ""),
            "fase4_motivo": senal.get("fase4_motivo", ""),
        },
        "metricas": {
            "puntaje": senal.get("puntaje", 0),
            "prioridad": senal.get("prioridad", 0),
            "score_final": senal.get("score_final", 0),
            "consenso": senal.get("consenso", 0),
            "indice_confirmacion_ia": senal.get("indice_confirmacion_ia", 0),
            "score_mercado": senal.get("score_mercado", 0),
            "confianza_cerebro": senal.get("cerebro_unico_confianza", 0),
        },
        "debug": {
            "razon": senal.get("razon", ""),
            "razones_setup": senal.get("razones_setup", ""),
            "razones_consenso": senal.get("razones_consenso", ""),
            "razon_confirmacion_ia": senal.get(
                "razon_confirmacion_ia", ""
            ),
            "razon_accion_precio": senal.get(
                "razon_accion_precio", ""
            ),
            "razon_ruptura": senal.get("razon_ruptura", ""),
            "cerebro_unico_motivos": senal.get("cerebro_unico_motivos", ""),
        },
        "resultado": {
            "estado_operacion": senal.get("estado_operacion", ""),
            "motivo_ejecucion": senal.get("motivo_ejecucion", ""),
            "resultado": senal.get("resultado", ""),
            "resultado_hipotetico": senal.get("resultado_hipotetico", ""),
        },
    }


def aplanar_decision_bootiq(decision):
    """
    Convierte el contrato BootIQ en columnas planas para CSV.
    No altera la decisión.
    """

    plano = {}

    for seccion, datos in (decision or {}).items():
        if not isinstance(datos, dict):
            plano[seccion] = datos
            continue

        for clave, valor in datos.items():
            if isinstance(valor, list):
                plano[f"bootiq_{seccion}_{clave}"] = " | ".join(
                    str(x.get("tipo", x)) if isinstance(x, dict) else str(x)
                    for x in valor
                )
            else:
                plano[f"bootiq_{seccion}_{clave}"] = valor

    return plano


def aplicar_decision_unificada_a_senal(senal, ctx=None):
    """
    Construye evidencia, llama una sola vez al Cerebro Único y sincroniza
    su resultado con la señal.

    No ejecuta operaciones, no aplica protocolos, no recalcula confianza y
    no toma una decisión alternativa.
    """

    senal = senal if isinstance(senal, dict) else {}
    ctx = ctx if isinstance(ctx, dict) else {}

    try:
        from constructor_evidencia import construir_evidencia_operacion
        from motor_decision import evaluar_decision_cerebro_unico

        evidencia = construir_evidencia_operacion(senal, ctx)
        decision_cerebro = evaluar_decision_cerebro_unico(evidencia)

        validar_contrato_cerebro(decision_cerebro)

        # Arranque sin historial: solo falta estadistica, nunca se inventa.
        # La excepcion es PRACTICE + entrada DIRECTA tecnicamente validada.
        from bootstrap_practice import habilitable_sin_memoria
        if habilitable_sin_memoria(evidencia, decision_cerebro):
            decision_cerebro = dict(decision_cerebro)
            decision_cerebro["decision"] = "OPERAR"
            decision_cerebro["operar"] = True
            decision_cerebro["requiere_protocolo"] = False
            decision_cerebro["modo_ejecucion"] = "DIRECTA"
            detalle_bootstrap = dict(
                decision_cerebro.get("resultado_decision_oficial") or {}
            )
            detalle_bootstrap.update({
                "decision": "OPERAR", "operar": True,
                "requiere_protocolo": False, "modo_ejecucion": "DIRECTA",
                "origen_autoridad": "BOOTSTRAP_PRACTICE_SIN_HISTORIAL",
                "motivo": "PRUEBA_PRACTICE_SIN_MEMORIA_CC2: sin estadistica, con validacion tecnica.",
            })
            decision_cerebro["resultado_decision_oficial"] = detalle_bootstrap
            senal["bootstrap_practice_sin_historial"] = True

        decision_oficial = str(
            decision_cerebro["decision"]
        ).upper().strip()
        decision_legacy = decision_cerebro.get(
            "decision_legacy", decision_oficial
        )
        operar = bool(decision_cerebro["operar"])
        confianza = decision_cerebro["confianza"]
        
        requiere_protocolo = bool(
            decision_cerebro["requiere_protocolo"]
        )
        
        modo_ejecucion = decision_cerebro["modo_ejecucion"]
        
        bloquear_por_riesgo = bool(
            decision_cerebro["bloquear_por_riesgo"]
        )
        riesgo_nivel = decision_cerebro.get(
            "riesgo_nivel",
            "BAJO",
        )
        
        riesgo_puntos = decision_cerebro.get(
            "riesgo_puntos",
            0,
        )
        motivos = _lista_segura(decision_cerebro.get("motivos", []))
        motivos_texto = _texto_lista(motivos)

        riesgo_compuesto = decision_cerebro.get("riesgo_compuesto", {})
        if not isinstance(riesgo_compuesto, dict):
            riesgo_compuesto = {}

        # Fase 4.10: snapshot del riesgo original para auditoria futura.
        # No se utiliza para decidir ni modifica la autorizacion.
        senal["auditoria_riesgo_compuesto"] = dict(riesgo_compuesto)

        motivos_riesgo = _texto_lista(
            riesgo_compuesto.get("motivos_riesgo", [])
        )

        ponderacion = decision_cerebro.get("ponderacion_estadistica", {})
        if not isinstance(ponderacion, dict):
            ponderacion = {}

        motivos_ponderacion = _texto_lista(
            ponderacion.get("motivos_ponderacion", [])
        )
        pesos_aplicados = _texto_lista(
            ponderacion.get("pesos_aplicados", [])
        )

        # Salida oficial del Cerebro Único.
        senal["cerebro_unico_decision"] = decision_oficial
        senal["cerebro_unico_decision_legacy"] = decision_legacy
        senal["cerebro_unico_operar"] = operar
        senal["cerebro_unico_confianza"] = confianza
        senal["cerebro_unico_requiere_protocolo"] = requiere_protocolo
        senal["cerebro_unico_modo_ejecucion"] = modo_ejecucion
        senal["cerebro_unico_riesgo"] = riesgo_nivel
        senal["cerebro_unico_riesgo_puntos"] = riesgo_puntos
        senal["cerebro_unico_bloquear_por_riesgo"] = bloquear_por_riesgo
        senal["cerebro_unico_motivos"] = motivos_texto

        # =====================================================
        # D7.7C — TRAZABILIDAD DE AUTORIDAD
        # =====================================================
        # Solo auditoría.
        # No altera operar, decision ni modo_ejecucion.

        resultado_oficial_detalle = decision_cerebro.get(
            "resultado_decision_oficial",
            {},
        )

        if not isinstance(resultado_oficial_detalle, dict):
            resultado_oficial_detalle = {}

        # Telemetria: persistir el motivo de la decision oficial, no la
        # explicacion preliminar de estrategia. No altera la autoridad.
        senal["motivo_decision_unificada"] = str(
            resultado_oficial_detalle.get("motivo") or motivos_texto or ""
        )

        senal["origen_autoridad"] = str(
            resultado_oficial_detalle.get(
                "origen_autoridad",
                "SIN_DATOS",
            )
            or "SIN_DATOS"
        ).strip()

        senal["decision_sombra_origen"] = str(
            resultado_oficial_detalle.get(
                "decision_sombra_origen",
                "",
            )
            or ""
        ).strip()

        senal["core4_rescate"] = bool(
            resultado_oficial_detalle.get(
                "core4_rescate",
                False,
            )
        )

        senal["core4_reglas"] = str(
            resultado_oficial_detalle.get(
                "core4_reglas",
                "",
            )
            or ""
        ).strip()

        campos_core4_previos = (
            "core4_alcanzado",
            "core4_match_previo",
            "core4_r1_previo",
            "core4_r2_previo",
            "core4_r4_previo",
            "core4_r6_previo",
            "core4_reglas_previas",
            "core4_invalidacion_dura_previa",
            "core4_invalidacion_selectiva_previa",
            "core4_motivos_selectivos_previos",
            "core4_mercado_valido_previo",
            "core4_elegible_estructural_previo",
            "core4_elegible_rescate_previo",
        )

        for campo in campos_core4_previos:
            senal[campo] = resultado_oficial_detalle.get(
                campo,
                "" if campo in {
                    "core4_reglas_previas",
                    "core4_motivos_selectivos_previos",
                } else False,
            )

        # =====================================================
        # STEP 7 LIVE SHADOW — DIAGNOSTICO D7.5
        # =====================================================
        # Solo transporte de telemetria.
        # No modifica la decision oficial.
        campos_d75_previos = (
            "d75_alcanzado",
            "d75_es_reaccion_zona",
            "d75_v3_operar_sombra",
            "d75_tendencia_alcista",
            "d75_mercado_limpio_normal",
            "d75_modo_directa",
            "d75_validacion_mercado",
            "d75_cumple",
        )

        for campo in campos_d75_previos:
            senal[campo] = bool(
                resultado_oficial_detalle.get(
                    campo,
                    False,
                )
            )

        # =====================================================
        # STEP 7 LIVE SHADOW — FUNNEL AUTORIZACION DIRECTA
        # =====================================================
        # Telemetria pura.
        # No modifica decision, operar, protocolo ni ejecucion.
        _step7_familia = str(
            senal.get("familia_setup", "") or ""
        ).lower().strip()

        _step7_protocolo = str(
            senal.get("protocolo_sugerido", "") or ""
        ).lower().strip()

        _step7_patron = str(
            senal.get(
                "estrategia",
                senal.get("patron", ""),
            )
            or ""
        ).lower().strip()

        _step7_reaccion_d75 = (
            _step7_familia == "reaccion_zona"
            or _step7_protocolo == "protocolo_reaccion_zona"
            or "reaccion compradora" in _step7_patron
            or "reaccion vendedora" in _step7_patron
        )

        _step7_mostrar_directa = (
            _step7_reaccion_d75
            or bool(senal.get("core4_match_previo", False))
            or str(decision_oficial).upper().strip() == "OPERAR"
        )

        if _step7_mostrar_directa:
            print(
                "STEP7 DIRECTA |",
                senal.get("activo", ""),
                "| FINAL:", decision_oficial,
                "| AUT:", senal.get("origen_autoridad", ""),
                "| D75",
                "cand:", int(_step7_reaccion_d75),
                "reach:", int(senal.get("d75_alcanzado", False)),
                "rz:", int(senal.get("d75_es_reaccion_zona", False)),
                "v3:", int(senal.get("d75_v3_operar_sombra", False)),
                "trend:", int(senal.get("d75_tendencia_alcista", False)),
                "market:", int(senal.get("d75_mercado_limpio_normal", False)),
                "mode:", int(senal.get("d75_modo_directa", False)),
                "val:", int(senal.get("d75_validacion_mercado", False)),
                "cumple:", int(senal.get("d75_cumple", False)),
                "| C4",
                "reach:", int(senal.get("core4_alcanzado", False)),
                "match:", int(senal.get("core4_match_previo", False)),
                "r1:", int(senal.get("core4_r1_previo", False)),
                "r2:", int(senal.get("core4_r2_previo", False)),
                "r4:", int(senal.get("core4_r4_previo", False)),
                "r6:", int(senal.get("core4_r6_previo", False)),
                "market:", int(senal.get("core4_mercado_valido_previo", False)),
                "hard:", int(senal.get("core4_invalidacion_dura_previa", False)),
                "selective:", int(senal.get("core4_invalidacion_selectiva_previa", False)),
                "rescue:", int(senal.get("core4_elegible_rescate_previo", False)),
                flush=True,
            )

        senal["directa_ruta_validada"] = bool(
            resultado_oficial_detalle.get(
                "directa_ruta_validada",
                False,
            )
        )

        # =====================================================
        # F5.7-C2A — VETO TÉCNICO SOMBRA
        # =====================================================
        # Solo auditoría. No modifica la decisión oficial.

        senal["veto_tecnico_sombra"] = bool(
            decision_cerebro.get(
                "veto_tecnico_sombra",
                False,
            )
        )

        try:
            senal["cantidad_vetos_tecnicos_sombra"] = int(
                decision_cerebro.get(
                    "cantidad_vetos_tecnicos_sombra",
                    0,
                )
                or 0
            )
        except (TypeError, ValueError):
            senal["cantidad_vetos_tecnicos_sombra"] = 0

        senal["vetos_tecnicos_sombra"] = _lista_segura(
            decision_cerebro.get(
                "vetos_tecnicos_sombra",
                [],
            )
        )

        senal["modo_veto_tecnico"] = str(
            decision_cerebro.get(
                "modo_veto_tecnico",
                "DIAGNOSTICO",
            )
            or "DIAGNOSTICO"
        ).upper().strip()
        # =====================================================
        # AUDITORÍA DE ENTRADA DIRECTA V3
        # =====================================================
        # Solo transporte de información.
        # No modifica la decisión oficial.
        
        senal["directa_evidencia_solida"] = bool(
            decision_cerebro.get(
                "directa_evidencia_solida",
                False,
            )
        )
        
        try:
            senal["directa_muestra"] = int(
                float(
                    decision_cerebro.get(
                        "directa_muestra",
                        0,
                    )
                    or 0
                )
            )
        except (TypeError, ValueError):
            senal["directa_muestra"] = 0
        
        senal["directa_confiabilidad"] = str(
            decision_cerebro.get(
                "directa_confiabilidad",
                "SIN_DATOS",
            )
            or "SIN_DATOS"
        ).upper().strip()
        
        senal["directa_nivel_probabilidad"] = str(
            decision_cerebro.get(
                "directa_nivel_probabilidad",
                decision_cerebro.get(
                    "nivel_probabilidad",
                    "",
                ),
            )
            or ""
        ).upper().strip()
        
        senal["directa_clave_probabilidad"] = str(
            decision_cerebro.get(
                "directa_clave_probabilidad",
                decision_cerebro.get(
                    "clave_probabilidad",
                    "",
                ),
            )
            or ""
        ).strip()
        # =====================================================
        # MODO SOMBRA ESTADÍSTICO BOOTIQ V3
        # =====================================================
        # Estos campos se transportan sin reinterpretarlos.
        # No cambian operar, decision_oficial ni modo_ejecucion.
        campos_sombra = (
            "modo_probabilidad",
            "probabilidad_estimada",
            "intervalo_probabilidad_inferior",
            "intervalo_probabilidad_superior",
            "muestra_probabilidad",
            "wins_probabilidad",
            "losses_probabilidad",
            "confiabilidad_probabilidad",
            "fuente_probabilidad_principal",
            "fuente_probabilidad_respaldo",
            "peso_fuente_probabilidad_principal",
            "peso_fuente_probabilidad_respaldo",
            "nivel_probabilidad_principal",
            "clave_probabilidad_principal",
            "decision_estadistica_sombra",
            "operar_estadistico_sombra",
            "requiere_protocolo_estadistico_sombra",
            "motivo_decision_estadistica_sombra",
            "resultado_decision_estadistica_sombra",
        )

        for campo in campos_sombra:
            if campo in decision_cerebro:
                senal[campo] = decision_cerebro.get(campo)

        # =====================================================
        # STEP 7 — TELEMETRIA FUENTES PROBABILIDAD V3
        # =====================================================
        # Observabilidad pura. No modifica probabilidad,
        # decision, aprendizaje, pesos ni autoridad operativa.
        _step7_principal = senal.get(
            "fuente_probabilidad_principal",
            {},
        )
        _step7_respaldo = senal.get(
            "fuente_probabilidad_respaldo",
            {},
        )

        if not isinstance(_step7_principal, dict):
            _step7_principal = {}
        if not isinstance(_step7_respaldo, dict):
            _step7_respaldo = {}

        print(
            "STEP7 V3 FUENTES | "
            f"activo:{senal.get('activo', '')} | "
            f"final:{decision_oficial} | "
            f"v3:{senal.get('decision_estadistica_sombra', '')} | "
            f"prob:{senal.get('probabilidad_estimada', 0)} | "
            f"muestra:{senal.get('muestra_probabilidad', 0)} | "
            f"PRINCIPAL[nivel:{_step7_principal.get('nivel', '')} "
            f"clave:{_step7_principal.get('clave', '')} "
            f"n:{_step7_principal.get('total', 0)} "
            f"wr:{_step7_principal.get('winrate', 0)} "
            f"p:{_step7_principal.get('probabilidad_ajustada', 0)} "
            f"peso:{senal.get('peso_fuente_probabilidad_principal', 0)}] | "
            f"RESPALDO[nivel:{_step7_respaldo.get('nivel', '')} "
            f"clave:{_step7_respaldo.get('clave', '')} "
            f"n:{_step7_respaldo.get('total', 0)} "
            f"wr:{_step7_respaldo.get('winrate', 0)} "
            f"p:{_step7_respaldo.get('probabilidad_ajustada', 0)} "
            f"peso:{senal.get('peso_fuente_probabilidad_respaldo', 0)}]"
        )

        # Garantías defensivas del contrato sombra.
        senal.setdefault("modo_probabilidad", "SOMBRA")
        senal.setdefault("probabilidad_estimada", 0.0)
        senal.setdefault("intervalo_probabilidad_inferior", 0.0)
        senal.setdefault("intervalo_probabilidad_superior", 0.0)
        senal.setdefault("muestra_probabilidad", 0)
        senal.setdefault("wins_probabilidad", 0)
        senal.setdefault("losses_probabilidad", 0)
        senal.setdefault("confiabilidad_probabilidad", "SIN_DATOS")
        senal.setdefault("fuente_probabilidad_principal", {})
        senal.setdefault("fuente_probabilidad_respaldo", {})
        senal.setdefault("nivel_probabilidad_principal", "")
        senal.setdefault("clave_probabilidad_principal", "")
        senal.setdefault("decision_estadistica_sombra", "SIN_DATOS")
        senal.setdefault("operar_estadistico_sombra", False)
        senal.setdefault(
            "requiere_protocolo_estadistico_sombra", False
        )
        senal.setdefault("motivo_decision_estadistica_sombra", "")
        # Garantías defensivas de auditoría directa V3.
        senal.setdefault("directa_evidencia_solida", False)
        senal.setdefault("directa_muestra", 0)
        senal.setdefault("directa_confiabilidad", "SIN_DATOS")
        senal.setdefault("directa_nivel_probabilidad", "")
        senal.setdefault("directa_clave_probabilidad", "")
        senal.setdefault("veto_tecnico_sombra", False)
        senal.setdefault("cantidad_vetos_tecnicos_sombra", 0)
        senal.setdefault("vetos_tecnicos_sombra", [])
        senal.setdefault("modo_veto_tecnico", "DIAGNOSTICO")
        # Alias de Fase 4: no representan una segunda decisión.
        senal["fase4_evaluada"] = True
        senal["fase4_confianza"] = confianza
        senal["fase4_decision"] = decision_oficial
        senal["fase4_permitir_operacion"] = operar
        senal["fase4_debe_bloquear"] = not operar
        senal["fase4_modo"] = modo_ejecucion
        senal["fase4_motivo"] = motivos_texto

        # Compatibilidad legacy: todos los campos reflejan el mismo resultado.
        senal["decision_unificada_accion"] = decision_oficial
        senal["decision_unificada_accion_legacy"] = decision_legacy
        senal["decision_unificada_score"] = confianza
        senal["decision_unificada_confianza"] = confianza
        senal["decision_unificada_razones"] = motivos_texto
        senal["decision_unificada_advertencias"] = ""
        senal["decision_unificada_bloqueos"] = (
            motivos_riesgo if not operar else ""
        )

        senal["ajuste_ponderacion"] = decision_cerebro.get(
            "ajuste_ponderacion", 0
        )
        senal["motivos_ponderacion"] = motivos_ponderacion
        senal["pesos_aplicados"] = pesos_aplicados
        senal["confianza_final_cerebro"] = confianza
        # =====================================================
        # BOOTIQ V3 — SEPARACIÓN LEGACY VS ESTADÍSTICA
        # =====================================================
        # Estos campos son exclusivamente de auditoría.
        # No modifican la decisión ni permiten operar.
        
        senal["origen_decision_oficial"] = decision_cerebro.get(
            "origen_decision_oficial",
            "CONFIANZA_LEGACY",
        )
        
        senal["origen_decision_estadistica"] = decision_cerebro.get(
            "origen_decision_estadistica",
            "PROBABILIDAD_HISTORICA_V3",
        )
        
        senal["sistemas_decision_separados"] = bool(
            decision_cerebro.get(
                "sistemas_decision_separados",
                False,
            )
        )
        
        senal["confianza_legacy"] = decision_cerebro.get(
            "confianza_legacy",
            confianza,
        )
        
        senal["confianza_base_legacy"] = decision_cerebro.get(
            "confianza_base_legacy",
            decision_cerebro.get("confianza_base", 50),
        )
        
        senal["probabilidad_v3"] = decision_cerebro.get(
            "probabilidad_v3",
            decision_cerebro.get("probabilidad_estimada", 0),
        )
        
        senal["desacuerdo_actual_vs_v3"] = bool(
            decision_cerebro.get(
                "desacuerdo_actual_vs_v3",
                False,
            )
        )
        
        senal["auditoria_separacion_v3"] = decision_cerebro.get(
            "auditoria_separacion_v3",
            {},
        )
        senal["pa_evidencias"] = decision_cerebro.get(
            "pa_evidencias",
            evidencia.get(
                "pa_evidencias",
                senal.get("pa_evidencias", []),
            ),
        )
        
        senal["mercado_evidencias"] = decision_cerebro.get(
            "mercado_evidencias",
            evidencia.get(
                "mercado_evidencias",
                senal.get("mercado_evidencias", []),
            ),
        )
        senal["evidencia_operacion"] = evidencia

        # =====================================================
        # Sincronizar evidencias oficiales del contrato BootIQ
        # =====================================================
        
        senal["pa_evidencias"] = _lista_segura(
            evidencia.get(
                "pa_evidencias",
                senal.get("pa_evidencias", []),
            )
        )
        
        senal["mercado_evidencias"] = _lista_segura(
            evidencia.get(
                "mercado_evidencias",
                senal.get("mercado_evidencias", []),
            )
        )
        
        senal["setup_evidencias"] = _lista_segura(
            evidencia.get(
                "setup_evidencias",
                senal.get("setup_evidencias", []),
            )
        )
        
        senal["riesgo_evidencias"] = _lista_segura(
            evidencia.get(
                "riesgo_evidencias",
                senal.get("riesgo_evidencias", []),
            )
        )
        
        senal["historial_evidencias"] = _lista_segura(
            evidencia.get(
                "historial_evidencias",
                senal.get("historial_evidencias", []),
            )
        )
        
        decision = crear_decision_bootiq(senal, ctx)
        return {
            "permitida": operar,
            "requiere_protocolo": requiere_protocolo,
            "modo_ejecucion": modo_ejecucion,
            "bloquear_por_riesgo": bloquear_por_riesgo,
            "senal": senal,
            "decision": decision,
            "resultado": decision_cerebro,
            "razon": "decisión aplicada por Cerebro Único",
        }

    except Exception as exc:
        mensaje_error = f"error decision_bootiq: {exc}"

        senal["cerebro_unico_decision"] = "ERROR"
        senal["cerebro_unico_operar"] = False
        senal["cerebro_unico_requiere_protocolo"] = False
        senal["cerebro_unico_modo_ejecucion"] = "BLOQUEADA"
        senal["cerebro_unico_bloquear_por_riesgo"] = True
        senal["cerebro_unico_motivos"] = mensaje_error

        senal["fase4_evaluada"] = True
        senal["fase4_permitir_operacion"] = False
        senal["fase4_debe_bloquear"] = True
        senal["fase4_decision"] = "ERROR"
        senal["fase4_modo"] = "BLOQUEADA"
        senal["fase4_motivo"] = mensaje_error

        senal["decision_unificada_accion"] = "ERROR"
        senal["decision_unificada_accion_legacy"] = "ERROR"
        senal["decision_unificada_score"] = 0
        senal["decision_unificada_confianza"] = 0
        senal["decision_unificada_razones"] = ""
        senal["decision_unificada_advertencias"] = mensaje_error
        senal["decision_unificada_bloqueos"] = "error"
        senal["motivo_decision_unificada"] = mensaje_error

        # El fallo del Cerebro también cierra el modo sombra de forma segura.
        senal["modo_probabilidad"] = "SOMBRA"
        senal["probabilidad_estimada"] = 0.0
        senal["intervalo_probabilidad_inferior"] = 0.0
        senal["intervalo_probabilidad_superior"] = 0.0
        senal["muestra_probabilidad"] = 0
        senal["wins_probabilidad"] = 0
        senal["losses_probabilidad"] = 0
        senal["confiabilidad_probabilidad"] = "SIN_DATOS"
        senal["fuente_probabilidad_principal"] = {}
        senal["fuente_probabilidad_respaldo"] = {}
        senal["nivel_probabilidad_principal"] = ""
        senal["clave_probabilidad_principal"] = ""
        senal["decision_estadistica_sombra"] = "ERROR_SOMBRA"
        senal["operar_estadistico_sombra"] = False
        senal["requiere_protocolo_estadistico_sombra"] = False
        senal["motivo_decision_estadistica_sombra"] = mensaje_error

        senal["veto_tecnico_sombra"] = False
        senal["cantidad_vetos_tecnicos_sombra"] = 0
        senal["vetos_tecnicos_sombra"] = []
        senal["modo_veto_tecnico"] = "ERROR"
        return {
            "permitida": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
            "bloquear_por_riesgo": True,
            "senal": senal,
            "decision": crear_decision_bootiq(senal, ctx),
            "resultado": {},
            "razon": f"error aplicando DecisionBootIQ: {exc}",
        }
