"""Paid Claude plan, server side, against a real MySQL/MariaDB and a fake Mercado Pago.
Skips (passes with a note) when no local database is running, so it never blocks other machines.

Checks: free users are refused with 402; the shared passcode still works; a paid user is let in and charged;
the monthly allowances stop them (each feature has its own; a Smart game counts once); the fair-use ceiling and the app-wide limit; real costs are logged; admins are never capped;
subscribe creates a Mercado Pago subscription with the right price; a webhook with a bad signature is refused;
a valid webhook activates the plan by reading Mercado Pago's own data; the admin can switch a plan on by hand.
"""
import hashlib, hmac, http.server, json, os, shutil, socket, subprocess, sys, threading, time, urllib.request, urllib.error

bad = []
def ok(c, m):
    print(("ok   " if c else "FAIL ") + m)
    if not c: bad.append(m)

try:
    import pymysql  # noqa
except ImportError:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--break-system-packages", "pymysql"], check=False)
try:
    import pymysql
    db = pymysql.connect(host="localhost", user="t", password="tpass", database="mtgtest", autocommit=True)
except Exception as e:
    print(f"skip: no local test database ({e.__class__.__name__}). Start MariaDB with user t/tpass and database mtgtest to run this.")
    sys.exit(0)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = "/tmp/mtg_billing_api"
shutil.rmtree(WORK, ignore_errors=True)
shutil.copytree(os.path.join(ROOT, "api"), os.path.join(WORK, "api"), ignore=shutil.ignore_patterns("config.php"))

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

# ---- fake Mercado Pago
MP = {"pre": {}, "calls": []}
class MPHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, obj):
        b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        MP["calls"].append(("POST", self.path, body, self.headers.get("Authorization")))
        if self.path == "/preapproval":
            pid = f"pre{len(MP['pre']) + 1}"
            MP["pre"][pid] = dict(body, id=pid, init_point=f"https://mp.example/checkout?preapproval_id={pid}")
            return self._send(201, MP["pre"][pid])
        self._send(404, {})
    def do_GET(self):
        MP["calls"].append(("GET", self.path, None, self.headers.get("Authorization")))
        if self.path.startswith("/preapproval/"):
            p = MP["pre"].get(self.path.split("/")[-1])
            return self._send(200, p) if p else self._send(404, {})
        self._send(404, {})
    def do_PUT(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        pid = self.path.split("/")[-1]
        if pid in MP["pre"]:
            MP["pre"][pid].update(body); return self._send(200, MP["pre"][pid])
        self._send(404, {})
mp_port = free_port()
threading.Thread(target=http.server.HTTPServer(("127.0.0.1", mp_port), MPHandler).serve_forever, daemon=True).start()

SECRET = "whsec_test"
with open(os.path.join(WORK, "api", "config.php"), "w") as f:
    f.write(f"""<?php return [
  'db' => ['host' => 'localhost', 'name' => 'mtgtest', 'user' => 't', 'pass' => 'tpass'],
  'anthropic' => ['api_key' => '', 'model' => 'claude-sonnet-5'],
  'app_passcode' => 'shared123',
  'site_url' => 'https://mtg.example',
  'mercadopago' => ['access_token' => 'TEST-TOKEN', 'webhook_secret' => '{SECRET}', 'api_base' => 'http://127.0.0.1:{mp_port}'],
  'claude_plan' => ['price_mxn' => 49, 'allow' => ['smart' => 1, 'smart_plus' => 1, 'advice' => 2, 'compare' => 1, 'explain' => 1, 'photo' => 1]],
];""")
# a tiny endpoint that only runs the gate, so the test needs no Anthropic key
with open(os.path.join(WORK, "api", "gate_probe.php"), "w") as f:
    f.write("""<?php require __DIR__ . '/bootstrap.php'; $in = read_json_body();
$how = claude_gate((string) ($in['feature'] ?? 'advice'), isset($in['game']) ? (string) $in['game'] : null); json_out(['ok' => true, 'how' => $how]);""")

php_port = free_port()
php = subprocess.Popen(["php", "-S", f"127.0.0.1:{php_port}", "-t", WORK], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
BASE = f"http://127.0.0.1:{php_port}/api"

def call(path, body=None, token=None, headers=None, method=None):
    h = {"Content-Type": "application/json"}
    if token: h["X-Auth-Token"] = token
    h.update(headers or {})
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + "/" + path, data=data, headers=h, method=method or ("POST" if body is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=20) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")

try:
    call("gate_probe.php", {})   # creates the schema
    cur = db.cursor()
    for t in ["claude_usage", "claude_feature_usage", "claude_calls", "claude_game_charges", "sessions", "users", "app_settings"]:
        cur.execute(f"DELETE FROM {t}")
    def mkuser(name, admin=0):
        cur.execute("INSERT INTO users (username, display_name, pass_hash, created_at, is_admin) VALUES (%s,%s,'x',NOW(),%s)", (name, name, admin))
        uid = cur.lastrowid; tok = hashlib.sha256(name.encode()).hexdigest()
        cur.execute("INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (%s,%s,NOW(),DATE_ADD(NOW(), INTERVAL 30 DAY))", (tok, uid))
        return uid, tok
    free_id, free_tok = mkuser("freeuser")
    paid_id, paid_tok = mkuser("paiduser")
    adm_id, adm_tok = mkuser("boss", 1)

    st, j = call("gate_probe.php", {}, token=free_tok)
    ok(st == 402 and j.get("code") == "plan_required", f"free user is refused with 402 plan_required ({st})")
    st, j = call("gate_probe.php", {}, token=free_tok, headers={"X-App-Key": "shared123"})
    ok(st == 200 and j.get("how") == "passcode", "the shared passcode still works as a backup")
    st, j = call("gate_probe.php", {}, headers={"X-App-Key": "wrong"})
    ok(st == 402, "a wrong passcode is refused")

    # admin switches the plan on by hand
    st, j = call("admin.php", {"action": "set_plan", "user_id": paid_id, "months": 1}, token=adm_tok)
    ok(st == 200, f"admin switches the plan on by hand ({st} {j})")
    st, j = call("billing.php", token=paid_tok)
    ok(st == 200 and j["plan"]["paid"] and j["plan"]["source"] == "manual" and j["plan"]["allow"]["advice"] == 2, f"billing status shows the manual plan: {j.get('plan')}")

    st, j = call("gate_probe.php", {}, token=paid_tok)
    ok(st == 200 and j.get("how") == "plan", "paid user gets in")
    st, j = call("gate_probe.php", {"feature": "smart", "game": "smart:g1"}, token=paid_tok)
    st2, j2 = call("gate_probe.php", {"feature": "smart", "game": "smart:g1"}, token=paid_tok)
    ok(st == 200 and st2 == 200, "a Smart game's later decisions are not refused")
    st, j = call("billing.php", token=paid_tok)
    ub = j["plan"]["used_by"]
    ok(ub["advice"] == 1 and ub["smart"] == 1 and j["plan"]["used"] == 2, f"one question + one Smart game, each counted in its own allowance: {ub}")
    st, j = call("gate_probe.php", {"feature": "smart", "game": "smart:g3"}, token=paid_tok)
    ok(st == 429 and j.get("code") == "monthly_cap" and j.get("feature") == "smart", f"a second Smart game over the 1-game allowance is refused ({st} {j.get('code')})")
    st, j = call("gate_probe.php", {"feature": "smart_plus", "game": "smart_plus:g2"}, token=paid_tok)
    ok(st == 200, f"Smart+ has its own allowance, so a Smart+ game still fits ({st})")
    st, j = call("gate_probe.php", {"feature": "smart_plus", "game": "smart_plus:g4"}, token=paid_tok)
    ok(st == 429 and j.get("feature") == "smart_plus", f"a second Smart+ game is refused ({st})")
    st, j = call("gate_probe.php", {}, token=paid_tok)
    ok(st == 200, "one more question still fits")
    st, j = call("gate_probe.php", {}, token=paid_tok)
    ok(st == 429 and "Ask Claude" in j.get("error", ""), f"then the monthly allowance stops them, in plain words: {j.get('error')}")
    st, j = call("admin.php", {"action": "set_plan", "user_id": paid_id, "months": -1, "uses": 300}, token=adm_tok)
    st, j = call("gate_probe.php", {}, token=paid_tok)
    st2, j2 = call("billing.php", token=paid_tok)
    ok(st == 200 and j2["plan"]["allow"]["advice"] == 6, f"a custom allowance size from the admin panel (300%) lifts the limit: {j2['plan']['allow']}")
    for _ in range(5): call("gate_probe.php", {"feature": "compare"}, token=adm_tok)
    st, j = call("gate_probe.php", {"feature": "smart_plus", "game": "x"}, token=adm_tok)
    ok(st == 200 and j.get("how") == "admin", "admins are never capped")

    # Fair use: what a subscriber's Claude calls cost may reach 90% of what they pay after IVA and Mercado Pago
    # 49 MXN: 49/1.16 = 42.24, fee (3.49% x 49 + 4) x 1.16 = 6.62, net 35.62, 90% = 32.06 MXN = 1.61 USD at 19.9
    st, j = call("billing.php", token=paid_tok)
    fair = j["plan"]["fair"]
    ok(fair and abs(fair["cap_mxn"] - 32.06 * 3) < 0.05, f"the fair-use ceiling is 90% of the net price, scaled with the custom allowance (300%): {fair}")
    cur.execute("UPDATE claude_usage SET cost_usd = 5 WHERE user_id = %s", (paid_id,))
    st, j = call("gate_probe.php", {"feature": "photo"}, token=paid_tok)
    ok(st == 429 and j.get("code") == "fair_use", f"past the fair-use ceiling, Claude features stop for the month ({st} {j.get('code')})")
    cur.execute("UPDATE claude_usage SET cost_usd = 0 WHERE user_id = %s", (paid_id,))

    # Real cost of each call, from the API's token counts (Sonnet 5: $2 in, $10 out per million; Haiku 5.5: $0.10 / $0.50)
    with open(os.path.join(WORK, "api", "record_probe.php"), "w") as f:
        f.write("""<?php require __DIR__ . '/bootstrap.php'; $in = read_json_body();
claude_record((string) $in['feature'], (string) $in['model'], $in['usage']); json_out(['ok' => true, 'cost' => claude_cost_usd((string) $in['model'], $in['usage'])]);""")
    st, j = call("record_probe.php", {"feature": "advice", "model": "claude-sonnet-5", "usage": {"input_tokens": 1000, "output_tokens": 500}}, token=paid_tok)
    ok(st == 200 and abs(j["cost"] - 0.007) < 1e-9, f"a Sonnet 5 answer of 1,000 in / 500 out costs $0.007: {j}")
    st, j = call("record_probe.php", {"feature": "smart", "model": "claude-haiku-5-5", "usage": {"input_tokens": 2000, "output_tokens": 100, "cache_read_input_tokens": 1000}}, token=paid_tok)
    ok(st == 200 and abs(j["cost"] - 0.00026) < 1e-9, f"a Haiku 5.5 decision of 2,000 in / 100 out / 1,000 cached costs $0.00026: {j}")
    cur.execute("SELECT COUNT(*), SUM(cost_usd) FROM claude_calls WHERE user_id = %s", (paid_id,))
    n, tot = cur.fetchone()
    cur.execute("SELECT cost_usd FROM claude_usage WHERE user_id = %s", (paid_id,))
    ok(n == 2 and abs(float(tot) - 0.00726) < 1e-6 and abs(float(cur.fetchone()[0]) - 0.00726) < 1e-6, f"both calls are logged and added to the player's month ({n}, {tot})")
    st, j = call("admin.php", token=adm_tok)
    c = j.get("costs", {})
    ok(abs(c.get("total_mxn", 0) - round(0.00726 * 19.9, 2)) < 0.01 and [f["name"] for f in c.get("by_feature", [])] == ["advice", "smart"] and c.get("top_users", [{}])[0].get("id") == paid_id,
       f"the admin page shows this month's Claude cost by feature and the top players: {c.get('total_mxn')} {[f['name'] for f in c.get('by_feature', [])]}")
    ok(abs(c.get("net_per_sub_mxn", 0) - 35.62) < 0.01 and abs(c.get("fair_cap_mxn", 0) - 32.06) < 0.01, f"and what one subscription leaves: {c.get('net_per_sub_mxn')} / {c.get('fair_cap_mxn')}")

    # App-wide monthly limit: once reached, Claude pauses for everyone but admins
    st, j = call("admin.php", {"action": "set_claude_limit", "mxn": 0.1}, token=adm_tok)
    ok(st == 200 and j.get("paused"), f"a monthly limit below this month's spend pauses Claude ({j})")
    st, j = call("gate_probe.php", {"feature": "compare"}, token=paid_tok)
    ok(st == 503 and j.get("code") == "app_budget", f"subscribers get a clear pause message ({st} {j.get('code')})")
    st, j = call("gate_probe.php", {}, headers={"X-App-Key": "shared123"})
    ok(st == 503, "the passcode is paused too")
    st, j = call("gate_probe.php", {"feature": "compare"}, token=adm_tok)
    ok(st == 200, "admins still get in, to test")
    st, j = call("admin.php", {"action": "set_claude_limit", "mxn": 0}, token=adm_tok)
    st, j = call("gate_probe.php", {"feature": "compare"}, token=paid_tok)
    ok(st == 200, "removing the limit resumes Claude")
    st, j = call("admin.php", {"action": "set_allowances", "allow": {"compare": 9, "bogus": 5}}, token=adm_tok)
    ok(st == 200 and j["allow"]["compare"] == 9 and "bogus" not in j["allow"], f"the admin can change what the plan includes: {j.get('allow')}")
    cur.execute("DELETE FROM app_settings WHERE k IN ('claude_allow', 'claude_month_limit_mxn')")   # leave the shared test database clean

    # free for one person: unlimited, no end date
    gift_id, gift_tok = mkuser("giftuser")
    st, j = call("admin.php", {"action": "set_free", "user_id": gift_id, "on": True}, token=adm_tok)
    for _ in range(5): call("gate_probe.php", {}, token=gift_tok)
    st, j = call("gate_probe.php", {"feature": "compare"}, token=gift_tok)
    st2, j2 = call("billing.php", token=gift_tok)
    ok(st == 200 and j2["plan"]["free"] == "gift" and j2["plan"]["allow"] is None and j2["plan"]["fair"] is None, f"free plan for one player: in, no limit ({st} {j2['plan']})")
    st, j = call("admin.php", {"action": "set_free", "user_id": gift_id, "on": False}, token=adm_tok)
    st, j = call("gate_probe.php", {}, token=gift_tok)
    ok(st == 402, "removing the free plan takes access away")
    st, j = call("admin.php", {"action": "set_free_all", "on": True}, token=free_tok)
    ok(st == 403, "only admins can flip the everyone switch")
    # free for everyone
    st, j = call("admin.php", {"action": "set_free_all", "on": True}, token=adm_tok)
    st, j = call("gate_probe.php", {"feature": "compare"}, token=gift_tok)
    st2, j2 = call("billing.php", token=gift_tok)
    ok(st == 200 and j2["plan"]["free"] == "everyone", f"free for everyone: any signed-in player gets in with no limit ({st})")
    st, j = call("gate_probe.php", {})
    ok(st == 402, "free for everyone still needs signing in")
    st, j = call("admin.php", {"action": "set_free_all", "on": False}, token=adm_tok)
    st, j = call("gate_probe.php", {}, token=gift_tok)
    ok(st == 402, "switching it off ends free access")

    # Mercado Pago subscription
    st, j = call("billing.php", {"action": "subscribe", "email": "not-an-email"}, token=free_tok)
    ok(st == 400, "subscribe needs a valid email")
    st, j = call("billing.php", {"action": "subscribe", "email": "player@example.com"}, token=free_tok)
    post = [c for c in MP["calls"] if c[0] == "POST"][-1]
    ok(st == 200 and j.get("checkout", "").startswith("https://mp.example/checkout"), f"subscribe returns the checkout link ({st} {j})")
    ok(post[2]["auto_recurring"]["transaction_amount"] == 49 and post[2]["auto_recurring"]["currency_id"] == "MXN" and post[2]["external_reference"] == f"mtgkb-u{free_id}" and post[3] == "Bearer TEST-TOKEN",
       f"subscription asks for MX$49/month for this user: {post[2]}")
    pid = list(MP["pre"])[-1]

    # webhook with a bad signature
    def hook(data_id, sig_ok=True):
        ts = str(int(time.time() * 1000)); rid = "req-123"
        manifest = f"id:{data_id.lower()};request-id:{rid};ts:{ts};"
        v1 = hmac.new(SECRET.encode(), manifest.encode(), hashlib.sha256).hexdigest() if sig_ok else "0" * 64
        return call(f"mp_webhook.php?type=subscription_preapproval&data.id={data_id}", {"type": "subscription_preapproval", "data": {"id": data_id}},
                    headers={"x-signature": f"ts={ts},v1={v1}", "x-request-id": rid})
    MP["pre"][pid]["status"] = "authorized"
    MP["pre"][pid]["next_payment_date"] = time.strftime("%Y-%m-%dT%H:%M:%S.000-06:00", time.gmtime(time.time() + 30 * 86400))
    st, j = hook(pid, sig_ok=False)
    st2, j2 = call("billing.php", token=free_tok)
    ok(st == 401 and not j2["plan"]["paid"], "a webhook with a bad signature changes nothing")
    st, j = hook(pid)
    st2, j2 = call("billing.php", token=free_tok)
    ok(st == 200 and j.get("synced") and j2["plan"]["paid"] and j2["plan"]["source"] == "mercadopago" and j2["plan"]["mp_status"] == "authorized",
       f"a valid webhook activates the plan from Mercado Pago's data: {j2['plan']}")
    # forged: someone else's id that Mercado Pago doesn't know
    st, j = hook("pre999")
    ok(st == 200 and not j.get("synced"), "an unknown subscription id grants nothing")
    # cancel keeps access until the paid date
    st, j = call("billing.php", {"action": "cancel"}, token=free_tok)
    ok(st == 200 and MP["pre"][pid]["status"] == "cancelled" and j["plan"]["paid"] and j["plan"]["mp_status"] == "cancelled",
       "cancel stops renewal at Mercado Pago and keeps access until the paid date")
finally:
    php.terminate()
    shutil.rmtree(WORK, ignore_errors=True)

if bad: print("FAIL " + "; ".join(bad))
