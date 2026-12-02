"""Mock provider for the first run. Replace with verified Solana/X providers later."""
from models import CoinSnapshot

class MockDataProvider:
    def fetch_new_coins(self):
        # Deliberately includes one obvious veto and one clean-looking mock candidate.
        return [
            CoinSnapshot(
                mint="MOCK_RUG_MINT", symbol="RUG", name="Mock Rug",
                age_minutes=42, mint_authority_open=True, freeze_authority_open=False,
                lp_locked_or_burned_pct=98, linked_wallet_network=False,
                top10_holding_pct=18, dev_holding_pct=1,
                flagged_early_wallets_pct=2, liquidity_usd=85000, fdv_usd=700000,
                lp_jump_1h_pct=4, trades_per_hour=420, volume_1h_usd=110000,
                scan_count=3,
                narrative={"story":"Mock community meme","stage":"early",
                           "shill_pattern":"organic","catalysts_48h":[],
                           "dev_red_flags":[],"evidence":"MOCK DATA — no live X evidence"}
            ),
            CoinSnapshot(
                mint="MOCK_CANDIDATE_MINT", symbol="SAFE", name="Mock Candidate",
                age_minutes=28, mint_authority_open=False, freeze_authority_open=False,
                lp_locked_or_burned_pct=98, linked_wallet_network=False,
                top10_holding_pct=22, dev_holding_pct=1.1,
                flagged_early_wallets_pct=4, liquidity_usd=90000, fdv_usd=800000,
                lp_jump_1h_pct=5, trades_per_hour=260, volume_1h_usd=150000,
                scan_count=3,
                narrative={"story":"A small community meme gaining attention",
                           "stage":"early","shill_pattern":"organic",
                           "catalysts_48h":[],"dev_red_flags":[],
                           "evidence":"MOCK DATA — no live X evidence"}
            )
        ]

    def fetch_position_updates(self, positions):
        # No market data is simulated in this initial ledger-only run.
        return {}
