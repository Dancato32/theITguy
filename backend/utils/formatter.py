"""Plain-English output formatter utilities."""


def bytes_to_human(b: int) -> str:
    if b >= 1024**3: return f"{b/1024**3:.1f} GB"
    if b >= 1024**2: return f"{b/1024**2:.1f} MB"
    if b >= 1024:    return f"{b/1024:.0f} KB"
    return f"{b} bytes"


def pct_label(pct: float) -> str:
    if pct >= 90: return "critically high"
    if pct >= 75: return "high"
    if pct >= 50: return "moderate"
    return "normal"


def health_label(score: int) -> str:
    if score >= 85: return "Your computer is in great shape"
    if score >= 70: return "Your computer is doing well"
    if score >= 55: return "A few things could be improved"
    if score >= 40: return "Your computer needs some attention"
    if score >= 20: return "Your computer is struggling"
    return "Your computer needs urgent attention"

