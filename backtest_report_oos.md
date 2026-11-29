# Backtest Sinyal Scanner

- Dibuat: 2026-11-29 11:50 UTC (durasi 65 detik)
- Periode sinyal: 2025-11-19 00:00 s/d 2026-08-16 00:00 UTC (270 hari) — candle dengan open_time ≥ akhir periode tidak memicu sinyal / tidak masuk baseline, tapi tetap dipakai untuk forward return
- Universe: 156 pair USDT (filter sama dengan scanner) | error: 0
- Pair dengan data di periode: 152 | punya data sejak awal periode (candle 4h pertama ≤ awal periode): 136
- Volume spike: ≥ 3x avg 20 candle & ≥ 50,000 USDT (1h)
- Reversal: engulfing ≤ 2% dari swing low (30 candle, window 3) & vol > 1.5x avg 20 (4h)
- Akumulasi: flat ≤ 20% / 42 candle, vol naik ≥ 1.3x, posisi ≤ 60% range 180 candle (4h)

> ⚠️ **Disclaimer:** angka di bawah adalah *forward return* sinyal mentah — perubahan harga dari close candle sinyal ke 24 jam / 7 hari sesudahnya. Ini **BUKAN PnL trading beneran**: tanpa fee, tanpa slippage, tanpa stop loss/take profit, dan mengasumsikan entry tepat di harga close. Universe memakai daftar pair & volume 24 jam **hari ini**, jadi coin yang sudah delisting tidak ikut (survivorship bias). Hasil masa lalu tidak menjamin hasil ke depan.

Cara baca: *Kejadian* = jumlah candle yang memicu sinyal. *Ada data* = kejadian yang sudah punya cukup candle sesudahnya (sinyal di ujung periode belum bisa diukur 7 hari). *Win rate* = % kejadian yang harganya naik di akhir horizon. Baris *dedup* = maksimal 1 kejadian per coin per 24 jam (sinyal yang nyala beruntun dihitung sekali). *Baseline* = rata-rata semua candle semua coin di periode yang sama, sebagai pembanding: sinyal baru berguna kalau hasilnya lebih baik dari baseline.

## Horizon 24 jam

| Sinyal | TF | Kejadian | Ada data 24j | Avg return | Median | Win rate | Avg max naik | Avg max turun |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Volume spike | 1h | 41,032 | 41,032 | -0.09% | -0.47% | 44.1% | +5.56% | -4.31% |
| Volume spike (dedup) | 1h | 18,088 | 18,088 | -0.11% | -0.39% | 44.6% | +4.64% | -3.91% |
| Reversal | 4h | 1,792 | 1,792 | -0.16% | -0.29% | 44.1% | +4.31% | -3.63% |
| Reversal (dedup) | 4h | 1,708 | 1,708 | -0.20% | -0.33% | 43.6% | +4.29% | -3.65% |
| Akumulasi | 4h | 22,372 | 22,372 | -0.19% | -0.25% | 44.8% | +3.46% | -3.04% |
| Akumulasi (dedup) | 4h | 5,191 | 5,191 | -0.23% | -0.24% | 45.0% | +3.55% | -3.08% |
| Baseline (semua candle) | 1h | 935,296 | 935,296 | -0.16% | -0.31% | 45.0% | +4.08% | -3.58% |
| Baseline (semua candle) | 4h | 233,828 | 233,828 | -0.16% | -0.30% | 45.1% | +4.09% | -3.58% |

## Horizon 7 hari

| Sinyal | TF | Kejadian | Ada data 7h | Avg return | Median | Win rate | Avg max naik | Avg max turun |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Volume spike | 1h | 41,032 | 41,032 | -1.50% | -2.27% | 39.4% | +13.71% | -10.54% |
| Volume spike (dedup) | 1h | 18,088 | 18,088 | -1.17% | -1.85% | 40.9% | +12.49% | -9.85% |
| Reversal | 4h | 1,792 | 1,792 | -0.56% | -1.12% | 42.6% | +12.50% | -8.79% |
| Reversal (dedup) | 4h | 1,708 | 1,708 | -0.66% | -1.22% | 42.4% | +12.40% | -8.84% |
| Akumulasi | 4h | 22,372 | 22,372 | -1.21% | -1.61% | 41.1% | +10.65% | -8.56% |
| Akumulasi (dedup) | 4h | 5,191 | 5,191 | -1.16% | -1.58% | 41.1% | +10.72% | -8.55% |
| Baseline (semua candle) | 1h | 935,296 | 935,296 | -0.92% | -1.64% | 41.9% | +12.16% | -9.46% |
| Baseline (semua candle) | 4h | 233,828 | 233,828 | -0.91% | -1.65% | 41.8% | +12.17% | -9.46% |

## Per regime BTC (close harian vs SMA20)

Regime ditentukan pada **waktu sinyal** (untuk baseline: waktu close candle), dari candle harian BTCUSDT terakhir yang **sudah tutup sebelum** waktu itu: close > SMA20 = *naik*, selain itu = *turun*. Regime bisa berubah selama holding period, dan itu disengaja. Sinyal dibandingkan dengan baseline **di regime yang sama dan timeframe yang sama**. *Mean setelah fee* = mean − 0.2% (FEE_ROUNDTRIP_PCT, Binance spot taker 0.1% x 2 sisi). Sel dengan n < 200 ditandai *n terlalu kecil* dan tidak boleh dipakai untuk kesimpulan.

### Horizon 24 jam

| Sinyal | TF | Regime | n | Mean | Median | Win rate | Mean setelah fee |
|---|---|---|---:|---:|---:|---:|---:|
| Volume spike (dedup) | 1h | naik | 7,905 | -0.16% | -0.50% | 43.4% | -0.36% |
| Reversal (dedup) | 4h | naik | 754 | -0.18% | -0.36% | 43.0% | -0.38% |
| Akumulasi (dedup) | 4h | naik | 2,636 | +0.09% | -0.08% | 47.0% | -0.11% |
| Baseline (semua candle) | 1h | naik | 407,777 | -0.05% | -0.29% | 45.0% | -0.25% |
| Baseline (semua candle) | 4h | naik | 101,947 | -0.05% | -0.29% | 45.1% | -0.25% |
| Volume spike (dedup) | 1h | turun | 10,183 | -0.06% | -0.29% | 45.6% | -0.26% |
| Reversal (dedup) | 4h | turun | 954 | -0.22% | -0.32% | 44.0% | -0.42% |
| Akumulasi (dedup) | 4h | turun | 2,555 | -0.56% | -0.43% | 42.9% | -0.76% |
| Baseline (semua candle) | 1h | turun | 527,519 | -0.24% | -0.33% | 45.0% | -0.44% |
| Baseline (semua candle) | 4h | turun | 131,881 | -0.24% | -0.31% | 45.1% | -0.44% |

### Horizon 7 hari

| Sinyal | TF | Regime | n | Mean | Median | Win rate | Mean setelah fee |
|---|---|---|---:|---:|---:|---:|---:|
| Volume spike (dedup) | 1h | naik | 7,905 | -0.97% | -2.07% | 39.5% | -1.17% |
| Reversal (dedup) | 4h | naik | 754 | -0.03% | -0.95% | 44.2% | -0.23% |
| Akumulasi (dedup) | 4h | naik | 2,636 | -0.51% | -1.67% | 40.8% | -0.71% |
| Baseline (semua candle) | 1h | naik | 407,777 | -0.70% | -1.85% | 40.4% | -0.90% |
| Baseline (semua candle) | 4h | naik | 101,947 | -0.73% | -1.90% | 40.1% | -0.93% |
| Volume spike (dedup) | 1h | turun | 10,183 | -1.32% | -1.63% | 42.0% | -1.52% |
| Reversal (dedup) | 4h | turun | 954 | -1.15% | -1.42% | 41.0% | -1.35% |
| Akumulasi (dedup) | 4h | turun | 2,555 | -1.83% | -1.51% | 41.4% | -2.03% |
| Baseline (semua candle) | 1h | turun | 527,519 | -1.08% | -1.44% | 43.1% | -1.28% |
| Baseline (semua candle) | 4h | turun | 131,881 | -1.06% | -1.41% | 43.2% | -1.26% |

### Kesimpulan per sinyal (regime naik, 24j)

Format: mean sinyal − mean baseline (regime & TF sama) = selisih (pp), lalu mean sinyal setelah fee 0.2%.

- Volume spike regime naik 24j: mean -0.16% − baseline regime naik -0.05% = -0.11 pp, setelah fee -0.36%
- Reversal regime naik 24j: mean -0.18% − baseline regime naik -0.05% = -0.13 pp, setelah fee -0.38%
- Akumulasi regime naik 24j: mean +0.09% − baseline regime naik -0.05% = +0.14 pp, setelah fee -0.11%

## Kejadian ekstrem 7 hari (dedup)

**Volume spike**

- terburuk: DEXEUSDT @ 2026-07-21 00:59 UTC → -92.8% (max naik +24.4%, max turun -95.9%)
- terburuk: DEXEUSDT @ 2026-07-17 12:59 UTC → -92.3% (max naik +30.9%, max turun -95.7%)
- terburuk: DEXEUSDT @ 2026-07-16 04:59 UTC → -89.1% (max naik +35.2%, max turun -90.2%)
- terbaik: BANKUSDT @ 2026-07-12 22:59 UTC → +434.9% (max naik +489.4%, max turun -1.7%)
- terbaik: 币安人生USDT @ 2026-04-08 04:59 UTC → +318.6% (max naik +420.7%, max turun -3.2%)
- terbaik: BANKUSDT @ 2026-07-17 09:59 UTC → +315.0% (max naik +379.2%, max turun -33.5%)

**Reversal**

- terburuk: DEXEUSDT @ 2026-07-21 07:59 UTC → -91.9% (max naik +14.4%, max turun -96.2%)
- terburuk: KAITOUSDT @ 2026-08-07 15:59 UTC → -56.2% (max naik +0.2%, max turun -57.0%)
- terburuk: SAHARAUSDT @ 2025-11-27 15:59 UTC → -50.5% (max naik +0.9%, max turun -58.2%)
- terbaik: ENSOUSDT @ 2026-01-21 03:59 UTC → +142.3% (max naik +340.6%, max turun -2.0%)
- terbaik: DASHUSDT @ 2026-01-12 03:59 UTC → +115.2% (max naik +155.2%, max turun -2.5%)
- terbaik: BANKUSDT @ 2026-07-10 11:59 UTC → +105.9% (max naik +127.4%, max turun -7.5%)

**Akumulasi**

- terburuk: SAHARAUSDT @ 2026-06-05 11:59 UTC → -52.3% (max naik +18.6%, max turun -61.4%)
- terburuk: PARTIUSDT @ 2026-04-08 23:59 UTC → -52.3% (max naik +9.0%, max turun -60.1%)
- terburuk: HUMAUSDT @ 2026-02-03 03:59 UTC → -46.5% (max naik +0.2%, max turun -49.0%)
- terbaik: BMTUSDT @ 2026-08-03 07:59 UTC → +192.3% (max naik +266.5%, max turun -1.6%)
- terbaik: LUNCUSDT @ 2025-12-03 15:59 UTC → +131.8% (max naik +190.2%, max turun -0.9%)
- terbaik: LUNCUSDT @ 2025-12-02 15:59 UTC → +116.8% (max naik +188.3%, max turun -3.1%)

Detail semua kejadian: `backtest_events_oos.csv`
