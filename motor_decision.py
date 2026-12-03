from detector_riesgo_compuesto import evaluar_riesgo_compuesto
from motor_aprendizaje_historico import (
    evaluar_aprendizaje_historico,
    evaluar_aprendizaje_post_protocolo,
)


# ============================================================
# UMBRALES OFICIALES DEL CEREBRO ÚNICO
# ============================================================

UMBRAL_CEREBRO_OPERAR = 62.0
UMBRAL_CEREBRO_PROTOCOLO = 55.0

# ============================================================
# DECISIÓN ESTADÍSTICA OFICIAL BOOTIQ V3
# ============================================================
#
# Estos son los únicos umbrales estadísticos utilizados
# por el Cerebro Único para autorizar o rechazar una señal.
#
# La palabra "sombra" queda únicamente como compatibilidad
# temporal de auditorías y CSV antiguos.
# ============================================================

UMBRAL_PROBABILIDAD_OPERAR = 55.0
UMBRAL_PROBABILIDAD_PROTOCOLO = 50.0
MIN_MUESTRA_PROBABILIDAD = 12

# Compatibilidad temporal con auditorías antiguas.
# NO gobiernan la decisión oficial.
MODO_SOMBRA_ESTADISTICO = True

UMBRAL_PROBABILIDAD_SOMBRA_OPERAR = (
    UMBRAL_PROBABILIDAD_OPERAR
)

UMBRAL_PROBABILIDAD_SOMBRA_PROTOCOLO = (
    UMBRAL_PROBABILIDAD_PROTOCOLO
)

MIN_MUESTRA_SOMBRA = MIN_MUESTRA_PROBABILIDAD

# ============================================================
# SEGURIDAD DE ENTRADA DIRECTA V3
# ============================================================
# Una señal puede tener probabilidad suficiente para operar,
# pero la entrada DIRECTA exige una evidencia histórica más sólida.
#
# Si no cumple estas condiciones no se bloquea:
# baja a OPERAR_CON_PROTOCOLO.

MIN_MUESTRA_OPERAR_DIRECTO = 20

CONFIABILIDADES_OPERAR_DIRECTO = {
    "ALTA",
    "MEDIA",
}
PERMITIR_ENTRADA_DIRECTA = False
# ============================================================
# AUDITORÍA LEGACY OPCIONAL
# ============================================================
# False = la ruta legacy NO se importa ni se calcula.
# True  = permite comparar contra la arquitectura anterior,
#         sin devolverle autoridad operativa.
AUDITORIA_LEGACY_ACTIVA = False

def _txt(v):
    return str(v or "").lower().strip()


def _num(v, default=0.0):
    """No propagar NaN/infinito a confianza, probabilidad o diagnosticos."""
    import math
    try:
        numero = float(v if v is not None else default)
    except (TypeError, ValueError, OverflowError):
        return float(default)
    return numero if math.isfinite(numero) else float(default)

# ============================================================
# F5.7-C2A — CANDIDATOS A VETO TÉCNICO EN SOMBRA
# ============================================================
#
# IMPORTANTE:
# - solo audita;
# - NO modifica operar;
# - NO modifica decision;
# - NO modifica protocolo;
# - NO bloquea operaciones.
#
# Los candidatos serán evaluados posteriormente con TRAIN/OOS.
# ============================================================

CANDIDATOS_VETO_TECNICO_SOMBRA = {
    "MERCADO_NO_VALIDADO",
    "ZONA_SR_NO_VALIDADA",
    "VELA_CONTRARIA_RECIENTE",
    "ACCION_PRECIO_NO_VALIDADA",
    "UBICACION_FATIGA_NO_VALIDADA",
    "ZONA_OPERADA_RECIENTE",
}


def evaluar_veto_tecnico_sombra(evidencia):
    """
    Detecta condiciones técnicas candidatas a veto.

    Esta función es exclusivamente diagnóstica.
    Nunca autoriza ni bloquea operaciones.
    """

    evidencia = (
        evidencia
        if isinstance(evidencia, dict)
        else {}
    )

    riesgos_raw = str(
        evidencia.get("riesgos_base", "")
        or ""
    )

    riesgos = {
        item.strip().upper()
        for item in riesgos_raw.split("|")
        if item.strip()
    }

    detectados = sorted(
        riesgos.intersection(
            CANDIDATOS_VETO_TECNICO_SOMBRA
        )
    )

    # ========================================================
    # D8-E50 — CONFLICTO ENTRE ESTRATEGIAS CON MAYORIA
    # ========================================================
    #
    # Evidencia:
    # - E47: cohorte de señales consistentemente negativa;
    # - E48: operaciones reales 4W/7L;
    # - E49: stress OOS3 2W/3L.
    #
    # TODAVIA ES SOMBRA:
    # no modifica la decisión oficial.
    # ========================================================

    # El cooldown preexistente ahora llega como evidencia estructurada.
    # Diagnostico solamente; no veta ni altera el Cerebro oficial.
    if evidencia.get("estrategia_en_cooldown") is True:
        detectados.append("ESTRATEGIA_EN_COOLDOWN")

    if bool(
        evidencia.get(
            "competencia_conflicto_con_mayoria",
            False,
        )
    ):
        detectados.append(
            "CONFLICTO_ESTRATEGIAS_CON_MAYORIA"
        )

    detectados = sorted(
        set(detectados)
    )

    # Interpretacion tecnica adicional, sin nuevos vetos ni cambios de decision.
    from diagnostico_indicadores_sombra import diagnosticar_indicadores_sombra
    indicadores_sombra = diagnosticar_indicadores_sombra(evidencia)

    return {
        "veto_tecnico_sombra": bool(detectados),
        "cantidad_vetos_tecnicos_sombra": len(detectados),
        "vetos_tecnicos_sombra": detectados,
        "modo_veto_tecnico": "DIAGNOSTICO",
        "indicadores_sombra": indicadores_sombra,
    }
# ============================================================
# ESPECIALISTAS INTERNOS DEL CEREBRO ÚNICO
# ============================================================

def evaluar_price_action_decision(evidencia):
    """
    Evalúa únicamente las evidencias de Price Action.

    No decide la operación.
    No bloquea.
    No modifica la evidencia.
    Solo devuelve ajuste y motivos.
    """

    direccion = _txt(evidencia.get("direccion", ""))
    pa_evidencias = evidencia.get("pa_evidencias", [])

    if not isinstance(pa_evidencias, list):
        pa_evidencias = []

    ajuste_evidencias = 0.0
    motivos = []
    evidencias_validas = 0
    evidencias_duplicadas = 0
    firmas_vistas = set()

    for ev in pa_evidencias:
        if not isinstance(ev, dict):
            continue

        tipo = _txt(ev.get("tipo", ""))
        direccion_ev = _txt(ev.get("direccion", ""))
        peso = _num(ev.get("peso", 0))
        fuerza = _num(ev.get("fuerza", 0))
        # El Cerebro tambien admite evidencias que evitan el constructor.
        # bool("False") no representa una confirmacion real.
        valor_confirmada = ev.get("confirmada", False)
        if isinstance(valor_confirmada, str):
            confirmada = valor_confirmada.strip().lower() in ("true", "1", "si", "sí", "yes")
        elif isinstance(valor_confirmada, bool):
            confirmada = valor_confirmada
        else:
            confirmada = valor_confirmada == 1

        # La misma observacion exacta no debe votar dos veces.
        # No agrupar tipos/direcciones distintos: pueden ser hechos independientes.
        firma = (tipo, direccion_ev, peso, fuerza, confirmada)
        if firma in firmas_vistas:
            evidencias_duplicadas += 1
            continue
        firmas_vistas.add(firma)
        evidencias_validas += 1

        if tipo == "contradiccion_pa":
            ajuste_evidencias -= 6
            motivos.append("PA: contradicción interna detectada.")
            continue

        if direccion_ev not in ["call", "put"]:
            continue

        if direccion_ev == direccion:
            ajuste = min(5, max(1, peso / 10))

            if confirmada:
                ajuste += 1

            if fuerza < 0.45:
                ajuste *= 0.5
                motivos.append("PA a favor débil: " + tipo)
            else:
                motivos.append("PA a favor: " + tipo)

            ajuste_evidencias += ajuste

        else:
            ajuste = min(6, max(2, abs(peso) / 9))
            ajuste_evidencias -= ajuste
            motivos.append("PA en contra: " + tipo)

    return {
        "ajuste": round(ajuste_evidencias, 2),
        "motivos": motivos,
        "total_evidencias": len(pa_evidencias),
        "evidencias_validas": evidencias_validas,
        "evidencias_duplicadas": evidencias_duplicadas,
    }


def evaluar_mercado_decision(evidencia):
    """
    Especialista de contexto de mercado.

    No decide la operación.
    No bloquea.
    No modifica la evidencia.
    No altera la confianza.

    Su función es únicamente detectar, organizar y describir
    el contexto de mercado para que el aprendizaje histórico
    y el Cerebro Único utilicen esa información.
    """

    mercado_evidencias = evidencia.get(
        "mercado_evidencias",
        [],
    )

    if not isinstance(mercado_evidencias, list):
        mercado_evidencias = []

    tipos_mercado = set()
    motivos = []
    evidencias_validas = 0

    for ev in mercado_evidencias:
        if not isinstance(ev, dict):
            continue

        evidencias_validas += 1

        tipo = _txt(ev.get("tipo", ""))

        if tipo:
            tipos_mercado.add(tipo)

    # ========================================================
    # MERCADO SOLO DIAGNOSTICA
    # ========================================================
    # No se aplican bonos ni penalizaciones manuales.
    # El valor estadístico del contexto debe provenir del
    # motor_aprendizaje_historico.py.
    # ========================================================

    ajuste = 0.0

    # ========================================================
    # TIPO PRINCIPAL DE MERCADO
    # ========================================================

    if "mercado_rango" in tipos_mercado:
        motivos.append(
            "Mercado: rango detectado, sin ajuste automático."
        )

    if "mercado_normal" in tipos_mercado:
        motivos.append(
            "Mercado: calidad normal operable, sin ajuste automático."
        )

    # ========================================================
    # CALIDAD
    # ========================================================

    if "mercado_limpio" in tipos_mercado:
        motivos.append(
            "Mercado: contexto limpio detectado, sin ajuste automático."
        )

    if "mercado_sucio" in tipos_mercado:
        motivos.append(
            "Mercado: contexto sucio o caótico detectado, "
            "sin ajuste automático."
        )

    # ========================================================
    # ESTADO DE TENDENCIA
    # ========================================================

    if "tendencia_alcista" in tipos_mercado:
        motivos.append(
            "Mercado: tendencia alcista detectada."
        )

    if "tendencia_bajista" in tipos_mercado:
        motivos.append(
            "Mercado: tendencia bajista detectada."
        )

    if "tendencia_fuerte" in tipos_mercado:
        motivos.append(
            "Mercado: tendencia fuerte detectada, "
            "sin ajuste automático."
        )

    if "tendencia_agotada" in tipos_mercado:
        motivos.append(
            "Mercado: tendencia agotada detectada, "
            "sin ajuste automático."
        )

    if "tendencia_debil" in tipos_mercado:
        motivos.append(
            "Mercado: tendencia débil detectada, "
            "sin ajuste automático."
        )

    if "tendencia_limpia" in tipos_mercado:
        motivos.append(
            "Mercado: tendencia limpia detectada, "
            "sin ajuste automático."
        )

    # ========================================================
    # RÉGIMEN Y RIESGO
    # ========================================================

    if "expansion_peligrosa" in tipos_mercado:
        motivos.append(
            "Mercado: expansión peligrosa detectada, "
            "sin ajuste automático."
        )

    if "rango_sucio" in tipos_mercado:
        motivos.append(
            "Mercado: rango sucio detectado, "
            "sin ajuste automático."
        )

    if "riesgo_mercado_alto" in tipos_mercado:
        motivos.append(
            "Mercado: riesgo general alto detectado, "
            "sin ajuste automático."
        )

    # ========================================================
    # SCORE DE MERCADO
    # ========================================================

    if "score_mercado_alto" in tipos_mercado:
        motivos.append(
            "Mercado: score alto detectado, "
            "sin ajuste automático."
        )

    if "score_mercado_bajo" in tipos_mercado:
        motivos.append(
            "Mercado: score bajo detectado, "
            "sin ajuste automático."
        )

    return {
        "ajuste": round(ajuste, 2),
        "motivos": motivos,
        "tipos_mercado": sorted(tipos_mercado),
        "total_evidencias": len(mercado_evidencias),
        "evidencias_validas": evidencias_validas,
        "modo": "DIAGNOSTICO",
    }

def evaluar_estrategia_decision(evidencia):
    """
    Evalúa la estrategia, el setup, las zonas y los riesgos estructurales.

    No decide la operación.
    No bloquea.
    No modifica la evidencia.
    Solo devuelve ajuste, motivos y familias detectadas.
    """

    patron = _txt(evidencia.get("patron", ""))
    tipo_setup = _txt(evidencia.get("tipo_setup", ""))
    subtipo_setup = _txt(evidencia.get("subtipo_setup", ""))
    accion_precio = _txt(evidencia.get("accion_precio", ""))
    riesgos_base = _txt(evidencia.get("riesgos_base", ""))
    fortalezas_base = _txt(evidencia.get("fortalezas_base", ""))

    ajuste = 0.0
    motivos = []
    familias_detectadas = []

    es_choch = (
        "choch" in patron
        or "choch" in tipo_setup
        or "choch" in subtipo_setup
    )

    if es_choch:
        familias_detectadas.append("CHOCH")

        if "choch_con_pa_a_favor" in subtipo_setup:
             motivos.append(
                 "Estrategia: CHOCH con PA a favor, sin ajuste automático."
             )
        if "choch_con_tendencia_debil" in riesgos_base:
            ajuste -= 5
            motivos.append("Estrategia: CHOCH con tendencia débil.")

        if "choch_sin_pa_valido" in riesgos_base:
            ajuste -= 4
            motivos.append("Estrategia: CHOCH sin PA válido.")

    es_pullback = (
        "pullback" in patron
        or "pullback" in tipo_setup
        or "pullback" in subtipo_setup
    )

    if es_pullback:
        familias_detectadas.append("PULLBACK")

        if "pullback_tendencia_insuficiente" in riesgos_base:
            ajuste -= 1
            motivos.append(
                "Estrategia: pullback con tendencia insuficiente; "
                "penalización estadística leve."
            )
        if "pullback_con_pa_y_tendencia" in fortalezas_base:
            ajuste += 1
            motivos.append(
                "Estrategia: pullback con PA y tendencia; "
                "bono moderado por muestra limitada."
            )

        if "pullback_balance_positivo" in subtipo_setup:
            motivos.append(
                "Estrategia: pullback con balance positivo, "
                "sin bono adicional para evitar duplicación."
            )

    es_sweep = (
        "sweep" in patron
        or "sweep" in tipo_setup
        or "sweep" in subtipo_setup
        or "liquidity" in patron
    )

    if es_sweep:
        familias_detectadas.append("SWEEP")

        if "sweep_sin_confirmacion_pa" in riesgos_base:
            motivos.append(
                "Estrategia: sweep sin confirmación PA, "
                "sin penalización automática."
            )

        if "sweep_con_confirmacion_pa_debil" in riesgos_base:
            motivos.append(
                "Estrategia: sweep con confirmación PA débil, "
                "sin penalización automática."
            )

        if "sweep_ruptura_confirmable" in subtipo_setup:
            motivos.append(
                "Estrategia: sweep con ruptura confirmable, "
                "sin bono automático."
            )
    if (
        "call_resistencia_sin_ruptura" in riesgos_base
        or "call_resistencia" in accion_precio
    ):
        motivos.append(
            "Estrategia: CALL cerca de resistencia sin ruptura, "
            "sin penalización automática."
        )

    if (
        "put_soporte_sin_ruptura" in riesgos_base
        or "put_soporte" in accion_precio
    ):
        motivos.append(
            "Estrategia: PUT cerca de soporte sin ruptura, "
            "sin penalización automática."
        )

    if (
        "reaccion_confirmada" in fortalezas_base
        or "zona_rechazo_confirmado" in subtipo_setup
    ):
        motivos.append(
            "Estrategia: reacción/zona confirmada, "
            "sin bono automático."
        )
    if "continuacion_tendencia_insuficiente" in riesgos_base:
        motivos.append(
            "Estrategia: continuación con tendencia insuficiente, "
            "sin penalización automática."
        )

    return {
        "ajuste": round(ajuste, 2),
        "motivos": motivos,
        "familias_detectadas": familias_detectadas,
    }


def calcular_confianza_cerebro(
    confianza_base,
    ajuste_aprendizaje,
    ajuste_price_action,
    ajuste_mercado,
    ajuste_estrategia,
    ajuste_ponderacion,
):
    """
    Calcula la confianza final del Cerebro Único
    y conserva el desglose completo de cada componente.

    Esta función no decide.
    Solamente calcula y registra.
    """

    confianza_base = _num(confianza_base, 50.0)
    ajuste_aprendizaje = _num(ajuste_aprendizaje, 0.0)
    ajuste_price_action = _num(ajuste_price_action, 0.0)
    ajuste_mercado = _num(ajuste_mercado, 0.0)
    ajuste_estrategia = _num(ajuste_estrategia, 0.0)
    ajuste_ponderacion = _num(ajuste_ponderacion, 0.0)

    ajuste_evidencias = (
        ajuste_price_action
        + ajuste_mercado
        + ajuste_estrategia
    )

    confianza_antes_ponderacion = (
        confianza_base
        + ajuste_aprendizaje
        + ajuste_evidencias
    )

    confianza_antes_ponderacion = round(
        max(0.0, min(100.0, confianza_antes_ponderacion)),
        2,
    )

    confianza_final = (
        confianza_antes_ponderacion
        + ajuste_ponderacion
    )

    confianza_final = round(
        max(0.0, min(100.0, confianza_final)),
        2,
    )

    auditoria_confianza = {
        "base": round(confianza_base, 2),
        "aprendizaje": round(ajuste_aprendizaje, 2),
        "price_action": round(ajuste_price_action, 2),
        "mercado": round(ajuste_mercado, 2),
        "estrategia": round(ajuste_estrategia, 2),
        "evidencias_total": round(ajuste_evidencias, 2),
        "ponderacion": round(ajuste_ponderacion, 2),
        "antes_ponderacion": confianza_antes_ponderacion,
        "total": confianza_final,
    }

    return {
        "confianza": confianza_final,
        "confianza_base": round(confianza_base, 2),
        "ajuste_aprendizaje": round(
            ajuste_aprendizaje,
            2,
        ),
        "ajuste_price_action": round(
            ajuste_price_action,
            2,
        ),
        "ajuste_mercado": round(
            ajuste_mercado,
            2,
        ),
        "ajuste_estrategia": round(
            ajuste_estrategia,
            2,
        ),
        "ajuste_evidencias": round(
            ajuste_evidencias,
            2,
        ),
        "ajuste_ponderacion": round(
            ajuste_ponderacion,
            2,
        ),
        "confianza_antes_ponderacion": (
            confianza_antes_ponderacion
        ),
        "auditoria_confianza": auditoria_confianza,
        "auditoria_confianza_legacy": auditoria_confianza,
    }

def clasificar_decision_estadistica_oficial(
    probabilidad,
    intervalo_inferior,
    intervalo_superior,
    muestra,
    confiabilidad,
    fuente_principal=None,
):
    """
    Clasifica la probabilidad histórica V3 para la decisión
    oficial del Cerebro Único.
    
    Esta función:
    - decide estadísticamente si una señal puede continuar;
    - no ejecuta operaciones;
    - no ejecuta protocolos;
    - no modifica el aprendizaje;
    - utiliza muestra y confiabilidad histórica.
    """

    probabilidad = _num(
        probabilidad,
        0.0,
    )

    intervalo_inferior = _num(
        intervalo_inferior,
        probabilidad,
    )

    intervalo_superior = _num(
        intervalo_superior,
        probabilidad,
    )

    try:
        muestra = int(
            float(
                muestra or 0
            )
        )
    except (TypeError, ValueError):
        muestra = 0

    confiabilidad = str(
        confiabilidad
        or "SIN_DATOS"
    ).upper().strip()

    fuente_principal = (
        fuente_principal
        if isinstance(
            fuente_principal,
            dict,
        )
        else {}
    )

    nivel = str(
        fuente_principal.get(
            "nivel",
            "",
        )
        or ""
    ).upper().strip()

    clave = str(
        fuente_principal.get(
            "clave",
            "",
        )
        or ""
    ).strip()

    # ========================================================
    # CONTRATO COMÚN DE AUDITORÍA
    # ========================================================

    datos_estadisticos = {
        "nivel": nivel,
        "clave": clave,
        "muestra": muestra,
        "confiabilidad": confiabilidad,
        "probabilidad": round(
            probabilidad,
            2,
        ),
        "intervalo_inferior": round(
            intervalo_inferior,
            2,
        ),
        "intervalo_superior": round(
            intervalo_superior,
            2,
        ),
    }


    # ========================================================
    # SIN FUENTE UTILIZABLE
    # ========================================================

    if (
        not fuente_principal
        or muestra <= 0
    ):
        return {
            "decision": "SIN_DATOS_ESTADISTICOS",
            "operar": False,
            "requiere_protocolo": False,
            "modo": "DIAGNOSTICO",
            "motivo": (
                "Sin fuente histórica principal utilizable."
            ),
            **datos_estadisticos,
        }

    # ========================================================
    # MUESTRA INSUFICIENTE
    # ========================================================

    if muestra < MIN_MUESTRA_PROBABILIDAD:
        return {
            "decision": (
                "NO_OPERAR_SOMBRA_"
                "MUESTRA_INSUFICIENTE"
            ),
            "operar": False,
            "requiere_protocolo": False,
            "modo": "DIAGNOSTICO",
            "motivo": (
                f"Probabilidad sombra "
                f"{probabilidad:.2f}%, pero muestra "
                f"{muestra} < "
                f"{MIN_MUESTRA_PROBABILIDAD}."
            ),
            **datos_estadisticos,
        }

    # ========================================================
    # CLASIFICACIÓN ESTADÍSTICA
    # ========================================================

    if (
        probabilidad
        >= UMBRAL_PROBABILIDAD_OPERAR
    ):
        decision = "OPERAR_SOMBRA"
        operar_sombra = True
        requiere_protocolo_sombra = False

    elif (
        probabilidad
        >= UMBRAL_PROBABILIDAD_PROTOCOLO
    ):
        decision = (
            "OPERAR_CON_PROTOCOLO_SOMBRA"
        )
        operar_sombra = True
        requiere_protocolo_sombra = True

    else:
        decision = "NO_OPERAR_SOMBRA"
        operar_sombra = False
        requiere_protocolo_sombra = False

    motivo = (
        f"Probabilidad sombra "
        f"{probabilidad:.2f}% | intervalo "
        f"{intervalo_inferior:.2f}%–"
        f"{intervalo_superior:.2f}% | "
        f"muestra {muestra} | "
        f"confiabilidad {confiabilidad}."
    )

    return {
        "decision": decision,
        "operar": operar_sombra,
        "requiere_protocolo": (
            requiere_protocolo_sombra
        ),
        "modo": "DIAGNOSTICO",
        "motivo": motivo,
        **datos_estadisticos,
    }

def evaluar_aptitud_entrada_directa(evidencia):
    """
    Evalúa si una señal ya autorizada estadísticamente
    puede ejecutarse DIRECTA.

    No decide si operar.
    No bloquea una señal.
    Solo determina si la ejecución necesita protocolo técnico.
    """

    evidencia = (
        evidencia
        if isinstance(evidencia, dict)
        else {}
    )

    subtipo_setup = _txt(
        evidencia.get("subtipo_setup", "")
    )

    modo_entrada_setup = _txt(
        evidencia.get("modo_entrada_setup", "")
    )

    pa_tipo = _txt(
        evidencia.get("pa_tipo", "")
    )

    requiere_ruptura = bool(
        evidencia.get(
            "requiere_ruptura_setup",
            False,
        )
    )

    requiere_confirmacion = bool(
        evidencia.get(
            "requiere_confirmacion_setup",
            False,
        )
    )

    riesgo_critico = bool(
        evidencia.get(
            "riesgo_estructural_critico_setup",
            False,
        )
    )

    ruptura_confirmada = bool(
        evidencia.get(
            "ruptura_confirmada",
            False,
        )
    )

    motivos = []

    # ========================================================
    # CONDICIONES QUE OBLIGAN A USAR PROTOCOLO
    # ========================================================

    if (
        requiere_ruptura
        and not ruptura_confirmada
    ):
        motivos.append(
            "Setup requiere ruptura pendiente."
        )

    if requiere_confirmacion:
        motivos.append(
            "Setup requiere confirmación pendiente."
        )

    if riesgo_critico:
        motivos.append(
            "Riesgo estructural crítico presente."
        )

    if subtipo_setup == "zona_sin_ruptura":
        motivos.append(
            "Zona sin ruptura requiere validación técnica."
        )

    if pa_tipo == "sin_contexto_claro":
        motivos.append(
            "Price Action sin contexto claro."
        )

    if (
        "esperar" in modo_entrada_setup
        or "no_operar" in modo_entrada_setup
        or "cancelar" in modo_entrada_setup
    ):
        motivos.append(
            "Modo de setup no autoriza entrada inmediata."
        )

    if motivos:
        return {
            "apta": False,
            "motivos": motivos,
        }

    # ========================================================
    # EVIDENCIA POSITIVA DE ENTRADA DIRECTA
    # ========================================================

    pa_claro = pa_tipo not in {
        "",
        "sin_contexto_claro",
    }

    modo_directo = (
        "directa" in modo_entrada_setup
    )

    estructura_resuelta = (
        ruptura_confirmada
        or pa_claro
        or modo_directo
    )

    if not estructura_resuelta:
        return {
            "apta": False,
            "motivos": [
                "No existe confirmación técnica suficiente "
                "para justificar entrada directa."
            ],
        }

    return {
        "apta": True,
        "motivos": [
            "Estructura técnica apta para entrada directa."
        ],
    }
def convertir_decision_v3_a_oficial(
    resultado_decision_estadistica,
    evidencia=None,
):
    """
    Convierte la clasificación estadística V3 al contrato
    operativo oficial.

    La estadística decide si la señal queda autorizada.

    La estructura técnica decide solamente si esa autorización
    puede ejecutarse DIRECTA o debe pasar por PROTOCOLO.

    Una señal autorizada nunca se convierte en NO_OPERAR
    únicamente por fallar la aptitud de entrada directa.
    """

    resultado = (
        resultado_decision_estadistica
        if isinstance(
            resultado_decision_estadistica,
            dict,
        )
        else {}
    )

    evidencia = (
        evidencia
        if isinstance(evidencia, dict)
        else {}
    )

    decision_estadistica = str(
        resultado.get(
            "decision",
            "SIN_DATOS",
        )
        or "SIN_DATOS"
    ).upper().strip()

    motivo_estadistico = str(
        resultado.get(
            "motivo",
            "",
        )
        or ""
    ).strip()

    nivel = str(
        resultado.get(
            "nivel",
            "",
        )
        or ""
    ).upper().strip()

    protocolo_sugerido = _txt(
        evidencia.get(
            "protocolo_sugerido",
            "",
        )
    )

    clave = str(
        resultado.get(
            "clave",
            "",
        )
        or ""
    ).strip()

    muestra = int(
        _num(
            resultado.get(
                "muestra",
                0,
            ),
            0,
        )
    )

    confiabilidad = str(
        resultado.get(
            "confiabilidad",
            "SIN_DATOS",
        )
        or "SIN_DATOS"
    ).upper().strip()

    # ========================================================
    # D7.1 — BLOQUEO OFICIAL PROTOCOLO_CHOCH
    # ========================================================
    #
    # D6.4 habia promovido CHOCH PREMIUM a entrada DIRECTA
    # para evitar la degradacion temporal del protocolo.
    #
    # Validacion independiente posterior:
    #
    # PROTOCOLO_CHOCH promovido por D6.4:
    #   7 operaciones | 2W / 5L | 28.57%
    #
    # La ventaja observada durante el descubrimiento de D6.4
    # no generalizo fuera de muestra.
    #
    # Contrato D7.1:
    # - Solo actua sobre CHOCH ya autorizado estadisticamente
    #   cuyo protocolo real es PROTOCOLO_CHOCH.
    # - PREMIUM y NO PREMIUM quedan bloqueados.
    # - No afecta CHOCH asociados a otros protocolos.
    # - No modifica RUPTURA_RESISTENCIA / F4.3.
    # - No modifica D6.6 CORE4.
    # ========================================================

    es_choch_autorizado = (
        decision_estadistica
        in {
            "OPERAR_SOMBRA",
            "OPERAR_CON_PROTOCOLO_SOMBRA",
        }
        and protocolo_sugerido
        == "protocolo_choch"
    )

    if es_choch_autorizado:
        return {
            "decision": "NO_OPERAR",
            "decision_legacy": "NO_OPERAR",
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": False,

            "directa_motivos_tecnicos": [
                (
                    "D7.1: PROTOCOLO_CHOCH bloqueado "
                    "tras fallar generalizacion independiente."
                )
            ],

            "motivo": (
                "D7.1: autorizacion estadistica anulada "
                "para PROTOCOLO_CHOCH. La promocion directa "
                "de D6.4 no generalizo fuera de muestra. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # D7.9 — CHOCH ALCISTA_NORMAL RSI >= 60
    # ========================================================
    #
    # Evidencia prospectiva acumulada D7.7 + D7.8:
    #
    # CHOCH + ALCISTA_NORMAL + RSI >= 60:
    #   5 operaciones | 0W / 5L | 0.00% | -125.00
    #
    # Distribución:
    #   D7.7: 1 operación  | 0W / 1L
    #   D7.8: 4 operaciones | 0W / 4L
    #
    # Contrato D7.9:
    # - Solo actúa sobre autorización estadística V3.
    # - Solo CHOCH alcista.
    # - Solo estado_tendencia ALCISTA_NORMAL.
    # - Solo RSI >= 60.
    # - No bloquea ALCISTA_FUERTE.
    # - No bloquea ALCISTA_DEBIL.
    # - No bloquea ALCISTA_NORMAL con RSI < 60.
    # - No modifica CORE4, D7.5 ni otras estrategias.
    # - No abre SUCIO / CAOTICO.
    #
    # Regla descubierta sobre muestra previa; requiere
    # validación prospectiva independiente.
    # ========================================================

    patron_d79 = _txt(
        evidencia.get(
            "patron",
            "",
        )
    )

    estado_tendencia_d79 = _txt(
        evidencia.get(
            "estado_tendencia",
            "",
        )
    )

    rsi_d79 = _num(
        evidencia.get(
            "rsi",
            0,
        ),
        0.0,
    )

    es_d79_choch_normal_rsi60 = (
        decision_estadistica
        in {
            "OPERAR_SOMBRA",
            "OPERAR_CON_PROTOCOLO_SOMBRA",
        }
        and patron_d79
        == "choch alcista"
        and estado_tendencia_d79
        == "alcista_normal"
        and rsi_d79 >= 60.0
    )

    if es_d79_choch_normal_rsi60:
        return {
            "decision": "NO_OPERAR",
            "decision_legacy": "NO_OPERAR",
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": False,

            "directa_motivos_tecnicos": [
                (
                    "D7.9: CHOCH alcista bloqueado "
                    "con tendencia ALCISTA_NORMAL "
                    "y RSI >= 60."
                )
            ],

            "motivo": (
                "D7.9: autorizacion estadistica anulada "
                "para CHOCH alcista con "
                "ALCISTA_NORMAL y RSI >= 60. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # D7.13C — CHOCH INVALIDADO POR TENDENCIA SUCIA
    # ========================================================
    #
    # Evidencia histórica V3:
    #   50 operaciones | 24W / 26L | 48.00% | -139.25
    #
    # Todas:
    #   core4_rescate = False
    #
    # Contrato:
    # - Solo autorizaciones estadísticas V3.
    # - Solo CHOCH alcista.
    # - Solo invalidación explícita de mercado.
    # - Solo motivo "tendencia sucia ... CHOCH ... bloqueado".
    # - No convierte validacion_mercado_ok=False en veto global.
    # - No modifica CORE4 ni otros patrones/motivos.
    # ========================================================

    patron_d713c = _txt(
        evidencia.get(
            "patron",
            "",
        )
    )

    validacion_mercado_d713c = evidencia.get(
        "validacion_mercado_ok",
        None,
    )

    razon_validacion_d713c = _txt(
        evidencia.get(
            "razon_validacion_mercado",
            "",
        )
    )

    es_d713c_choch_tendencia_sucia = (
        decision_estadistica
        in {
            "OPERAR_SOMBRA",
            "OPERAR_CON_PROTOCOLO_SOMBRA",
        }
        and patron_d713c == "choch alcista"
        and validacion_mercado_d713c is False
        and "tendencia sucia" in razon_validacion_d713c
        and "choch" in razon_validacion_d713c
        and "bloqueado" in razon_validacion_d713c
    )

    if es_d713c_choch_tendencia_sucia:
        return {
            "decision": "NO_OPERAR",
            "decision_legacy": "NO_OPERAR",
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,
            "directa_aptitud_tecnica": False,

            "directa_motivos_tecnicos": [
                (
                    "D7.13C: CHOCH alcista invalidado "
                    "por tendencia sucia."
                )
            ],

            "motivo": (
                "D7.13C: autorizacion estadistica anulada "
                "para CHOCH alcista con invalidacion explicita "
                "de mercado por tendencia sucia. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # D7.17 — CHOCH V3 CONDICIONADO CONTRA TENDENCIA
    # ========================================================
    #
    # Evidencia prospectiva bajo la ruta:
    #   CHOCH alcista
    #   + OPERAR_CON_PROTOCOLO_SOMBRA
    #   + validacion_mercado_ok = False
    #   + "CHOCH contra tendencia bloqueado"
    #
    # Resultado observado:
    #   5 ops | 1W / 4L | PNL -79.00
    #
    # Contrato:
    # - Solo autorización V3 condicionada.
    # - Solo CHOCH alcista.
    # - Solo invalidación técnica exacta contra tendencia.
    # - No convierte validacion_mercado_ok=False en veto global.
    # - No modifica CORE4 ni otros patrones.
    # ========================================================

    es_d717_choch_contra_tendencia = (
        decision_estadistica
        == "OPERAR_CON_PROTOCOLO_SOMBRA"
        and patron_d713c
        == "choch alcista"
        and validacion_mercado_d713c is False
        and razon_validacion_d713c
        == "choch contra tendencia bloqueado"
    )

    if es_d717_choch_contra_tendencia:
        return {
            "decision": "NO_OPERAR",
            "decision_legacy": "NO_OPERAR",
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,
            "directa_aptitud_tecnica": False,

            "directa_motivos_tecnicos": [
                (
                    "D7.17: CHOCH alcista condicionado "
                    "invalidado por estar contra tendencia."
                )
            ],

            "motivo": (
                "D7.17: autorizacion V3 condicionada anulada "
                "para CHOCH alcista con invalidacion tecnica "
                "exacta contra tendencia. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # D7.5 — REACCION_ZONA EN TENDENCIA ALCISTA → DIRECTA
    # ========================================================
    #
    # Evidencia temporal acumulada:
    #
    # OOS anterior:
    #   62 señales | 39W / 23L | 62.90%
    #
    # Histórico limpio:
    #   8 señales | 7W / 1L | 87.50%
    #
    # OOS D55:
    #   36 señales | 24W / 12L | 66.67%
    #
    # OOS3:
    #   5 señales | 3W / 2L | 60.00%
    #
    # Combinado:
    #   111 señales | 73W / 38L | 65.77%
    #
    # Por ruta previa:
    #   DIRECTA:    5  | 3W / 2L   | 60.00%
    #   PROTOCOLO: 19  | 13W / 6L  | 68.42%
    #   RECHAZADA: 87  | 57W / 30L | 65.52%
    #
    # Fuera de TENDENCIA_ALCISTA:
    #   29 señales | 12W / 17L | 41.38%
    #
    # Contrato D7.5:
    # - Solo REACCION_ZONA.
    # - Solo TENDENCIA_ALCISTA.
    # - Solo mercado LIMPIO o NORMAL.
    # - Solo setups cuyo modo técnico ya es DIRECTA.
    # - No elimina un protocolo exigido por V3.
    # - Nunca habilita SUCIO / CAOTICO.
    # - No modifica D7.1, D6.6 ni F4.3.
    # ========================================================

    estrategia_d75 = _txt(
        evidencia.get(
            "estrategia",
            "",
        )
        or evidencia.get(
            "patron",
            "",
        )
    )

    familia_d75 = _txt(
        evidencia.get(
            "familia_setup",
            "",
        )
    )

    mercado_d75 = _txt(
        evidencia.get(
            "mercado",
            "",
        )
        or evidencia.get(
            "tipo_mercado",
            "",
        )
    )

    calidad_mercado_d75 = _txt(
        evidencia.get(
            "calidad_mercado",
            "",
        )
    )

    modo_entrada_d75 = _txt(
        evidencia.get(
            "modo_entrada_setup",
            "",
        )
    )

    # ========================================================
    # D7.7B — D7.5 NO PUEDE RESCATAR MERCADO INVALIDADO
    # ========================================================
    #
    # LIVE prospectivo mostró degradación clara cuando
    # validar_estrategia_por_mercado() marcaba explícitamente
    # la señal como no válida.
    #
    # Importante:
    # - Esto NO crea un veto global.
    # - Solo impide que la excepción D7.5 rescate una señal
    #   que el mercado declaró explícitamente inválida.
    # - Si el campo no existe (replay histórico antiguo),
    #   D7.5 mantiene comportamiento compatible.

    validacion_mercado_d77 = evidencia.get(
        "validacion_mercado_ok",
        None,
    )

    es_reaccion_zona_d75 = (
        familia_d75 == "reaccion_zona"
        or protocolo_sugerido == "protocolo_reaccion_zona"
        or "reaccion compradora" in estrategia_d75
        or "reaccion vendedora" in estrategia_d75
    )

    # ========================================================
    # D7.15 — D7.5 NO RESCATA RECHAZO ESTADISTICO V3
    # ========================================================
    #
    # Validacion PRACTICE posterior al freeze D7.5:
    #
    # NO_OPERAR_SOMBRA rescatado por D7.5:
    #   19 ops | 10W / 9L | 52.63% | PNL -12.25
    #
    # V3 ya autorizado y promovido por D7.5:
    #   3 ops | 2W / 1L | 66.67% | PNL +17.25
    #
    # Contrato:
    # - D7.5 ya NO revive un rechazo estadistico V3.
    # - Solo puede promover OPERAR_SOMBRA ya autorizado por V3.
    # - OPERAR_CON_PROTOCOLO_SOMBRA conserva su protocolo.
    # - No modifica CORE4 ni otras autoridades.
    # ========================================================

    cumple_d75 = (
        es_reaccion_zona_d75
        and decision_estadistica
        == "OPERAR_SOMBRA"
        and mercado_d75 == "tendencia_alcista"
        and calidad_mercado_d75
        in {
            "limpio",
            "normal",
        }
        and modo_entrada_d75 == "directa"

        # D7.7B:
        # una invalidacion tecnica explicita impide SOLO
        # el rescate extraordinario de D7.5.
        and validacion_mercado_d77 is not False
    )

    # ========================================================
    # STEP 7 LIVE SHADOW — DIAGNOSTICO D7.5
    # ========================================================
    # Telemetria pura. No modifica ninguna condicion,
    # decision, protocolo ni modo de ejecucion.
    evidencia["_d75_diagnostico_previo"] = {
        "d75_alcanzado": True,
        "d75_es_reaccion_zona": bool(es_reaccion_zona_d75),
        "d75_v3_operar_sombra": bool(
            decision_estadistica == "OPERAR_SOMBRA"
        ),
        "d75_tendencia_alcista": bool(
            mercado_d75 == "tendencia_alcista"
        ),
        "d75_mercado_limpio_normal": bool(
            calidad_mercado_d75 in {"limpio", "normal"}
        ),
        "d75_modo_directa": bool(
            modo_entrada_d75 == "directa"
        ),
        "d75_validacion_mercado": bool(
            validacion_mercado_d77 is not False
        ),
        "d75_cumple": bool(cumple_d75),
    }

    if cumple_d75:
        return {
            "decision": "OPERAR",
            "decision_legacy": (
                "OPERAR_DIRECTO_O_CONFIRMADO"
            ),
            "operar": True,
            "requiere_protocolo": False,
            "modo_ejecucion": "DIRECTA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "D7_5_REACCION_ZONA_ALCISTA"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": True,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": True,

            "directa_motivos_tecnicos": [
                (
                    "D7.5: REACCION_ZONA en "
                    "TENDENCIA_ALCISTA con mercado "
                    "LIMPIO/NORMAL y modo técnico DIRECTA."
                )
            ],

            "directa_ruta_validada": True,

            "motivo": (
                "D7.5: REACCION_ZONA autorizada para "
                "entrada directa por ventaja consistente "
                "en cuatro periodos temporales. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # D6.6 — RESCATE CORE4 DIRECTO
    # ========================================================
    #
    # Solo rescata señales que el V3 estadístico habría
    # rechazado, pero que pertenecen a patrones robustos
    # repetidos en dos OOS independientes.
    #
    # CORE4 + modo DIRECTA:
    #
    # OOS anterior:
    #   58 | 43W / 15L | 74.14%
    #
    # OOS nuevo:
    #   39 | 26W / 13L | 66.67%
    #
    # Combinado:
    #   97 | 69W / 28L | 71.13%
    #
    # No rescata:
    # - ESPERAR_RUPTURA
    # - mercado SUCIO
    # - mercado CAOTICO
    # ========================================================

    tipo_setup_core4 = _txt(
        evidencia.get(
            "tipo_setup",
            "",
        )
    )

    calidad_setup_core4 = _txt(
        evidencia.get(
            "calidad_setup",
            "",
        )
    )

    subtipo_setup_core4 = _txt(
        evidencia.get(
            "subtipo_setup",
            "",
        )
    )

    pa_core4 = _txt(
        evidencia.get(
            "pa_tipo",
            "",
        )
        or evidencia.get(
            "pa_profesional",
            "",
        )
        or evidencia.get(
            "tipo_pa_profesional",
            "",
        )
    )

    direccion_core4 = _txt(
        evidencia.get(
            "direccion",
            "",
        )
    )

    estrategia_core4 = _txt(
        evidencia.get(
            "estrategia",
            "",
        )
        or evidencia.get(
            "patron",
            "",
        )
    )

    modo_entrada_core4 = _txt(
        evidencia.get(
            "modo_entrada_setup",
            "",
        )
    )

    calidad_mercado_core4 = _txt(
        evidencia.get(
            "calidad_mercado",
            "",
        )
    )

    tipo_mercado_core4 = _txt(
        evidencia.get(
            "tipo_mercado",
            "",
        )
    )

    rsi_core4 = _num(
        evidencia.get(
            "rsi",
            0.0,
        ),
        0.0,
    )

    puntaje_core4 = _num(
        evidencia.get(
            "puntaje",
            0.0,
        ),
        0.0,
    )

    ema_bajista_core4 = bool(
        evidencia.get(
            "ema_bajista",
            False,
        )
    )

    estado_tendencia_core4 = _txt(
        evidencia.get(
            "estado_tendencia",
            "",
        )
    )

    # ========================================================
    # D7.8 — R4 NO RESCATA PULLBACK CON FILTRO REFORZADO
    # ========================================================
    #
    # Evidencia prospectiva D7.7:
    # este subtipo de R4 degradó claramente el resultado.
    #
    # Importante:
    # - NO bloquea todos los pullback bajistas.
    # - NO elimina R4 completo.
    # - NO crea un veto fuera del Cerebro.
    # - Solo retira esta ruta del rescate R4.

    razon_validacion_mercado_core4 = _txt(
        evidencia.get(
            "razon_validacion_mercado",
            "",
        )
    )
    razon_zona_sr_core4 = _txt(
        evidencia.get(
            "razon_zona_sr",
            "",
        )
    )

    accion_precio_core4 = _txt(
        evidencia.get(
            "accion_precio",
            "",
        )
    )

    activo_debil_core4 = bool(
        evidencia.get(
            "activo_bloqueable_historico",
            False,
        )
    )

    memoria_permite_core4 = evidencia.get(
        "memoria_permite",
        True,
    )

    # ========================================================
    # CORE4 — INVALIDACIONES DURAS
    # ========================================================
    #
    # Evidencia prospectiva R8:
    # los rescates CORE4 que sobreescribieron estas
    # invalidaciones concentraron el deterioro observado.
    #
    # No se bloquea CORE4 completo.
    # No se bloquea validacion_mercado_ok=False de forma global.
    # No se bloquea cualquier fallo SR.
    #
    # Solo se impide que CORE4 rescate estos casos concretos.
    core4_invalidacion_dura = (
        activo_debil_core4

        or memoria_permite_core4 is False

        or razon_validacion_mercado_core4
        == "rango sucio: señal bloqueada"

        or razon_zona_sr_core4
        == (
            "zona bloqueada: mercado delicado "
            "requiere mejor confirmación"
        )
    )
    core4_r1 = (
        tipo_setup_core4 == "indefinido"
        and calidad_setup_core4 == "premium"
    )

    # ========================================================
    # D7.18 — R2 RESPETA CONTRATO ORIGINAL DEL PULLBACK CALL
    # ========================================================
    #
    # CORE4 R2 fue validado cuando "pullback alcista a EMA"
    # solo podía nacer con el filtro técnico completo del
    # generador original.
    #
    # Al ampliar posteriormente motor_estrategias.py para que
    # el Cerebro recibiera señales más amplias, R2 empezó a
    # rescatar también pullbacks que nunca formaron parte de
    # su población OOS original.
    #
    # Esta protección NO restringe R2 globalmente.
    # Solo restaura el contrato original cuando la estrategia
    # concreta es "pullback alcista a EMA".
    # ========================================================

    core4_r2_base = (
        direccion_core4 == "call"
        and pa_core4
        == "rechazo_comprador_confirmado"
    )

    ema_alcista_core4 = bool(
        evidencia.get(
            "ema_alcista",
            False,
        )
    )

    cerca_resistencia_core4 = bool(
        evidencia.get(
            "cerca_resistencia",
            False,
        )
    )

    posicion_rango_core4 = _num(
        evidencia.get(
            "posicion_rango",
            0.5,
        ),
        0.5,
    )

    vela_climax_alcista_core4 = bool(
        evidencia.get(
            "vela_climax_alcista",
            False,
        )
    )

    rechazo_bajista_real_core4 = bool(
        evidencia.get(
            "rechazo_bajista_real",
            False,
        )
    )

    presion_corta_core4 = _txt(
        evidencia.get(
            "presion_corta",
            "",
        )
    )

    direccion_presion_core4 = _txt(
        evidencia.get(
            "direccion_presion",
            "",
        )
    )

    rechazo_contexto_core4 = _num(
        evidencia.get(
            "rechazo_contexto",
            0,
        ),
        0.0,
    )

    patron_vela_contexto_core4 = _num(
        evidencia.get(
            "patron_vela_contexto",
            0,
        ),
        0.0,
    )

    nombre_patron_vela_core4 = _txt(
        evidencia.get(
            "nombre_patron_vela",
            "",
        )
    )

    patron_call_ok_core4 = bool(
        evidencia.get(
            "patron_call_ok",
            False,
        )
    )

    fuerza_ultima_core4 = _num(
        evidencia.get(
            "fuerza_ultima",
            0.0,
        ),
        0.0,
    )

    ultima_open_core4 = _num(
        evidencia.get(
            "ultima_open",
            0.0,
        ),
        0.0,
    )

    ultima_close_core4 = _num(
        evidencia.get(
            "ultima_close",
            0.0,
        ),
        0.0,
    )

    core4_r2_pullback_alcista_contrato = (
        ema_alcista_core4
        and tipo_mercado_core4
        == "tendencia_alcista"
        and calidad_mercado_core4
        in {
            "limpio",
            "normal",
        }
        and estado_tendencia_core4.startswith(
            "alcista"
        )
        and 42.0 <= rsi_core4 <= 58.0
        and not cerca_resistencia_core4
        and posicion_rango_core4 <= 0.72
        and not vela_climax_alcista_core4
        and not rechazo_bajista_real_core4
        and presion_corta_core4
        in {
            "alcista",
            "neutra",
        }
        and (
            rechazo_contexto_core4 == 1.0
            or patron_vela_contexto_core4 == 1.0
            or patron_call_ok_core4
            or direccion_presion_core4
            in {
                "alcista",
                "compra",
            }
        )
        and not (
            fuerza_ultima_core4 >= 0.78
            and ultima_close_core4 > ultima_open_core4
            and posicion_rango_core4 >= 0.65
        )
    )

    core4_r2 = (
        core4_r2_base
        and (
            estrategia_core4
            != "pullback alcista a ema"
            or core4_r2_pullback_alcista_contrato
        )
    )

    # ========================================================
    # D7.19 — CORE4 R1/R2 NO RESCATAN ENVOLVENTE
    # ========================================================
    #
    # Evidencia vigente tras excluir R4 D7.16 obsoleto:
    #   3 operaciones | 0W / 3L | PNL -75.00
    #
    # Casos:
    # - R1 a favor de tendencia: 1L
    # - R1 contra tendencia:     1L
    # - R2 contra tendencia:     1L
    #
    # No bloquea envolventes globalmente.
    # No modifica R4 ni R6.
    # Solo impide que CORE4 R1/R2 reviva un NO_OPERAR_SOMBRA
    # cuando el patrón de vela detectado es una envolvente.
    # ========================================================

    core4_invalidacion_r1_r2_envolvente = (
        (core4_r1 or core4_r2)
        and "envolvente" in nombre_patron_vela_core4
    )

    core4_r4 = (
        estrategia_core4
        == "pullback bajista a ema"
        and calidad_setup_core4
        == "premium"

        # D7.12:
        # Al ampliar deliberadamente motor_estrategias.py,
        # el antiguo contrato técnico de este pullback dejó
        # de actuar antes del Cerebro.
        #
        # R4 conserva ahora esa protección dentro de la
        # autoridad correcta, sin volver a estrechar el
        # generador.
        and ema_bajista_core4
        and tipo_mercado_core4
        == "tendencia_bajista"
        and estado_tendencia_core4
        in {
            "bajista_normal",
            "bajista_fuerte",
        }
        and puntaje_core4 >= 18.0
        and (
            estado_tendencia_core4
            == "bajista_fuerte"
            or puntaje_core4 >= 20.0
        )
        and 40.0 <= rsi_core4 <= 64.0

        # D7.8 / D7.16:
        # estas variantes pierden permiso de rescate R4.
        #
        # D7.16:
        # validar_estrategia_por_mercado() retorna antes en
        # TENDENCIA_SUCIA, por lo que esa señal nunca alcanza
        # el filtro reforzado inferior. La ruta prospectiva
        # observada bajo el contrato actual:
        #   6 ops | 2W / 4L | PNL -58.75
        and razon_validacion_mercado_core4
        not in {
            "pullback bajista permitido con filtro reforzado",
            "tendencia sucia: pullback bajista permitido con puntaje alto",
        }
    )

    core4_r6 = (
        estrategia_core4
        in {
            "continuacion bajista con tendencia",
            "continuación bajista con tendencia",
        }
        and pa_core4
        == "impulso_bajista_fuerte"
    )

    # ========================================================
    # CORE4 — INVALIDACIÓN SELECTIVA R6
    # ========================================================
    #
    # No se elimina R6 completo.
    # Solo pierde permiso de rescate cuando coinciden:
    # - probabilidad V3 < 50
    # - soporte cerca
    # - sin ruptura confirmada
    # ========================================================

    probabilidad_core4 = _num(
        resultado.get(
            "probabilidad",
            0.0,
        ),
        0.0,
    )

    core4_invalidacion_r6_sr = (
        core4_r6
        and probabilidad_core4 < 50.0
        and (
            razon_zona_sr_core4
            == "put bloqueado: soporte cerca sin ruptura confirmada"
            or accion_precio_core4
            == "put_soporte_cerca_sin_ruptura"
        )
    )

    core4_invalidacion_r1_vendedor_debil = (
        core4_r1
        and estrategia_core4
        in {
            "reacción vendedora en resistencia",
            "reaccion vendedora en resistencia",
        }
        and estado_tendencia_core4
        in {
            "alcista_debil",
            "bajista_debil",
            "indefinida",
        }
    )

    # D7.21 - R1 NO RESCATA ZONA_GENERICA
    # Evidencia multiventana ZONA_GENERICA: 16 ops | 6W/10L | 37.50%.
    # En fresco, los 2 casos directos fueron 0W/2L y ambos fueron
    # rescates R1 de un NO_OPERAR_SOMBRA del V3.
    # Solo retira esa combinacion; R1 conserva el resto de su autoridad.
    core4_invalidacion_r1_zona_generica = (
        core4_r1
        and subtipo_setup_core4 == "zona_generica"
    )

    # D7.25 - R1 NO RESCATA EN MERCADO RANGO
    # Evidencia multiventana post-D7.24:
    # - rescates R1 en TENDENCIA_ALCISTA: 16 | 12W/4L | 75.00%
    # - rescates R1 en TENDENCIA_BAJISTA: 39 | 26W/13L | 66.67%
    # - rescates R1 en RANGO:              3 |  0W/3L |  0.00%
    #
    # Universo R1-like completo en RANGO:
    # 54 señales | 26W/28L | 48.15%, por debajo de break-even.
    #
    # Solo retira autoridad extraordinaria de rescate R1 cuando
    # el V3 estadístico ya decidió NO_OPERAR_SOMBRA en un mercado RANGO.
    # Conserva expresamente R1+R2 cuando R2 debe pasar por
    # PROTOCOLO_RUPTURA_RESISTENCIA.
    # No bloquea RANGO globalmente ni modifica R4/R6.
    core4_invalidacion_r1_mercado_rango = (
        core4_r1
        and tipo_mercado_core4 == "rango"
        and not (
            core4_r2
            and protocolo_sugerido
            == "protocolo_ruptura_resistencia"
        )
    )

    # D7.22 - R1 NO RESCATA CONTRADICCION_PA
    # Evidencia multiventana: 11 rescates R1 con contradiccion PA,
    # 4W/7L = 36.36%. La evidencia PA se conserva; solo pierde
    # autoridad extraordinaria de rescate sobre NO_OPERAR_SOMBRA.
    pa_evidencias_core4 = evidencia.get("pa_evidencias", [])
    if not isinstance(pa_evidencias_core4, list):
        pa_evidencias_core4 = []

    core4_contradiccion_pa = any(
        isinstance(ev, dict)
        and _txt(ev.get("tipo", "")) == "contradiccion_pa"
        for ev in pa_evidencias_core4
    )

    core4_invalidacion_r1_contradiccion_pa = (
        core4_r1
        and core4_contradiccion_pa
    )

    # D7.24 - R1 NO RESCATA RECHAZO VENDEDOR PUT DEBIL/AGOTADO
    # Evidencia multiventana bajo D7.22:
    #   5 rescates R1 operados | 0W / 5L
    #   FRESCO: 1L
    #   D55:    1L
    #   OOS3:   3L
    #
    # Contrato quirurgico:
    # - solo fuente principal exacta
    #   PA_DIRECCION|RECHAZO_VENDEDOR_CONFIRMADO|PUT;
    # - solo PUT con soporte cercano sin ruptura o absorcion compradora;
    # - solo R1;
    # - invalida si la tendencia es BAJISTA_AGOTADA
    #   o BAJISTA_FUERTE,
    #   o si PA detecta IMPULSO_BAJISTA_AGOTANDOSE.
    #
    # No toca autorizaciones estadisticas normales/protocolo.
    # No modifica R2, R4 ni R6.
    core4_impulso_bajista_agotandose = any(
        isinstance(ev, dict)
        and _txt(ev.get("tipo", ""))
        == "impulso_bajista_agotandose"
        for ev in pa_evidencias_core4
    )

    core4_invalidacion_r1_rechazo_vendedor_put_debil = (
        core4_r1
        and direccion_core4 == "put"
        and str(clave or "").upper().strip()
        == "PA_DIRECCION|RECHAZO_VENDEDOR_CONFIRMADO|PUT"
        and accion_precio_core4
        in {
            "put_soporte_cerca_sin_ruptura",
            "absorcion_compradora",
        }
        and (
            estado_tendencia_core4
            in {
                "bajista_agotada",
                "bajista_fuerte",
            }
            or core4_impulso_bajista_agotandose
        )
    )

    # ========================================================
    # D7.20 — R2 SOLO PIERDE AUTORIDAD DE RESCATE
    # ========================================================
    #
    # Evidencia prospectiva independiente:
    #
    # 2026-09-02 a 2026-09-08:
    #   R2 solo: 28 ops | 14W / 14L | PNL -50.50
    #
    # 2026-09-15 a 2026-09-17:
    #   R2 solo: 12 ops | 4W / 8L | PNL -115.25
    #
    # Combinado:
    #   40 ops | 18W / 22L | PNL -165.75
    #
    # En cambio R1+R2:
    #   10 ops | 8W / 2L | PNL +121.25
    #
    # No bloquea R2 como evidencia.
    # No modifica R1, R4 ni R6.
    # Solo impide que R2, por sí solo, sobreescriba
    # un NO_OPERAR_SOMBRA del V3 estadístico.
    # ========================================================

    core4_invalidacion_r2_solo = (
        core4_r2
        and not core4_r1
    )

    # ========================================================
    # 9X36-H — R1+R2 NO RESCATA EN BAJISTA_DEBIL
    # ========================================================
    #
    # Evidencia cronologica ejecutada:
    #
    # AGOSTO:
    #   3 casos | 0W / 3L | 0.00%
    #
    # SEPTIEMBRE:
    #   8 casos | 3W / 5L | 37.50%
    #
    # Combinado:
    #   11 casos | 3W / 8L | 27.27%
    #
    # Al retirar exclusivamente este contexto:
    # - R1+R2 retenido: 34 casos | 22W / 12L | 64.71%
    # - CORE4 agosto:  60.00%
    # - CORE4 septiembre ejecutado: 61.82%
    #
    # Contrato:
    # - solo aplica cuando R1 y R2 coinciden;
    # - solo estado_tendencia BAJISTA_DEBIL;
    # - no modifica R1 solo, R2 solo, R4 ni R6;
    # - no modifica protocolo, timing ni thresholds.
    # ========================================================

    core4_invalidacion_r1_r2_bajista_debil = (
        core4_r1
        and core4_r2
        and estado_tendencia_core4
        == "bajista_debil"
    )

    # ========================================================
    # 9X36-M — R6 SOLO PIERDE AUTORIDAD PRODUCTIVA
    # ========================================================
    #
    # Evidencia historica deduplicada bajo contrato actual:
    #   12 eventos unicos | 5W / 7L | 41.67%
    #
    # Observado en multiples ventanas y estados de tendencia:
    # - BAJISTA_NORMAL
    # - BAJISTA_FUERTE
    # - BAJISTA_DEBIL
    #
    # Contrato:
    # - solo bloquea R6 cuando aparece sin R1/R2/R4;
    # - no modifica R1, R2, R4 ni combinaciones mixtas;
    # - no modifica timing, protocolo ni thresholds.
    # ========================================================

    core4_invalidacion_r6_solo = (
        core4_r6
        and not core4_r1
        and not core4_r2
        and not core4_r4
    )

    core4_invalidacion_selectiva = (
        core4_invalidacion_r6_sr
        or core4_invalidacion_r1_vendedor_debil
        or core4_invalidacion_r1_zona_generica
        or core4_invalidacion_r1_mercado_rango
        or core4_invalidacion_r1_contradiccion_pa
        or core4_invalidacion_r1_rechazo_vendedor_put_debil
        or core4_invalidacion_r1_r2_envolvente
        or core4_invalidacion_r2_solo
        or core4_invalidacion_r1_r2_bajista_debil
        or core4_invalidacion_r6_solo
    )

    # Auditoría causal: preservar cada invalidación que realmente
    # se activó, sin alterar la condición selectiva anterior.
    core4_motivos_selectivos_previos = "|".join(
        nombre
        for nombre, activo in (
            ("R6_SOPORTE_SIN_RUPTURA", core4_invalidacion_r6_sr),
            ("R1_VENDEDOR_DEBIL", core4_invalidacion_r1_vendedor_debil),
            ("R1_ZONA_GENERICA", core4_invalidacion_r1_zona_generica),
            ("R1_MERCADO_RANGO", core4_invalidacion_r1_mercado_rango),
            ("R1_CONTRADICCION_PA", core4_invalidacion_r1_contradiccion_pa),
            ("R1_RECHAZO_VENDEDOR_PUT_DEBIL", core4_invalidacion_r1_rechazo_vendedor_put_debil),
            ("R1_R2_ENVOLVENTE", core4_invalidacion_r1_r2_envolvente),
            ("R2_SOLO", core4_invalidacion_r2_solo),
            ("R1_R2_BAJISTA_DEBIL", core4_invalidacion_r1_r2_bajista_debil),
            ("R6_SOLO", core4_invalidacion_r6_solo),
        )
        if activo
    )

    core4_match = (
        core4_r1
        or core4_r2
        or core4_r4
        or core4_r6
    )

    core4_mercado_valido = (
        calidad_mercado_core4
        in {
            "limpio",
            "normal",
        }
    )

    # ========================================================
    # 9X36-V — R1 SOLO AUTONOMO DEL SELECTOR V3
    # ========================================================
    #
    # Evidencia historica deduplicada para R1_SOLO
    # estructuralmente valido fuera de NO_OPERAR_SOMBRA:
    #
    #   14 eventos unicos | 11W / 3L | 78.57%
    #
    # Por mes:
    # - JULIO:      3 | 2W / 1L | 66.67%
    # - AGOSTO:    10 | 8W / 2L | 80.00%
    # - SEPTIEMBRE: 1 | 1W / 0L | 100.00%
    #
    # Contrafactual sobre JUL/AGO/SEP principales:
    #   +7 operaciones | 6W / 1L | 85.71%
    #   sistema: 65.57% -> 67.65%
    #
    # Contrato:
    # - solo R1 sin R2/R4/R6 puede aceptar
    #   OPERAR_CON_PROTOCOLO_SOMBRA;
    # - las combinaciones R1+R2 siguen requiriendo
    #   NO_OPERAR_SOMBRA;
    # - no revive autoridad generica V3;
    # - no modifica protocolo, timing ni thresholds.
    # ========================================================

    core4_r1_solo = (
        core4_r1
        and not core4_r2
        and not core4_r4
        and not core4_r6
    )

    core4_selector_v3_valido = (
        decision_estadistica
        == "NO_OPERAR_SOMBRA"
        or (
            core4_r1_solo
            and decision_estadistica
            == "OPERAR_CON_PROTOCOLO_SOMBRA"
        )
    )

    core4_directa = (
        core4_selector_v3_valido
        and core4_match
        and core4_mercado_valido
        and not core4_invalidacion_dura
        and not core4_invalidacion_selectiva
        and modo_entrada_core4
        == "directa"
    )

    # ========================================================
    # AUDITORÍA CORE4 PREVIA A AUTORIDAD
    # ========================================================
    # Telemetría pura:
    # - describe las reglas estructurales CORE4 observadas;
    # - se calcula antes de ejecutar cualquier rescate;
    # - no modifica decision, operar, protocolo ni ranking;
    # - permite estudiar CORE4 sin aprender de core4_rescate.
    reglas_core4_previas = []

    if core4_r1:
        reglas_core4_previas.append(
            "R1_INDEFINIDO_PREMIUM"
        )

    if core4_r2:
        reglas_core4_previas.append(
            "R2_RECHAZO_COMPRADOR_CONFIRMADO"
        )

    if core4_r4:
        reglas_core4_previas.append(
            "R4_PULLBACK_BAJISTA_PREMIUM"
        )

    if core4_r6:
        reglas_core4_previas.append(
            "R6_CONT_BAJISTA_IMPULSO_FUERTE"
        )

    core4_elegible_estructural_previo = (
        core4_match
        and core4_mercado_valido
        and not core4_invalidacion_dura
        and not core4_invalidacion_selectiva
        and modo_entrada_core4
        == "directa"
    )

    evidencia["_core4_diagnostico_previo"] = {
        "core4_alcanzado": True,
        "core4_match_previo": bool(core4_match),
        "core4_r1_previo": bool(core4_r1),
        "core4_r2_previo": bool(core4_r2),
        "core4_r4_previo": bool(core4_r4),
        "core4_r6_previo": bool(core4_r6),
        "core4_reglas_previas": "|".join(
            reglas_core4_previas
        ),
        "core4_invalidacion_dura_previa": bool(
            core4_invalidacion_dura
        ),
        "core4_invalidacion_selectiva_previa": bool(
            core4_invalidacion_selectiva
        ),
        "core4_motivos_selectivos_previos": core4_motivos_selectivos_previos,
        "core4_mercado_valido_previo": bool(
            core4_mercado_valido
        ),
        "core4_elegible_estructural_previo": bool(
            core4_elegible_estructural_previo
        ),
        "core4_elegible_rescate_previo": bool(
            decision_estadistica
            == "NO_OPERAR_SOMBRA"
            and core4_elegible_estructural_previo
        ),
    }

    if core4_directa:

        reglas_core4 = []

        if core4_r1:
            reglas_core4.append(
                "R1_INDEFINIDO_PREMIUM"
            )

        if core4_r2:
            reglas_core4.append(
                "R2_RECHAZO_COMPRADOR_CONFIRMADO"
            )

        if core4_r4:
            reglas_core4.append(
                "R4_PULLBACK_BAJISTA_PREMIUM"
            )

        if core4_r6:
            reglas_core4.append(
                "R6_CONT_BAJISTA_IMPULSO_FUERTE"
            )

        # ====================================================
        # D7.13B — CORE4 R2 RESPETA RUPTURA DE RESISTENCIA
        # ====================================================
        #
        # R2 conserva su autoridad de rescate CORE4.
        #
        # Pero si la capa técnica ya determinó que existe una
        # resistencia cercana sin ruptura y asignó
        # PROTOCOLO_RUPTURA_RESISTENCIA, CORE4 no puede
        # convertir esa señal en DIRECTA.
        #
        # No se bloquea la señal:
        # pasa a motor_protocolos.py para confirmar una ruptura
        # estructural real dentro de su ventana temporal.
        # ====================================================

        if (
            core4_r2
            and protocolo_sugerido
            == "protocolo_ruptura_resistencia"
        ):
            return {
                "decision": "OPERAR_CON_PROTOCOLO",
                "decision_legacy": (
                    "OPERAR_CON_CONFIRMACION"
                ),
                "operar": True,
                "requiere_protocolo": True,
                "modo_ejecucion": "PROTOCOLO",
                "bloquear_por_riesgo": False,
                "riesgo_extremo_diagnostico": False,

                "origen_autoridad": (
                    "D6_6_CORE4_OOS"
                ),

                "decision_sombra_origen": (
                    decision_estadistica
                ),

                "nivel_probabilidad": nivel,
                "clave_probabilidad": clave,

                "directa_evidencia_solida": False,
                "directa_muestra": muestra,
                "directa_confiabilidad": confiabilidad,

                "directa_aptitud_tecnica": False,

                "directa_motivos_tecnicos": [
                    (
                        "D7.13B: CORE4 R2 conserva rescate, "
                        "pero requiere "
                        "PROTOCOLO_RUPTURA_RESISTENCIA."
                    )
                ],

                "directa_ruta_validada": False,

                "core4_rescate": True,
                "core4_reglas": "|".join(
                    reglas_core4
                ),

                "motivo": (
                    "D7.13B: R2 conserva autorización CORE4, "
                    "pero la resistencia cercana sin ruptura "
                    "debe confirmarse técnicamente mediante "
                    "PROTOCOLO_RUPTURA_RESISTENCIA. "
                    + motivo_estadistico
                ).strip(),
            }

        return {
            "decision": "OPERAR",
            "decision_legacy": (
                "OPERAR_DIRECTO_O_CONFIRMADO"
            ),
            "operar": True,
            "requiere_protocolo": False,
            "modo_ejecucion": "DIRECTA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "D6_6_CORE4_OOS"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            # La estadística V3 original no autorizó.
            # La autorización procede de una ruta OOS
            # específicamente validada.
            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": True,

            "directa_motivos_tecnicos": [
                (
                    "D6.6 CORE4: "
                    + ", ".join(reglas_core4)
                )
            ],

            "directa_ruta_validada": True,

            "core4_rescate": True,
            "core4_reglas": "|".join(
                reglas_core4
            ),

            "motivo": (
                "D6.6: señal rechazada por la "
                "probabilidad histórica V3, pero "
                "rescatada por CORE4 DIRECTA, "
                "validado en dos OOS independientes. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # D7.10 — V3 NO AUTORIZA REACCION COMPRADORA EN SOPORTE
    # ========================================================
    #
    # Evidencia prospectiva independiente:
    #
    # D7.7:
    #   1 operación | 0W / 1L | -25.00
    #
    # D7.8:
    #   1 operación | 0W / 1L | -25.00
    #
    # D7.9:
    #   1 operación | 0W / 1L | -25.00
    #
    # Combinado:
    #   3 operaciones | 0W / 3L | 0.00% | -75.00
    #
    # Contrato D7.10:
    # - Solo actúa sobre autorización estadística V3.
    # - Solo reacción compradora en soporte.
    # - No bloquea reacción vendedora.
    # - D7.5 ya tuvo prioridad antes de este punto.
    # - CORE4 ya tuvo oportunidad de rescatar antes de este punto.
    # - No modifica R1/R2/R4/R6.
    # - No abre SUCIO / CAOTICO.
    #
    # Regla descubierta sobre muestra prospectiva acumulada;
    # requiere nueva validación prospectiva independiente.
    # ========================================================

    estrategia_d710 = _txt(
        evidencia.get(
            "estrategia",
            "",
        )
        or evidencia.get(
            "patron",
            "",
        )
    )

    es_d710_v3_reaccion_compradora = (
        decision_estadistica
        in {
            "OPERAR_SOMBRA",
            "OPERAR_CON_PROTOCOLO_SOMBRA",
        }
        and estrategia_d710
        in {
            "reaccion compradora en soporte",
            "reacción compradora en soporte",
        }
    )

    if es_d710_v3_reaccion_compradora:
        return {
            "decision": "NO_OPERAR",
            "decision_legacy": "NO_OPERAR",
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": False,

            "directa_motivos_tecnicos": [
                (
                    "D7.10: reaccion compradora en soporte "
                    "no autorizada directamente por V3."
                )
            ],

            "motivo": (
                "D7.10: autorizacion estadistica V3 anulada "
                "para reaccion compradora en soporte tras "
                "0W/3L en D7.7, D7.8 y D7.9. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # D7.11 — CHOCH ALCISTA CON RESISTENCIA SIN RUPTURA
    # ========================================================
    #
    # Regresión detectada tras centralizar autoridad:
    #
    # Antes de retirar filtros del generador, CHOCH alcista
    # con CALL_RESISTENCIA_CERCA_SIN_RUPTURA solo nacía si
    # PA era IMPULSO_ALCISTA_FUERTE.
    #
    # La generación ahora es deliberadamente amplia y el
    # Cerebro Único debe conservar esa protección.
    #
    # Evidencia:
    #
    # LIVE desde D7.1:
    #   CHOCH + OPERAR_CON_PROTOCOLO_SOMBRA
    #   85 ops | 42W / 43L | 49.41% | -186.25
    #
    # Post 3ed671c:
    #   16 ops | 5W / 11L | 31.25% | -169.75
    #
    # OOS4, CALL_RESISTENCIA_CERCA_SIN_RUPTURA:
    #
    #   IMPULSO_ALCISTA_FUERTE:
    #     7 señales | 4W / 3L hipotético
    #     2 operadas | 2W / 0L
    #
    #   SIN IMPULSO_ALCISTA_FUERTE:
    #     5 señales | 2W / 3L hipotético
    #     1 operada | 0W / 1L
    #
    # Contrato:
    # - Solo autorización estadística V3 condicionada.
    # - Solo CHOCH alcista.
    # - Solo resistencia cerca sin ruptura.
    # - IMPULSO_ALCISTA_FUERTE conserva permiso.
    # - CORE4 ya tuvo prioridad antes de este punto.
    # - No modifica motor_protocolos.py.
    # ========================================================

    patron_d711 = _txt(
        evidencia.get(
            "patron",
            "",
        )
        or evidencia.get(
            "estrategia",
            "",
        )
    )

    accion_precio_d711 = _txt(
        evidencia.get(
            "accion_precio",
            "",
        )
    )

    pa_d711 = _txt(
        evidencia.get(
            "pa_tipo",
            "",
        )
        or evidencia.get(
            "pa_profesional",
            "",
        )
        or evidencia.get(
            "tipo_pa_profesional",
            "",
        )
    )

    es_d711_choch_resistencia_debil = (
        decision_estadistica
        == "OPERAR_CON_PROTOCOLO_SOMBRA"
        and patron_d711
        == "choch alcista"
        and accion_precio_d711
        == "call_resistencia_cerca_sin_ruptura"
        and pa_d711
        != "impulso_alcista_fuerte"
    )

    if es_d711_choch_resistencia_debil:
        return {
            "decision": "NO_OPERAR",
            "decision_legacy": "NO_OPERAR",
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": False,

            "directa_motivos_tecnicos": [
                (
                    "D7.11: CHOCH alcista condicionado "
                    "con resistencia cercana sin ruptura "
                    "requiere IMPULSO_ALCISTA_FUERTE."
                )
            ],

            "motivo": (
                "D7.11: autorización estadística condicionada "
                "anulada para CHOCH alcista con resistencia "
                "cercana sin ruptura y sin "
                "IMPULSO_ALCISTA_FUERTE. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # D7.14 — CHOCH ALCISTA FUERTE EXTENDIDO EN RESISTENCIA
    # ========================================================
    #
    # Evidencia histórica V3:
    #
    # CHOCH + ALCISTA_FUERTE + resistencia cercana:
    #
    #   RSI < 60:
    #     8 ops | 5W / 3L | 62.50% | +29.75
    #
    #   RSI 60-69.99:
    #     5 ops | 3W / 2L | 60.00% | +12.50
    #
    #   RSI >= 70:
    #     12 ops | 5W / 7L | 41.67% | -69.75
    #
    # Contrato:
    # - Solo autorizaciones estadísticas V3.
    # - Solo CHOCH alcista.
    # - Solo tendencia avanzada ALCISTA_FUERTE.
    # - Solo CALL con resistencia cercana sin ruptura.
    # - Solo RSI >= 70.
    # - No bloquea RSI < 70.
    # - No modifica CORE4.
    # - No modifica motor_protocolos.py.
    # ========================================================

    estado_tendencia_d714 = _txt(
        evidencia.get(
            "estado_tendencia",
            "",
        )
    )

    try:
        rsi_d714 = float(
            evidencia.get(
                "rsi",
                0.0,
            )
            or 0.0
        )
    except (
        TypeError,
        ValueError,
    ):
        rsi_d714 = 0.0

    es_d714_choch_fuerte_extendido = (
        decision_estadistica
        in {
            "OPERAR_SOMBRA",
            "OPERAR_CON_PROTOCOLO_SOMBRA",
        }
        and patron_d711
        == "choch alcista"
        and accion_precio_d711
        == "call_resistencia_cerca_sin_ruptura"
        and estado_tendencia_d714
        == "alcista_fuerte"
        and rsi_d714
        >= 70.0
    )

    if es_d714_choch_fuerte_extendido:
        return {
            "decision": "NO_OPERAR",
            "decision_legacy": "NO_OPERAR",
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": False,

            "directa_motivos_tecnicos": [
                (
                    "D7.14: CHOCH alcista ALCISTA_FUERTE "
                    "con resistencia cercana sin ruptura "
                    "y RSI >= 70."
                )
            ],

            "motivo": (
                "D7.14: autorización estadística V3 anulada "
                "para CHOCH alcista ALCISTA_FUERTE con "
                "resistencia cercana sin ruptura y RSI >= 70. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # 9X35-R — V3 COMO SOMBRA, NO COMO AUTORIDAD GENERICA
    # ========================================================
    #
    # Evidencia multiventana:
    # - JULIO:      15 ops | 10W / 5L  | 66.67%
    # - AGOSTO:    688 ops | 351W/337L | 51.02%
    # - SEPTIEMBRE:508 ops | 245W/263L | 48.23%
    # - TOTAL:    1211 ops | 606W/605L | 50.04%
    #
    # Contrato:
    # - V3 sigue calculando decision_estadistica;
    # - V3 sigue disponible como selector interno de rutas
    #   explicitamente validadas (D7.5 / CORE4);
    # - V3 no autoriza operaciones genericas por si solo.
    # ========================================================

    AUTORIDAD_GENERICA_V3_HABILITADA = False

    # ========================================================
    # V3 AUTORIZA OPERACIÓN
    # ========================================================

    if (
        AUTORIDAD_GENERICA_V3_HABILITADA
        and decision_estadistica == "OPERAR_SOMBRA"
    ):

        evidencia_directa_solida = (
            muestra
            >= MIN_MUESTRA_OPERAR_DIRECTO
            and confiabilidad
            in CONFIABILIDADES_OPERAR_DIRECTO
        )

        diagnostico_directa = (
            evaluar_aptitud_entrada_directa(
                evidencia
            )
        )

        aptitud_tecnica_directa = bool(
            diagnostico_directa.get(
                "apta",
                False,
            )
        )

        motivos_directa = list(
            diagnostico_directa.get(
                "motivos",
                [],
            )
            or []
        )

        # ====================================================
        # DIRECTA
        # ====================================================

        if (
            PERMITIR_ENTRADA_DIRECTA
            and evidencia_directa_solida
            and aptitud_tecnica_directa
        ):
            return {
                "decision": "OPERAR",
                "decision_legacy": (
                    "OPERAR_DIRECTO_O_CONFIRMADO"
                ),
                "operar": True,
                "requiere_protocolo": False,
                "modo_ejecucion": "DIRECTA",
                "bloquear_por_riesgo": False,
                "riesgo_extremo_diagnostico": False,

                "origen_autoridad": (
                    "PROBABILIDAD_HISTORICA_V3"
                ),

                "decision_sombra_origen": (
                    decision_estadistica
                ),

                "nivel_probabilidad": nivel,
                "clave_probabilidad": clave,

                "directa_evidencia_solida": True,
                "directa_muestra": muestra,
                "directa_confiabilidad": confiabilidad,

                "directa_aptitud_tecnica": True,
                "directa_motivos_tecnicos": (
                    motivos_directa
                ),

                "motivo": (
                    "V3 autorizó entrada directa "
                    "con evidencia estadística y "
                    "estructura técnica suficientes. "
                    + motivo_estadistico
                ).strip(),
            }

        # ====================================================
        # AUTORIZADA, PERO REQUIERE PROTOCOLO
        # ====================================================

        razones = []

        if not PERMITIR_ENTRADA_DIRECTA:
            razones.append(
                "entrada directa desactivada; "
                "se exige confirmación técnica"
            )

        if not evidencia_directa_solida:
            razones.append(
                "evidencia estadística insuficiente "
                "para entrada directa"
            )

        if not aptitud_tecnica_directa:
            razones.append(
                "estructura técnica requiere protocolo"
            )

        razon_texto = "; ".join(
            razones
        )

        return {
            "decision": "OPERAR_CON_PROTOCOLO",
            "decision_legacy": (
                "OPERAR_CON_CONFIRMACION"
            ),
            "operar": True,
            "requiere_protocolo": True,
            "modo_ejecucion": "PROTOCOLO",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": (
                evidencia_directa_solida
            ),

            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": (
                aptitud_tecnica_directa
            ),

            "directa_motivos_tecnicos": (
                motivos_directa
            ),

            "motivo": (
                "V3 autorizó la señal, pero "
                + razon_texto
                + "; se exige protocolo. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # V3 AUTORIZA SOLO CON PROTOCOLO
    # ========================================================
    # ========================================================
    # F4.3-I — RUPTURA_RESISTENCIA DIRECTA VALIDADA
    # ========================================================
    #
    # Esta ruta NO autoriza una señal nueva.
    #
    # La señal debe haber sido previamente autorizada por
    # la clasificación estadística V3.
    #
    # Solo cambia el modo de ejecución:
    #
    #   PROTOCOLO_RUPTURA_RESISTENCIA
    #   PROTOCOLO -> DIRECTA
    #
    # Evidencia congelada F4.3:
    #
    # TRAIN:
    #   17 señales
    #   11W / 6L
    #   64.71%
    #
    # VALIDACION:
    #   10 señales
    #   6W / 4L
    #   60.00%
    #
    # El protocolo posterior degradaba la ventaja temporal.
    # ========================================================

    if (
        AUTORIDAD_GENERICA_V3_HABILITADA
        and decision_estadistica
        == "OPERAR_CON_PROTOCOLO_SOMBRA"
        and protocolo_sugerido
        == "protocolo_ruptura_resistencia"
        and _txt(
            evidencia.get(
                "accion_precio",
                "",
            )
        )
        != "call_resistencia_cerca_sin_ruptura"
    ):
        return {
            "decision": "OPERAR",
            "decision_legacy": (
                "OPERAR_DIRECTO_O_CONFIRMADO"
            ),
            "operar": True,
            "requiere_protocolo": False,
            "modo_ejecucion": "DIRECTA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            # No afirmamos que cumple la antigua regla
            # genérica de directa. Es una ruta de ejecución
            # específicamente validada en F4.3.
            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": False,

            "directa_motivos_tecnicos": [
                (
                    "F4.3: PROTOCOLO_RUPTURA_RESISTENCIA "
                    "validado para ejecución directa."
                )
            ],

            "directa_ruta_validada": True,

            "motivo": (
                "V3 autorizó la señal estadísticamente. "
                "F4.3 validó PROTOCOLO_RUPTURA_RESISTENCIA "
                "como entrada directa para preservar la "
                "ventaja temporal de la señal. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # D7.26 — REACCION_ZONA NO AUTORIZA PUT EN RANGO ALCISTA_DEBIL
    # ========================================================
    #
    # Evidencia multiventana:
    #
    # Contexto exacto:
    # - PROTOCOLO_REACCION_ZONA
    # - mercado RANGO
    # - tendencia ALCISTA_DEBIL
    # - direccion PUT
    # - subtipo ZONA_RECHAZO_CONFIRMADO
    # - accion PUT_SOPORTE_CERCA_SIN_RUPTURA
    #
    # Universo observado:
    #   28 casos | 13W / 15L | 46.43%
    #
    # Casos que V3 llego a autorizar con protocolo:
    #   2 casos | 0W / 2L
    #
    # La confirmacion posterior no corrige el contexto:
    # ambas perdidas mostraron impulso y micro-ruptura validos.
    #
    # Contrato:
    # - no modifica PROTOCOLO_REACCION_ZONA globalmente;
    # - no modifica timing;
    # - solo retira autoridad productiva a este contexto exacto.
    # ========================================================

    es_d726_reaccion_zona_rango_alcista_debil = (
        decision_estadistica
        == "OPERAR_CON_PROTOCOLO_SOMBRA"
        and protocolo_sugerido
        == "protocolo_reaccion_zona"
        and tipo_mercado_core4
        == "rango"
        and estado_tendencia_core4
        == "alcista_debil"
        and direccion_core4
        == "put"
        and subtipo_setup_core4
        == "zona_rechazo_confirmado"
        and accion_precio_core4
        == "put_soporte_cerca_sin_ruptura"
    )

    if es_d726_reaccion_zona_rango_alcista_debil:
        return {
            "decision": "NO_OPERAR",
            "decision_legacy": "NO_OPERAR",
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "BLOQUEADA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": False,
            "directa_motivos_tecnicos": [
                (
                    "D7.26: REACCION_ZONA PUT en RANGO "
                    "con tendencia ALCISTA_DEBIL, "
                    "zona_rechazo_confirmado y soporte "
                    "cercano sin ruptura."
                )
            ],

            "motivo": (
                "D7.26: autoridad estadistica condicionada "
                "anulada para REACCION_ZONA PUT en RANGO "
                "ALCISTA_DEBIL con soporte cercano sin ruptura. "
                + motivo_estadistico
            ).strip(),
        }

    if (
        AUTORIDAD_GENERICA_V3_HABILITADA
        and decision_estadistica
        == "OPERAR_CON_PROTOCOLO_SOMBRA"
    ):
        return {
            "decision": "OPERAR_CON_PROTOCOLO",
            "decision_legacy": (
                "OPERAR_CON_CONFIRMACION"
            ),
            "operar": True,
            "requiere_protocolo": True,
            "modo_ejecucion": "PROTOCOLO",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,

            "origen_autoridad": (
                "PROBABILIDAD_HISTORICA_V3"
            ),

            "decision_sombra_origen": (
                decision_estadistica
            ),

            "nivel_probabilidad": nivel,
            "clave_probabilidad": clave,

            "directa_evidencia_solida": False,
            "directa_muestra": muestra,
            "directa_confiabilidad": confiabilidad,

            "directa_aptitud_tecnica": False,
            "directa_motivos_tecnicos": [
                (
                    "La clasificación estadística "
                    "ya exige protocolo."
                )
            ],

            "motivo": (
                "V3 estadístico autorizó operación "
                "condicionada a protocolo. "
                + motivo_estadistico
            ).strip(),
        }

    # ========================================================
    # NO AUTORIZADA
    # ========================================================

    return {
        "decision": "NO_OPERAR",
        "decision_legacy": "NO_OPERAR",
        "operar": False,
        "requiere_protocolo": False,
        "modo_ejecucion": "BLOQUEADA",
        "bloquear_por_riesgo": False,
        "riesgo_extremo_diagnostico": False,

        "origen_autoridad": (
            "PROBABILIDAD_HISTORICA_V3"
        ),

        "decision_sombra_origen": (
            decision_estadistica
        ),

        "nivel_probabilidad": nivel,
        "clave_probabilidad": clave,

        "directa_evidencia_solida": False,
        "directa_muestra": muestra,
        "directa_confiabilidad": confiabilidad,

        "directa_aptitud_tecnica": False,
        "directa_motivos_tecnicos": [],

        "motivo": (
            ("V3_SOMBRA_FAVORABLE_SIN_AUTORIDAD_GENERICA: clasificación estadística favorable, pero autoridad genérica deshabilitada. " if not AUTORIDAD_GENERICA_V3_HABILITADA and decision_estadistica in {"OPERAR_SOMBRA", "OPERAR_CON_PROTOCOLO_SOMBRA"} else "V3 estadístico no autorizó operación. ")
            + motivo_estadistico
        ).strip(),
    }
def _clasificar_decision_legacy_auditoria(
    confianza,
    riesgo_nivel,
):
    """
    Clasificador de la arquitectura LEGACY.

    Solo se ejecuta cuando:
        AUDITORIA_LEGACY_ACTIVA = True

    No participa en la decisión oficial BootIQ V3.
    No autoriza operaciones en la ruta productiva actual.
    """

    confianza = _num(confianza, 0.0)

    riesgo_nivel = str(
        riesgo_nivel or "BAJO"
    ).upper().strip()

    # ========================================================
    # RIESGO EXTREMO EN MODO DIAGNÓSTICO
    # ========================================================
    # El backtest mostró que la categoría EXTREMO no justifica
    # un bloqueo automático:
    #
    # 701 señales
    # 360 WIN
    # 341 LOSS
    # 51.36% de winrate
    #
    # El riesgo continúa registrado, pero la decisión dependerá
    # de la confianza y de los umbrales oficiales del Cerebro.
    # ========================================================
    
    riesgo_extremo_diagnostico = riesgo_nivel == "EXTREMO"

    # ========================================================
    # CONFIANZA ALTA
    # ========================================================

    if confianza >= UMBRAL_CEREBRO_OPERAR:
        return {
            "decision": "OPERAR",
            "decision_legacy": "OPERAR_DIRECTO_O_CONFIRMADO",
            "operar": True,
            "requiere_protocolo": False,
            "modo_ejecucion": "DIRECTA",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": riesgo_extremo_diagnostico,
            "motivo": (
                "Cerebro único: confianza alta; "
                "entrada directa autorizada."
            ),
        }

    # ========================================================
    # CONFIANZA INTERMEDIA
    # ========================================================

    if confianza >= UMBRAL_CEREBRO_PROTOCOLO:
        return {
            "decision": "OPERAR_CON_PROTOCOLO",
            "decision_legacy": "OPERAR_CON_CONFIRMACION",
            "operar": True,
            "requiere_protocolo": True,
            "modo_ejecucion": "PROTOCOLO",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": riesgo_extremo_diagnostico,
            "motivo": (
                "Cerebro único: confianza intermedia; "
                "requiere confirmación del protocolo."
            ),
        }

    # ========================================================
    # CONFIANZA INSUFICIENTE
    # ========================================================

    return {
        "decision": "NO_OPERAR",
        "decision_legacy": "NO_OPERAR",
        "operar": False,
        "requiere_protocolo": False,
        "modo_ejecucion": "BLOQUEADA",
        "bloquear_por_riesgo": False,
        "riesgo_extremo_diagnostico": riesgo_extremo_diagnostico,
        "motivo": (
            "Cerebro único: confianza inferior "
            "al mínimo operativo."
        ),
    }



def construir_auditoria_separacion_v3(
    resultado_confianza,
    resultado_decision_oficial,
    probabilidad_estimada,
    muestra_probabilidad,
    confiabilidad_probabilidad,
    fuente_probabilidad_principal,
    resultado_decision_sombra,
):
    """
    Auditoría de la arquitectura BootIQ V3.
    
    AUTORIDAD OFICIAL:
    - motor_aprendizaje_historico;
    - probabilidad estimada;
    - muestra histórica;
    - confiabilidad;
    - fuente histórica principal;
    - clasificación estadística oficial;
    - motor_decision.py produce la única decisión operativa.
    
    ARQUITECTURA LEGACY:
    - motor_inferencia;
    - motor_confianza;
    - ponderación antigua;
    - confianza legacy.
    
    Legacy puede conservarse temporalmente para auditoría,
    pero no tiene autoridad para autorizar ni bloquear operaciones.
    
    Esta función no decide.
    Solo verifica y documenta la separación arquitectónica.
    """

    resultado_confianza = (
        resultado_confianza
        if isinstance(resultado_confianza, dict)
        else {}
    )
    resultado_decision_oficial = (
        resultado_decision_oficial
        if isinstance(resultado_decision_oficial, dict)
        else {}
    )
    resultado_decision_sombra = (
        resultado_decision_sombra
        if isinstance(resultado_decision_sombra, dict)
        else {}
    )
    fuente_probabilidad_principal = (
        fuente_probabilidad_principal
        if isinstance(fuente_probabilidad_principal, dict)
        else {}
    )

    decision_oficial = str(
        resultado_decision_oficial.get("decision", "NO_OPERAR")
        or "NO_OPERAR"
    ).upper().strip()

    decision_sombra = str(
        resultado_decision_sombra.get("decision", "SIN_DATOS")
        or "SIN_DATOS"
    ).upper().strip()

    operar_oficial = bool(
        resultado_decision_oficial.get("operar", False)
    )
    operar_sombra = bool(
        resultado_decision_sombra.get("operar", False)
    )

    return {
        "sistemas_separados": True,
        "sistema_oficial_actual": "PROBABILIDAD_HISTORICA_V3",
        "sistema_estadistico_v3": "AUTORIDAD_OFICIAL",
        "sistema_legacy": (
            "AUDITORIA_ACTIVA"
            if AUDITORIA_LEGACY_ACTIVA
            else "DESACTIVADO"
        ),

        "decision_oficial": decision_oficial,
        "operar_oficial": operar_oficial,
        "confianza_legacy": _num(
            resultado_confianza.get("confianza", 0.0),
            0.0,
        ),

        "decision_sombra": decision_sombra,
        "operar_sombra": operar_sombra,
        "probabilidad_v3": round(
            _num(probabilidad_estimada, 0.0),
            2,
        ),
        "muestra_v3": int(
            _num(muestra_probabilidad, 0)
        ),
        "confiabilidad_v3": str(
            confiabilidad_probabilidad or "SIN_DATOS"
        ).upper().strip(),

        "nivel_fuente_v3": str(
            fuente_probabilidad_principal.get("nivel", "")
            or ""
        ).upper().strip(),
        "clave_fuente_v3": str(
            fuente_probabilidad_principal.get("clave", "")
            or ""
        ).strip(),

        "desacuerdo_operativo": (
            operar_oficial != operar_sombra
        ),

        "legacy_desglose": {
            "confianza_base": _num(
                resultado_confianza.get("confianza_base", 0.0),
                0.0,
            ),
            "ajuste_aprendizaje": _num(
                resultado_confianza.get(
                    "ajuste_aprendizaje",
                    0.0,
                ),
                0.0,
            ),
            "ajuste_price_action": _num(
                resultado_confianza.get(
                    "ajuste_price_action",
                    0.0,
                ),
                0.0,
            ),
            "ajuste_mercado": _num(
                resultado_confianza.get(
                    "ajuste_mercado",
                    0.0,
                ),
                0.0,
            ),
            "ajuste_estrategia": _num(
                resultado_confianza.get(
                    "ajuste_estrategia",
                    0.0,
                ),
                0.0,
            ),
            "ajuste_ponderacion": _num(
                resultado_confianza.get(
                    "ajuste_ponderacion",
                    0.0,
                ),
                0.0,
            ),
        },
    }



def _resultado_legacy_neutro():
    """
    Salida compatible cuando la arquitectura legacy está apagada.

    Mantiene las claves antiguas para no romper consumidores,
    pero no ejecuta motor_inferencia ni motor_ponderacion.
    """

    resultado_confianza = {
        "confianza": 50.0,
        "confianza_base": 50.0,
        "ajuste_aprendizaje": 0.0,
        "ajuste_price_action": 0.0,
        "ajuste_mercado": 0.0,
        "ajuste_estrategia": 0.0,
        "ajuste_evidencias": 0.0,
        "ajuste_ponderacion": 0.0,
        "confianza_antes_ponderacion": 50.0,
        "auditoria_confianza": {
            "modo": "LEGACY_DESACTIVADO",
            "base": 50.0,
            "aprendizaje": 0.0,
            "price_action": 0.0,
            "mercado": 0.0,
            "estrategia": 0.0,
            "evidencias_total": 0.0,
            "ponderacion": 0.0,
            "antes_ponderacion": 50.0,
            "total": 50.0,
        },
    }

    return {
        "resultado_inferencia": {
            "confianza": 50.0,
            "decision": "LEGACY_DESACTIVADO",
            "motivos": [],
        },
        "ponderacion": {
            "ajuste_ponderacion": 0.0,
            "motivos_ponderacion": [],
            "modo": "LEGACY_DESACTIVADO",
        },
        "resultado_confianza": resultado_confianza,
        "resultado_decision": {
            "decision": "LEGACY_DESACTIVADO",
            "decision_legacy": "LEGACY_DESACTIVADO",
            "operar": False,
            "requiere_protocolo": False,
            "modo_ejecucion": "DIAGNOSTICO",
            "bloquear_por_riesgo": False,
            "riesgo_extremo_diagnostico": False,
            "motivo": "Auditoría legacy desactivada.",
        },
        "confianza_base": 50.0,
        "confianza": 50.0,
        "ajuste_aprendizaje": 0.0,
        "ajuste_ponderacion": 0.0,
        "auditoria_confianza": resultado_confianza[
            "auditoria_confianza"
        ],
    }


def _evaluar_legacy_opcional(
    evidencia,
    aprendizaje,
    ajuste_price_action,
    ajuste_mercado,
    ajuste_estrategia,
    riesgo_nivel,
):
    """
    Ejecuta la arquitectura antigua únicamente cuando la auditoría
    legacy está activada.

    Los imports son locales a propósito. Con la bandera en False,
    BootIQ V3 no necesita cargar esos motores.
    """

    if not AUDITORIA_LEGACY_ACTIVA:
        return _resultado_legacy_neutro()

    from motor_inferencia import inferir_confianza
    from motor_ponderacion import calcular_ponderacion_estadistica

    resultado_inferencia = inferir_confianza(evidencia)
    ponderacion = calcular_ponderacion_estadistica(evidencia)

    confianza_base = resultado_inferencia.get(
        "confianza",
        50.0,
    )

    ajuste_aprendizaje = aprendizaje.get(
        "ajuste_confianza_aprendizaje",
        0,
    )

    ajuste_ponderacion = ponderacion.get(
        "ajuste_ponderacion",
        0,
    )

    resultado_confianza = calcular_confianza_cerebro(
        confianza_base=confianza_base,
        ajuste_aprendizaje=ajuste_aprendizaje,
        ajuste_price_action=ajuste_price_action,
        ajuste_mercado=ajuste_mercado,
        ajuste_estrategia=ajuste_estrategia,
        ajuste_ponderacion=ajuste_ponderacion,
    )

    confianza = resultado_confianza.get(
        "confianza",
        50.0,
    )

    resultado_decision = _clasificar_decision_legacy_auditoria(
        confianza=confianza,
        riesgo_nivel=riesgo_nivel,
    )

    return {
        "resultado_inferencia": resultado_inferencia,
        "ponderacion": ponderacion,
        "resultado_confianza": resultado_confianza,
        "resultado_decision": resultado_decision,
        "confianza_base": confianza_base,
        "confianza": confianza,
        "ajuste_aprendizaje": ajuste_aprendizaje,
        "ajuste_ponderacion": ajuste_ponderacion,
        "auditoria_confianza": resultado_confianza.get(
            "auditoria_confianza",
            {},
        ),
    }

def evaluar_decision_post_protocolo(
    evidencia,
):
    """
    Segunda evaluación del Cerebro Único.

    Se ejecuta únicamente DESPUÉS de que
    motor_protocolos haya encontrado una
    entrada técnica.

    No recalcula protocolo.
    No aprende aquí.
    No usa campos legacy.

    Consume exclusivamente aprendizaje
    post-protocolo generado en TRAIN.
    """

    if not isinstance(evidencia, dict):
        evidencia = {}

    aprendizaje = (
        evaluar_aprendizaje_post_protocolo(
            evidencia
        )
    )

    encontrado = bool(
        aprendizaje.get(
            "aprendizaje_post_protocolo_encontrado",
            False,
        )
    )

    probabilidad = _num(
        aprendizaje.get(
            "probabilidad_post_protocolo",
            0,
        ),
        0.0,
    )

    inferior = _num(
        aprendizaje.get(
            "intervalo_post_protocolo_inferior",
            probabilidad,
        ),
        probabilidad,
    )

    superior = _num(
        aprendizaje.get(
            "intervalo_post_protocolo_superior",
            probabilidad,
        ),
        probabilidad,
    )

    muestra = int(
        aprendizaje.get(
            "muestra_post_protocolo",
            0,
        )
        or 0
    )

    confiabilidad = aprendizaje.get(
        "confiabilidad_post_protocolo",
        "SIN_DATOS",
    )

    # ========================================================
    # C-C2 — TODAVÍA SIN VETO PRODUCTIVO
    # ========================================================
    #
    # Primero medimos la probabilidad post-protocolo
    # usando exclusivamente TRAIN.
    #
    # No bloqueamos todavía.
    # ========================================================

    return {
        "decision_post_protocolo": (
            "EVALUAR"
            if encontrado
            else "SIN_DATOS"
        ),

        "autoriza_post_protocolo": True,

        "probabilidad_post_protocolo": (
            round(
                probabilidad,
                2,
            )
        ),

        "intervalo_post_protocolo_inferior": (
            round(
                inferior,
                2,
            )
        ),

        "intervalo_post_protocolo_superior": (
            round(
                superior,
                2,
            )
        ),

        "muestra_post_protocolo": muestra,

        "confiabilidad_post_protocolo": (
            confiabilidad
        ),

        "fuente_post_protocolo_principal": (
            aprendizaje.get(
                "fuente_post_protocolo_principal"
            )
        ),

        "fuente_post_protocolo_respaldo": (
            aprendizaje.get(
                "fuente_post_protocolo_respaldo"
            )
        ),

        "fuentes_post_protocolo": (
            aprendizaje.get(
                "fuentes_post_protocolo",
                [],
            )
        ),
        "claves_consultadas_post_protocolo": (
            aprendizaje.get(
                "claves_consultadas_post_protocolo",
                [],
            )
        ),
        
        "claves_descartadas_post_protocolo": (
            aprendizaje.get(
                "claves_descartadas_post_protocolo",
                [],
            )
        ),
    }
# ============================================================
# CEREBRO ÚNICO OFICIAL BOOTIQ
# ============================================================
# Esta es la única función autorizada para tomar la decisión final.
#
# Ruta activa:
#   constructor_evidencia.py
#       -> decision_bootiq.py
#       -> evaluar_decision_cerebro_unico()
#       -> bot.py
#       -> entrada.py
#       -> operaciones.py
# ============================================================

def evaluar_decision_cerebro_unico(evidencia):
    """
    Cerebro único BootIQ.

    Integra especialistas.
    No bloquea desde módulos externos.
    Decide una sola vez al final.
    """

    # ========================================================
    # RUTA OFICIAL V3
    # ========================================================
    riesgo_compuesto = evaluar_riesgo_compuesto(evidencia)

    resultado_veto_tecnico_sombra = (
        evaluar_veto_tecnico_sombra(
            evidencia
        )
    )

    aprendizaje = evaluar_aprendizaje_historico(evidencia)
    # Diagnósticos internos. No deciden ni bloquean V3.
    resultado_pa = evaluar_price_action_decision(evidencia)
    resultado_mercado = evaluar_mercado_decision(evidencia)
    resultado_estrategia = evaluar_estrategia_decision(evidencia)

    ajuste_price_action = _num(
        resultado_pa.get("ajuste", 0),
        0.0,
    )

    ajuste_mercado = _num(
        resultado_mercado.get("ajuste", 0),
        0.0,
    )

    ajuste_estrategia = _num(
        resultado_estrategia.get("ajuste", 0),
        0.0,
    )

    ajuste_evidencias = (
        ajuste_price_action
        + ajuste_mercado
        + ajuste_estrategia
    )

    riesgo_nivel = riesgo_compuesto.get(
        "riesgo_nivel",
        "BAJO",
    )
    riesgo_puntos = riesgo_compuesto.get(
        "riesgo_puntos",
        0,
    )

    # ========================================================
    # RUTA LEGACY OPCIONAL — SOLO AUDITORÍA
    # ========================================================
    legacy = _evaluar_legacy_opcional(
        evidencia=evidencia,
        aprendizaje=aprendizaje,
        ajuste_price_action=ajuste_price_action,
        ajuste_mercado=ajuste_mercado,
        ajuste_estrategia=ajuste_estrategia,
        riesgo_nivel=riesgo_nivel,
    )

    resultado_inferencia_legacy = legacy[
        "resultado_inferencia"
    ]
    ponderacion = legacy["ponderacion"]
    resultado_confianza_legacy = legacy[
        "resultado_confianza"
    ]
    resultado_decision_legacy = legacy[
        "resultado_decision"
    ]

    confianza_base_legacy = legacy["confianza_base"]
    confianza_legacy = legacy["confianza"]

    ajuste_aprendizaje_legacy = legacy[
        "ajuste_aprendizaje"
    ]
    ajuste_ponderacion_legacy = legacy[
        "ajuste_ponderacion"
    ]
    auditoria_confianza_legacy = legacy[
        "auditoria_confianza"
    ]

    # Probabilidad estadística V3 que alimenta la decisión oficial.
    probabilidad_estimada = _num(
        aprendizaje.get("probabilidad_estimada", 0.0),
        0.0,
    )
    # ========================================================
    # CONFIANZA OFICIAL V3
    # ========================================================
    # La decisión operativa oficial se basa en la probabilidad
    # histórica V3. Por tanto, la confianza oficial debe
    # representar esa misma probabilidad.
    #
    # La confianza legacy se conserva únicamente para auditoría.
    # ========================================================
    
    confianza_oficial = round(
        max(0.0, min(100.0, probabilidad_estimada)),
        2,
    )
    intervalo_probabilidad_inferior = _num(
        aprendizaje.get(
            "intervalo_probabilidad_inferior",
            probabilidad_estimada,
        ),
        probabilidad_estimada,
    )
    intervalo_probabilidad_superior = _num(
        aprendizaje.get(
            "intervalo_probabilidad_superior",
            probabilidad_estimada,
        ),
        probabilidad_estimada,
    )
    muestra_probabilidad = aprendizaje.get("muestra_historica", 0)
    wins_probabilidad = aprendizaje.get("wins", 0)
    losses_probabilidad = aprendizaje.get("losses", 0)
    confiabilidad_probabilidad = aprendizaje.get(
        "confiabilidad_muestra",
        "SIN_DATOS",
    )
    fuente_probabilidad_principal = aprendizaje.get(
        "fuente_probabilidad_principal"
    )
    fuente_probabilidad_respaldo = aprendizaje.get(
        "fuente_probabilidad_respaldo"
    )
    modo_probabilidad = aprendizaje.get("modo_probabilidad", "SOMBRA")

    resultado_decision_estadistica = (
        clasificar_decision_estadistica_oficial(
            probabilidad=probabilidad_estimada,
            intervalo_inferior=intervalo_probabilidad_inferior,
            intervalo_superior=intervalo_probabilidad_superior,
            muestra=muestra_probabilidad,
            confiabilidad=confiabilidad_probabilidad,
            fuente_principal=fuente_probabilidad_principal,
        )
    )

    # ========================================================
    # DECISIÓN OFICIAL V3 — AUTORIDAD ESTADÍSTICA
    # ========================================================
    resultado_decision_oficial = convertir_decision_v3_a_oficial(
         resultado_decision_estadistica,
         evidencia=evidencia,
     )

    diagnostico_core4_previo = evidencia.get(
        "_core4_diagnostico_previo",
        {},
    )

    if isinstance(diagnostico_core4_previo, dict):
        resultado_decision_oficial.update(
            diagnostico_core4_previo
        )

    # ========================================================
    # STEP 7 LIVE SHADOW — TRANSPORTE DIAGNOSTICO D7.5
    # ========================================================
    # Solo auditoria. No modifica la decision oficial.
    diagnostico_d75_previo = evidencia.get(
        "_d75_diagnostico_previo",
        {},
    )

    if isinstance(diagnostico_d75_previo, dict):
        resultado_decision_oficial.update(
            diagnostico_d75_previo
        )

    auditoria_separacion_v3 = construir_auditoria_separacion_v3(
        resultado_confianza=resultado_confianza_legacy,
        resultado_decision_oficial=resultado_decision_oficial,
        probabilidad_estimada=probabilidad_estimada,
        muestra_probabilidad=muestra_probabilidad,
        confiabilidad_probabilidad=confiabilidad_probabilidad,
        fuente_probabilidad_principal=fuente_probabilidad_principal,
        resultado_decision_sombra=resultado_decision_estadistica,
    )

    decision = resultado_decision_oficial["decision"]
    operar = resultado_decision_oficial["operar"]
    
    decision_legacy = resultado_decision_legacy.get(
        "decision",
        "NO_OPERAR",
    )
    
    requiere_protocolo = bool(
        resultado_decision_oficial.get("requiere_protocolo", False)
    )
    
    modo_ejecucion = resultado_decision_oficial.get(
        "modo_ejecucion",
        "BLOQUEADA",
    )
    
    bloquear_por_riesgo = bool(
        resultado_decision_oficial.get("bloquear_por_riesgo", False)
    )
    riesgo_extremo_diagnostico = bool(
        resultado_decision_oficial.get(
            "riesgo_extremo_diagnostico",
            False,
        )
    )
    motivos = []

    if AUDITORIA_LEGACY_ACTIVA:
        motivos.extend(
            resultado_inferencia_legacy.get(
                "motivos",
                [],
            )
        )

    motivos.extend(
        riesgo_compuesto.get(
            "motivos_riesgo",
            [],
        )
    )

    motivo_aprendizaje = aprendizaje.get("motivo_aprendizaje", "")
    if motivo_aprendizaje:
        motivos.append(motivo_aprendizaje)

    motivos.extend(resultado_pa.get("motivos", []))
    motivos.extend(resultado_mercado.get("motivos", []))
    motivos.extend(resultado_estrategia.get("motivos", []))
    if AUDITORIA_LEGACY_ACTIVA:
        motivos.extend(
            ponderacion.get(
                "motivos_ponderacion",
                [],
            )
        )

        motivo_decision_legacy = (
            resultado_decision_legacy.get(
                "motivo",
                "",
            )
        )
        if motivo_decision_legacy:
            motivos.append(
                "Legacy auditoría: "
                + motivo_decision_legacy
            )

    motivo_decision = resultado_decision_oficial.get(
        "motivo",
        "",
    )
    if motivo_decision:
        motivos.append(motivo_decision)

    motivo_estadistico = (
        resultado_decision_estadistica.get(
            "motivo",
            "",
        )
    )
    
    if motivo_estadistico:
        motivos.append(
            "Decisión estadística: "
            + motivo_estadistico
        )
    # ========================================================
    # EVIDENCIAS OFICIALES UTILIZADAS POR EL CEREBRO
    # ========================================================

    pa_evidencias = evidencia.get("pa_evidencias", [])
    if not isinstance(pa_evidencias, list):
        pa_evidencias = []

    mercado_evidencias = evidencia.get("mercado_evidencias", [])
    if not isinstance(mercado_evidencias, list):
        mercado_evidencias = []

    return {
        "operar": operar,
        "decision": decision,
        "decision_legacy": decision_legacy,
        "requiere_protocolo": requiere_protocolo,
        "modo_ejecucion": modo_ejecucion,
        "bloquear_por_riesgo": bloquear_por_riesgo,
        "riesgo_extremo_diagnostico": riesgo_extremo_diagnostico,
        "pa_evidencias": pa_evidencias,
        "mercado_evidencias": mercado_evidencias,
        "confianza": confianza_oficial,
        "confianza_legacy": confianza_legacy,
        "confianza_base": confianza_base_legacy,
        "confianza_base_legacy": confianza_base_legacy,
        "ajuste_evidencias": round(ajuste_evidencias, 2),
        "resultado_price_action": resultado_pa,
        "resultado_mercado": resultado_mercado,
        "resultado_estrategia": resultado_estrategia,
        "resultado_confianza": resultado_confianza_legacy,
        "resultado_confianza_legacy": resultado_confianza_legacy,
        "auditoria_confianza": auditoria_confianza_legacy,
        "auditoria_confianza_legacy": auditoria_confianza_legacy,
        "ajuste_price_action": ajuste_price_action,
        "ajuste_mercado": ajuste_mercado,
        "ajuste_estrategia": ajuste_estrategia,
        "resultado_decision_final": resultado_decision_oficial,
        "resultado_decision_oficial": resultado_decision_oficial,
        # ==================================================
        # AUDITORÍA DE ENTRADA DIRECTA V3
        # ==================================================
        
        "directa_evidencia_solida": bool(
            resultado_decision_oficial.get(
                "directa_evidencia_solida",
                False,
            )
        ),
        
        "directa_muestra": int(
            _num(
                resultado_decision_oficial.get(
                    "directa_muestra",
                    0,
                ),
                0,
            )
        ),
        
        "directa_confiabilidad": str(
            resultado_decision_oficial.get(
                "directa_confiabilidad",
                "SIN_DATOS",
            )
            or "SIN_DATOS"
        ).upper().strip(),
        
        "directa_nivel_probabilidad": str(
            resultado_decision_oficial.get(
                "nivel_probabilidad",
                "",
            )
            or ""
        ).upper().strip(),
        
        "directa_clave_probabilidad": str(
            resultado_decision_oficial.get(
                "clave_probabilidad",
                "",
            )
            or ""
        ).strip(),
        "resultado_decision_legacy": resultado_decision_legacy,
        "riesgo_nivel": riesgo_nivel,
        "riesgo_puntos": riesgo_puntos,
        "veto_tecnico_sombra": bool(
            resultado_veto_tecnico_sombra.get(
                "veto_tecnico_sombra",
                False,
            )
        ),

        "cantidad_vetos_tecnicos_sombra": int(
            resultado_veto_tecnico_sombra.get(
                "cantidad_vetos_tecnicos_sombra",
                0,
            )
            or 0
        ),

        "vetos_tecnicos_sombra": list(
            resultado_veto_tecnico_sombra.get(
                "vetos_tecnicos_sombra",
                [],
            )
            or []
        ),

        "modo_veto_tecnico": (
            resultado_veto_tecnico_sombra.get(
                "modo_veto_tecnico",
                "DIAGNOSTICO",
            )
        ),
        "motivos": motivos,
        "detalle_inferencia": resultado_inferencia_legacy,
        "detalle_inferencia_legacy": resultado_inferencia_legacy,
        "riesgo_compuesto": riesgo_compuesto,
        "aprendizaje_historico": aprendizaje,
        "decision_aprendizaje": aprendizaje.get(
            "decision_aprendizaje",
            "",
        ),
        "ajuste_confianza_aprendizaje": ajuste_aprendizaje_legacy,
        "ajuste_ponderacion": ajuste_ponderacion_legacy,
        "ponderacion_estadistica": ponderacion,

        # ==================================================
        # FASE 1 V3 — AUTORIDAD ÚNICA
        # ==================================================
        # La probabilidad histórica V3 alimenta la decisión oficial.
        # La arquitectura legacy queda únicamente como auditoría
        # opcional y no posee autoridad operativa.
        # ==================================================
        "origen_decision_oficial": "PROBABILIDAD_HISTORICA_V3",
        "origen_decision_estadistica": "PROBABILIDAD_HISTORICA_V3",
        "origen_decision_legacy": (
            "CONFIANZA_LEGACY"
            if AUDITORIA_LEGACY_ACTIVA
            else "LEGACY_DESACTIVADO"
        ),
        "auditoria_legacy_activa": AUDITORIA_LEGACY_ACTIVA,
        "sistemas_decision_separados": True,
        "probabilidad_v3": round(probabilidad_estimada, 2),
        "auditoria_separacion_v3": auditoria_separacion_v3,
        "desacuerdo_actual_vs_v3": bool(
            auditoria_separacion_v3.get(
                "desacuerdo_operativo",
                False,
            )
        ),

        # Salida estadística sombra BootIQ V3.
        "modo_probabilidad": modo_probabilidad,
        "probabilidad_estimada": round(probabilidad_estimada, 2),
        "intervalo_probabilidad_inferior": round(
            intervalo_probabilidad_inferior, 2
        ),
        "intervalo_probabilidad_superior": round(
            intervalo_probabilidad_superior, 2
        ),
        "muestra_probabilidad": muestra_probabilidad,
        "wins_probabilidad": wins_probabilidad,
        "losses_probabilidad": losses_probabilidad,
        "confiabilidad_probabilidad": confiabilidad_probabilidad,
        "fuente_probabilidad_principal": fuente_probabilidad_principal,
        "fuente_probabilidad_respaldo": fuente_probabilidad_respaldo,
        "peso_fuente_probabilidad_principal": aprendizaje.get(
            "peso_fuente_probabilidad_principal",
            0.0,
        ),
        "peso_fuente_probabilidad_respaldo": aprendizaje.get(
            "peso_fuente_probabilidad_respaldo",
            0.0,
        ),
        "decision_estadistica_sombra": resultado_decision_estadistica.get(
            "decision", "SIN_DATOS"
        ),
        "operar_estadistico_sombra": bool(
            resultado_decision_estadistica.get("operar", False)
        ),
        "requiere_protocolo_estadistico_sombra": bool(
            resultado_decision_estadistica.get("requiere_protocolo", False)
        ),
        "nivel_probabilidad_principal": resultado_decision_estadistica.get(
            "nivel", ""
        ),
        "clave_probabilidad_principal": resultado_decision_estadistica.get(
            "clave", ""
        ),
        "motivo_decision_estadistica_sombra": resultado_decision_estadistica.get(
            "motivo", ""
        ),
        "resultado_decision_estadistica_sombra": resultado_decision_estadistica,
    }
