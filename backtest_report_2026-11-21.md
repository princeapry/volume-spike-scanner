# Backtest Sinyal Scanner

- Dibuat: 2026-11-21 16:05 UTC (durasi 28 detik)
- Periode sinyal: 2026-08-23 s/d 2026-11-21 (90 hari)
- Universe: 230 pair USDT (filter sama dengan scanner) | error: 0
- Volume spike: ≥ 3x avg 20 candle & ≥ 50,000 USDT (1h)
- Reversal: engulfing ≤ 2% dari swing low (30 candle, window 3) & vol > 1.5x avg 20 (4h)
- Akumulasi: flat ≤ 20% / 42 candle, vol naik ≥ 1.3x, posisi ≤ 60% range 180 candle (4h)

> ⚠️ **Disclaimer:** angka di bawah adalah *forward return* sinyal mentah — perubahan harga dari close candle sinyal ke 24 jam / 7 hari sesudahnya. Ini **BUKAN PnL trading beneran**: tanpa fee, tanpa slippage, tanpa stop loss/take profit, dan mengasumsikan entry tepat di harga close. Universe memakai daftar pair & volume 24 jam **hari ini**, jadi coin yang sudah delisting tidak ikut (survivorship bias). Hasil masa lalu tidak menjamin hasil ke depan.

Cara baca: *Kejadian* = jumlah candle yang memicu sinyal. *Ada data* = kejadian yang sudah punya cukup candle sesudahnya (sinyal di ujung periode belum bisa diukur 7 hari). *Win rate* = % kejadian yang harganya naik di akhir horizon. Baris *dedup* = maksimal 1 kejadian per coin per 24 jam (sinyal yang nyala beruntun dihitung sekali). *Baseline* = rata-rata semua candle semua coin di periode yang sama, sebagai pembanding: sinyal baru berguna kalau hasilnya lebih baik dari baseline.

## Horizon 24 jam

| Sinyal | TF | Kejadian | Ada data 24j | Avg return | Median | Win rate | Avg max naik | Avg max turun |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Volume spike | 1h | 22,374 | 22,087 | +0.10% | -0.32% | 46.1% | +6.00% | -4.69% |
| Volume spike (dedup) | 1h | 9,752 | 9,694 | +0.02% | -0.26% | 46.3% | +4.94% | -4.23% |
| Reversal | 4h | 747 | 743 | -0.02% | -0.22% | 45.9% | +4.74% | -3.79% |
| Reversal (dedup) | 4h | 717 | 714 | +0.05% | -0.18% | 46.6% | +4.79% | -3.78% |
| Akumulasi | 4h | 8,813 | 8,783 | -0.38% | -0.38% | 43.4% | +3.12% | -3.39% |
| Akumulasi (dedup) | 4h | 2,047 | 2,037 | -0.13% | -0.24% | 46.0% | +3.37% | -3.41% |
| Baseline (semua candle) | 1h | 488,384 | 488,384 | -0.21% | -0.41% | 44.4% | +4.31% | -3.98% |
| Baseline (semua candle) | 4h | 121,928 | 121,928 | -0.21% | -0.39% | 44.7% | +4.32% | -3.98% |

## Horizon 7 hari

| Sinyal | TF | Kejadian | Ada data 7h | Avg return | Median | Win rate | Avg max naik | Avg max turun |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Volume spike | 1h | 22,374 | 20,615 | -1.04% | -3.43% | 37.2% | +15.07% | -11.17% |
| Volume spike (dedup) | 1h | 9,752 | 9,045 | -0.78% | -3.24% | 37.3% | +13.68% | -10.58% |
| Reversal | 4h | 747 | 712 | -1.53% | -3.24% | 37.9% | +11.11% | -10.33% |
| Reversal (dedup) | 4h | 717 | 684 | -1.49% | -3.30% | 38.5% | +11.32% | -10.39% |
| Akumulasi | 4h | 8,813 | 8,500 | -3.10% | -5.00% | 27.9% | +8.99% | -10.40% |
| Akumulasi (dedup) | 4h | 2,047 | 1,976 | -2.78% | -4.76% | 29.3% | +9.44% | -10.22% |
| Baseline (semua candle) | 1h | 455,264 | 455,264 | -0.93% | -3.37% | 36.9% | +13.33% | -10.59% |
| Baseline (semua candle) | 4h | 113,648 | 113,648 | -0.93% | -3.37% | 36.9% | +13.35% | -10.59% |

## Kejadian ekstrem 7 hari (dedup)

**Volume spike**

- terburuk: INITUSDT @ 2026-11-10 14:59 UTC → -67.8% (max naik +26.5%, max turun -70.1%)
- terburuk: KAVAUSDT @ 2026-11-09 23:59 UTC → -61.6% (max naik +1.6%, max turun -63.4%)
- terburuk: KAVAUSDT @ 2026-11-14 03:59 UTC → -61.0% (max naik +0.8%, max turun -63.2%)
- terbaik: LSKUSDT @ 2026-09-09 17:59 UTC → +573.3% (max naik +1630.1%, max turun -9.6%)
- terbaik: ONEUSDT @ 2026-09-14 22:59 UTC → +509.7% (max naik +629.1%, max turun -7.7%)
- terbaik: QNTUSDT @ 2026-09-21 02:59 UTC → +321.4% (max naik +474.6%, max turun -0.1%)

**Reversal**

- terburuk: KAVAUSDT @ 2026-11-14 03:59 UTC → -61.0% (max naik +0.8%, max turun -63.2%)
- terburuk: BLURUSDT @ 2026-10-09 23:59 UTC → -44.7% (max naik +1.0%, max turun -49.2%)
- terburuk: SOPHUSDT @ 2026-10-11 15:59 UTC → -42.3% (max naik +0.3%, max turun -42.3%)
- terbaik: NEARUSDT @ 2026-09-16 11:59 UTC → +88.7% (max naik +90.9%, max turun -2.6%)
- terbaik: BMTUSDT @ 2026-10-19 15:59 UTC → +75.6% (max naik +208.0%, max turun -0.9%)
- terbaik: INITUSDT @ 2026-10-22 15:59 UTC → +70.8% (max naik +98.9%, max turun -12.6%)

**Akumulasi**

- terburuk: KAVAUSDT @ 2026-11-07 19:59 UTC → -57.6% (max naik +2.4%, max turun -62.0%)
- terburuk: KAVAUSDT @ 2026-11-08 19:59 UTC → -55.7% (max naik +1.9%, max turun -63.3%)
- terburuk: SOPHUSDT @ 2026-10-14 07:59 UTC → -44.7% (max naik +0.9%, max turun -49.7%)
- terbaik: QNTUSDT @ 2026-09-20 19:59 UTC → +188.0% (max naik +202.2%, max turun -1.1%)
- terbaik: NILUSDT @ 2026-09-18 15:59 UTC → +185.1% (max naik +239.3%, max turun -0.2%)
- terbaik: GTCUSDT @ 2026-09-28 07:59 UTC → +145.3% (max naik +186.6%, max turun -2.8%)

Detail semua kejadian: `backtest_events.csv`
