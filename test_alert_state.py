"""Tes alert_state (filter_new/commit) + urutan kirim-lalu-komit di keempat scanner
+ retry send_telegram. Tanpa network: scan, pengiriman, dan requests.post dipalsukan."""
import os, sys, tempfile, time
from types import SimpleNamespace
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.pop("ALERT_COOLDOWN_HOURS", None)  # pakai default per scanner

import requests
import alert_state
import scanner as base
import reversal_scanner, confluence_scanner, accumulation_scanner

FAIL = []
def check(label, got, want):
    if got != want:
        FAIL.append(f"{label}: {got!r} != {want!r}"); print(f"  FAIL {label}: {got!r} != {want!r}")
    else:
        print(f"  ok   {label} = {got!r}")

TMP = tempfile.mkdtemp(prefix="alert_state_test_")
alert_state.STATE_DIR = TMP
def path(name): return os.path.join(TMP, f"{name}.json")
def disk(name):
    try:
        with open(path(name), "rb") as fh: return fh.read()
    except FileNotFoundError: return None
def reset(name):
    if os.path.exists(path(name)): os.remove(path(name))
def item(sym): return SimpleNamespace(symbol=sym)
def syms(items): return [i.symbol for i in items]

real_sleep = time.sleep
SLEPT = []
time.sleep = lambda s: SLEPT.append(s)  # scanner & send_telegram tidak benar-benar tidur

NOW = 1_800_000_000.0
H = 3600

# ============ [1] filter_new tidak menulis state ============
print("\n[1] filter_new tidak mengubah state di disk")
reset("accumulation")
kept, sup = alert_state.filter_new("accumulation", [item("AAAUSDT"), item("BBBUSDT")], now=NOW)
check("tanpa file state: semua lolos", syms(kept), ["AAAUSDT", "BBBUSDT"])
check("tanpa file state: file tidak dibuat", disk("accumulation"), None)

alert_state.save("accumulation", {"AAAUSDT": NOW - 1 * H, "OLDUSDT": NOW - 48 * H}, now=NOW)
before = disk("accumulation")
kept, sup = alert_state.filter_new("accumulation",
                                   [item("AAAUSDT"), item("BBBUSDT"), item("OLDUSDT")], now=NOW)
check("AAA ditahan (1 jam < 24 jam)", sup, ["AAAUSDT"])
check("BBB & OLD lolos", syms(kept), ["BBBUSDT", "OLDUSDT"])
check("byte file state identik", disk("accumulation"), before)

kept, sup = alert_state.filter_new("accumulation", [item("CCCUSDT"), item("CCCUSDT")], now=NOW)
check("symbol dobel dalam satu run diambil sekali", syms(kept), ["CCCUSDT"])

# ============ [2] commit menandai symbol ============
print("\n[2] commit() menandai symbol")
reset("accumulation")
alert_state.commit("accumulation", ["AAAUSDT", "BBBUSDT"], now=NOW)
st = alert_state.load("accumulation")
check("AAA tercatat di NOW", st.get("AAAUSDT"), NOW)
check("BBB tercatat di NOW", st.get("BBBUSDT"), NOW)
kept, sup = alert_state.filter_new("accumulation", [item("AAAUSDT"), item("ZZZUSDT")], now=NOW + 1 * H)
check("setelah commit, AAA ditahan", sup, ["AAAUSDT"])
kept, sup = alert_state.filter_new("accumulation", [item("AAAUSDT")], now=NOW + 25 * H)
check("setelah cooldown 24 jam lewat, AAA lolos lagi", syms(kept), ["AAAUSDT"])

alert_state.commit("accumulation", ["CCCUSDT"], now=NOW + 2 * H)
st = alert_state.load("accumulation")
check("commit kedua tidak menghapus entri lama", (st.get("AAAUSDT"), st.get("CCCUSDT")), (NOW, NOW + 2 * H))

os.environ["ALERT_COOLDOWN_HOURS"] = "0"
reset("accumulation")
alert_state.commit("accumulation", ["AAAUSDT"], now=NOW)
check("cooldown 0 (dedup mati): commit tidak menulis", disk("accumulation"), None)
del os.environ["ALERT_COOLDOWN_HOURS"]

# ============ [3]+[4] urutan di main() keempat scanner ============
SCANNERS = [
    # (modul, nama state, bentuk return scan())
    (base, "volume-spike", lambda it: (it, 50, 0)),
    (reversal_scanner, "reversal", lambda it: (it, 50, 0)),
    (confluence_scanner, "confluence", lambda it: (it, 50, 0, {})),
    (accumulation_scanner, "accumulation", lambda it: (it, 50, 0)),
]
real_send = base.send_telegram
base.TELEGRAM_BOT_TOKEN, base.TELEGRAM_CHAT_ID = "TESTTOKEN", "123"

def run_main(mod, name, shape, symbols, *, dry=False, fail_at=None, n_msgs=3):
    """Jalankan mod.main() dengan scan palsu. fail_at=k -> pesan ke-k gagal."""
    sent = []
    def fake_send(text):
        if fail_at is not None and len(sent) + 1 == fail_at:
            raise RuntimeError("ConnectionResetError(104, 'Connection reset by peer')")
        sent.append(text)
    mod.scan = lambda: shape([item(s) for s in symbols])
    mod.build_messages = lambda *a, **k: [f"pesan {i}" for i in range(1, n_msgs + 1)]
    base.send_telegram = fake_send
    base.DRY_RUN = dry
    return mod.main(), sent

for mod, name, shape in SCANNERS:
    print(f"\n[3] {name}: pengiriman gagal -> state tidak berubah")
    reset(name)
    alert_state.commit(name, ["LAMAUSDT"], now=time.time() - 30 * 24 * H + H)  # entri lama yang sah
    before = disk(name)

    rc, sent = run_main(mod, name, shape, ["AAAUSDT", "BBBUSDT"], fail_at=1)
    check("gagal di pesan 1: exit 1", rc, 1)
    check("gagal di pesan 1: state identik", disk(name), before)

    rc, sent = run_main(mod, name, shape, ["AAAUSDT", "BBBUSDT"], fail_at=2)
    check("gagal di pesan 2 dari 3: exit 1", rc, 1)
    check("gagal di pesan 2 dari 3: pesan 1 sempat terkirim", sent, ["pesan 1"])
    check("gagal di pesan 2 dari 3: TIDAK komit sebagian", disk(name), before)

    kept, _ = alert_state.filter_new(name, [item("AAAUSDT"), item("BBBUSDT")])
    check("run berikutnya: pair yang sama masih lolos", syms(kept), ["AAAUSDT", "BBBUSDT"])

    print(f"[3] {name}: pengiriman sukses -> state dikomit")
    rc, sent = run_main(mod, name, shape, ["AAAUSDT", "BBBUSDT"])
    check("sukses: exit 0", rc, 0)
    check("sukses: 3 pesan terkirim", len(sent), 3)
    st = alert_state.load(name)
    check("sukses: AAA & BBB tercatat", ("AAAUSDT" in st, "BBBUSDT" in st), (True, True))
    rc, sent = run_main(mod, name, shape, ["AAAUSDT", "BBBUSDT"])
    check("run berikutnya: ditahan dedup, tidak ada kiriman", sent, [])

    print(f"[4] {name}: DRY_RUN tidak menyentuh state")
    reset(name)
    rc, sent = run_main(mod, name, shape, ["AAAUSDT"], dry=True)
    check("DRY_RUN: exit 0", rc, 0)
    check("DRY_RUN: tidak mengirim", sent, [])
    check("DRY_RUN tanpa state: file tidak dibuat", disk(name), None)
    alert_state.commit(name, ["LAMAUSDT"])
    before = disk(name)
    run_main(mod, name, shape, ["AAAUSDT"], dry=True)
    check("DRY_RUN dengan state: byte identik", disk(name), before)

base.send_telegram = real_send
base.DRY_RUN = False

# ============ [5] retry send_telegram ============
class Resp:
    def __init__(self, status, body=None, text=""):
        self.status_code, self._body, self.text = status, body, text
        self.ok = 200 <= status < 300
    def json(self):
        if self._body is None: raise ValueError("bukan JSON")
        return self._body

def fake_post(seq):
    calls = []
    def post(url, data=None, timeout=None):
        calls.append(url)
        r = seq[len(calls) - 1]
        if isinstance(r, Exception): raise r
        return r
    return post, calls

def send_with(seq):
    SLEPT.clear()
    post, calls = fake_post(seq)
    requests.post = post
    err = None
    try: base.send_telegram("halo")
    except Exception as exc: err = exc
    return err, calls, list(SLEPT)

real_post = requests.post
print("\n[5] send_telegram: retry yang sungguhan")
err, calls, slept = send_with([requests.exceptions.ConnectionError("reset by peer"), Resp(502, text="Bad Gateway"), Resp(200)])
check("ConnectionError lalu 502 lalu OK: sukses", err, None)
check("3 percobaan", len(calls), 3)
check("backoff 2s lalu 5s", slept, [2, 5])

err, calls, slept = send_with([requests.exceptions.ReadTimeout("read timed out")] * 4)
check("timeout terus: raise RuntimeError", type(err).__name__, "RuntimeError")
check("4 percobaan", len(calls), 4)
check("backoff 2,5,10 (tidak tidur setelah percobaan terakhir)", slept, [2, 5, 10])
check("pesan menyebut penyebab terakhir", "ReadTimeout" in str(err), True)

err, calls, slept = send_with([Resp(503, text="x")] * 4)
check("5xx terus: raise setelah 4 percobaan", (len(calls), "HTTP 503" in str(err)), (4, True))

err, calls, slept = send_with([Resp(400, {"ok": False}, text="Bad Request: chat not found")])
check("400: raise langsung, 1 percobaan", (len(calls), slept), (1, []))
check("400: pesan memuat status", "400" in str(err), True)

err, calls, slept = send_with([Resp(429, {"parameters": {"retry_after": 7}}), Resp(200)])
check("429: tunggu retry_after 7 detik lalu sukses", (err, slept), (None, [7.0]))

err, calls, slept = send_with([Resp(429, None, text="Too Many Requests"), Resp(200)])
check("429 tanpa JSON: fallback 5 detik", (err, slept), (None, [5]))

err, calls, slept = send_with([requests.exceptions.ConnectionError(
    "Max retries exceeded with url: /botTESTTOKEN/sendMessage")] * 4)
check("token bot disensor dari pesan error", "TESTTOKEN" in str(err), False)

requests.post = real_post
time.sleep = real_sleep

print("\n" + "="*58)
if FAIL:
    print(f"{len(FAIL)} GAGAL:"); [print("  -",f) for f in FAIL]; sys.exit(1)
print("SEMUA TES LULUS")
