"""Six-agent risk desk. Agents 1-3 and 6 are deterministic code; no LLM guesses."""
import config
from models import AgentResult

def _missing(value):
    return value is None

class RugAgent:
    name = "RUG"
    def check(self, c):
        checks = [
            (c.mint_authority_open is True, "Mint authority is open"),
            (c.freeze_authority_open is True, "Freeze authority is open"),
            (_missing(c.mint_authority_open) or _missing(c.freeze_authority_open), "Authority data missing"),
            (_missing(c.lp_locked_or_burned_pct) or c.lp_locked_or_burned_pct < config.MIN_LP_LOCK_OR_BURN_PCT, "LP lock/burn below 95% or unknown"),
            (c.linked_wallet_network is True or _missing(c.linked_wallet_network), "Linked-wallet network found or data missing"),
            (_missing(c.top10_holding_pct) or c.top10_holding_pct > config.MAX_TOP10_HOLDING_PCT, "Top 10 concentration above 30% or unknown"),
            (_missing(c.dev_holding_pct) or c.dev_holding_pct > config.MAX_DEV_HOLDING_PCT, "Dev concentration above 2% or unknown"),
        ]
        reasons = [msg for bad, msg in checks if bad]
        return AgentResult(self.name, bool(reasons), "; ".join(reasons) or "No configured RUG veto", "On-chain fields from provider")

class SniperAgent:
    name = "SNIPER"
    def check(self, c):
        reasons = []
        if _missing(c.age_minutes) or c.age_minutes < config.MIN_COIN_AGE_MINUTES:
            reasons.append("Coin younger than 20 minutes or age unavailable")
        if _missing(c.flagged_early_wallets_pct) or c.flagged_early_wallets_pct > config.MAX_FLAGGED_EARLY_WALLETS_HOLDING_PCT:
            reasons.append("Flagged early wallets hold over 10% or data missing")
        return AgentResult(self.name, bool(reasons), "; ".join(reasons) or "No configured SNIPER veto")

class LiquidityAgent:
    name = "LIQUIDITY"
    def check(self, c):
        reasons = []
        fields = [c.liquidity_usd, c.fdv_usd, c.lp_jump_1h_pct, c.trades_per_hour, c.volume_1h_usd]
        if any(_missing(x) for x in fields):
            reasons.append("Liquidity metrics incomplete")
        else:
            if c.liquidity_usd < config.MIN_LIQUIDITY_USD:
                reasons.append("Liquidity below $40k")
            if c.fdv_usd <= 0 or (c.liquidity_usd / c.fdv_usd * 100) < config.MIN_LIQUIDITY_TO_FDV_PCT:
                reasons.append("Liquidity below 8% of FDV")
            if c.lp_jump_1h_pct >= config.MAX_LP_JUMP_1H_PCT:
                reasons.append("LP jumped 20%+ in one hour")
            if c.trades_per_hour < config.MIN_TRADES_PER_HOUR:
                reasons.append("Fewer than 150 trades/hour")
            if c.liquidity_usd <= 0 or (c.volume_1h_usd / c.liquidity_usd) > config.MAX_VOLUME_TO_LIQUIDITY_RATIO:
                reasons.append("Volume exceeds 3x liquidity")
        return AgentResult(self.name, bool(reasons), "; ".join(reasons) or "No configured LIQUIDITY veto")

class NarrativeAgent:
    name = "NARRATIVE"
    def check(self, c):
        n = c.narrative or {}
        required = ["story", "stage", "shill_pattern", "catalysts_48h", "dev_red_flags", "evidence"]
        missing = [k for k in required if n.get(k) is None]
        reasons = []
        if missing:
            reasons.append("Narrative data missing: " + ", ".join(missing))
        if n.get("stage") != "early":
            reasons.append("Narrative is not early")
        if n.get("shill_pattern") != "organic":
            reasons.append("Shilling is not verified organic")
        if n.get("catalysts_48h"):
            reasons.append("Dated catalyst within 48h")
        if n.get("dev_red_flags"):
            reasons.append("Developer red flags reported")
        return AgentResult(self.name, bool(reasons), "; ".join(reasons) or "Narrative passes mock/provider checks",
                           str(n.get("evidence", "No evidence")))

class CourtAgent:
    name = "COURT"
    def decide(self, c, results):
        vetoes = [r for r in results if r.veto]
        if c.scan_count < config.MIN_SCANS_BEFORE_JUDGMENT:
            return AgentResult(self.name, True, "Fewer than 3 completed scans")
        if vetoes:
            return AgentResult(self.name, True, "PASS: " + vetoes[0].agent + " veto — " + vetoes[0].reason)
        # A BUY verdict is only a paper candidate; no position is opened here.
        return AgentResult(self.name, False, "BUY CANDIDATE: no configured veto; death risk not proven absent")

class ExitGuardAgent:
    name = "EXIT_GUARD"
    def check(self, position, update, now_hours):
        if not update:
            return AgentResult(self.name, True, "No fresh position data — hold action blocked; request fresh data")
        gain = update.get("gain_pct")
        lp_change = update.get("lp_change_pct")
        change_5m = update.get("price_change_5m_pct")
        if None in (gain, lp_change, change_5m):
            return AgentResult(self.name, True, "Stale/incomplete exit data — no automated action")
        reasons = []
        if lp_change <= config.EXIT_LP_DROP_PCT: reasons.append("LP fell 15%")
        if change_5m <= config.EXIT_DROP_5M_PCT: reasons.append("Price fell 12% in 5 minutes")
        if gain <= config.HARD_STOP_PCT: reasons.append("Hard stop at -18%")
        if position.half_taken and position.peak_gain_pct - gain >= config.TRAILING_DRAWDOWN_AFTER_HALF_PCT:
            reasons.append("25% trailing drawdown after half exit")
        if now_hours >= config.TIME_STOP_HOURS: reasons.append("24-hour time stop")
        return AgentResult(self.name, bool(reasons), "; ".join(reasons) or "No exit trigger")
