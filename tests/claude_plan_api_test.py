"""Claude plan, server side (Dec 29): the Smart+ opponent asks the stronger model (Sonnet) only for attacks, blocks
and main-phase turns with two or more real choices, and the small one (Haiku) for routine plays; when the month's
Smart+ games are used up, the game carries on as a Smart game; every call is logged with its real cost; photo lookup
is part of the plan. Runs against a stand-in for the Anthropic API.
Needs a local MariaDB with user t/tpass and database mtgtest; skips otherwise."""
import os, sys, json, time, shutil, socket, subprocess, threading, hashlib, http.server, urllib.request, urllib.error, base64
bad = []
def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond: bad.append(msg)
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
WORK = "/tmp/mtg_claude_plan_api"
shutil.rmtree(WORK, ignore_errors=True)
shutil.copytree(os.path.join(ROOT, "api"), os.path.join(WORK, "api"), ignore=shutil.ignore_patterns("config.php"))
def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
SEEN = []
class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        SEEN.append(body)
        is_photo = any(c.get("type") == "image" for c in body["messages"][0]["content"])
        text = json.dumps({"cards": []}) if is_photo else json.dumps({"choice": "o0", "ids": [], "pairs": [], "why": "Best play."})
        b = json.dumps({"model": body["model"], "content": [{"type": "text", "text": text}],
                        "usage": {"input_tokens": 2000, "output_tokens": 100}}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
fp = free_port()
threading.Thread(target=http.server.HTTPServer(("127.0.0.1", fp), Fake).serve_forever, daemon=True).start()
with open(os.path.join(WORK, "api", "config.php"), "w") as f:
    f.write(f"""<?php return [
  'db' => ['host' => 'localhost', 'name' => 'mtgtest', 'user' => 't', 'pass' => 'tpass'],
  'anthropic' => ['api_key' => 'sk-test', 'api_base' => 'http://127.0.0.1:{fp}', 'model' => 'claude-sonnet-5'],
  'claude_plan' => ['price_mxn' => 99, 'allow' => ['smart' => 2, 'smart_plus' => 1, 'advice' => 2, 'compare' => 1, 'explain' => 1, 'photo' => 1]],
];""")
pp = free_port()
php = subprocess.Popen(["php", "-S", f"127.0.0.1:{pp}", "-t", WORK], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
BASE = f"http://127.0.0.1:{pp}/api"
def call(path, body=None, token=None):
    h = {"Content-Type": "application/json"}
    if token: h["X-Auth-Token"] = token
    req = urllib.request.Request(BASE + "/" + path, data=json.dumps(body).encode() if body is not None else None, headers=h, method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
STATE = {"turn": 3, "you": {"life": 40, "hand": [], "battlefield": []}, "opponent": {"life": 40, "battlefield": []}}
def decide(tok, game, kind, n_options, level="smart_plus", first=None):
    opts = [{"id": f"o{i}", "action": "cast", "card": {"name": f"Card {i}"}} for i in range(n_options)] + ([{"id": "pass", "action": "stop"}] if kind == "main" else [])
    if kind == "block": opts = {"attackers": [{"id": "x0"}], "possibleBlockers": [{"id": "b0"}]}
    SEEN.clear()
    body = {"level": level, "kind": kind, "game": game, "state": STATE, "options": opts}
    if first is not None: body["first"] = first
    st, j = call("ai_opponent.php", body, token=tok)
    return st, j, (SEEN[0]["model"] if SEEN else None)
try:
    call("health.php")
    cur = db.cursor()
    for t in ["claude_usage", "claude_feature_usage", "claude_calls", "claude_game_charges", "sessions", "app_settings"]:
        cur.execute(f"DELETE FROM {t}")
    def mkuser(name, paid):
        cur.execute("DELETE FROM users WHERE username=%s", (name,))
        cur.execute("INSERT INTO users (username, display_name, pass_hash, created_at, plan_until) VALUES (%s,%s,'x',NOW(),%s)",
                    (name, name, "2099-01-01 00:00:00" if paid else None))
        uid = cur.lastrowid; tok = hashlib.sha256(name.encode()).hexdigest()
        cur.execute("INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (%s,%s,NOW(),DATE_ADD(NOW(), INTERVAL 30 DAY))", (tok, uid))
        return uid, tok
    free_id, free_tok = mkuser("cp_free", False)
    paid_id, paid_tok = mkuser("cp_paid", True)

    # Smart+: the stronger model for the moves that shape the game, the small one for routine plays
    st, j, m = decide(paid_tok, "g1", "attack", 2)
    ok(st == 200 and m == "claude-sonnet-5-6" and j.get("downgraded") is False, f"Smart+ attack with two possible attackers: Sonnet ({st} {m})")
    st, j, m = decide(paid_tok, "g1", "block", 1)
    ok(m == "claude-sonnet-5-6", f"Smart+ blocks: Sonnet ({m})")
    st, j, m = decide(paid_tok, "g1", "main", 2, first=True)
    ok(m == "claude-sonnet-5-6", f"Smart+ first choice of a main phase with two spells to choose from: Sonnet ({m})")
    st, j, m = decide(paid_tok, "g1", "main", 2, first=False)
    ok(m == "claude-haiku-5-5", f"Smart+ later choices in the same phase: Haiku ({m})")
    st, j, m = decide(paid_tok, "g1", "main", 1, first=True)
    ok(st == 200 and m == "claude-haiku-5-5", f"Smart+ main phase with one spell or pass: Haiku ({m})")
    st, j, m = decide(paid_tok, "g1", "attack", 1)
    ok(m == "claude-haiku-5-5", f"Smart+ attack with a single possible attacker: Haiku ({m})")
    st, j, m = decide(paid_tok, "s1", "main", 3, level="smart", first=True)
    ok(m == "claude-haiku-5-5", f"Smart always uses Haiku ({m})")

    # Every call is logged with its real cost: 3 Sonnet calls (2,000 in, 100 out = $0.005 each) + Haiku calls ($0.00025 each)
    cur.execute("SELECT feature, model, COUNT(*), SUM(cost_usd) FROM claude_calls WHERE user_id=%s GROUP BY feature, model ORDER BY feature, model", (paid_id,))
    rows = [(f, mo, n, round(float(c), 6)) for f, mo, n, c in cur.fetchall()]
    ok(rows == [("smart", "claude-haiku-5-5", 1, 0.00025), ("smart_plus", "claude-haiku-5-5", 3, 0.00075), ("smart_plus", "claude-sonnet-5-6", 3, 0.015)],
       f"each decision is logged with its model and real cost: {rows}")

    # The month's single Smart+ game is used: a new game carries on as Smart (counted as a Smart game)
    st, j, m = decide(paid_tok, "g2", "attack", 2)
    ok(st == 200 and j.get("downgraded") is True and m == "claude-haiku-5-5", f"Smart+ games used up: the next game plays as Smart ({st} {j.get('downgraded')} {m})")
    st, j = call("billing.php", token=paid_tok)
    ub = j["plan"]["used_by"]
    ok(ub["smart_plus"] == 1 and ub["smart"] == 2, f"it counts as a Smart game: {ub}")
    st, j, m = decide(paid_tok, "g3", "attack", 2)
    ok(st == 429 and j.get("feature") == "smart", f"with the Smart games used up too, the classic AI takes over ({st} {j.get('code')})")
    ok(m is None, "and Claude isn't called")

    # Photo lookup is part of the plan: free players are refused before any call to Claude
    png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")
    def photo(tok):
        bnd = "XbOuNdArY"
        data = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"c.png\"\r\nContent-Type: image/png\r\n\r\n").encode() + png + f"\r\n--{bnd}--\r\n".encode()
        req = urllib.request.Request(BASE + "/identify.php", data=data, headers={"Content-Type": f"multipart/form-data; boundary={bnd}", "X-Auth-Token": tok}, method="POST")
        SEEN.clear()
        try:
            with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")
    st, j = photo(free_tok)
    ok(st == 402 and j.get("code") == "plan_required" and not SEEN, f"free players: photo lookup needs the plan, and Claude isn't called ({st})")
    st, j = photo(paid_tok)
    ok(st == 200 and len(SEEN) == 1, f"subscribers: photo lookup works ({st} {j.get('error')})")
    cur.execute("SELECT COUNT(*) FROM claude_calls WHERE user_id=%s AND feature='photo'", (paid_id,))
    ok(cur.fetchone()[0] == 1, "and its cost is logged")
    st, j = photo(paid_tok)
    ok(st == 429 and j.get("feature") == "photo", f"the month's photo lookups run out like the other features ({st})")
finally:
    php.terminate()
print(f"{len(bad)} failed")
if bad: print("FAIL", len(bad))
