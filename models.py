from dataclasses import dataclass, field
from typing import Optional, List, Dict
from datetime import datetime, timezone

def utc_now():
    return datetime.now(timezone.utc).isoformat()

@dataclass
class CoinSnapshot:
    mint: str
    symbol: str
    name: str
    age_minutes: float
    mint_authority_open: Optional[bool]
    freeze_authority_open: Optional[bool]
    lp_locked_or_burned_pct: Optional[float]
    linked_wallet_network: Optional[bool]
    top10_holding_pct: Optional[float]
    dev_holding_pct: Optional[float]
    flagged_early_wallets_pct: Optional[float]
    liquidity_usd: Optional[float]
    fdv_usd: Optional[float]
    lp_jump_1h_pct: Optional[float]
    trades_per_hour: Optional[int]
    volume_1h_usd: Optional[float]
    price_change_5m_pct: float = 0.0
    lp_change_pct: float = 0.0
    scan_count: int = 0
    first_seen_at: str = field(default_factory=utc_now)
    narrative: Optional[Dict] = None

@dataclass
class AgentResult:
    agent: str
    veto: bool
    reason: str
    evidence: str = ""
    checked_at: str = field(default_factory=utc_now)

@dataclass
class Decision:
    mint: str
    symbol: str
    verdict: str
    named_risk: str
    reasons: List[AgentResult]
    decided_at: str = field(default_factory=utc_now)

@dataclass
class PaperPosition:
    mint: str
    symbol: str
    entry_price: float
    ticket_usd: float = 20.0
    opened_at: str = field(default_factory=utc_now)
    half_taken: bool = False
    peak_gain_pct: float = 0.0
    status: str = "OPEN"
