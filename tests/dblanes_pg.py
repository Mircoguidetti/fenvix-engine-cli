"""Test support for database lanes (runner/dblanes.py): a scratch PostgreSQL 16 cluster shaped like a CI `services:`
container, as the probes of the review build it (new-brain dbl/probes/lib.sh).

* run as the OS user `postgres` (initdb refuses root), superuser `postgres` with a password, host auth md5 (a SCRAM
  verifier logs in with SCRAM), local auth trust;
* the server listens on this machine's non-loopback address only, and a TCP forwarder on 127.0.0.1 stands in for
  Docker's port publishing (docker-proxy): a job connects to 127.0.0.1:<published port> and the server sees the
  forwarder's non-loopback address in `h=`, as a service container sees the Docker bridge gateway;
* the server log goes to a file (stderr, `logging_collector` off, the image's default); a `docker` command stand-in
  (`docker ps --filter publish=<port> --filter ancestor=<image> -q`, `docker logs --since <t> <id>`) answers from it.
  R8's Docker discovery itself is DECLARED in the review and not measured here (O2): the stand-in only lets the
  rest of the feature run end to end in a container without Docker.

Missing PostgreSQL 16 binaries, no `runuser`, or no non-loopback IPv4 address: the tests are skipped with the reason.
"""
from __future__ import annotations

import os
import shutil
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path

import pytest

BIN = Path(os.environ.get("FENVIX_PG_BIN", "/usr/lib/postgresql/16/bin"))
ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "dblanes"
SUPER_PW = "postgres"
IMAGE = "postgres:16"


def skip_reason() -> str | None:
    for b in ("initdb", "pg_ctl", "postgres"):
        if not (BIN / b).exists():
            return f"PostgreSQL 16 binaries not found in {BIN} ({b} missing)"
    for b in ("psql", "pg_dump", "pg_dumpall", "pg_restore"):
        if not shutil.which(b):
            return f"{b} not on PATH"
    if os.geteuid() == 0 and not shutil.which("runuser"):
        return "running as root without runuser (initdb refuses root)"
    if os.geteuid() == 0:
        try:
            import pwd
            pwd.getpwnam("postgres")
        except KeyError:
            return "no OS user postgres to run the server as"
    if not host_ip():
        return "no non-loopback IPv4 address (the server must see a non-loopback client address, as in CI)"
    return None


def host_ip() -> str | None:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.123", 9))  # no packet is sent: only the route's source address
        ip = s.getsockname()[0]
    except OSError:
        return None
    finally:
        s.close()
    return None if ip.startswith("127.") else ip


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Forwarder:
    """127.0.0.1:<port> -> <ip>:<server port>, one thread pair per connection (docker-proxy's role)."""

    def __init__(self, target: tuple[str, int]):
        self.target = target
        self.sock = socket.socket()
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.sock.listen(256)
        self.stop = False
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while not self.stop:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            try:
                u = socket.create_connection(self.target)
            except OSError:
                c.close()
                continue
            for a, b in ((c, u), (u, c)):
                threading.Thread(target=self._pipe, args=(a, b), daemon=True).start()

    @staticmethod
    def _pipe(a, b):
        try:
            while True:
                d = a.recv(65536)
                if not d:
                    break
                b.sendall(d)
        except OSError:
            pass
        finally:
            for s in (a, b):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def close(self):
        self.stop = True
        self.sock.close()


DOCKER_SHIM = r'''#!/usr/bin/env python3
# Test stand-in for the Docker CLI (tests/dblanes_pg.py): one "container", the scratch cluster.
import json, os, re, sys, datetime
cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "docker-shim.json")))
a = sys.argv[1:]
if a[:1] == ["ps"]:
    f = [a[i + 1] for i, x in enumerate(a) if x == "--filter" and i + 1 < len(a)]
    pub = [x.split("=", 1)[1] for x in f if x.startswith("publish=")]
    anc = [x.split("=", 1)[1] for x in f if x.startswith("ancestor=")]
    ok = all(p == str(cfg["port"]) for p in pub) and all(i == cfg["image"] for i in anc)
    for x in f:
        if x.startswith("network="):
            ok = ok and x.split("=", 1)[1] == cfg.get("network")
    if ok:
        print(cfg["id"])
    sys.exit(0)
if a[:1] == ["logs"]:
    n = cfg.get("fail_logs_after")  # tests: `docker logs` fails from its (n+1)-th call (code review 1, B2)
    if n is not None:
        cf = cfg["log"] + ".logs-calls"
        c = int(open(cf).read()) if os.path.exists(cf) else 0
        open(cf, "w").write(str(c + 1))
        if c >= n:
            sys.stderr.write("Error response from daemon: simulated failure\n"); sys.exit(1)
    since = None
    if "--since" in a:
        since = float(a[a.index("--since") + 1])
    if a[-1] != cfg["id"]:
        sys.stderr.write("Error: No such container: %s\n" % a[-1]); sys.exit(1)
    keep = since is None
    for line in open(cfg["log"], errors="replace"):
        m = re.match(r"(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+) (\w+) ", line)
        if m:
            t = datetime.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=datetime.timezone.utc).timestamp()
            keep = since is None or t >= since
        if keep:
            sys.stderr.write(line)
    sys.exit(0)
sys.stderr.write("docker stand-in: unsupported %r\n" % a); sys.exit(1)
'''


class Cluster:
    def __init__(self, base: Path, opts: str = ""):
        self.base = base
        self.data = base / "data"
        self.log = base / "server.log"
        self.ip = host_ip()
        self.port = free_port()
        self.opts = opts
        self.fwd: Forwarder | None = None
        self.shim = base / "shim"

    # -- OS user postgres
    def _as_pg(self, *cmd, **kw):
        if os.geteuid() == 0:
            cmd = ("runuser", "-u", "postgres", "--", *cmd)
        return subprocess.run(cmd, **kw)

    def start(self):
        self.base.mkdir(parents=True, exist_ok=True)
        if os.geteuid() == 0:
            shutil.chown(self.base, "postgres")
        pw = self.base / "pw"
        pw.write_text(SUPER_PW + "\n")
        if os.geteuid() == 0:
            shutil.chown(pw, "postgres")
        if not self.data.exists():
            r = self._as_pg(str(BIN / "initdb"), "-D", str(self.data), "-U", "postgres", f"--pwfile={pw}",
                            "--auth-host=md5", "--auth-local=trust", capture_output=True, text=True)
            assert r.returncode == 0, r.stdout + r.stderr
            # the postgres image's rule: every host by password (here md5, as the probes' clusters)
            with open(self.data / "pg_hba.conf", "a") as fh:
                fh.write("host all all 0.0.0.0/0 md5\n")
        self.log.touch()
        if os.geteuid() == 0:
            shutil.chown(self.log, "postgres")
        self.pg_ctl("start")
        if self.fwd is None:
            self.fwd = Forwarder((self.ip, self.port))
        self.write_shim()
        return self

    def pg_ctl(self, action: str, extra: str = ""):
        o = f"-p {self.port} -k {self.base} -c listen_addresses={self.ip} {self.opts} {extra}"
        r = self._as_pg(str(BIN / "pg_ctl"), "-D", str(self.data), "-o", o, "-l", str(self.log), "-w",
                        *(["-m", "fast"] if action in ("stop", "restart") else []), action,
                        capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr

    def stop(self):
        try:
            self.pg_ctl("stop")
        finally:
            if self.fwd:
                self.fwd.close()

    def write_shim(self, image: str = IMAGE, network: str | None = None):
        import json
        self.shim.mkdir(exist_ok=True)
        (self.shim / "docker").write_text(DOCKER_SHIM)
        (self.shim / "docker").chmod(0o755)
        (self.shim / "docker-shim.json").write_text(json.dumps(
            {"port": self.published, "image": image, "id": "fenvixpg0", "log": str(self.log), "network": network}))

    @property
    def published(self) -> int:
        return self.fwd.port

    # -- clients
    def url(self, db: str, user: str = "postgres", pw: str = SUPER_PW, scheme: str = "postgres") -> str:
        return f"{scheme}://{user}:{pw}@127.0.0.1:{self.published}/{db}"

    def psql(self, db: str, sql: str, user: str = "postgres", pw: str = SUPER_PW, check: bool = True,
             extra_env: dict | None = None) -> str:
        env = {k: v for k, v in os.environ.items() if not k.startswith("PG")}
        env.update({"PGPASSWORD": pw, **(extra_env or {})})
        r = subprocess.run(["psql", "-X", "-At", "-v", "ON_ERROR_STOP=1", "-h", "127.0.0.1", "-p", str(self.published),
                            "-U", user, "-d", db, "-c", sql], capture_output=True, text=True, env=env)
        if check:
            assert r.returncode == 0, f"psql {db} as {user}: {sql}\n{r.stdout}{r.stderr}"
        return r.stdout.strip() if check else (r.stdout + r.stderr)

    def psql_lines(self, db: str, statements: list[str], user="postgres", pw=SUPER_PW):
        for s in statements:
            self.psql(db, s, user=user, pw=pw)

    def log_text(self) -> str:
        return self.log.read_text(errors="replace")


def seed_job_db(c: Cluster, db: str, grant_option: bool = True):
    """lib.sh seed_job_db: app (SCRAM) owns the app objects, legacy (md5), citext + pgcrypto, database and
    role-in-database settings, REVOKE CONNECT FROM PUBLIC + grants (one WITH GRANT OPTION), a comment, a seed with
    now() and gen_random_uuid()."""
    c.psql("postgres", "DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='app') THEN "
                       "SET LOCAL password_encryption = 'scram-sha-256'; CREATE ROLE app LOGIN PASSWORD 'app_pw'; END IF; "
                       "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='legacy') THEN SET LOCAL password_encryption = 'md5'; "
                       "CREATE ROLE legacy LOGIN PASSWORD 'legacy_pw'; END IF; END $$")
    if db != "postgres":
        c.psql("postgres", f"CREATE DATABASE {db} OWNER app")
    for s in (f"ALTER DATABASE {db} SET timezone = 'America/New_York'",
              f"ALTER DATABASE {db} SET work_mem = '7MB'",
              f"ALTER ROLE app IN DATABASE {db} SET statement_timeout = '12s'",
              f"ALTER ROLE app IN DATABASE {db} SET search_path = app_schema, public",
              f"REVOKE CONNECT ON DATABASE {db} FROM PUBLIC",
              f"GRANT CONNECT ON DATABASE {db} TO app, legacy",
              f"GRANT CREATE ON DATABASE {db} TO app" + (" WITH GRANT OPTION" if grant_option else ""),
              f"COMMENT ON DATABASE {db} IS 'job database'"):
        c.psql("postgres", s)
    for s in ("CREATE EXTENSION IF NOT EXISTS citext", "CREATE EXTENSION IF NOT EXISTS pgcrypto",
              "CREATE SCHEMA app_schema AUTHORIZATION app", "GRANT USAGE ON SCHEMA app_schema TO legacy"):
        c.psql(db, s)
    for s in ("CREATE TABLE app_schema.users (id uuid PRIMARY KEY DEFAULT gen_random_uuid(), email citext UNIQUE, "
              "created_at timestamptz DEFAULT now())",
              "INSERT INTO app_schema.users (email) SELECT 'u'||g||'@x.io' FROM generate_series(1,1000) g",
              "CREATE SEQUENCE app_schema.counter START 41", "SELECT nextval('app_schema.counter')",
              "GRANT SELECT ON app_schema.users TO legacy",
              "GRANT SELECT ON app_schema.counter TO legacy", "ANALYZE app_schema.users"):
        c.psql(db, s, user="app", pw="app_pw")


APPVIEW = ("SELECT current_user, current_setting('TimeZone'), current_setting('work_mem'), current_setting('statement_timeout'), "
           "current_setting('search_path'), (SELECT string_agg(extname||' '||extversion,',' ORDER BY extname) FROM pg_extension), "
           "(SELECT md5(string_agg(id::text||email||created_at::text, ',' ORDER BY id)) FROM app_schema.users), "
           "(SELECT last_value FROM app_schema.counter), (SELECT string_agg(c.relname||':'||pg_get_userbyid(c.relowner)||':'||"
           "coalesce(c.relacl::text,''),',' ORDER BY c.relname) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
           "WHERE n.nspname='app_schema')")


def appview(c: Cluster, db: str, who: str) -> str:
    pw = {"app": "app_pw", "legacy": "legacy_pw"}[who]
    return c.psql(db, APPVIEW, user=who, pw=pw)


def workflow(tmp: Path, name: str, port: int, job: str = "test") -> dict:
    """A checkout with .github/workflows/<name> (fixture template, @PORT@ replaced) and the step environment of the
    test step (GITHUB_WORKSPACE, GITHUB_WORKFLOW_REF, GITHUB_JOB, GITHUB_REPOSITORY)."""
    ws = tmp / "checkout"
    (ws / ".github" / "workflows").mkdir(parents=True, exist_ok=True)
    text = (FIX / "workflows" / name).read_text().replace("@PORT@", str(port))
    (ws / ".github" / "workflows" / "ci.yml").write_text(text)
    return {"GITHUB_WORKSPACE": str(ws), "GITHUB_REPOSITORY": "acme/app",
            "GITHUB_WORKFLOW_REF": "acme/app/.github/workflows/ci.yml@refs/heads/main", "GITHUB_JOB": job}


@pytest.fixture(scope="session")
def pg(tmp_path_factory):
    why = skip_reason()
    if why:
        pytest.skip(f"database lanes: {why}")
    c = new_cluster()
    yield c
    c.stop()
    shutil.rmtree(c.base, ignore_errors=True)


def new_cluster(opts: str = "") -> Cluster:
    """A cluster in its own directory under /var/tmp (pytest's tmp is 0700 root: the server user cannot enter it)."""
    import tempfile
    d = Path(tempfile.mkdtemp(prefix="fenvix-dblanes-", dir="/var/tmp"))
    d.chmod(0o755)
    return Cluster(d / "c", opts).start()


def kill_quietly(p: subprocess.Popen):
    try:
        p.send_signal(signal.SIGKILL)
    except OSError:
        pass
    p.wait()


def wait_for(pred, timeout=10.0):
    t = time.monotonic()
    while time.monotonic() - t < timeout:
        if pred():
            return True
        time.sleep(0.05)
    return False
