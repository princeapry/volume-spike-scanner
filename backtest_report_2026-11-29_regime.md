# Backtest Sinyal Scanner

- Dibuat: 2026-11-29 11:39 UTC (durasi 21 detik)
- Periode sinyal: 2026-08-31 s/d 2026-11-29 (90 hari)
- Universe: 156 pair USDT (filter sama dengan scanner) | error: 0
- Volume spike: ≥ 3x avg 20 candle & ≥ 50,000 USDT (1h)
- Reversal: engulfing ≤ 2% dari swing low (30 candle, window 3) & vol > 1.5x avg 20 (4h)
- Akumulasi: flat ≤ 20% / 42 candle, vol naik ≥ 1.3x, posisi ≤ 60% range 180 candle (4h)

> ⚠️ **Disclaimer:** angka di bawah adalah *forward return* sinyal mentah — perubahan harga dari close candle sinyal ke 24 jam / 7 hari sesudahnya. Ini **BUKAN PnL trading beneran**: tanpa fee, tanpa slippage, tanpa stop loss/take profit, dan mengasumsikan entry tepat di harga close. Universe memakai daftar pair & volume 24 jam **hari ini**, jadi coin yang sudah delisting tidak ikut (survivorship bias). Hasil masa lalu tidak menjamin hasil ke depan.

Cara baca: *Kejadian* = jumlah candle yang memicu sinyal. *Ada data* = kejadian yang sudah punya cukup candle sesudahnya (sinyal di ujung periode belum bisa diukur 7 hari). *Win rate* = % kejadian yang harganya naik di akhir horizon. Baris *dedup* = maksimal 1 kejadian per coin per 24 jam (sinyal yang nyala beruntun dihitung sekali). *Baseline* = rata-rata semua candle semua coin di periode yang sama, sebagai pembanding: sinyal baru berguna kalau hasilnya lebih baik dari baseline.

## Horizon 24 jam

| Sinyal | TF | Kejadian | Ada data 24j | Avg return | Median | Win rate | Avg max naik | Avg max turun |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Volume spike | 1h | 14,919 | 14,701 | -0.03% | -0.23% | 46.6% | +5.78% | -4.68% |
| Volume spike (dedup) | 1h | 6,590 | 6,473 | +0.05% | -0.19% | 46.8% | +5.01% | -4.21% |
| Reversal | 4h | 571 | 564 | -0.08% | -0.28% | 44.5% | +4.38% | -3.62% |
| Reversal (dedup) | 4h | 547 | 540 | +0.06% | -0.23% | 45.6% | +4.44% | -3.57% |
| Akumulasi | 4h | 6,719 | 6,662 | -0.34% | -0.34% | 43.3% | +3.12% | -3.21% |
| Akumulasi (dedup) | 4h | 1,544 | 1,531 | -0.24% | -0.27% | 44.4% | +3.25% | -3.29% |
| Baseline (semua candle) | 1h | 331,142 | 331,142 | -0.12% | -0.30% | 45.4% | +4.36% | -3.95% |
| Baseline (semua candle) | 4h | 82,670 | 82,670 | -0.12% | -0.28% | 45.7% | +4.37% | -3.95% |

## Horizon 7 hari

| Sinyal | TF | Kejadian | Ada data 7h | Avg return | Median | Win rate | Avg max naik | Avg max turun |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Volume spike | 1h | 14,919 | 13,564 | -1.10% | -3.43% | 37.0% | +13.97% | -11.22% |
| Volume spike (dedup) | 1h | 6,590 | 6,004 | -0.93% | -3.38% | 36.8% | +13.07% | -10.76% |
| Reversal | 4h | 571 | 518 | -1.31% | -3.36% | 36.7% | +10.73% | -10.23% |
| Reversal (dedup) | 4h | 547 | 494 | -1.19% | -3.32% | 37.4% | +11.01% | -10.24% |
| Akumulasi | 4h | 6,719 | 6,343 | -2.64% | -4.72% | 27.6% | +9.27% | -9.96% |
| Akumulasi (dedup) | 4h | 1,544 | 1,458 | -2.51% | -4.50% | 29.1% | +9.43% | -9.86% |
| Baseline (semua candle) | 1h | 308,678 | 308,678 | -1.14% | -3.66% | 35.4% | +12.68% | -10.83% |
| Baseline (semua candle) | 4h | 77,054 | 77,054 | -1.16% | -3.69% | 35.4% | +12.67% | -10.84% |

## Per regime BTC (close harian vs SMA20)

Regime ditentukan pada **waktu sinyal** (untuk baseline: waktu close candle), dari candle harian BTCUSDT terakhir yang **sudah tutup sebelum** waktu itu: close > SMA20 = *naik*, selain itu = *turun*. Regime bisa berubah selama holding period, dan itu disengaja. Sinyal dibandingkan dengan baseline **di regime yang sama dan timeframe yang sama**. *Mean setelah fee* = mean − 0.2% (FEE_ROUNDTRIP_PCT, Binance spot taker 0.1% x 2 sisi). Sel dengan n < 200 ditandai *n terlalu kecil* dan tidak boleh dipakai untuk kesimpulan.

### Horizon 24 jam

| Sinyal | TF | Regime | n | Mean | Median | Win rate | Mean setelah fee |
|---|---|---|---:|---:|---:|---:|---:|
| Volume spike (dedup) | 1h | naik | 2,245 | +0.60% | +0.01% | 50.0% | +0.40% |
| Reversal (dedup) | 4h | naik | 125 ⚠️ n terlalu kecil | +0.07% | -0.39% | 44.0% | -0.13% |
| Akumulasi (dedup) | 4h | naik | 380 | +0.83% | +0.53% | 58.7% | +0.63% |
| Baseline (semua candle) | 1h | naik | 112,834 | +0.43% | +0.00% | 49.9% | +0.23% |
| Baseline (semua candle) | 4h | naik | 28,210 | +0.43% | +0.00% | 49.8% | +0.23% |
| Volume spike (dedup) | 1h | turun | 4,228 | -0.24% | -0.34% | 45.1% | -0.44% |
| Reversal (dedup) | 4h | turun | 415 | +0.05% | -0.19% | 46.0% | -0.15% |
| Akumulasi (dedup) | 4h | turun | 1,151 | -0.59% | -0.53% | 39.7% | -0.79% |
| Baseline (semua candle) | 1h | turun | 218,308 | -0.41% | -0.50% | 43.1% | -0.61% |
| Baseline (semua candle) | 4h | turun | 54,460 | -0.41% | -0.46% | 43.6% | -0.61% |

### Horizon 7 hari

| Sinyal | TF | Regime | n | Mean | Median | Win rate | Mean setelah fee |
|---|---|---|---:|---:|---:|---:|---:|
| Volume spike (dedup) | 1h | naik | 2,245 | +0.89% | -1.58% | 41.6% | +0.69% |
| Reversal (dedup) | 4h | naik | 125 ⚠️ n terlalu kecil | +1.04% | +0.30% | 51.2% | +0.84% |
| Akumulasi (dedup) | 4h | naik | 380 | +1.58% | -1.54% | 41.1% | +1.38% |
| Baseline (semua candle) | 1h | naik | 112,834 | +1.04% | -1.49% | 43.3% | +0.84% |
| Baseline (semua candle) | 4h | naik | 28,210 | +0.96% | -1.58% | 43.0% | +0.76% |
| Volume spike (dedup) | 1h | turun | 3,759 | -2.01% | -4.56% | 33.8% | -2.21% |
| Reversal (dedup) | 4h | turun | 369 | -1.95% | -4.80% | 32.8% | -2.15% |
| Akumulasi (dedup) | 4h | turun | 1,078 | -3.95% | -5.72% | 25.0% | -4.15% |
| Baseline (semua candle) | 1h | turun | 195,844 | -2.40% | -4.98% | 30.9% | -2.60% |
| Baseline (semua candle) | 4h | turun | 48,844 | -2.38% | -4.97% | 31.0% | -2.58% |

### Kesimpulan per sinyal (regime naik, 24j)

Format: mean sinyal − mean baseline (regime & TF sama) = selisih (pp), lalu mean sinyal setelah fee 0.2%.

- Volume spike regime naik 24j: mean +0.60% − baseline regime naik +0.43% = +0.17 pp, setelah fee +0.40%
- Reversal regime naik 24j: mean +0.07% − baseline regime naik +0.43% = -0.36 pp, setelah fee -0.13% ⚠️ n terlalu kecil (n sinyal 125, n baseline 28,210)
- Akumulasi regime naik 24j: mean +0.83% − baseline regime naik +0.43% = +0.40 pp, setelah fee +0.63%

## Kejadian ekstrem 7 hari (dedup)

**Volume spike**

- terburuk: INITUSDT @ 2026-11-10 14:59 UTC → -67.8% (max naik +26.5%, max turun -70.1%)
- terburuk: KAVAUSDT @ 2026-11-09 23:59 UTC → -61.6% (max naik +1.6%, max turun -63.4%)
- terburuk: KAVAUSDT @ 2026-11-14 03:59 UTC → -61.0% (max naik +0.8%, max turun -63.2%)
- terbaik: ONEUSDT @ 2026-09-14 22:59 UTC → +509.7% (max naik +629.1%, max turun -7.7%)
- terbaik: QNTUSDT @ 2026-09-21 02:59 UTC → +321.4% (max naik +474.6%, max turun -0.1%)
- terbaik: QNTUSDT @ 2026-09-23 14:59 UTC → +310.7% (max naik +420.5%, max turun -3.2%)

**Reversal**

- terburuk: KAVAUSDT @ 2026-11-14 03:59 UTC → -61.0% (max naik +0.8%, max turun -63.2%)
- terburuk: BLURUSDT @ 2026-10-09 23:59 UTC → -44.7% (max naik +1.0%, max turun -49.2%)
- terburuk: AEROUSDT @ 2026-11-07 19:59 UTC → -28.0% (max naik +3.1%, max turun -29.2%)
- terbaik: NEARUSDT @ 2026-09-16 11:59 UTC → +88.7% (max naik +90.9%, max turun -2.6%)
- terbaik: BMTUSDT @ 2026-10-19 15:59 UTC → +75.6% (max naik +208.0%, max turun -0.9%)
- terbaik: MMTUSDT @ 2026-11-17 11:59 UTC → +73.7% (max naik +135.3%, max turun -16.4%)

**Akumulasi**

- terburuk: KAVAUSDT @ 2026-11-07 19:59 UTC → -57.6% (max naik +2.4%, max turun -62.0%)
- terburuk: KAVAUSDT @ 2026-11-08 19:59 UTC → -55.7% (max naik +1.9%, max turun -63.3%)
- terburuk: 牛来USDT @ 2026-11-13 03:59 UTC → -39.5% (max naik +14.7%, max turun -42.2%)
- terbaik: QNTUSDT @ 2026-09-20 19:59 UTC → +188.0% (max naik +202.2%, max turun -1.1%)
- terbaik: GTCUSDT @ 2026-09-28 07:59 UTC → +145.3% (max naik +186.6%, max turun -2.8%)
- terbaik: MMTUSDT @ 2026-11-12 15:59 UTC → +135.7% (max naik +167.4%, max turun -18.4%)

Detail semua kejadian: `backtest_events.csv`
