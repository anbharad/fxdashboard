"""Approved equivalent yield histories; no implicit substitutions."""
from dataclasses import dataclass

@dataclass(frozen=True)
class YieldAlternative:
    series: str
    provider: str
    url: str

# FRED distributes the US Treasury constant-maturity 2-year series in percent.
# Other currencies have no approved equivalent fallback yet.
USD_FRED = YieldAlternative("DGS2", "FRED DGS2 (US Treasury constant maturity)",
                            "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2")
YIELD_ALTERNATIVES = {"USD": (USD_FRED,)}
