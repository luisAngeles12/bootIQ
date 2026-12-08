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
