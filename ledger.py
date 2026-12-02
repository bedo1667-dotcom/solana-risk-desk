"""SQLite audit ledger and threat-cost attribution for paper decisions."""
import sqlite3
from datetime import datetime, timezone
import config

class Ledger:
    def __init__(self, path=config.DATABASE_PATH):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS scans(
          id INTEGER PRIMARY KEY, ts TEXT, mint TEXT, symbol TEXT,
          verdict TEXT, named_risk TEXT, scan_count INTEGER);
        CREATE TABLE IF NOT EXISTS agent_events(
          id INTEGER PRIMARY KEY, scan_id INTEGER, agent TEXT,
          veto INTEGER, reason TEXT, evidence TEXT);
        CREATE TABLE IF NOT EXISTS paper_positions(
          id INTEGER PRIMARY KEY, mint TEXT, symbol TEXT, ticket_usd REAL,
          status TEXT, opened_at TEXT, closed_at TEXT, pnl_usd REAL DEFAULT 0,
          exit_reason TEXT);
        """)
        self.db.commit()

    def record_decision(self, decision, scan_count):
        cur = self.db.execute(
            "INSERT INTO scans(ts,mint,symbol,verdict,named_risk,scan_count) VALUES(?,?,?,?,?,?)",
            (decision.decided_at, decision.mint, decision.symbol, decision.verdict,
             decision.named_risk, scan_count))
        scan_id = cur.lastrowid
        for r in decision.reasons:
            self.db.execute(
                "INSERT INTO agent_events(scan_id,agent,veto,reason,evidence) VALUES(?,?,?,?,?)",
                (scan_id, r.agent, int(r.veto), r.reason, r.evidence))
        self.db.commit()
        return scan_id

    def open_paper_position(self, mint, symbol, ticket_usd=config.PAPER_TICKET_USD):
        cur = self.db.execute(
            "INSERT INTO paper_positions(mint,symbol,ticket_usd,status,opened_at) VALUES(?,?,?,?,?)",
            (mint, symbol, ticket_usd, "OPEN", datetime.now(timezone.utc).isoformat()))
        self.db.commit()
        return cur.lastrowid

    def threat_costs(self):
        # Attribute realized paper losses to the veto reason that would have blocked
        # the corresponding losing candidate. Until closed paper trades exist, costs are zero.
        rows = self.db.execute("""
          SELECT ae.agent, COALESCE(SUM(MAX(0, -pp.pnl_usd)),0) AS avoided_loss_usd,
                 COUNT(DISTINCT ae.scan_id) AS veto_count
          FROM agent_events ae
          LEFT JOIN scans s ON s.id=ae.scan_id
          LEFT JOIN paper_positions pp ON pp.mint=s.mint AND pp.status='CLOSED'
          WHERE ae.veto=1
          GROUP BY ae.agent ORDER BY avoided_loss_usd DESC, veto_count DESC
        """).fetchall()
        return [dict(r) for r in rows]

    def show_ledger(self):
        scans = self.db.execute("SELECT * FROM scans ORDER BY id DESC LIMIT 20").fetchall()
        costs = self.threat_costs()
        print("\\n=== RECENT DECISIONS ===")
        for r in scans:
            print(f"{r['symbol']:<8} {r['verdict']:<12} {r['named_risk']}")
        print("\\n=== THREAT COST LEDGER ===")
        if not costs:
            print("No veto events yet.")
        for r in costs:
            print(f"{r['agent']:<14} vetoes={r['veto_count']} avoided_loss=${r['avoided_loss_usd']:.2f}")
        print("Note: avoided-loss attribution remains $0 until counterfactual/closed paper outcomes are recorded.")
