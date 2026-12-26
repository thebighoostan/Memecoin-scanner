import json
import os
import time
import logging
import html
import requests
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
MIN_LIQUIDITY = float(os.getenv("MIN_LIQUIDITY_USD", "5000"))
MIN_VOL_5M = float(os.getenv("MIN_VOLUME_5M_USD", "1000"))
MAX_AGE = float(os.getenv("MAX_PAIR_AGE_HOURS", "48"))
MIN_SCORE = int(os.getenv("MIN_ALERT_SCORE", "55"))
DEX = "https://api.dexscreener.com"
RUG = "https://api.rugcheck.xyz"
STATE = "seen_mints.json"
s = requests.Session()
s.headers["User-Agent"] = "SolanaMemeScanner/1.0"

def get(url):
    r=s.get(url, timeout=20); r.raise_for_status(); return r.json()

def age_hours(p):
    t=p.get("pairCreatedAt")
    return max(0,(time.time()*1000-float(t))/3600000) if t else None

def score(p):
    points=[]; risks=[]; n=0
    liq=float((p.get("liquidity") or {}).get("usd") or 0)
    vol=p.get("volume") or {}; v5=float(vol.get("m5") or 0); v1=float(vol.get("h1") or 0)
    tx=(p.get("txns") or {}).get("m5") or {}
    buys=int(tx.get("buys") or 0); sells=int(tx.get("sells") or 0)
    pc=p.get("priceChange") or {}; ch=float(pc.get("m5") or 0)
    age=age_hours(p)
    if liq>=25000: n+=20; points.append("Liquidity ≥ $25k")
    elif liq>=MIN_LIQUIDITY: n+=12; points.append("Liquidity meets minimum")
    else: risks.append("Thin liquidity")
    if v5>=10000: n+=20; points.append("Strong 5m volume")
    elif v5>=MIN_VOL_5M: n+=12; points.append("5m volume present")
    else: risks.append("Low 5m volume")
    if buys+sells>=20 and buys>sells*1.3: n+=15; points.append("Buy-side transaction imbalance")
    elif sells>buys*1.5: risks.append("Sell-side transaction imbalance")
    if v1>=50000: n+=10; points.append("High 1h volume")
    if ch>10: n+=10; points.append("Positive 5m momentum")
    elif ch < -15: risks.append("Sharp 5m decline")
    if age is not None and age<=6: n+=15; points.append("Very new pool")
    elif age is not None and age<=MAX_AGE: n+=8; points.append("New pool")
    elif age is None: risks.append("Pool age unavailable")
    return min(100,n),points,risks

def send(text):
    r=requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                    json={"chat_id":CHAT_ID,"text":text,"parse_mode":"HTML","disable_web_page_preview":True},timeout=20)
    r.raise_for_status()

def main():
    seen=set()
    try:
        seen=set(json.loads(open(STATE).read()))
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    mints=[]
    for endpoint in ("/token-profiles/latest/v1","/token-boosts/latest/v1"):
        try:
            data=get(DEX+endpoint)
            if isinstance(data,list):
                mints += [x.get("tokenAddress","") for x in data if x.get("chainId")=="solana"]
        except Exception as e: print("Discovery feed error:",e)
    mints=list(dict.fromkeys(x for x in mints if x))[:75]
    pairs=[]
    for i in range(0,len(mints),30):
        try:
            data=get(f"{DEX}/tokens/v1/solana/{','.join(mints[i:i+30])}")
            if isinstance(data,list): pairs += data
        except Exception as e: print("Pair lookup error:",e)
    best={}
    for p in pairs:
        mint=(p.get("baseToken") or {}).get("address")
        if mint and (mint not in best or float((p.get("liquidity") or {}).get("usd") or 0)>float((best[mint].get("liquidity") or {}).get("usd") or 0)):
            best[mint]=p
    candidates=[]
    for mint,p in best.items():
        age=age_hours(p); liq=float((p.get("liquidity") or {}).get("usd") or 0)
        v5=float(((p.get("volume") or {}).get("m5")) or 0)
        sc,pos,risks=score(p)
        if mint not in seen and liq>=MIN_LIQUIDITY and v5>=MIN_VOL_5M and (age is None or age<=MAX_AGE) and sc>=MIN_SCORE:
            candidates.append((sc,mint,p,pos,risks))
    candidates.sort(reverse=True,key=lambda x:x[0])
    print(f"Checked {len(best)} pools; {len(candidates)} new candidates.")
    for sc,mint,p,pos,risks in candidates[:8]:
        token=p.get("baseToken") or {}; liq=float((p.get("liquidity") or {}).get("usd") or 0)
        vol=p.get("volume") or {}; tx=(p.get("txns") or {}).get("m5") or {}
        age=age_hours(p); age_txt=f"{age:.1f}h" if age is not None else "unknown"
        rug_status="Not checked / report unavailable"; rug_flags=[]
        try:
            report=get(f"{RUG}/v1/tokens/{mint}/report")
            flags=report.get("risks") or []
            rug_flags=[str(x.get("name") or x.get("description") or "Risk flag") for x in flags[:4] if isinstance(x,dict)]
            if report.get("mintAuthority"): rug_flags.append("Mint authority present")
            if report.get("freezeAuthority"): rug_flags.append("Freeze authority present")
            rug_status="Flags found" if rug_flags else "No flags surfaced by report"
        except Exception as e: print("RugCheck unavailable:",e)
        esc=lambda x: html.escape(str(x))
        msg=(
          f"🚨 <b>SOLANA MOMENTUM WATCH — {sc}/100</b>\n"
          f"<b>{esc(token.get('name','Unknown'))} ({esc(token.get('symbol','?'))})</b>\n"
          f"Price: ${esc(p.get('priceUsd','n/a'))} | Pool age: {age_txt}\n"
          f"Liquidity: ${liq:,.0f} | Vol 5m: ${float(vol.get('m5') or 0):,.0f}\n"
          f"Buys/Sells 5m: {tx.get('buys',0)}/{tx.get('sells',0)}\n"
          f"RugCheck: {esc(rug_status)}\n"
          f"🟢 {esc('; '.join(pos[:4]))}\n"
          f"⚠️ {esc('; '.join(risks[:4]))}\n"
          f"🔎 {esc('; '.join(rug_flags[:4]))}\n"
          f"Mint: <code>{esc(mint)}</code>\n"
          f'<a href="{esc(p.get("url","https://dexscreener.com/solana"))}">Open DexScreener chart</a>\n'
          "⚠️ Heuristic alert, not an audit or recommendation. Verify independently."
        )
        send(msg); seen.add(mint)
    with open(STATE,"w") as f: json.dump(sorted(seen)[-5000:],f)
if __name__=="__main__": main()
