import os
import time
import traceback
import threading
from collections import deque

from flask import Flask, jsonify, request

from data import PumpPortalDataProvider
from agents import (
    RugAgent,
    SniperAgent,
    LiquidityAgent,
    NarrativeAgent,
    CourtAgent
)
from ledger import Ledger
from models import Decision


SCAN_INTERVAL = 60

app = Flask(__name__)

recent_coins = deque(maxlen=200)
data_lock = threading.Lock()

scan_stats = {
    "total": 0,
    "rejected": 0,
    "candidates": 0,
    "last_scan": None,
    "status": "STARTING"
}


# ==============================
# RISK ANALYSIS
# ==============================

def assess(coin):

    results = [
        RugAgent().check(coin),
        SniperAgent().check(coin),
        LiquidityAgent().check(coin),
        NarrativeAgent().check(coin)
    ]

    court = CourtAgent().decide(coin, results)
    results.append(court)

    vetoes = [result for result in results if result.veto]

    verdict = "PASS" if vetoes else "BUY_CANDIDATE"

    named_risk = (
        vetoes[0].agent + ": " + vetoes[0].reason
        if vetoes
        else "No configured veto; risk remains"
    )

    return Decision(
        coin.mint,
        coin.symbol,
        verdict,
        named_risk,
        results
    )


# ==============================
# SAVE COIN
# ==============================

def save_coin(coin, decision):

    item = {
        "name": str(coin.name or "Unknown"),
        "symbol": str(coin.symbol or "N/A"),
        "mint": str(coin.mint or ""),
        "age": round(coin.age_minutes or 0, 2),
        "scan_count": coin.scan_count,
        "verdict": decision.verdict,
        "risk": decision.named_risk,
        "reasons": [
            {
                "agent": str(r.agent),
                "reason": str(r.reason),
                "veto": bool(r.veto)
            }
            for r in decision.reasons
        ]
    }

    with data_lock:
        recent_coins.appendleft(item)

        scan_stats["total"] += 1

        if decision.verdict == "PASS":
            scan_stats["rejected"] += 1
        else:
            scan_stats["candidates"] += 1


# ==============================
# DASHBOARD
# ==============================

@app.route("/")
def home():

    return r"""
<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SOLANA RISK DESK</title>

<style>

:root {
    --bg: #080d16;
    --panel: #101a29;
    --panel2: #142237;
    --border: #24364d;
    --text: #e8f0fa;
    --muted: #8294aa;
    --green: #00e5a0;
    --red: #ff5570;
    --yellow: #ffca65;
}

* {
    box-sizing: border-box;
}

body {
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: Inter, Arial, sans-serif;
}

button, input {
    font: inherit;
}

.topbar {
    height: 72px;
    border-bottom: 1px solid var(--border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 28px;
    background: #0b1320;
    position: sticky;
    top: 0;
    z-index: 10;
}

.brand {
    display: flex;
    align-items: center;
    gap: 13px;
    font-size: 19px;
    font-weight: 800;
    letter-spacing: 1px;
}

.brand-icon {
    width: 38px;
    height: 38px;
    border-radius: 11px;
    background: linear-gradient(135deg, #00e5a0, #087b75);
    display: grid;
    place-items: center;
    color: #06120f;
    font-weight: 900;
}

.brand span {
    color: var(--green);
}

.live {
    color: var(--green);
    font-size: 12px;
    font-weight: bold;
    display: flex;
    align-items: center;
    gap: 8px;
}

.live-dot {
    width: 8px;
    height: 8px;
    background: var(--green);
    border-radius: 50%;
    box-shadow: 0 0 12px var(--green);
}

.container {
    max-width: 1500px;
    margin: auto;
    padding: 28px;
}

.heading {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 25px;
    gap: 15px;
}

.heading h1 {
    margin: 0;
    font-size: 25px;
}

.heading p {
    color: var(--muted);
    font-size: 13px;
    margin: 8px 0 0;
}

.stats {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 15px;
    margin-bottom: 25px;
}

.stat {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 20px;
}

.stat-label {
    color: var(--muted);
    font-size: 12px;
    margin-bottom: 13px;
}

.stat-value {
    font-size: 29px;
    font-weight: 800;
}

.stat-total { color: white; }
.stat-green { color: var(--green); }
.stat-red { color: var(--red); }
.stat-yellow { color: var(--yellow); }

.workspace {
    display: grid;
    grid-template-columns: minmax(0, 1.15fr) minmax(350px, 0.85fr);
    gap: 20px;
    align-items: start;
}

.panel {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 15px;
    overflow: hidden;
}

.panel-header {
    padding: 19px 20px;
    border-bottom: 1px solid var(--border);
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
}

.panel-title {
    font-size: 15px;
    font-weight: 800;
}

.count {
    color: var(--muted);
    font-size: 12px;
}

.toolbar {
    padding: 15px;
    display: flex;
    gap: 9px;
    flex-wrap: wrap;
    border-bottom: 1px solid var(--border);
}

.search {
    flex: 1;
    min-width: 140px;
    background: #091321;
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 11px 13px;
    color: white;
    outline: none;
}

.search:focus {
    border-color: var(--green);
}

.filter {
    border: 1px solid var(--border);
    background: #142237;
    color: var(--muted);
    border-radius: 9px;
    padding: 10px 13px;
    cursor: pointer;
}

.filter.active {
    background: #073c32;
    color: var(--green);
    border-color: #087d64;
}

.coin-list {
    max-height: 690px;
    overflow-y: auto;
}

.coin-row {
    padding: 17px 19px;
    border-bottom: 1px solid #1e2d40;
    cursor: pointer;
    transition: .15s;
}

.coin-row:hover {
    background: #17263b;
}

.coin-row.selected {
    background: #152c35;
    border-left: 3px solid var(--green);
}

.coin-top {
    display: flex;
    justify-content: space-between;
    gap: 10px;
    align-items: center;
}

.coin-name {
    font-weight: 800;
    font-size: 14px;
}

.coin-symbol {
    color: var(--muted);
    font-size: 12px;
    margin-top: 5px;
}

.badge {
    font-size: 10px;
    font-weight: 900;
    padding: 6px 9px;
    border-radius: 6px;
    white-space: nowrap;
}

.badge-red {
    color: var(--red);
    background: #3a1b29;
}

.badge-green {
    color: var(--green);
    background: #10372e;
}

.coin-meta {
    display: flex;
    gap: 17px;
    color: var(--muted);
    font-size: 11px;
    margin-top: 13px;
    flex-wrap: wrap;
}

.detail-content {
    padding: 20px;
}

.empty {
    padding: 55px 20px;
    text-align: center;
    color: var(--muted);
}

.detail-symbol {
    color: var(--green);
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 1px;
}

.detail-name {
    font-size: 25px;
    font-weight: 900;
    margin: 8px 0 15px;
    overflow-wrap: anywhere;
}

.verdict {
    display: inline-block;
    padding: 9px 13px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 900;
}

.verdict-red {
    background: #421b2b;
    color: var(--red);
}

.verdict-green {
    background: #103d32;
    color: var(--green);
}

.section-label {
    color: var(--muted);
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 1px;
    margin: 25px 0 12px;
}

.risk-box {
    background: #0b1421;
    border: 1px solid var(--border);
    padding: 14px;
    border-radius: 10px;
    line-height: 1.6;
    font-size: 13px;
    overflow-wrap: anywhere;
}

.reason {
    display: flex;
    gap: 11px;
    background: #0c1725;
    border: 1px solid #1d3044;
    padding: 13px;
    border-radius: 9px;
    margin-bottom: 9px;
}

.reason-icon {
    font-size: 15px;
}

.reason-name {
    font-weight: 800;
    font-size: 12px;
    margin-bottom: 5px;
}

.reason-text {
    font-size: 12px;
    color: var(--muted);
    line-height: 1.5;
    overflow-wrap: anywhere;
}

.info-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px;
}

.info {
    background: #0b1421;
    border: 1px solid var(--border);
    padding: 13px;
    border-radius: 9px;
}

.info-label {
    font-size: 10px;
    color: var(--muted);
    margin-bottom: 8px;
}

.info-value {
    font-size: 15px;
    font-weight: 800;
    overflow-wrap: anywhere;
}

.mint {
    font-size: 11px;
    color: var(--muted);
    overflow-wrap: anywhere;
    line-height: 1.6;
}

.copy {
    background: #12372f;
    border: 1px solid #176b57;
    color: var(--green);
    border-radius: 7px;
    padding: 9px 12px;
    font-size: 11px;
    font-weight: bold;
    cursor: pointer;
    margin-top: 10px;
}

.footer {
    text-align: center;
    color: #62758c;
    font-size: 11px;
    padding: 25px 10px;
}

@media(max-width: 900px) {
    .workspace {
        grid-template-columns: 1fr;
    }

    .coin-list {
        max-height: 450px;
    }
}

@media(max-width: 600px) {
    .topbar {
        padding: 0 15px;
    }

    .brand {
        font-size: 15px;
    }

    .container {
        padding: 16px 12px;
    }

    .stats {
        grid-template-columns: 1fr 1fr;
        gap: 9px;
    }

    .stat {
        padding: 14px;
    }

    .stat-value {
        font-size: 23px;
    }

    .heading h1 {
        font-size: 20px;
    }

    .detail-name {
        font-size: 21px;
    }
}

</style>
</head>

<body>

<header class="topbar">
    <div class="brand">
        <div class="brand-icon">S</div>
        SOLANA <span>RISK DESK</span>
    </div>

    <div class="live">
        <div class="live-dot"></div>
        LIVE SYSTEM
    </div>
</header>

<main class="container">

    <div class="heading">
        <div>
            <h1>Risk Intelligence Terminal</h1>
            <p>Solana token monitoring and multi-agent risk analysis</p>
        </div>
    </div>

    <section class="stats">

        <div class="stat">
            <div class="stat-label">TOPLAM ANALİZ</div>
            <div class="stat-value stat-total" id="total">0</div>
        </div>

        <div class="stat">
            <div class="stat-label">ALIM ADAYI</div>
            <div class="stat-value stat-green" id="candidates">0</div>
        </div>

        <div class="stat">
            <div class="stat-label">ELENEN COIN</div>
            <div class="stat-value stat-red" id="rejected">0</div>
        </div>

        <div class="stat">
            <div class="stat-label">EKRANDAKİ COIN</div>
            <div class="stat-value stat-yellow" id="visible">0</div>
        </div>

    </section>

    <section class="workspace">

        <div class="panel">

            <div class="panel-header">
                <div class="panel-title">◈ LIVE TOKEN FEED</div>
                <div class="count" id="feedCount">0 COIN</div>
            </div>

            <div class="toolbar">

                <input
                    class="search"
                    id="search"
                    placeholder="Coin veya mint ara..."
                    autocomplete="off"
                >

                <button class="filter active" data-filter="ALL">Tümü</button>
                <button class="filter" data-filter="BUY_CANDIDATE">Aday</button>
                <button class="filter" data-filter="PASS">Elenen</button>

            </div>

            <div class="coin-list" id="coinList">
                <div class="empty">Canlı veriler bekleniyor...</div>
            </div>

        </div>

        <div class="panel">

            <div class="panel-header">
                <div class="panel-title">◈ TOKEN INTELLIGENCE</div>
                <div class="count">RISK REPORT</div>
            </div>

            <div class="detail-content" id="details">
                <div class="empty">
                    <div style="font-size:35px;margin-bottom:15px">◎</div>
                    Analiz raporunu görmek için listeden bir coin seç.
                </div>
            </div>

        </div>

    </section>

    <div class="footer">
        SOLANA RISK DESK · PAPER MODE · NO REAL TRADES
    </div>

</main>

<script>

let allCoins = [];
let selectedMint = null;
let activeFilter = "ALL";

function esc(value) {
    return String(value ?? "").replace(/[&<>"']/g, function(c) {
        return {
            "&": "&",
            "<": "<",
            ">": ">",
            '"': """,
            "'": "'"
        }[c];
    });
}

function badge(verdict) {
    return verdict === "PASS"
        ? '<span class="badge badge-red">ELENDİ</span>'
        : '<span class="badge badge-green">ADAY</span>';
}

function renderStats(coins) {

    const rejected = coins.filter(c => c.verdict === "PASS").length;
    const candidates = coins.filter(c => c.verdict === "BUY_CANDIDATE").length;

    document.getElementById("total").textContent = coins.length;
    document.getElementById("rejected").textContent = rejected;
    document.getElementById("candidates").textContent = candidates;
}

function filteredCoins() {

    const query = document.getElementById("search").value.toLowerCase();

    return allCoins.filter(c => {

        const matchesFilter =
            activeFilter === "ALL" || c.verdict === activeFilter;

        const matchesSearch =
            String(c.symbol).toLowerCase().includes(query) ||
            String(c.name).toLowerCase().includes(query) ||
            String(c.mint).toLowerCase().includes(query);

        return matchesFilter && matchesSearch;
    });
}

function renderList() {

    const coins = filteredCoins();

    document.getElementById("visible").textContent = coins.length;
    document.getElementById("feedCount").textContent = coins.length + " COIN";

    const list = document.getElementById("coinList");

    if (!coins.length) {
        list.innerHTML = '<div class="empty">Bu filtrede coin bulunamadı.</div>';
        return;
    }

    list.innerHTML = coins.map(c => `

        <div class="coin-row ${selectedMint === c.mint ? "selected" : ""}"
             data-mint="${esc(c.mint)}">

            <div class="coin-top">
                <div>
                    <div class="coin-name">${esc(c.name)}</div>
                    <div class="coin-symbol">$${esc(c.symbol)}</div>
                </div>

                ${badge(c.verdict)}
            </div>

            <div class="coin-meta">
                <span>◷ ${esc(c.age)} dk</span>
                <span>⌁ ${esc(c.scan_count)} tarama</span>
            </div>

        </div>

    `).join("");
}

function renderDetails(c) {

    if (!c) return;

    const verdictClass = c.verdict === "PASS"
        ? "verdict-red"
        : "verdict-green";

    const verdictText = c.verdict === "PASS"
        ? "ELENDİ · RİSK TESPİT EDİLDİ"
        : "ALIM ADAYI · ONAY BEKLİYOR";

    const reasons = (c.reasons || []).map(r => `

        <div class="reason">
            <div class="reason-icon">
                ${r.veto ? "🔴" : "🟢"}
            </div>

            <div>
                <div class="reason-name">${esc(r.agent)}</div>
                <div class="reason-text">${esc(r.reason)}</div>
            </div>
        </div>

    `).join("");

    document.getElementById("details").innerHTML = `

        <div class="detail-symbol">$${esc(c.symbol)}</div>

        <div class="detail-name">${esc(c.name)}</div>

        <div class="verdict ${verdictClass}">
            ${verdictText}
        </div>

        <div class="section-label">TOKEN INFORMATION</div>

        <div class="info-grid">

            <div class="info">
                <div class="info-label">TOKEN YAŞI</div>
                <div class="info-value">${esc(c.age)} dk</div>
            </div>

            <div class="info">
                <div class="info-label">TARAMA SAYISI</div>
                <div class="info-value">${esc(c.scan_count)}</div>
            </div>

        </div>

        <div class="section-label">MAIN RISK ASSESSMENT</div>

        <div class="risk-box">${esc(c.risk)}</div>

        <div class="section-label">MULTI-AGENT ANALYSIS</div>

        ${reasons || '<div class="empty">Ajan raporu bulunamadı.</div>'}

        <div class="section-label">CONTRACT ADDRESS / MINT</div>

        <div class="risk-box">
            <div class="mint">${esc(c.mint)}</div>

            <button class="copy" id="copyMint">
                MINT ADRESİNİ KOPYALA
            </button>
        </div>

        <div class="section-label">SYSTEM NOTICE</div>

        <div class="risk-box">
            Bu sonuç otomatik risk değerlendirmesidir.
            Alım işlemi gerçekleştirilmez.
            İnsan onayı gereklidir.
        </div>

    `;

    document.getElementById("copyMint").addEventListener("click", async () => {
        try {
            await navigator.clipboard.writeText(c.mint);
            document.getElementById("copyMint").textContent = "KOPYALANDI ✓";
        } catch (e) {
            document.getElementById("copyMint").textContent = "KOPYALANAMADI";
        }
    });
}

document.getElementById("coinList").addEventListener("click", function(e) {

    const row = e.target.closest(".coin-row");

    if (!row) return;

    selectedMint = row.dataset.mint;

    const coin = allCoins.find(c => c.mint === selectedMint);

    renderList();
    renderDetails(coin);
});

document.getElementById("search").addEventListener("input", renderList);

document.querySelectorAll(".filter").forEach(button => {

    button.addEventListener("click", () => {

        activeFilter = button.dataset.filter;

        document.querySelectorAll(".filter").forEach(b => {
            b.classList.remove("active");
        });

        button.classList.add("active");

        renderList();
    });
});

async function updateDashboard() {

    try {

        const response = await fetch("/api/coins", {
            cache: "no-store"
        });

        if (!response.ok) throw new Error("API error");

        const coins = await response.json();

        allCoins = coins;

        renderStats(coins);
        renderList();

        if (selectedMint) {
            const selected = allCoins.find(c => c.mint === selectedMint);

            if (selected) {
                renderDetails(selected);
            } else {
                selectedMint = null;
            }
        }

    } catch (error) {

        document.getElementById("coinList").innerHTML =
            '<div class="empty">Veri bağlantısı bekleniyor...</div>';

    }
}

updateDashboard();
setInterval(updateDashboard, 5000);

</script>

</body>
</html>
"""


# ==============================
# API
# ==============================

@app.route("/api/coins")
def api_coins():

    with data_lock:
        return jsonify(list(recent_coins))


@app.route("/api/stats")
def api_stats():

    with data_lock:
        return jsonify(dict(scan_stats))


@app.route("/health")
def health():

    return jsonify({"status": "online"})


# ==============================
# WEB SERVER
# ==============================

def start_web():

    port = int(os.environ.get("PORT", 8080))

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False,
        use_reloader=False,
        threaded=True
    )


# ==============================
# CONSOLE
# ==============================

def print_decision(coin, decision):

    print("\n------------------------------", flush=True)
    print("COIN:", coin.name, flush=True)
    print("SYMBOL:", coin.symbol, flush=True)
    print("MINT:", coin.mint, flush=True)
    print("VERDICT:", decision.verdict, flush=True)
    print("MAIN RISK:", decision.named_risk, flush=True)

    for result in decision.reasons:

        status = "VETO" if result.veto else "CLEAR"

        print(
            status,
            "|",
            result.agent,
            "|",
            result.reason,
