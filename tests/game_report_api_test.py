"""Server side of "Send this game to Claude" (Dec 28): api/engine_reports.php files the whole game as one GitHub
issue (labels engine-gap + game-review), keeps the newest log lines that fit, makes @mentions inert, limits
6 games per player per day. Needs a local MariaDB with user t/tpass and database mtgtest; skips otherwise."""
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
WORK = "/tmp/mtg_game_report_api"
shutil.rmtree(WORK, ignore_errors=True)
shutil.copytree(os.path.join(ROOT, "api"), os.path.join(WORK, "api"), ignore=shutil.ignore_patterns("config.php"))
def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p
GH = {"issues": []}
class GHHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        GH["issues"].append((self.path, body, self.headers.get("Authorization")))
        n = len(GH["issues"])
        if body.get("title") == "Game review: refused":   # GitHub saying no (a missing label, an expired token...)
            b = json.dumps({"message": "Validation Failed"}).encode()
            self.send_response(422); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b); return
        b = json.dumps({"number": 100 + n, "html_url": f"https://github.example/issues/{100 + n}"}).encode()
        self.send_response(201); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
gh_port = free_port()
threading.Thread(target=http.server.HTTPServer(("127.0.0.1", gh_port), GHHandler).serve_forever, daemon=True).start()
with open(os.path.join(WORK, "api", "config.php"), "w") as f:
    f.write(f"""<?php return [
  'db' => ['host' => 'localhost', 'name' => 'mtgtest', 'user' => 't', 'pass' => 'tpass'],
  'github' => ['token' => 'gh-test', 'repo' => 'owner/repo', 'api_base' => 'http://127.0.0.1:{gh_port}'],
];""")
php_port = free_port()
php = subprocess.Popen(["php", "-S", f"127.0.0.1:{php_port}", "-t", WORK], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
BASE = f"http://127.0.0.1:{php_port}/api"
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
    st, j = call("engine_reports.php", {"game": {}})
    ok(st == 401, f"signed-out players can't send games ({st})")
    cur = db.cursor()
    cur.execute("DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE username='gamer')"); cur.execute("DELETE FROM users WHERE username='gamer'")
    cur.execute("DELETE FROM rate_limits") if cur.execute("SHOW TABLES LIKE 'rate_limits'") else None
    cur.execute("INSERT INTO users (username, display_name, pass_hash, created_at) VALUES ('gamer','Gamer','x',NOW())")
    uid = cur.lastrowid; tok = hashlib.sha256(b"gamer").hexdigest()
    cur.execute("INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (%s,%s,NOW(),DATE_ADD(NOW(), INTERVAL 30 DAY))", (tok, uid))
    log = [f"line {i} " + "x" * 60 for i in range(1500)] + ["AI's Doom Blade destroys your Lathliss"]
    game = {"title": "Lathliss vs Gisa, turn 9", "note": "Why did @someone's Lathliss die? ```", "summary": "Smart AI, turn 9", "board": "You: life 30\n  Battlefield: Mountain ×7", "log": log}
    st, j = call("engine_reports.php", {"game": game}, token=tok)
    ok(st == 200 and j.get("issue_number") == 101 and j.get("issue_url"), f"the game is filed as an issue: {st} {j}")
    path, body, auth = GH["issues"][-1]
    ok(path == "/repos/owner/repo/issues" and auth == "Bearer gh-test", f"sent to the configured repository with the token: {path}")
    ok(body["title"] == "Game review: Lathliss vs Gisa, turn 9" and body["labels"] == ["engine-gap", "game-review"], f"title and labels: {body['title']} {body['labels']}")
    text = body["body"]
    ok("@\u200bsomeone" in text and "Why did @someone" not in text and text.count("```") == 4, "mentions and code fences from the note are made harmless")
    ok("Battlefield: Mountain ×7" in text and "Smart AI, turn 9" in text, "board and summary are included")
    ok("AI's Doom Blade destroys your Lathliss" in text and "earlier lines left out" in text and len(text) < 65000, f"the newest log lines are kept within GitHub's size limit ({len(text)} characters)")
    cur.execute("SELECT COUNT(*) FROM engine_reports WHERE user_id=%s AND context='game review'", (uid,))
    ok(cur.fetchone()[0] == 1, "the report is also stored in the database")
    st, j = call("engine_reports.php", {"game": {"title": "refused", "log": ["a"]}}, token=tok)
    ok(st == 502 and "try again" in j.get("error", ""), f"when GitHub refuses the game, the player is told to try again, not that it was sent ({st} {j.get('error')})")
    codes = [call("engine_reports.php", {"game": {"title": "t", "log": ["a"]}}, token=tok)[0] for _ in range(5)]
    ok(codes[:4] == [200] * 4 and codes[4] == 429, f"6 games a day per player: {codes}")
finally:
    php.terminate()
print(f"{len(bad)} failed")
