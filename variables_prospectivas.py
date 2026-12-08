"""Offline causal feature extraction. No labels, broker, or production memory."""
from math import isfinite
from motor_causal_prospectivo import Candle, Opportunity

FEATURE_NAMES = (
    "body_fraction", "upper_wick_fraction", "lower_wick_fraction",
    "close_position", "body_direction", "relative_range", "zero_range",
)


def validate_history(opportunity):
    if not isinstance(opportunity, Opportunity):
        raise ValueError("INVALID_OPPORTUNITY")
    t = opportunity.signal_ts
    h = opportunity.history
    if type(t) is not int or t % 60 or not isinstance(h, tuple) or not h:
        raise ValueError("INVALID_HISTORY")
    for i, c in enumerate(h):
        if (not isinstance(c, Candle) or c.asset != opportunity.asset
                or c.opened != t - 60 * (len(h) - i)):
            raise ValueError("NONCAUSAL_OR_DISCONTINUOUS_HISTORY")
    return h


def geometry(opportunity):
    """Last closed candle only. Zero range is encoded explicitly."""
    c = validate_history(opportunity)[-1]
    span = c.high - c.low
    body = c.close - c.open
    if span == 0:
        values = (0.0, 0.0, 0.0, 0.5, 0, 0.0, 1)
    else:
        values = (
            abs(body) / span,
            (c.high - max(c.open, c.close)) / span,
            (min(c.open, c.close) - c.low) / span,
            (c.close - c.low) / span,
            1 if body > 0 else -1 if body < 0 else 0,
            span / c.open,
            0,
        )
    if not all(isfinite(v) for v in values):
        raise ValueError("NONFINITE_FEATURE")
    return dict(zip(FEATURE_NAMES, values))


VOLATILITY_NAMES = (
    "atr14_relative", "range_to_prior14", "atr5_to_atr14",
    "close_return_std14", "prior_range_zero", "atr14_zero",
)


def volatility(opportunity):
    """Fixed windows; prior range reference excludes the current candle."""
    from statistics import fmean, pstdev
    h = validate_history(opportunity)
    if len(h) < 15:
        raise ValueError("INSUFFICIENT_VOLATILITY_HISTORY")
    current = h[-1]
    true_ranges = [
        max(c.high-c.low, abs(c.high-p.close), abs(c.low-p.close))
        for p,c in zip(h[-15:-1],h[-14:])
    ]
    atr14 = fmean(true_ranges)
    atr5 = fmean(true_ranges[-5:])
    prior_range = fmean(c.high-c.low for c in h[-15:-1])
    returns = [(c.close-p.close)/p.close
               for p,c in zip(h[-15:-1],h[-14:])]
    values = (
        atr14/current.close,
        (current.high-current.low)/prior_range if prior_range else 0.0,
        atr5/atr14 if atr14 else 0.0,
        pstdev(returns),
        int(prior_range == 0),
        int(atr14 == 0),
    )
    if not all(isfinite(v) for v in values):
        raise ValueError("NONFINITE_FEATURE")
    return dict(zip(VOLATILITY_NAMES, values))


MOMENTUM_NAMES = (
    "return1", "return5", "return10", "direction_balance5",
    "efficiency10", "signed_acceleration5", "body_fraction_change5",
)


def momentum(opportunity):
    """Fixed, closed-candle measurements, not directional trading rules."""
    from statistics import fmean
    h = validate_history(opportunity)
    if len(h) < 11:
        raise ValueError("INSUFFICIENT_MOMENTUM_HISTORY")
    closes = [c.close for c in h[-11:]]
    returns = [(b-a)/a for a,b in zip(closes,closes[1:])]
    changes = [b-a for a,b in zip(closes,closes[1:])]
    path = sum(abs(x) for x in changes)
    def body_fraction(c):
        span = c.high-c.low
        return abs(c.close-c.open)/span if span else 0.0
    values = (
        returns[-1],
        (closes[-1]-closes[-6])/closes[-6],
        (closes[-1]-closes[0])/closes[0],
        sum(1 if x>0 else -1 if x<0 else 0 for x in changes[-5:])/5,
        (closes[-1]-closes[0])/path if path else 0.0,
        fmean(returns[-5:])-fmean(returns[:5]),
        fmean(body_fraction(c) for c in h[-5:])-
        fmean(body_fraction(c) for c in h[-10:-5]),
    )
    if not all(isfinite(v) for v in values):
        raise ValueError("NONFINITE_FEATURE")
    return dict(zip(MOMENTUM_NAMES, values))


STRUCTURE_NAMES = (
    "structure_position20", "higher_high_fraction10", "lower_low_fraction10",
    "higher_low_fraction10", "lower_high_fraction10", "structure_width20",
    "structure_zero_range20",
)


def structure(opportunity):
    """Prior 20 candle envelope and ten closed-candle transitions."""
    h = validate_history(opportunity)
    if len(h) < 21:
        raise ValueError("INSUFFICIENT_STRUCTURE_HISTORY")
    prior = h[-21:-1]
    upper = max(c.high for c in prior)
    lower = min(c.low for c in prior)
    width = upper-lower
    close = h[-1].close
    pairs = tuple(zip(h[-11:-1],h[-10:]))
    values = (
        (close-lower)/width if width else 0.5,
        sum(b.high>a.high for a,b in pairs)/10,
        sum(b.low<a.low for a,b in pairs)/10,
        sum(b.low>a.low for a,b in pairs)/10,
        sum(b.high<a.high for a,b in pairs)/10,
        width/close,
        int(width==0),
    )
    if not all(isfinite(v) for v in values):
        raise ValueError("NONFINITE_FEATURE")
    return dict(zip(STRUCTURE_NAMES, values))


LEVEL_NAMES = (
    "support_distance_atr14", "resistance_distance_atr14",
    "support_available", "resistance_available",
    "support_age_minutes", "resistance_age_minutes",
    "level_atr_zero",
)


def levels(opportunity):
    """Nearest confirmed historical pivots on either side of current close.

    Strict two-neighbor pivots, confirmed using only the prior 29 candles.
    Current candle excluded from pivot detection and ATR reference.
    Missing distances and ages use zero with explicit availability flags.
    These are research proxies, not production support/resistance levels.
    """
    from statistics import fmean
    h = validate_history(opportunity)
    if len(h) < 30:
        raise ValueError("INSUFFICIENT_LEVEL_HISTORY")
    prior = h[-30:-1]
    close = h[-1].close
    atr = fmean(max(c.high-c.low, abs(c.high-p.close), abs(c.low-p.close))
                for p,c in zip(prior[-15:-1],prior[-14:]))
    supports = []
    resistances = []
    for i in range(2,len(prior)-2):
        c = prior[i]
        neighbors = prior[i-2:i]+prior[i+1:i+3]
        if c.low <= close and all(c.low < x.low for x in neighbors):
            supports.append(c)
        if c.high >= close and all(c.high > x.high for x in neighbors):
            resistances.append(c)
    s = max(supports,key=lambda c:(c.low,c.opened),default=None)
    r = min(resistances,key=lambda c:(c.high,-c.opened),default=None)
    values = (
        (close-s.low)/atr if s is not None and atr else 0.0,
        (r.high-close)/atr if r is not None and atr else 0.0,
        int(s is not None),
        int(r is not None),
        (opportunity.signal_ts-s.opened-60)/60 if s is not None else 0.0,
        (opportunity.signal_ts-r.opened-60)/60 if r is not None else 0.0,
        int(atr==0),
    )
    if not all(isfinite(v) for v in values):
        raise ValueError("NONFINITE_FEATURE")
    return dict(zip(LEVEL_NAMES, values))


INTERACTION_NAMES = (
    "signed_body_expansion", "wick_imbalance_position",
    "efficiency_volatility", "momentum_structure",
    "support_proximity_lower_wick", "resistance_proximity_upper_wick",
)
BASE_NAMES = FEATURE_NAMES + VOLATILITY_NAMES + MOMENTUM_NAMES + STRUCTURE_NAMES + LEVEL_NAMES
ALL_FEATURE_NAMES = BASE_NAMES + INTERACTION_NAMES


def extract(opportunity):
    """Fixed feature schema; no fitting, labels, external state or decisions."""
    result = {}
    for family in (geometry, volatility, momentum, structure, levels):
        result.update(family(opportunity))
    f = result
    values = (
        f["body_direction"] * f["body_fraction"] * f["range_to_prior14"],
        (f["lower_wick_fraction"]-f["upper_wick_fraction"]) * (2*f["close_position"]-1),
        f["efficiency10"] * f["atr5_to_atr14"],
        f["return5"] * (2*f["structure_position20"]-1),
        f["lower_wick_fraction"]/(1+f["support_distance_atr14"])
        if f["support_available"] and not f["level_atr_zero"] else 0.0,
        f["upper_wick_fraction"]/(1+f["resistance_distance_atr14"])
        if f["resistance_available"] and not f["level_atr_zero"] else 0.0,
    )
    result.update(zip(INTERACTION_NAMES, values))
    if tuple(result) != ALL_FEATURE_NAMES or len(set(ALL_FEATURE_NAMES)) != len(ALL_FEATURE_NAMES):
        raise ValueError("INVALID_FEATURE_SCHEMA")
    if not all(isfinite(v) for v in result.values()):
        raise ValueError("NONFINITE_FEATURE")
    return result
