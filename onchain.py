"""
onchain.py - data on-chain untuk scanner Binance Alpha / token baru.

Sumber:
  - DexScreener  : harga, likuiditas, volume, umur pair, buy/sell flow. Gratis, tanpa API key.
  - GoPlus Labs  : cek keamanan kontrak (honeypot, mint authority, konsentrasi holder). Gratis.

Dependency: TIDAK ADA. Cuma stdlib Python 3.9+.
Sengaja pakai urllib, bukan requests, biar bisa langsung jalan di GitHub Actions
tanpa nambah apa pun ke requirements.txt.

Pemakaian cepat:
    from onchain import get_token, check_safety, screen

    m = get_token("bsc", "0x...")         # data market
    s = check_safety("bsc", "0x...")      # cek keamanan kontrak
    r = screen("bsc", "0x...")            # dua-duanya + catatan

CLI:
    python onchain.py bsc 0x0e09fabb73bd3ade0a17ecc321fd13a19e81ce82
    python onchain.py search PEPE

PERINGATAN: modul ini mengembalikan FAKTA yang bisa diukur, bukan skor ajaib.
Tidak ada "skor 0-100" di sini dengan sengaja. Angka-angka di bawah (turnover,
flow imbalance, umur pair) adalah bahan mentah - lo yang harus backtest
kombinasi mana yang punya edge. Jangan dipakai sebagai sinyal beli apa adanya.

RUANG LINGKUP: modul ini untuk token yang BELUM dikenal - baru listing, Binance
Alpha, hasil screening. Dipakai di token mapan (CAKE, WBNB, wrapped SOL) dia akan
memberi false positive, karena flag GoPlus mengukur "kontrak ini bisa menyakiti
saya atau tidak", dan token besar memang sah menyimpan wewenang itu. Jangan
menambah pengecualian khusus untuk token besar - persempit pemakaiannya.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

__all__ = [
    "get_token",
    "get_all_pairs",
    "search",
    "check_safety",
    "screen",
    "OnchainError",
    "GOPLUS_EVM_CHAINS",
]

DEX_BASE = "https://api.dexscreener.com"
GOPLUS_BASE = "https://api.gopluslabs.io/api/v1"
USER_AGENT = "onchain.py/1.0"
TIMEOUT = 15

# DexScreener membatasi jumlah pool yang dikembalikan per token (teramati: 30).
PAIRS_PAGE_LIMIT = 30

# Chain ID untuk GoPlus (pakai EVM chain id standar).
# Chain di luar daftar ini tetap jalan di DexScreener, cuma safety check-nya dilewati.
GOPLUS_EVM_CHAINS: Dict[str, str] = {
    "ethereum": "1",
    "bsc": "56",
    "polygon": "137",
    "base": "8453",
    "arbitrum": "42161",
    "optimism": "10",
    "avalanche": "43114",
    "linea": "59144",
    "zksync": "324",
    "scroll": "534352",
    "opbnb": "204",
    "mantle": "5000",
    "blast": "81457",
    "fantom": "250",
    "cronos": "25",
}

# Alamat burn yang umum - jangan dihitung sebagai whale.
BURN_ADDRESSES = {
    "0x0000000000000000000000000000000000000000",
    "0x000000000000000000000000000000000000dead",
    "0xdead000000000000000042069420694206942069",
}


class OnchainError(Exception):
    """Gagal ambil data setelah semua retry."""


# ---------------------------------------------------------------- rate limiting

class _Pacer:
    """Pembatas laju sederhana: jaga jarak minimum antar request.

    DexScreener: 300 req/menit untuk pairs & search, 60 req/menit untuk
    token-profiles & token-boosts. GoPlus tidak mendokumentasikan limitnya
    secara publik, jadi di sini dipasang konservatif.
    """

    def __init__(self, per_minute: int) -> None:
        self.min_interval = 60.0 / float(per_minute)
        self._last = 0.0

    def wait(self) -> None:
        delta = time.monotonic() - self._last
        if delta < self.min_interval:
            time.sleep(self.min_interval - delta)
        self._last = time.monotonic()


_PACE_DEX_FAST = _Pacer(280)   # pairs, token-pairs, search (limit asli 300)
_PACE_DEX_SLOW = _Pacer(55)    # token-profiles, token-boosts (limit asli 60)
_PACE_GOPLUS = _Pacer(30)      # konservatif


def _get(url: str, pacer: _Pacer, retries: int = 3) -> Any:
    """GET + parse JSON, dengan retry pada 429 dan 5xx."""
    last_err: Optional[Exception] = None
    for attempt in range(retries):
        pacer.wait()
        req = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code == 429:
                retry_after = exc.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 2.0 * (attempt + 1)
                time.sleep(min(delay, 30.0))
                continue
            if 500 <= exc.code < 600:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise OnchainError(f"HTTP {exc.code} dari {url}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_err = exc
            time.sleep(1.5 * (attempt + 1))
    raise OnchainError(f"Gagal ambil {url}: {last_err}")


# ---------------------------------------------------------------- konversi aman

def _f(value: Any, default: float = 0.0) -> float:
    """float() yang tidak meledak. DexScreener kirim priceUsd sebagai string,
    GoPlus kirim semuanya sebagai string, dan sebagian field bisa null."""
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _i(value: Any, default: int = 0) -> int:
    try:
        return int(_f(value, default))
    except (TypeError, ValueError):
        return default


def _d(value: Any) -> Dict[str, Any]:
    """Pastikan dict. Beberapa pair punya "priceChange": {} atau liquidity null."""
    return value if isinstance(value, dict) else {}


def _flow(buys: int, sells: int) -> Optional[float]:
    """Ketimpangan buy vs sell, dinormalisasi ke -1.0 .. +1.0.

    +1 = semua beli, -1 = semua jual, 0 = seimbang.
    Lebih stabil daripada rasio buys/sells yang meledak kalau sells = 0.
    """
    total = buys + sells
    if total == 0:
        return None
    return round((buys - sells) / total, 4)


# ---------------------------------------------------------------- DexScreener

def get_all_pairs(chain: str, address: str) -> List[Dict[str, Any]]:
    """Semua pair DEX untuk satu token. Raw dari DexScreener, belum diringkas."""
    url = f"{DEX_BASE}/token-pairs/v1/{urllib.parse.quote(chain)}/{urllib.parse.quote(address)}"
    data = _get(url, _PACE_DEX_FAST)
    if isinstance(data, list):
        return [p for p in data if isinstance(p, dict)]
    # endpoint lama membalas {"pairs": [...]}
    pairs = _d(data).get("pairs")
    return [p for p in pairs if isinstance(p, dict)] if isinstance(pairs, list) else []


def _summarize(pair: Dict[str, Any]) -> Dict[str, Any]:
    """Ringkas satu objek pair jadi field rata yang gampang di-log dan di-alert."""
    liq = _f(_d(pair.get("liquidity")).get("usd"))
    vol = _d(pair.get("volume"))
    chg = _d(pair.get("priceChange"))
    txns = _d(pair.get("txns"))
    base = _d(pair.get("baseToken"))

    created_ms = pair.get("pairCreatedAt")
    age_hours: Optional[float] = None
    if created_ms:
        # pairCreatedAt adalah Unix timestamp dalam MILIDETIK
        age_hours = round((time.time() - _f(created_ms) / 1000.0) / 3600.0, 2)

    vol_h24 = _f(vol.get("h24"))
    vol_h1 = _f(vol.get("h1"))

    h1 = _d(txns.get("h1"))
    h24 = _d(txns.get("h24"))
    buys_h1, sells_h1 = _i(h1.get("buys")), _i(h1.get("sells"))
    buys_h24, sells_h24 = _i(h24.get("buys")), _i(h24.get("sells"))

    return {
        "chain": pair.get("chainId"),
        "dex": pair.get("dexId"),
        "pair_address": pair.get("pairAddress"),
        "url": pair.get("url"),
        "symbol": base.get("symbol"),
        "name": base.get("name"),
        "token_address": base.get("address"),
        "quote_symbol": _d(pair.get("quoteToken")).get("symbol"),
        "price_usd": _f(pair.get("priceUsd")) or None,
        "liquidity_usd": liq,
        "fdv": _f(pair.get("fdv")) or None,
        "market_cap": _f(pair.get("marketCap")) or None,
        "volume_m5": _f(vol.get("m5")),
        "volume_h1": vol_h1,
        "volume_h6": _f(vol.get("h6")),
        "volume_h24": vol_h24,
        "change_m5": _f(chg.get("m5")) if "m5" in chg else None,
        "change_h1": _f(chg.get("h1")) if "h1" in chg else None,
        "change_h6": _f(chg.get("h6")) if "h6" in chg else None,
        "change_h24": _f(chg.get("h24")) if "h24" in chg else None,
        "buys_h1": buys_h1,
        "sells_h1": sells_h1,
        "buys_h24": buys_h24,
        "sells_h24": sells_h24,
        "flow_h1": _flow(buys_h1, sells_h1),
        "flow_h24": _flow(buys_h24, sells_h24),
        "txns_h1": buys_h1 + sells_h1,
        "txns_h24": buys_h24 + sells_h24,
        # Turnover: volume 24 jam dibagi kedalaman likuiditas.
        # Ini metrik yang paling dekat dengan "akumulasi diam-diam":
        # turnover tinggi + perubahan harga kecil = banyak yang pindah tangan
        # tanpa harga gerak. Tetap harus di-backtest.
        "turnover_h24": round(vol_h24 / liq, 3) if liq > 0 else None,
        "turnover_h1": round(vol_h1 / liq, 4) if liq > 0 else None,
        "age_hours": age_hours,
    }


def get_token(
    chain: str,
    address: str,
    *,
    min_liquidity_usd: float = 0.0,
) -> Optional[Dict[str, Any]]:
    """Data market satu token, diambil dari pool paling dalam.

    Mengembalikan None kalau token tidak ketemu di DexScreener atau total
    likuiditasnya di bawah min_liquidity_usd.

    Field tambahan di luar _summarize():
        pair_count            - jumlah pool DEX yang dikembalikan API
        total_liquidity_usd   - likuiditas gabungan pool yang dikembalikan
        pairs_truncated       - True kalau API memotong daftar pool di
                                PAIRS_PAGE_LIMIT; artinya total_liquidity_usd
                                adalah batas bawah, bukan total sebenarnya
        liquidity_share       - porsi pool terdalam terhadap total (1.0 = single
                                pool). None kalau pairs_truncated, karena
                                angkanya akan menyesatkan
    """
    pairs = get_all_pairs(chain, address)
    if not pairs:
        return None

    total_liq = sum(_f(_d(p.get("liquidity")).get("usd")) for p in pairs)
    if total_liq < min_liquidity_usd:
        return None

    deepest = max(pairs, key=lambda p: _f(_d(p.get("liquidity")).get("usd")))
    out = _summarize(deepest)
    out["pair_count"] = len(pairs)
    out["total_liquidity_usd"] = round(total_liq, 2)
    # Kalau batas pool API kena, total_liquidity_usd cuma BATAS BAWAH dan
    # liquidity_share jadi terlalu besar - lebih baik None daripada angka salah.
    # Token baru biasanya punya 1-5 pool, jadi ini jarang kena.
    truncated = len(pairs) >= PAIRS_PAGE_LIMIT
    out["pairs_truncated"] = truncated
    out["liquidity_share"] = (
        None
        if truncated
        else (round(out["liquidity_usd"] / total_liq, 3) if total_liq > 0 else None)
    )
    return out


def search(query: str, *, limit: int = 10, min_liquidity_usd: float = 0.0) -> List[Dict[str, Any]]:
    """Cari token by nama, symbol, atau address. Diurutkan dari likuiditas terbesar."""
    url = f"{DEX_BASE}/latest/dex/search?q={urllib.parse.quote(query)}"
    pairs = _d(_get(url, _PACE_DEX_FAST)).get("pairs") or []
    rows = [_summarize(p) for p in pairs if isinstance(p, dict)]
    rows = [r for r in rows if r["liquidity_usd"] >= min_liquidity_usd]
    rows.sort(key=lambda r: r["liquidity_usd"], reverse=True)
    return rows[:limit]


# ---------------------------------------------------------------- GoPlus

def _top_holder_share(holders: Any, *, skip_locked: bool) -> Optional[float]:
    """Porsi supply yang dipegang holder teratas, dalam persen (0-100).

    GoPlus mengirim 'percent' sebagai string dan dokumentasinya tidak konsisten
    soal satuan (ada yang fraksi 0-1, ada yang sudah persen). Jadi di sini
    jumlahnya dinormalisasi: kalau total <= 1.0 dianggap fraksi lalu dikali 100.
    """
    if not isinstance(holders, list) or not holders:
        return None
    total = 0.0
    counted = 0
    for h in holders:
        if not isinstance(h, dict):
            continue
        addr = str(h.get("address") or h.get("account") or "").lower()
        tag = str(h.get("tag") or "").lower()
        locked = _i(h.get("is_locked")) == 1
        if skip_locked:
            if locked or addr in BURN_ADDRESSES:
                continue
            if any(k in tag for k in ("lock", "burn", "dead", "dex", "pair", "pool")):
                continue
        total += _f(h.get("percent"))
        counted += 1
    if counted == 0:
        return 0.0
    if total <= 1.0:
        total *= 100.0
    return round(min(total, 100.0), 2)


def _holder_breakdown(holders: Any) -> Dict[str, Optional[float]]:
    """Pecah kepemilikan 10 holder teratas jadi tiga kelompok, dalam persen (0-100).

    wallet_pct   - wallet biasa (EOA). INI sinyal konsentrasi yang sebenarnya:
                   satu orang pegang porsi besar dan bisa jual kapan saja.
    contract_pct - kontrak (LP pool, bridge, staking, vesting). Porsi besar di sini
                   normal untuk token mapan dan BUKAN sinyal whale.
    locked_pct   - terkunci atau dibakar (is_locked, alamat burn, tag lock/burn).

    Kenapa dipisah: GoPlus sering mengirim `tag` kosong untuk kontrak DEX dan
    bridge, jadi penyaringan berbasis tag saja meloloskan mereka ke angka whale -
    itu yang membuat WBNB terbaca "10 wallet teratas pegang 36.6% supply" padahal
    pemegangnya pool dan bridge, bukan orang.

    Satuan `percent` GoPlus tidak konsisten - kadang fraksi (0.3), kadang persen
    (30). Skalanya ditentukan SEKALI dari total semua holder lalu dipakai ke
    ketiga kelompok, supaya tidak ada kelompok yang dikali 100 sendirian.
    """
    if not isinstance(holders, list) or not holders:
        return {"wallet_pct": None, "contract_pct": None, "locked_pct": None}

    wallet = contract = locked = 0.0
    for h in holders:
        if not isinstance(h, dict):
            continue
        pct = _f(h.get("percent"))
        addr = str(h.get("address") or h.get("account") or "").lower()
        tag = str(h.get("tag") or "").lower()
        if (
            _i(h.get("is_locked")) == 1
            or addr in BURN_ADDRESSES
            or any(k in tag for k in ("lock", "burn", "dead"))
        ):
            locked += pct
        elif _i(h.get("is_contract")) == 1 or any(
            k in tag for k in ("dex", "pair", "pool", "bridge", "router")
        ):
            contract += pct
        else:
            wallet += pct

    scale = 100.0 if (wallet + contract + locked) <= 1.0 else 1.0
    return {
        "wallet_pct": round(min(wallet * scale, 100.0), 2),
        "contract_pct": round(min(contract * scale, 100.0), 2),
        "locked_pct": round(min(locked * scale, 100.0), 2),
    }


def _safety_evm(chain: str, address: str) -> Dict[str, Any]:
    chain_id = GOPLUS_EVM_CHAINS[chain]
    url = f"{GOPLUS_BASE}/token_security/{chain_id}?contract_addresses={urllib.parse.quote(address)}"
    payload = _get(url, _PACE_GOPLUS)
    result = _d(_d(payload).get("result"))
    # GoPlus memakai alamat kontrak huruf kecil sebagai key
    row = _d(result.get(address.lower()))
    if not row:
        return {
            "supported": True,
            "data_available": False,
            "risk": "unknown",
            "critical": [],
            "warnings": ["GoPlus tidak punya data untuk kontrak ini (biasanya token terlalu baru)"],
        }

    buy_tax = _f(row.get("buy_tax")) * 100.0
    sell_tax = _f(row.get("sell_tax")) * 100.0

    critical: List[str] = []
    warnings: List[str] = []

    # Owner sudah renounce (owner = alamat 0x0 / dead) -> fungsi yang cuma bisa
    # dipanggil owner (pause, blacklist, whitelist) tidak bisa dipakai lagi.
    # Tapi kalau ada hidden owner atau ownership bisa diambil kembali, renounce
    # itu tidak berarti apa-apa, jadi jangan dianggap renounce.
    owner = str(row.get("owner_address") or "").lower()
    owner_renounced = (
        owner in BURN_ADDRESSES
        and _i(row.get("hidden_owner")) != 1
        and _i(row.get("can_take_back_ownership")) != 1
    )

    def _owner_gated(msg: str) -> None:
        if owner_renounced:
            warnings.append(f"{msg} (owner sudah renounce, fungsi tidak bisa dipakai)")
        else:
            critical.append(msg)

    if _i(row.get("is_honeypot")) == 1:
        critical.append("HONEYPOT - tidak bisa dijual")
    if _i(row.get("cannot_sell_all")) == 1:
        critical.append("tidak bisa jual seluruh posisi")
    if _i(row.get("cannot_buy")) == 1:
        critical.append("tidak bisa dibeli")
    if _i(row.get("is_mintable")) == 1:
        critical.append("mintable - supply bisa ditambah kapan saja")
    if _i(row.get("transfer_pausable")) == 1:
        _owner_gated("transfer bisa dibekukan owner")
    if _i(row.get("is_blacklisted")) == 1:
        _owner_gated("ada fungsi blacklist")
    if sell_tax >= 10.0:
        critical.append(f"pajak jual {sell_tax:.1f}%")

    if _i(row.get("is_open_source")) == 0:
        warnings.append("kontrak tidak open source - tidak bisa diaudit")
    if _i(row.get("is_proxy")) == 1:
        warnings.append("kontrak proxy - logikanya bisa diganti")
    if _i(row.get("is_whitelisted")) == 1:
        warnings.append(
            "ada fungsi whitelist (owner sudah renounce)" if owner_renounced
            else "ada fungsi whitelist"
        )
    if 0 < sell_tax < 10.0:
        warnings.append(f"pajak jual {sell_tax:.1f}%")
    if buy_tax > 0:
        warnings.append(f"pajak beli {buy_tax:.1f}%")
    if _i(row.get("hidden_owner")) == 1:
        warnings.append("owner disembunyikan")
    if _i(row.get("can_take_back_ownership")) == 1:
        warnings.append("ownership bisa diambil kembali")

    breakdown = _holder_breakdown(row.get("holders"))
    top10 = breakdown["wallet_pct"]
    if top10 is not None and top10 >= 50.0:
        critical.append(f"10 wallet teratas pegang {top10:.1f}% supply")
    elif top10 is not None and top10 >= 25.0:
        warnings.append(f"10 wallet teratas pegang {top10:.1f}% supply")

    lp_locked = _top_holder_share(row.get("lp_holders"), skip_locked=False)

    return {
        "supported": True,
        "data_available": True,
        "risk": "high" if critical else ("medium" if warnings else "low"),
        "critical": critical,
        "warnings": warnings,
        "holder_count": _i(row.get("holder_count")) or None,
        "total_supply": _f(row.get("total_supply")) or None,
        "owner_address": row.get("owner_address") or None,
        "owner_renounced": owner_renounced,
        "buy_tax_pct": round(buy_tax, 2) if buy_tax else 0.0,
        "sell_tax_pct": round(sell_tax, 2) if sell_tax else 0.0,
        "top10_holder_pct": top10,
        "top10_contract_pct": breakdown["contract_pct"],
        "top10_locked_pct": breakdown["locked_pct"],
        "lp_holder_pct_tracked": lp_locked,
        "is_open_source": _i(row.get("is_open_source")) == 1,
        "is_mintable": _i(row.get("is_mintable")) == 1,
        "is_proxy": _i(row.get("is_proxy")) == 1,
    }


def _safety_solana(address: str) -> Dict[str, Any]:
    url = f"{GOPLUS_BASE}/solana/token_security?contract_addresses={urllib.parse.quote(address)}"
    payload = _get(url, _PACE_GOPLUS)
    result = _d(_d(payload).get("result"))
    row = _d(result.get(address))
    if not row:
        return {
            "supported": True,
            "data_available": False,
            "risk": "unknown",
            "critical": [],
            "warnings": ["GoPlus tidak punya data untuk mint ini"],
        }

    def _status(key: str) -> bool:
        """Field Solana berbentuk {"authority": [...], "status": "0"}."""
        return _i(_d(row.get(key)).get("status")) == 1

    critical: List[str] = []
    warnings: List[str] = []

    if _status("mintable"):
        critical.append("mint authority masih aktif - supply bisa ditambah")
    if _status("freezable"):
        critical.append("freeze authority masih aktif - token lo bisa dibekukan")
    if _i(row.get("non_transferable")) == 1:
        critical.append("token tidak bisa ditransfer")
    if _status("closable"):
        critical.append("akun token bisa ditutup oleh authority")
    if _status("balance_mutable_authority"):
        critical.append("saldo bisa diubah oleh authority")

    if _status("metadata_mutable"):
        warnings.append("metadata masih bisa diubah")
    if _status("transfer_fee_upgradable"):
        warnings.append("transfer fee bisa dinaikkan")
    if row.get("transfer_hook"):
        warnings.append("ada transfer hook - logika custom saat transfer")
    if _i(row.get("trusted_token")) != 1:
        warnings.append("bukan token terverifikasi GoPlus")

    # LP burn: makin tinggi burn_percent, makin kecil risiko rug pull likuiditas
    lp_burn: Optional[float] = None
    dex_list = row.get("dex")
    if isinstance(dex_list, list) and dex_list:
        burns = [_f(_d(d).get("burn_percent")) for d in dex_list if isinstance(d, dict)]
        burns = [b for b in burns if b > 0]
        if burns:
            lp_burn = round(max(burns), 2)
    if lp_burn is not None and lp_burn < 50.0:
        warnings.append(f"LP burn cuma {lp_burn:.0f}% - sisanya bisa ditarik")

    return {
        "supported": True,
        "data_available": True,
        "risk": "high" if critical else ("medium" if warnings else "low"),
        "critical": critical,
        "warnings": warnings,
        "holder_count": _i(row.get("holder_count")) or None,
        "lp_burn_pct": lp_burn,
        "mint_authority_active": _status("mintable"),
        "freeze_authority_active": _status("freezable"),
        "metadata_mutable": _status("metadata_mutable"),
        "trusted_token": _i(row.get("trusted_token")) == 1,
        # CATATAN: field 'percent' di holders Solana sering mengembalikan "0"
        # dan tidak cocok dengan balance-nya. Jangan dipakai buat hitung
        # konsentrasi holder di Solana - datanya tidak bisa dipercaya.
        "top10_holder_pct": None,
    }


def check_safety(chain: str, address: str) -> Dict[str, Any]:
    """Cek keamanan kontrak via GoPlus.

    risk = "high"    -> ada flag kritis, jangan sentuh
    risk = "medium"  -> ada peringatan, baca 'warnings'
    risk = "low"     -> TIDAK ADA FLAG TERDETEKSI. Ini bukan berarti aman.
                        GoPlus cuma baca kode kontrak; dia tidak tahu niat tim,
                        tidak tahu soal wallet tim yang disebar, dan tidak bisa
                        mendeteksi rug yang dilakukan lewat penjualan biasa.
    risk = "unknown" -> chain tidak didukung atau data belum ada
    """
    chain = chain.lower()
    if chain == "solana":
        return _safety_solana(address)
    if chain in GOPLUS_EVM_CHAINS:
        return _safety_evm(chain, address)
    return {
        "supported": False,
        "data_available": False,
        "risk": "unknown",
        "critical": [],
        "warnings": [f"chain '{chain}' tidak didukung GoPlus di modul ini"],
    }


# ---------------------------------------------------------------- gabungan

def screen(
    chain: str,
    address: str,
    *,
    min_liquidity_usd: float = 0.0,
    skip_safety: bool = False,
) -> Optional[Dict[str, Any]]:
    """Market + safety dalam satu panggilan, plus daftar 'notes' siap kirim ke Telegram.

    Mengembalikan None kalau token tidak ketemu atau likuiditasnya di bawah batas.
    Set skip_safety=True kalau lo cuma butuh data market (hemat 1 request).
    """
    market = get_token(chain, address, min_liquidity_usd=min_liquidity_usd)
    if market is None:
        return None

    safety: Dict[str, Any] = {"risk": "skipped", "critical": [], "warnings": []}
    if not skip_safety:
        try:
            safety = check_safety(chain, address)
        except OnchainError as exc:
            safety = {
                "risk": "unknown",
                "critical": [],
                "warnings": [f"cek GoPlus gagal: {exc}"],
            }

    notes: List[str] = []
    age = market.get("age_hours")
    if age is None:
        # Untuk screener token baru, umur yang tidak diketahui itu sendiri
        # informasi - jangan diam. Pool baru/scam sering tanpa pairCreatedAt.
        notes.append("umur pair tidak diketahui (pairCreatedAt kosong)")
    elif age < 24:
        notes.append(f"pair baru berumur {age:.1f} jam")
    if market.get("pairs_truncated"):
        notes.append(
            f"daftar pool dipotong di {PAIRS_PAGE_LIMIT} oleh API - "
            "total likuiditas adalah batas bawah"
        )
    if market.get("pair_count") == 1:
        notes.append("cuma 1 pool - likuiditas terkonsentrasi di satu tempat")
    turnover = market.get("turnover_h24")
    chg24 = market.get("change_h24")
    if turnover is not None and turnover > 3 and chg24 is not None and abs(chg24) < 10:
        notes.append(
            f"turnover {turnover:.1f}x likuiditas tapi harga cuma {chg24:+.1f}% "
            "- banyak pindah tangan tanpa harga gerak"
        )
    if market["liquidity_usd"] > 0 and market["volume_h24"] < market["liquidity_usd"] * 0.05:
        notes.append("volume sangat tipis dibanding likuiditas")
    notes.extend(f"KRITIS: {c}" for c in safety.get("critical", []))
    notes.extend(f"warning: {w}" for w in safety.get("warnings", []))

    return {"market": market, "safety": safety, "notes": notes}


# ---------------------------------------------------------------- CLI

def _cli(argv: List[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 1
    if argv[0] == "search":
        for row in search(" ".join(argv[1:])):
            print(
                f"{row['chain']:<10} {str(row['symbol']):<12} "
                f"liq=${row['liquidity_usd']:>14,.0f}  "
                f"vol24=${row['volume_h24']:>14,.0f}  {row['token_address']}"
            )
        return 0
    chain, address = argv[0], argv[1]
    report = screen(chain, address)
    if report is None:
        print(f"Token {address} tidak ketemu di chain {chain}")
        return 1
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(_cli(sys.argv[1:]))
