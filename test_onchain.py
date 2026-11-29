"""Tes onchain.py setelah tiga perbaikan + coverage untuk logika renounce."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import onchain

FAIL = []
def check(label, got, want):
    if got != want:
        FAIL.append(f"{label}: {got!r} != {want!r}"); print(f"  FAIL {label}: {got!r} != {want!r}")
    else:
        print(f"  ok   {label} = {got!r}")

now_ms = int(time.time() * 1000)

def pair(addr, liq, *, created=True, vol24=450000.0):
    p = {"chainId":"bsc","dexId":"pancakeswap","pairAddress":addr,
         "baseToken":{"address":"0xTOK","name":"T","symbol":"TST"},
         "quoteToken":{"symbol":"USDT"},"priceUsd":"0.52",
         "liquidity":{"usd":liq},
         "volume":{"m5":1000.0,"h1":20000.0,"h6":100000.0,"h24":vol24},
         "priceChange":{"m5":0.1,"h1":1.0,"h6":3.0,"h24":4.0},
         "txns":{"h1":{"buys":75,"sells":25},"h24":{"buys":600,"sells":400}}}
    if created: p["pairCreatedAt"] = now_ms - 10*3600*1000
    return p

# ============ REGRESI: perilaku lama harus tetap sama ============
print("\n[R1] regresi: pool terdalam + metrik turunan")
PAIRS = [pair("0xSMALL",10000.0,vol24=5000.0), pair("0xDEEP",90000.0)]
onchain.get_all_pairs = lambda c,a: PAIRS
m = onchain.get_token("bsc","0xTOK")
check("pair_address", m["pair_address"], "0xDEEP")
check("turnover_h24", m["turnover_h24"], 5.0)
check("flow_h1", m["flow_h1"], 0.5)
check("liquidity_share (tidak truncated)", m["liquidity_share"], 0.9)
check("pairs_truncated", m["pairs_truncated"], False)

print("\n[R2] regresi: edge case field hilang")
e = onchain._summarize({"chainId":"bsc","baseToken":{"symbol":"X"},
                        "liquidity":None,"volume":{},"priceChange":{},"txns":{}})
check("liquidity null", e["liquidity_usd"], 0.0)
check("turnover None", e["turnover_h24"], None)
check("change_h24 None", e["change_h24"], None)
check("age None", e["age_hours"], None)

print("\n[R3] regresi: normalisasi skala fraksi vs persen")
frac = [{"address":f"0x{i}","percent":"0.06"} for i in range(10)]
pct  = [{"address":f"0x{i}","percent":"6.0"} for i in range(10)]
check("fraksi -> 60%", onchain._holder_breakdown(frac)["wallet_pct"], 60.0)
check("persen -> 60%", onchain._holder_breakdown(pct)["wallet_pct"], 60.0)

# ============ PERBAIKAN 1: pairs_truncated ============
print("\n[1] pairs_truncated kalau API memotong daftar pool")
P30 = [pair(f"0x{i}", 1000.0) for i in range(30)]
onchain.get_all_pairs = lambda c,a: P30
m30 = onchain.get_token("bsc","0xTOK")
check("pair_count", m30["pair_count"], 30)
check("pairs_truncated True", m30["pairs_truncated"], True)
check("liquidity_share None (bukan angka salah)", m30["liquidity_share"], None)
check("total_liquidity_usd tetap ada (batas bawah)", m30["total_liquidity_usd"], 30000.0)

P29 = [pair(f"0x{i}", 1000.0) for i in range(29)]
onchain.get_all_pairs = lambda c,a: P29
m29 = onchain.get_token("bsc","0xTOK")
check("29 pool -> tidak truncated", m29["pairs_truncated"], False)
check("29 pool -> liquidity_share terisi", m29["liquidity_share"], 0.034)

onchain._get = lambda u,p,retries=3: {"result":{}}
r30 = onchain.screen("bsc","0xTOK")
onchain.get_all_pairs = lambda c,a: P30
r30 = onchain.screen("bsc","0xTOK")
check("catatan truncated muncul", any("dipotong di 30" in n for n in r30["notes"]), True)

# ============ PERBAIKAN 2: umur tidak diketahui ============
print("\n[2] umur tidak diketahui jadi catatan, bukan kesunyian")
onchain.get_all_pairs = lambda c,a: [pair("0xNOAGE",90000.0,created=False)]
rn = onchain.screen("bsc","0xTOK")
check("age_hours None", rn["market"]["age_hours"], None)
check("ada catatan umur tak diketahui", any("umur pair tidak diketahui" in n for n in rn["notes"]), True)

onchain.get_all_pairs = lambda c,a: [pair("0xNEW",90000.0)]
PAIRS_NEW = [pair("0xNEW",90000.0)]
PAIRS_NEW[0]["pairCreatedAt"] = now_ms - 3*3600*1000
onchain.get_all_pairs = lambda c,a: PAIRS_NEW
rnew = onchain.screen("bsc","0xTOK")
check("umur 3 jam -> catatan pair baru", any("pair baru berumur 3.0 jam" in n for n in rnew["notes"]), True)
check("tidak dobel catatan umur", sum("umur" in n for n in rnew["notes"]), 1)

# ============ PERBAIKAN 3: kontrak dikeluarkan dari konsentrasi whale ============
print("\n[3] kontrak dipisah dari angka whale (kasus WBNB)")
# tag kosong tapi is_contract=1 -> inilah yang lolos di versi lama
wbnb_like = [{"address":"0xPOOL1","tag":"","is_contract":"1","percent":"0.20","is_locked":0},
             {"address":"0xBRIDGE","tag":"","is_contract":"1","percent":"0.14","is_locked":0},
             {"address":"0xORANG","tag":"","is_contract":"0","percent":"0.026","is_locked":0}]
b = onchain._holder_breakdown(wbnb_like)
check("wallet_pct cuma orang", b["wallet_pct"], 2.6)
check("contract_pct terpisah", b["contract_pct"], 34.0)
check("locked_pct", b["locked_pct"], 0.0)

onchain._get = lambda u,p,retries=3: {"result":{"0xwbnb":{
    "is_honeypot":"0","is_mintable":"0","is_open_source":"1","holder_count":"1000",
    "holders":wbnb_like}}}
sw = onchain.check_safety("bsc","0xWBNB")
check("risk low (bukan medium karena kontrak)", sw["risk"], "low")
check("tidak ada warning konsentrasi", sw["warnings"], [])
check("top10_contract_pct dilaporkan", sw["top10_contract_pct"], 34.0)

print("\n[3b] whale asli tetap kena")
real_whale = [{"address":"0xW","tag":"","is_contract":"0","percent":"0.55","is_locked":0}]
onchain._get = lambda u,p,retries=3: {"result":{"0xw":{
    "is_honeypot":"0","is_mintable":"0","is_open_source":"1","holders":real_whale}}}
srw = onchain.check_safety("bsc","0xW")
check("risk high", srw["risk"], "high")
check("alasan konsentrasi", any("55.0% supply" in c for c in srw["critical"]), True)

print("\n[3c] burn/locked masuk kelompok sendiri, skala tetap konsisten")
mixed = [{"address":"0x000000000000000000000000000000000000dead","percent":"0.50","is_locked":1},
         {"address":"0xPOOL","is_contract":"1","percent":"0.30"},
         {"address":"0xORANG","percent":"0.10"}]
bm = onchain._holder_breakdown(mixed)
check("locked 50%", bm["locked_pct"], 50.0)
check("contract 30%", bm["contract_pct"], 30.0)
check("wallet 10%", bm["wallet_pct"], 10.0)
check("total = 90% (skala sama untuk semua)", round(bm["locked_pct"]+bm["contract_pct"]+bm["wallet_pct"],1), 90.0)

# ============ COVERAGE BARU: logika renounce dari sesi PC ============
print("\n[4] logika owner renounce (sebelumnya tanpa tes)")
def goplus(**kw):
    base = {"is_honeypot":"0","is_mintable":"0","is_open_source":"1","holders":[]}
    base.update(kw)
    return lambda u,p,retries=3: {"result":{"0xr":base}}

onchain._get = goplus(owner_address="0x0000000000000000000000000000000000000000",
                      transfer_pausable="1", is_blacklisted="1")
s = onchain.check_safety("bsc","0xR")
check("owner_renounced True", s["owner_renounced"], True)
check("pause turun jadi warning", any("dibekukan" in w for w in s["warnings"]), True)
check("blacklist turun jadi warning", any("blacklist" in w for w in s["warnings"]), True)
check("tidak ada critical", s["critical"], [])
check("risk medium, bukan high", s["risk"], "medium")

onchain._get = goplus(owner_address="0x000000000000000000000000000000000000dead",
                      transfer_pausable="1", hidden_owner="1")
s2 = onchain.check_safety("bsc","0xR")
check("hidden_owner -> renounce tidak diakui", s2["owner_renounced"], False)
check("pause tetap critical", any("dibekukan" in c for c in s2["critical"]), True)

onchain._get = goplus(owner_address="0x0000000000000000000000000000000000000000",
                      is_blacklisted="1", can_take_back_ownership="1")
s3 = onchain.check_safety("bsc","0xR")
check("can_take_back -> renounce tidak diakui", s3["owner_renounced"], False)
check("blacklist tetap critical", any("blacklist" in c for c in s3["critical"]), True)

onchain._get = goplus(owner_address="0x0000000000000000000000000000000000000000",
                      is_mintable="1")
s4 = onchain.check_safety("bsc","0xR")
check("renounce TIDAK menurunkan mintable", any("mintable" in c for c in s4["critical"]), True)
check("risk tetap high", s4["risk"], "high")

onchain._get = goplus(owner_address="0x73feaa1ee314f8c655e354234017be2193c9e24e",
                      transfer_pausable="1")
s5 = onchain.check_safety("bsc","0xR")
check("owner normal -> tidak renounce", s5["owner_renounced"], False)
check("pause critical", any("dibekukan" in c for c in s5["critical"]), True)

# ============ jalur Solana tidak tersentuh ============
print("\n[5] regresi: jalur Solana")
onchain._get = lambda u,p,retries=3: {"result":{"MINT":{
    "mintable":{"authority":["x"],"status":"1"},"freezable":{"authority":[],"status":"0"},
    "metadata_mutable":{"authority":[],"status":"1"},"holder_count":"1200",
    "trusted_token":0,"transfer_hook":[],"dex":[{"burn_percent":30.0}]}}}
ss = onchain.check_safety("solana","MINT")
check("risk high", ss["risk"], "high")
check("mint authority kritis", any("mint authority" in c for c in ss["critical"]), True)
check("lp_burn_pct", ss["lp_burn_pct"], 30.0)
check("top10 Solana tetap None", ss["top10_holder_pct"], None)

print("\n" + "="*58)
if FAIL:
    print(f"{len(FAIL)} GAGAL:"); [print("  -",f) for f in FAIL]; sys.exit(1)
print("SEMUA TES LULUS")
