import time
import config
from data import MockDataProvider
from agents import RugAgent, SniperAgent, LiquidityAgent, NarrativeAgent, CourtAgent
from models import Decision
from ledger import Ledger

def assess(coin):
    results = [
        RugAgent().check(coin),
        SniperAgent().check(coin),
        LiquidityAgent().check(coin),
        NarrativeAgent().check(coin),
    ]
    court = CourtAgent().decide(coin, results)
    results.append(court)
    vetoes = [r for r in results if r.veto]
    verdict = "PASS" if vetoes else "BUY_CANDIDATE"
    named_risk = f"{vetoes[0].agent}: {vetoes[0].reason}" if vetoes else "No configured veto; unquantified market risk remains"
    return Decision(coin.mint, coin.symbol, verdict, named_risk, results)

def run_mock():
    ledger = Ledger()
    provider = MockDataProvider()
    print("SOLANA RISK DESK — MOCK / PAPER MODE")
    print("No wallet. No private keys. No real orders. Human approval required.")
    for coin in provider.fetch_new_coins():
        decision = assess(coin)
        ledger.record_decision(decision, coin.scan_count)
        print(f"\\n{coin.symbol}: {decision.verdict}")
        print(f"Named risk: {decision.named_risk}")
        for result in decision.reasons:
            status = "VETO" if result.veto else "CLEAR"
            print(f"  [{status}] {result.agent}: {result.reason}")
            if result.evidence:
                print(f"       Evidence: {result.evidence}")
        if decision.verdict == "BUY_CANDIDATE":
            print("  NOT OPENED: candidate only; explicit human approval is required.")
    ledger.show_ledger()

def run_live_loop():
    raise NotImplementedError(
        "Live providers are deliberately not enabled. First select/verify Solana "
        "on-chain data and X access providers; then implement freshness checks."
    )

if __name__ == "__main__":
    if config.MOCK_MODE:
        run_mock()
    else:
        run_live_loop()
