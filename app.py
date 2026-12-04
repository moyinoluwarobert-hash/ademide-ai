import os
import hmac
from datetime import datetime, timezone

import ccxt
import pandas as pd
import psycopg
import streamlit as st
from psycopg.rows import dict_row

st.set_page_config(page_title="ADEMIDE AI", page_icon="◆", layout="wide")

st.markdown("""
<style>
[data-testid="stAppViewContainer"]{background:#0b1220}
[data-testid="stSidebar"]{background:#101a2b}
.block-container{max-width:1240px;padding:1.3rem 1rem 3rem}
h1,h2,h3,p,label,span{color:#edf3ff}
[data-testid="stMetric"]{background:#142238;border:1px solid #2a405d;padding:14px;border-radius:14px}
[data-testid="stMetricLabel"]{color:#b7c7dc!important}
[data-testid="stMetricValue"]{color:#fff!important}
.stButton>button{border-radius:10px;min-height:42px;font-weight:600}
@media(max-width:700px){.block-container{padding:.8rem .6rem 2rem}h1{font-size:1.8rem!important}}
</style>
""", unsafe_allow_html=True)

def setting(name, default=""):
    try:
        value = st.secrets.get(name, default)
    except Exception:
        value = default
    return value or os.getenv(name, default)

DATABASE_URL = setting("ADEMIDE_DATABASE_URL") or setting("DATABASE_URL")

# Always enforce the project-scoped username for this Supabase shared Session Pooler.
# Keep the saved password and host intact; never display the password.
from urllib.parse import urlsplit, urlunsplit, quote, unquote

if DATABASE_URL and "pooler.supabase.com" in DATABASE_URL:
    _parts = urlsplit(DATABASE_URL)
    _password = _parts.password or ""
    _userinfo = "postgres.qlevkecbznfdmuxybhuc"
    if _password:
        _userinfo += ":" + quote(unquote(_password), safe="")
    _netloc = _userinfo + "@" + _parts.hostname
    if _parts.port:
        _netloc += ":" + str(_parts.port)
    DATABASE_URL = urlunsplit((_parts.scheme, _netloc, _parts.path, _parts.query, _parts.fragment))
# Safe deployment diagnostics: expose only host, port, database, and username (never credentials).
try:
    _db_parts = urlsplit(DATABASE_URL) if DATABASE_URL else None
    DB_DIAGNOSTIC = (
        f"{_db_parts.username or '(no username)'}@{_db_parts.hostname or '(no host)'}:"
        f"{_db_parts.port or 5432}/{(_db_parts.path or '/postgres').lstrip('/')}"
    ) if _db_parts else "not configured"
except Exception:
    DB_DIAGNOSTIC = "connection string could not be parsed"

APP_BUILD = "pooler-user-fix-diagnostic-2026-12-04"

ADMIN_USERNAME = setting("ADEMIDE_ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = setting("ADEMIDE_ADMIN_PASSWORD")

def db():
    if not DATABASE_URL:
        raise RuntimeError("ADEMIDE_DATABASE_URL is missing from Streamlit Community Cloud app secrets.")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10)

def get_account():
    with db() as conn:
        return conn.execute("SELECT * FROM paper_account WHERE id=1").fetchone()

def get_trades():
    with db() as conn:
        return conn.execute("SELECT * FROM paper_trades ORDER BY opened_at DESC LIMIT 100").fetchall()

def get_events():
    with db() as conn:
        return conn.execute("SELECT created_at, level, message, details FROM worker_events ORDER BY created_at DESC LIMIT 30").fetchall()

def set_paused(paused):
    with db() as conn:
        conn.execute(
            "UPDATE paper_account SET paused=%s, pause_reason=%s, updated_at=now() WHERE id=1",
            (paused, "PAUSED FROM DASHBOARD" if paused else None)
        )
        conn.commit()

def market_snapshot():
    exchange = ccxt.kraken({"enableRateLimit": True, "timeout": 15000})
    rows = exchange.fetch_ohlcv("BTC/USDT", timeframe="15m", limit=120)
    if not rows:
        raise RuntimeError("Kraken returned no BTC/USDT candles.")
    frame = pd.DataFrame(rows, columns=["ms","open","high","low","close","volume"])
    frame["time"] = pd.to_datetime(frame["ms"], unit="ms", utc=True)
    frame["EMA 9"] = frame["close"].ewm(span=9, adjust=False).mean()
    frame["EMA 21"] = frame["close"].ewm(span=21, adjust=False).mean()
    return frame

if not st.session_state.get("authenticated"):
    st.title("ADEMIDE AI")
    st.caption("PRIVATE BTC PAPER-TRADING DASHBOARD")
    st.info("Safe test mode · Virtual funds only · No exchange order access")
    if not ADMIN_PASSWORD:
        st.error("Dashboard login is not configured yet. Add ADEMIDE_ADMIN_USERNAME and ADEMIDE_ADMIN_PASSWORD to the app's Streamlit secrets.")
        st.stop()
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in", use_container_width=True)
    if submitted:
        good_user = hmac.compare_digest(username.strip(), str(ADMIN_USERNAME))
        good_pass = hmac.compare_digest(password, str(ADMIN_PASSWORD))
        if good_user and good_pass:
            st.session_state.authenticated = True
            st.session_state.username = username.strip()
            st.rerun()
        st.error("Username or password is incorrect.")
    st.stop()

st.title("ADEMIDE AI")
st.caption("Persistent paper-trading account · Signed in as " + st.session_state.username)\nst.caption(f"Build: {APP_BUILD} · Database target: {DB_DIAGNOSTIC}")
st.warning("SAFE TEST MODE — virtual funds only. This dashboard cannot place real exchange orders.")

with st.sidebar:
    st.subheader("Control centre")
    st.caption("Market: BTC/USDT · 15-minute chart")
    if st.button("Log out", use_container_width=True):
        st.session_state.authenticated = False
        st.session_state.pop("username", None)
        st.rerun()
    st.divider()
    st.markdown("**Paper risk limits**")
    st.write("Risk per trade: **0.5%**")
    st.write("Maximum exposure: **25%**")
    st.write("Stop loss: **1.5%**")
    st.write("Take profit: **3%**")
    st.write("Daily loss limit: **2%**")
    st.write("Maximum drawdown: **6%**")
    st.write("Maximum trades/day: **3**")
    st.write("Cooldown: **30 minutes**")
    st.write("Estimated fee: **0.10% per side**")
    st.caption("These are worker-side limits, not editable dashboard sliders.")

try:
    account = get_account()
    if not account:
        st.error("The paper_account row is missing. The dashboard will not create or reset account data automatically.")
        st.stop()
    trades = get_trades()
    events = get_events()
except Exception as exc:
    st.error("Could not connect to the ADEMIDE AI Supabase database.")
    st.code(str(exc))
    st.caption(f"Build: {APP_BUILD} · Database target: {DB_DIAGNOSTIC}")\n    st.caption("The password is never displayed. If this build marker is absent after redeploy, Streamlit is running an older commit.")
    st.stop()

left, right = st.columns([1, 1])
with left:
    st.metric("Worker status", "PAUSED" if account["paused"] else "ENABLED")
with right:
    st.metric("Latest worker signal", account["last_signal"] or "WAIT")

if account["paused"]:
    st.warning("Paper worker is paused. " + (account["pause_reason"] or "No reason recorded."))
    if st.button("Resume paper worker", type="primary"):
        set_paused(False)
        st.rerun()
else:
    st.success("Paper worker is not paused.")
    if st.button("Pause paper worker", type="secondary"):
        set_paused(True)
        st.rerun()

position = account["position"]
cash = float(account["cash"])
initial = float(account["initial_balance"])
price = float(account["last_price"]) if account["last_price"] is not None else None
equity = cash + (float(position["qty"]) * price if position and price else 0)
realized = sum(float(t["pnl"] or 0) for t in trades if t["side"] == "SELL")
closed_count = sum(1 for t in trades if t["side"] == "SELL")
wins = sum(1 for t in trades if t["side"] == "SELL" and float(t["pnl"] or 0) > 0)

a,b,c,d = st.columns(4)
a.metric("Virtual equity", f"${equity:,.2f}")
b.metric("Available cash", f"${cash:,.2f}")
c.metric("BTC market price", f"${price:,.2f}" if price else "—")
d.metric("Closed-trade win rate", f"{wins/closed_count*100:.1f}%" if closed_count else "—")

st.caption("Initial virtual balance: $%.2f · Last worker check: %s" % (
    initial, account["last_check"].astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    if account["last_check"] else "Not yet recorded"
))

if position:
    st.subheader("Open simulated BTC position")
    p1,p2,p3 = st.columns(3)
    p1.metric("Entry price", f"${float(position['entry']):,.2f}")
    p2.metric("Stop loss", f"${float(position['stop']):,.2f}")
    p3.metric("Take profit", f"${float(position['target']):,.2f}")
else:
    st.info("No open simulated BTC position.")

st.subheader("Bitcoin market · 15-minute candles")
try:
    frame = market_snapshot()
    st.line_chart(frame.set_index("time")[["close","EMA 9","EMA 21"]].tail(100))
    st.caption("Public Kraken market data. Strategy uses EMA 9/21 and RSI confirmation on completed candles.")
except Exception as exc:
    st.warning("Live chart temporarily unavailable: " + str(exc))

st.subheader("Paper trade journal")
if trades:
    display = []
    for trade in trades:
        display.append({
            "Time (UTC)": trade["opened_at"],
            "Side": trade["side"],
            "Entry": float(trade["entry_price"]),
            "Exit": float(trade["exit_price"]) if trade["exit_price"] is not None else None,
            "Quantity": float(trade["qty"]),
            "P/L": float(trade["pnl"]),
            "Reason": trade["reason"],
            "Status": "CLOSED" if trade["closed_at"] else "OPEN"
        })
    st.dataframe(pd.DataFrame(display), use_container_width=True, hide_index=True)
else:
    st.info("No simulated trades recorded yet. The system waits when entry conditions are not met.")

st.subheader("Worker activity")
if events:
    event_rows = [{"Time (UTC)": e["created_at"], "Level": e["level"], "Event": e["message"]} for e in events]
    st.dataframe(pd.DataFrame(event_rows), use_container_width=True, hide_index=True)
else:
    st.info("No worker events recorded yet.")

st.info("The dashboard reads the same Supabase account used by the background worker. A 15-minute scheduled GitHub job is not continuous monitoring; new trade entries remain disabled in that schedule. Do not add exchange API keys or real funds.")
