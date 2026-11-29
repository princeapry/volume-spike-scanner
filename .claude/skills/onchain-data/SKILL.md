---
name: onchain-data
description: Ambil data on-chain token lewat DexScreener (harga, likuiditas, volume, umur pair, buy/sell flow) dan cek keamanan kontrak lewat GoPlus (honeypot, mint authority, konsentrasi holder). Pakai skill ini setiap kali butuh data DEX atau on-chain untuk sebuah token/alamat kontrak - termasuk token Binance Alpha, token baru listing, cek rug, atau screening sebelum entry. Jangan pakai untuk data harga pair Binance (itu pakai Binance API), atau pertanyaan konsep tanpa data.
---

# Data On-Chain: DexScreener + GoPlus

Dua API gratis tanpa API key. Jangan cari API key, jangan minta ke user - tidak ada.

## Ruang lingkup

Modul ini untuk token yang **belum dikenal**: baru listing, Binance Alpha, hasil
screening. Dipakai di token mapan (CAKE, WBNB, wrapped SOL) dia akan memberi false
positive, karena flag GoPlus mengukur "kontrak ini bisa menyakiti saya atau tidak",
dan token besar memang sah menyimpan wewenang itu - CAKE `is_mintable: "1"` karena
emisinya dicetak MasterChef.

Kalau hasilnya terasa salah di token besar, **jangan tambah pengecualian khusus**
untuk token itu. Itu menyetel alat ke data tesnya sendiri, dan pengecualiannya akan
ikut meloloskan token scam yang kebetulan mirip. Persempit pemakaiannya.

## Aturan pertama: pakai `onchain.py`, jangan curl manual

Kalau `onchain.py` ada di repo ini, pakai itu. Dia sudah menangani rate limit,
retry, field yang hilang, dan perbedaan struktur EVM vs Solana.

```python
from onchain import get_token, check_safety, screen, search

screen("bsc", "0x...")                      # market + safety + notes
get_token("solana", "...", min_liquidity_usd=20000)
search("PEPE", limit=5)
```

Atau dari terminal:

```bash
python onchain.py bsc 0x0e09fabb73bd3ade0a17ecc321fd13a19e81ce82
python onchain.py search PEPE
```

Baru `curl` manual kalau butuh endpoint yang belum dibungkus modul.

## Endpoint DexScreener

Base: `https://api.dexscreener.com`

| Tujuan | Path |
|---|---|
| Cari by nama / symbol / address | `/latest/dex/search?q={query}` |
| Data token (max 30 address, pisah koma) | `/tokens/v1/{chainId}/{tokenAddresses}` |
| Semua pool dari satu token | `/token-pairs/v1/{chainId}/{tokenAddress}` |
| Detail satu pool | `/latest/dex/pairs/{chainId}/{pairId}` |
| Token profile terbaru | `/token-profiles/latest/v1` |
| Token yang sedang di-boost | `/token-boosts/latest/v1` |
| Boost paling aktif | `/token-boosts/top/v1` |

`chainId`: `bsc`, `solana`, `base`, `ethereum`, `arbitrum`, `polygon`, `avalanche`, `optimism`.

**Rate limit:** 300 req/menit untuk search & pairs & token-pairs. 60 req/menit untuk
token-profiles & token-boosts. Dua bucket terpisah.

### Struktur objek pair (nama field persis)

```
chainId, dexId, pairAddress, url, labels[]
baseToken  { address, name, symbol }
quoteToken { address, name, symbol }
priceNative, priceUsd                     <- STRING, bukan number
txns       { m5|h1|h6|h24: { buys, sells } }
volume     { m5, h1, h6, h24 }
priceChange{ m5, h1, h6, h24 }
liquidity  { base, quote, usd }
fdv, marketCap
pairCreatedAt                             <- Unix timestamp MILIDETIK
info       { imageUrl, websites[], socials[] }
```

Jebakan yang harus diantisipasi:
- `priceUsd` itu string. Selalu cast ke float.
- `pairCreatedAt` dalam **milidetik**, bukan detik. Bagi 1000 dulu.
- Tidak semua pair punya semua timeframe. `volume.m5` bisa tidak ada.
- `priceChange` bisa berupa objek kosong `{}`.
- `liquidity` bisa `null`. Jangan langsung `["usd"]`.
- `labels` dan `info` tidak selalu ada.
- Satu token bisa punya banyak pool. Pakai pool dengan `liquidity.usd` terbesar
  sebagai acuan harga, tapi jumlahkan semua pool untuk total likuiditas.

## Endpoint GoPlus (cek keamanan kontrak)

Base: `https://api.gopluslabs.io/api/v1`

**EVM:** `/token_security/{chain_id}?contract_addresses={address}`
chain_id pakai EVM chain id: bsc=56, ethereum=1, base=8453, arbitrum=42161,
polygon=137, optimism=10, avalanche=43114.

Envelope: `{ code, message, result }`. Di dalam `result`, key-nya adalah
**alamat kontrak huruf kecil**. Harus `.lower()` dulu atau hasilnya kosong.

Field penting (semuanya **string** `"0"`/`"1"`):
`is_honeypot`, `cannot_sell_all`, `cannot_buy`, `is_mintable`, `transfer_pausable`,
`is_blacklisted`, `is_whitelisted`, `is_open_source`, `is_proxy`, `hidden_owner`,
`can_take_back_ownership`, `buy_tax`, `sell_tax`, `owner_address`, `holder_count`,
`total_supply`, `holders[]`, `lp_holders[]`.

Tiap entri `holders[]`: `address`, `tag`, `is_contract`, `balance`, `percent`, `is_locked`.

**Solana:** `/solana/token_security?contract_addresses={mint}`
Strukturnya **beda total** dari EVM. Key-nya mint address (case-sensitive, jangan
di-lowercase). Field authority berbentuk objek bersarang:

```
mintable                  { authority[], status }   status "1" = mint authority masih aktif
freezable                 { authority[], status }
metadata_mutable          { authority[], status }
closable                  { authority[], status }
balance_mutable_authority { authority[], status }
holder_count, total_supply, non_transferable, trusted_token
lp_holders[], holders[]
dex[] { dex_name, burn_percent, lp_amount, tvl, open_time, price }
```

## Hal yang harus diingat saat menafsirkan data

1. **`is_mintable: "1"` atau `mintable.status: "1"` itu red flag besar.** Supply bisa
   ditambah kapan saja. Untuk token baru, ini alasan paling sering orang kena rug.
2. **`percent` di holders Solana sering mengembalikan `"0"`** dan tidak cocok dengan
   `balance`-nya. Jangan hitung konsentrasi holder di Solana dari field ini.
3. **Satuan `percent` di EVM tidak konsisten** - kadang fraksi (0.3), kadang persen (30).
   Normalisasi: kalau total <= 1.0, kali 100.
4. **Jangan hitung kontrak dan alamat burn sebagai whale.** GoPlus sering mengirim
   `tag` **kosong** untuk kontrak DEX dan bridge, jadi penyaringan berbasis `tag`
   saja meloloskan mereka - itu yang membuat WBNB terbaca "10 wallet teratas pegang
   36.6% supply" padahal pemegangnya pool dan bridge, bukan orang. Pakai juga
   `is_contract`. `onchain.py` memecahnya jadi tiga kelompok:
   `top10_holder_pct` (wallet biasa - **ini** sinyal konsentrasinya),
   `top10_contract_pct` (pool/bridge/staking - normal, bukan sinyal), dan
   `top10_locked_pct` (terkunci/dibakar). Ambang kritis hanya dipakai ke wallet.
5. **Boost di DexScreener itu PROMOSI BERBAYAR**, bukan sinyal organik. Tim token
   bayar supaya tokennya naik di listing. Token dengan boost tinggi = marketing
   agresif, yang justru sering ciri rug. Jangan pernah pakai boost sebagai sinyal beli.
6. **`risk: "low"` bukan berarti aman.** GoPlus cuma membaca kode kontrak. Dia tidak
   tahu niat tim, tidak tahu soal wallet tim yang disebar ke banyak alamat, dan tidak
   bisa mendeteksi rug yang dilakukan lewat penjualan biasa. Artinya cuma
   "tidak ada flag terdeteksi".
7. **Fungsi pause/blacklist tidak berbahaya kalau owner sudah renounce.** Kalau
   `owner_address` = `0x000...0` / `0x...dead` dan tidak ada `hidden_owner` atau
   `can_take_back_ownership`, fungsi itu tidak bisa dipanggil lagi. `onchain.py`
   menurunkannya jadi warning dan mengisi `owner_renounced: true`. Contoh: PEPE.
   `is_mintable` tetap dianggap kritis karena mint bisa dipegang role selain owner.
8. **Umur pair < 24 jam = data statistiknya belum berarti.** Volume dan flow di jam-jam
   pertama didominasi bot dan wallet tim.
9. **`age_hours: null` bukan "aman", tapi "tidak diketahui".** Sebagian pool tidak
   punya `pairCreatedAt`. Untuk screener token baru, umur yang tidak diketahui itu
   sendiri informasi, jadi `screen()` mengeluarkan catatan khusus - jangan
   diperlakukan sama dengan pair yang terbukti tua.

## Metrik turunan yang berguna

- **`turnover_h24` = volume 24 jam / likuiditas.** Turnover tinggi (>3x) dengan
  perubahan harga kecil (<10%) artinya banyak token pindah tangan tanpa harga bergerak.
  Ini pola yang paling dekat dengan "akumulasi diam-diam" - tapi di token kecil,
  pelakunya sering market maker atau bot, bukan smart money.
- **`flow_h1` = (buys - sells) / (buys + sells)**, rentang -1 sampai +1. Lebih stabil
  daripada rasio buys/sells yang meledak kalau sells = 0.
- **`liquidity_share`** = porsi pool terdalam terhadap total. Kalau 1.0 (cuma satu pool),
  likuiditas terkonsentrasi di satu tempat dan lebih gampang ditarik.
- **`pairs_truncated`** = `True` kalau API memotong daftar pool di 30 (batas yang
  teramati). Waktu itu terjadi, `total_liquidity_usd` cuma **batas bawah**, dan
  `liquidity_share` dikembalikan `None` karena angkanya akan menyesatkan - bukan
  karena gagal dihitung. Token baru biasanya punya 1-5 pool, jadi ini jarang kena;
  yang kena justru token besar, dan itu bukan sasaran modul ini.

## Yang TIDAK bisa dilakukan API ini

- Tidak ada data historis OHLCV. DexScreener cuma kasih snapshot sekarang plus
  agregat m5/h1/h6/h24. Untuk backtest, harus simpan snapshot sendiri secara berkala,
  atau pakai sumber lain (GeckoTerminal punya endpoint OHLCV).
- Tidak ada data orderbook atau transaksi individual.
- Tidak bisa melacak wallet tertentu. Untuk itu butuh block explorer atau indexer.
- Tidak ada riwayat kepemilikan. Snapshot holder cuma kondisi saat ini.

## Peringatan untuk sinyal trading

Data on-chain tidak membuat sebuah strategi jadi valid. Kalau user minta
memasukkan sinyal on-chain ke scanner, ingatkan bahwa filter baru harus di-backtest
dulu sebelum dipercaya - menambah filter yang belum diuji di atas filter lain yang
belum diuji cuma membuat kesalahan terlihat lebih canggih.
