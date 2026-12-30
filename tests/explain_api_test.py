"""Server side of 'Ask Claude why' (Dec 28): api/explain.php needs a signed-in player with the paid plan (or the
passcode), counts all questions about one game as one use, sends the step with its context to Claude and returns
the answer. Needs a local MariaDB with user t/tpass and database mtgtest; skips otherwise."""
import os, sys, json, time, shutil, socket, subprocess, threading, hashlib, http.server, urllib.request, urllib.error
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
WORK = "/tmp/mtg_explain_api"
shutil.rmtree(WORK, ignore_errors=True)
shutil.copytree(os.path.join(ROOT, "api"), os.path.join(WORK, "api"), ignore=shutil.ignore_patterns("config.php"))
def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
SEEN = []
class Fake(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        SEEN.append((self.path, body, self.headers.get("x-api-key")))
        b = json.dumps({"content": [{"type": "text", "text": "Your Bear died because it took 3 damage and has toughness 2."}]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
fp = free_port()
threading.Thread(target=http.server.HTTPServer(("127.0.0.1", fp), Fake).serve_forever, daemon=True).start()
with open(os.path.join(WORK, "api", "config.php"), "w") as f:
    f.write(f"""<?php return [
  'db' => ['host' => 'localhost', 'name' => 'mtgtest', 'user' => 't', 'pass' => 'tpass'],
  'anthropic' => ['api_key' => 'sk-test', 'api_base' => 'http://127.0.0.1:{fp}'],
  'claude_plan' => ['price_mxn' => 49, 'monthly_uses' => 3, 'smart_plus_weight' => 2],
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
        with urllib.request.urlopen(req, timeout=20) as r: return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
try:
    call("health.php")
    cur = db.cursor()
    cur.execute("DELETE FROM app_settings WHERE k IN ('claude_allow', 'claude_month_limit_mxn', 'claude_free_all')")
    def mkuser(name, paid):
        cur.execute("SELECT id FROM users WHERE username=%s", (name,)); r = cur.fetchone()
        if r: cur.execute("DELETE FROM sessions WHERE user_id=%s", (r[0],)); cur.execute("DELETE FROM claude_usage WHERE user_id=%s", (r[0],)); cur.execute("DELETE FROM claude_game_charges WHERE user_id=%s", (r[0],)); cur.execute("DELETE FROM users WHERE id=%s", (r[0],))
        cur.execute("INSERT INTO users (username, display_name, pass_hash, created_at) VALUES (%s,%s,'x',NOW())", (name, name))
        uid = cur.lastrowid; tok = hashlib.sha256(name.encode()).hexdigest()
        cur.execute("INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (%s,%s,NOW(),DATE_ADD(NOW(), INTERVAL 30 DAY))", (tok, uid))
        if paid: cur.execute("UPDATE users SET plan_until = DATE_ADD(NOW(), INTERVAL 30 DAY), plan_source = 'manual' WHERE id=%s", (uid,))
        return uid, tok
    q = {"game": "g123", "step": "Your Grey Bear dies", "before": ["You attack with Grey Bear", "  Big Ogre blocks Grey Bear"], "after": [], "board": "Player: life 40", "cards": [{"name": "Grey Bear", "text": "Creature — Bear 2/2"}]}
    st, j = call("explain.php", q)
    ok(st == 401, f"signed out: refused ({st})")
    _, free_tok = mkuser("explainfree", False)
    st, j = call("explain.php", q, token=free_tok)
    ok(st == 402, f"without the plan: refused with 402 ({st})")
    uid, tok = mkuser("explainpaid", True)
    st, j = call("explain.php", q, token=tok)
    ok(st == 200 and j.get("answer", "").startswith("Your Bear died"), f"with the plan: Claude's answer comes back ({st} {j})")
    path, body, key = SEEN[-1]
    text = body["messages"][0]["content"][0]["text"]
    ok(path == "/v1/messages" and key == "sk-test" and "THE STEP TO EXPLAIN:\nYour Grey Bear dies" in text and "Big Ogre blocks" in text and "Creature — Bear" in text, "the step, its context and the card text are sent")
    st2, _ = call("explain.php", dict(q, step="Big Ogre blocks Grey Bear"), token=tok)
    cur.execute("SELECT COALESCE(SUM(uses),0) FROM claude_usage WHERE user_id=%s", (uid,))
    ok(st2 == 200 and int(cur.fetchone()[0]) == 1, "two questions about the same game count as one use")
    st3, j3 = call("explain.php", dict(q, game="g999"), token=tok)
    cur.execute("SELECT COALESCE(SUM(uses),0) FROM claude_usage WHERE user_id=%s", (uid,))
    ok(st3 == 200 and int(cur.fetchone()[0]) == 2, f"another game counts as a second use ({st3} {j3})")
    st, j = call("explain.php", dict(q, step=""), token=tok)
    ok(st == 400, f"an empty step is refused ({st})")
finally:
    php.terminate()
print(f"{len(bad)} failed")
