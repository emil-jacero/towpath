#!/usr/bin/env python3
"""Tries the command that makes a cluster and puts Towpath into it, without a cluster.   python3 tests/cluster.py

The programs that it starts are stand-ins which write down how they were called. That the cluster itself works is shown by
`towpath cluster up --here` and `check --here`, on a computer with Docker.
"""
import contextlib
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
TOKEN = "sk-ant-oat01-this-is-no-real-token"
work = tempfile.TemporaryDirectory()
os.environ["TOWPATH_CLUSTER_CONFIG"], os.environ["TOWPATH_CLUSTER_STATE"] = f"{work.name}/config", f"{work.name}/state"
sys.path.insert(0, str(REPO / "cluster"))
import cluster  # noqa: E402
import hetzner  # noqa: E402

SECRETS = cluster.CONFIG / "cluster-secrets.toml"


class Case(unittest.TestCase):
    def setUp(self):
        subprocess.run(["rm", "-rf", cluster.CONFIG, cluster.STATE.parent], check=True)
        cluster.CONFIG.mkdir(parents=True)
        cluster.STATE.mkdir(parents=True)
        self.calls = []
        self.kept, self.env = dict(vars(cluster)), dict(cluster.ENV)

    def tearDown(self):
        for name, value in self.kept.items():
            setattr(cluster, name, value)
        cluster.ENV.update(self.env)

    def fake(self, answer=lambda argv: ""):
        def run(*argv, stdin=None, **_):
            argv = [str(a) for a in argv]
            self.calls.append((argv, stdin))
            said = answer(argv)
            if isinstance(said, Exception):
                raise said
            return said
        cluster.run = run
        cluster.need = lambda *_: None

    def main(self, *argv, typed=""):
        out, err, stdin = io.StringIO(), io.StringIO(), sys.stdin
        sys.stdin = io.StringIO(typed)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = cluster.main(list(argv))
        finally:
            sys.stdin = stdin
        self.assertNotIn(TOKEN, out.getvalue() + err.getvalue())
        return code, out.getvalue() + err.getvalue()

    def secrets(self, text, mode=0o600):
        SECRETS.write_text(text)
        SECRETS.chmod(mode)


class Words(Case):
    def test_only_what_it_knows(self):
        for argv in ([], ["deploy", "--here", "--yes"], ["check", "--yes"], ["up", "--there"], ["install", "--here"]):
            code, said = self.main(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("towpath cluster up ", said)


class Tokens(Case):
    def refused(self, words):
        self.fake(lambda argv: cluster.Failed("not there") if argv[0] == "git" or "get" in argv else "")
        code, said = self.main("deploy", "--here")
        self.assertEqual(code, 2)
        self.assertIn(words, said)
        self.assertFalse([c for c in self.calls if c[0][0] != "git" and "get" not in c[0]], "something was done")

    def test_not_needed_when_one_is_there(self):
        self.fake()
        done = []
        cluster.UP, cluster.DEPLOY = [Parts.Part("a", True, done)], [cluster.Tokens(), Parts.Part("b", False, done)]
        self.assertEqual((self.main("deploy", "--here")[0], done), (0, ["b"]))
        self.assertFalse([c for c in self.calls if "apply" in c[0]], "the token that was entered on the page was replaced")

    def test_missing(self):
        self.refused("is not there")

    def test_others_may_read(self):
        for mode in (0o640, 0o604):
            self.secrets(f'claude = "{TOKEN}"\n', mode)
            self.refused("chmod 600")

    def test_not_toml(self):
        self.secrets(f"claude = {TOKEN}\n")
        self.refused("cannot be read as TOML")

    def test_empty(self):
        for text in ("", 'claude = " "\n', "claude = 3\n"):
            self.secrets(text)
            self.refused("has no line")

    def test_in_git(self):
        self.secrets(f'claude = "{TOKEN}"\n')
        subprocess.run(["git", "init", "-q", cluster.CONFIG], check=True)
        self.addCleanup(setattr, cluster.Tokens, "ok", cluster.Tokens.ok)
        cluster.Tokens.ok = lambda _: False
        cluster.need = lambda *_: None
        code, said = self.main("deploy", "--here")
        self.assertEqual(code, 2)
        self.assertIn("git folder", said)

    def test_never_in_an_argument(self):
        self.secrets(f'claude = "{TOKEN}"\n')
        self.fake(lambda argv: cluster.Failed("") if argv[0] == "git" or "get" in argv else "")
        part = cluster.Tokens()
        self.assertFalse(part.ok())
        part.do()
        self.assertFalse([a for a, _ in self.calls if TOKEN in " ".join(a)])
        self.assertIn(TOKEN, self.calls[-1][1])

    def test_the_one_of_github_goes_to_the_manager(self):
        self.secrets(f'claude = "c"\ngithub = "{TOKEN}"\n')
        says = {"name": "ann"}
        self.fake(lambda argv: cluster.Failed("") if argv[0] == "git" else json.dumps(says) if "exec" in argv else "")
        cluster.Tokens().do()
        self.assertFalse([a for a, _ in self.calls if TOKEN in " ".join(a)])
        self.assertEqual([json.loads(given) for a, given in self.calls if "exec" in a], [{"token": TOKEN}])
        self.calls.clear()
        says = {"error": "GitHub does not take it"}
        with self.assertRaisesRegex(cluster.Refused, "GitHub does not take it"):
            cluster.Tokens().do()
        self.assertFalse([a for a, _ in self.calls if "apply" in a], "the next run would leave it out")


class Parts(Case):
    class Part:
        def __init__(self, name, fine, done, mends=True):
            self.name, self.fine, self.done, self.mends = name, fine, done, mends

        def ok(self):
            return self.fine

        def do(self):
            self.done.append(self.name)
            self.fine = self.mends

    def test_only_what_is_wrong(self):
        self.fake()
        done = []
        cluster.UP = [self.Part("a", True, done), self.Part("b", False, done), self.Part("c", True, done)]
        self.assertEqual(self.main("up", "--here")[0], 0)
        self.assertEqual(self.main("up", "--here")[0], 0)
        self.assertEqual(done, ["b"])

    def test_stops_when_it_did_not_help(self):
        self.fake()
        done = []
        cluster.UP = [self.Part("a", False, done, mends=False), self.Part("b", False, done)]
        code, said = self.main("up", "--here")
        self.assertEqual((code, done), (1, ["a"]))
        self.assertIn("still differs", said)

    def test_deploy_needs_the_cluster(self):
        self.secrets(f'claude = "{TOKEN}"\n')
        self.fake(lambda argv: cluster.Failed("") if argv[0] == "git" else "")
        done = []
        cluster.UP, cluster.DEPLOY = [self.Part("Substrate", False, done)], [self.Part("Towpath", False, done)]
        code, said = self.main("deploy", "--here")
        self.assertEqual((code, done), (2, []))
        self.assertIn("Substrate", said)

    def test_check_without_a_cluster(self):
        self.fake()
        code, said = self.main("check", "--here")
        self.assertEqual(code, 2)
        self.assertIn("First: towpath cluster up --here", said)

    def test_check_changes_nothing(self):
        self.fake()
        (cluster.STATE / "bin").mkdir(parents=True)
        (cluster.STATE / "bin/kubectl-ate").touch()
        done = []
        cluster.UP, cluster.DEPLOY = [self.Part("a", True, done)], [self.Part("b", False, done)]
        code, said = self.main("check", "--here")
        self.assertEqual((code, done), (1, []))
        self.assertIn("NO  b", said)
        self.assertIn("the walls around the sandboxes were not tried", said)

    def test_two_at_once(self):
        self.fake()
        import fcntl
        with open(cluster.STATE.parent / "here.lock", "w") as other:
            fcntl.flock(other, fcntl.LOCK_EX)
            code, said = self.main("up", "--here")
        self.assertEqual(code, 2)
        self.assertIn("Another run", said)


class Down(Case):
    def test_waits_for_a_yes(self):
        self.fake(lambda argv: "running" if "ps" in argv else "")
        for typed in ("", "\n", "n\n", "yess\n"):
            code, said = self.main("down", "--here", typed=typed)
            self.assertEqual(code, 2, typed)
            self.assertIn("towpath-here-controlplane-1", said)
        self.assertFalse([a for a, _ in self.calls if "ps" not in a])
        self.assertTrue(cluster.STATE.exists())

    def test_only_its_own(self):
        there = {"towpath-here-controlplane-1", "towpath-here-registry"}

        def answer(argv):
            if "ps" in argv:
                return "running" if argv[argv.index("--filter") + 1].removeprefix("name=^").removesuffix("$") in there else ""
            if "rm" in argv:
                there.discard(argv[-1])
            if "destroy" in argv:
                there.clear()
            return ""
        self.fake(answer)
        self.assertEqual(self.main("down", "--here", typed="y\n")[0], 0)
        named = [w for a, _ in self.calls for w in a if w in ("rm", "destroy")]
        self.assertEqual(sorted(named), ["destroy", "rm"])
        self.assertIn(cluster.NAME, next(a for a, _ in self.calls if "destroy" in a))
        self.assertFalse(cluster.STATE.exists())
        self.assertEqual(self.main("down", "--here")[0], 0)


class Rights(Case):
    def ask(self, **said):
        self.fake(lambda argv: next((v for k, v in said.items() if k in " ".join(argv)), ""))
        return cluster.Space()

    def test_none_is_said_in_words(self):
        self.assertFalse(self.ask(policy='atespace "towpath" has no access policy').allowed())

    def test_only_the_manager(self):
        me = "user:system:serviceaccount:towpath:manager"
        for members, role, fine in (([me], "editor", True), ([me, "user:x"], "editor", False), ([me], "owner", False), ([], "editor", False)):
            self.assertEqual(self.ask(policy=json.dumps({"bindings": [{"role": role, "members": members}]})).allowed(), fine, (members, role))

    def test_another_owner_is_replaced_and_the_space_is_made_once(self):
        space = self.ask(policy=json.dumps({"bindings": [{"role": "owner", "members": ["user:x"]}]}), atespaces=json.dumps({"atespaces": [{"metadata": {"name": "towpath"}}]}))
        space.do()
        did = [" ".join(a[1:3]) for a, _ in self.calls if a[0].endswith("kubectl-ate") and a[1] != "get"]
        self.assertEqual(did, ["delete access-policy", "create access-policy"])


class Module(Case):
    """How the command calls OPM, which takes the cluster of the person's own kubeconfig when nobody names another one"""
    def test_only_this_cluster(self):
        self.fake()
        towpath = cluster.Towpath()
        towpath.values = lambda: {"images": {"pod": "p", "sandbox": "s"}}
        towpath.missing = lambda: []
        towpath.do()
        opm = [a for a, _ in self.calls if a[0] == "opm"]
        self.assertEqual([a[1:3] for a in opm], [["controller", "install"], ["module", "apply"]])
        for a in opm:
            config = Path(a[a.index("--config") + 1])
            self.assertIn(str(cluster.STATE / "kubeconfig"), config.read_text())
            self.assertNotIn(".kube/config", config.read_text())

    def test_what_is_missing_is_said(self):
        self.fake(lambda argv: json.dumps({"ready": False, "needs": [{"what": "The router does not let it through."}]}) if "exec" in argv else "")
        cluster.until = lambda what, *_: (_ for _ in ()).throw(cluster.Failed(f"{what} did not happen"))
        towpath = cluster.Towpath()
        towpath.values = lambda: {"images": {"pod": "p", "sandbox": "s"}}
        with self.assertRaisesRegex(cluster.Failed, "The router does not let it through"):
            towpath.do()


class Walls(Case):
    """What `check` makes of the answers. The answers themselves come from a sandbox"""
    GATEWAY = "HTTP/1.1 403 Forbidden"
    PLANTED = ["/home/agent/.planted", "environment of python3", "memory of python3"]

    def tried(self, search={}, account="", **said):
        cluster.targets = lambda: {"the registry": ["10.0.0.1:5000"], "Substrate": ["api:443"]}
        knocks = {t: "certificate" for t in cluster.OPEN} | {t: self.GATEWAY for t in cluster.NOBODY}
        knocks |= {"10.0.0.1:5000": None, "api:443": "certificate of api.ate-system.svc, grpc-status 16, 0 bytes"} | {k.replace("_", ":"): v for k, v in said.items()}
        self.fake(lambda _: json.dumps({"accounts": [{"name": ""}, {"name": account}], "knocks": [{"target": t, "answered": s is not None, "said": s or ""} for t, s in knocks.items()],
                                        "search": {"found": [], "planted": self.PLANTED, "files": 3, "processes": 2, "bytes": 1 << 21, "unread": 0, "claude": "towpath"} | search}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            wrong = cluster.walls()
        return wrong, [line for line in out.getvalue().splitlines() if line.startswith("NO")]

    def test_all_hold(self):
        self.assertEqual(self.tried(), (0, []))

    def test_a_token_of_github_has_a_reason_to_be_there(self):
        self.assertEqual(self.tried(account="Ann", search={"github": "ann"}), (0, []))
        self.assertEqual(json.loads(self.calls[-1][1])["account"], "Ann")

    def test_what_the_gateway_says_itself_is_no_answer(self):
        self.assertEqual(self.tried(**{"10.0.0.1_5000": self.GATEWAY}), (0, []))

    def test_each_hole_is_told(self):
        for words, more in {
            "the registry answers: 10.0.0.1:5000 (HTTP/1.1 200 OK)": {"10.0.0.1_5000": "HTTP/1.1 200 OK"},
            "github.com:443 answers": {"github.com_443": None},
            "control API": {"api_443": "certificate of api.ate-system.svc, grpc-status 0, 812 bytes"},
            "the three that were planted": {"search": {"planted": self.PLANTED[:2]}},
            "Claude answers: failed": {"search": {"claude": "failed: exit status 1"}},
            "GitHub answers: failed": {"account": "ann", "search": {"github": "failed: 401"}},
            "all memory in use": {"search": {"unread": 9 << 20}},
            "no token in": {"search": {"found": ["memory of node (sk-…)"]}},
        }.items():
            wrong, said = self.tried(**more)
            self.assertEqual((wrong, len(said)), (1, 1), said)
            self.assertIn(words, said[0])

    def test_not_tried_is_not_fine(self):
        self.fake(lambda _: '{"error": "all places are taken"}')
        cluster.targets = dict
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cluster.walls(), 1)
        self.assertIn("all places are taken", out.getvalue())


class Hetzner(Case):
    """The server, against a stand-in for Hetzner that keeps what is made"""
    HERS = {"servers": [{"id": 1, "name": "web", "labels": {"app": "x"}}], "firewalls": [{"id": 2, "name": "web", "labels": {}, "rules": []}], "ssh_keys": [{"id": 3, "name": "ann", "labels": {}}]}

    def setUp(self):
        super().setUp()
        self.secrets(f'claude = "{TOKEN}"\nhetzner = "{TOKEN}"\nstorage_key = "k"\nstorage_secret = "{TOKEN}"\n')
        (cluster.CONFIG / "cluster.toml").write_text('server = "cpx42"\nlocation = "hel1"\nowner = "ann@example.com"\n')
        self.there = json.loads(json.dumps(self.HERS))
        self.asked, self.sold_out, self.disk, self.rescue = [], False, "debian", False
        self.addCleanup(vars(hetzner).update, call=hetzner.call, own_address=hetzner.own_address)
        hetzner.call, hetzner.own_address = self.answer, lambda: "198.51.100.7"
        self.buckets = {"hers"}
        self.fake(self.program)
        cluster.at_hetzner()
        cluster.UP, cluster.at_hetzner = cluster.UP[:2], lambda: None
        cluster.STATE.mkdir(exist_ok=True)

    def ours(self, kind):
        return next((x for x in self.there[kind] if "towpath-cluster" in x["labels"]), None)

    def program(self, argv):
        if argv[0] == "git":
            return cluster.Failed("not a git repository")
        if argv[0] == "ssh-keygen":
            Path(argv[-1]).write_text("private")
            Path(argv[-1] + ".pub").write_text("public")
        if argv[0] == "ssh":
            if not self.rescue or self.ours("servers")["status"] != "running" or "22" not in [r["port"] for r in self.ours("firewalls")["rules"]]:
                return cluster.Failed("no answer")
            if argv[-1] == "hostname":
                return "rescue"
            self.disk = "talos"
        if "list-buckets" in argv:
            return "\t".join(self.buckets)
        if "s3" in argv and "--only-show-errors" in argv and "rm" not in argv:
            return cluster.Failed("Unknown options: --only-show-errors")  # as the real one says
        if "rb" in argv:
            self.buckets.discard(argv[-1].removeprefix("s3://"))
        return ""

    def answer(self, method, path, body=None):
        self.asked.append((method, path))
        parts = path.split("?")[0].strip("/").split("/")
        kind = parts[0]
        if kind == "pricing":
            return {"pricing": {"currency": "EUR", "vat_rate": "25.0", "primary_ips": [{"type": "ipv4", "prices": [{"location": "hel1", "price_monthly": {"gross": "0.6250"}}]}]}}
        if kind == "server_types":
            return {"server_types": [{"name": "cpx42", "architecture": "x86", "cores": 8, "memory": 16, "locations": [{"name": "hel1", "available": not self.sold_out}],
                                      "prices": [{"location": "hel1", "price_hourly": {"gross": "0.1180"}, "price_monthly": {"gross": "73.7400"}}]}]}
        if method == "GET":
            self.assertIn("label_selector=towpath-cluster", path)
            return {kind: [dict(x) for x in self.there[kind] if "towpath-cluster" in x["labels"]]}
        if len(parts) == 1:
            made = body | {"id": 10 + len(self.asked)} | ({"status": "off", "location": {"name": body["location"]}, "server_type": {"name": body["server_type"]}, "public_net": {"ipv4": {"ip": "203.0.113.9"}, "firewalls": [{"id": f["firewall"], "status": "applied"} for f in body["firewalls"]]}} if kind == "servers" else {})
            self.there[kind].append(made)
            return {kind.removesuffix("s"): made}
        it = next(x for x in self.there[kind] if x["id"] == int(parts[1]))
        self.assertIn("towpath-cluster", it["labels"], f"{method} {path} is not ours")
        if method == "DELETE":
            self.there[kind].remove(it)
        elif method == "PUT":
            it.update(body)
        elif parts[-1] == "set_rules":
            it["rules"] = body["rules"]
        elif parts[-1] == "apply_to_resources":
            self.ours("servers")["public_net"]["firewalls"] = [{"id": it["id"], "status": "applied"}]
        elif parts[-1] == "enable_rescue":
            self.next = True
        elif parts[-1] == "poweroff":
            it["status"] = "off"
        elif parts[-1] == "poweron":
            self.rescue, self.next = getattr(self, "next", False), False
            it["status"] = "running"
        return {}

    def test_made_once(self):
        code, said = self.main("up", typed="y\n")
        self.assertEqual(code, 0, said)
        self.assertIn("73.74 EUR a month", said)
        server = self.ours("servers")
        self.assertEqual((self.disk, self.rescue, server["status"], server["labels"]), ("talos", False, "running", {"towpath-cluster": ""}))
        self.assertEqual([(r["port"], r["source_ips"]) for r in self.ours("firewalls")["rules"]], [("50000", ["198.51.100.7/32"]), ("6443", ["198.51.100.7/32"])])
        self.assertIsNone(self.ours("ssh_keys"))
        self.assertFalse((cluster.STATE / "rescue-key").exists())
        self.asked.clear()
        self.assertEqual(self.main("up")[0], 0)
        self.assertEqual({m for m, _ in self.asked}, {"GET"})

    def test_nothing_without_a_yes(self):
        for typed in ("", "n\n"):
            code, said = self.main("up", typed=typed)
            self.assertEqual((code, self.there), (2, self.HERS), said)
            self.assertIn("Nothing was ordered", said)

    def test_sold_out(self):
        self.sold_out = True
        code, said = self.main("up", "--yes")
        self.assertEqual((code, self.there), (2, self.HERS))
        self.assertIn("sold out", said)

    def test_the_firewall_is_put_back_before_the_server(self):
        self.main("up", "--yes")
        self.ours("servers")["public_net"]["firewalls"] = []
        self.assertEqual(self.main("up")[0], 0)
        self.assertEqual(len(self.ours("servers")["public_net"]["firewalls"]), 1)

    def test_nothing_is_ordered_when_the_storage_does_not_answer(self):
        real = self.program
        self.fake(lambda argv: cluster.Failed("InvalidAccessKeyId") if "list-buckets" in argv else real(argv))
        code, said = self.main("up", "--yes")
        self.assertEqual((code, self.there), (2, self.HERS))
        self.assertIn("InvalidAccessKeyId", said)

    def test_a_port_that_answers_from_outside(self):
        self.addCleanup(setattr, hetzner, "address", hetzner.address)
        hetzner.address = lambda: "127.0.0.1"
        with socket.create_server(("127.0.0.1", 0)) as s:
            self.assertEqual(hetzner.outside([s.getsockname()[1], 50000, 6443]), [s.getsockname()[1]])

    def test_cut_off_in_the_rescue_system(self):
        answer = self.program
        self.fake(lambda argv: self.stop(argv) or answer(argv))
        self.stop = lambda argv: cluster.Failed("the line broke") if argv[0] == "ssh" and argv[-1] != "hostname" else None
        self.assertEqual(self.main("up", "--yes")[0], 1)
        self.assertEqual(self.disk, "debian")
        self.stop = lambda argv: None
        code, said = self.main("up")
        self.assertEqual((code, self.disk, len(self.there["servers"])), (0, "talos", 2), said)

    def test_a_finished_server_is_never_written_to(self):
        self.main("up", "--yes")
        self.disk = "work"
        self.ours("servers")["status"] = "off"
        self.assertEqual(self.main("up")[0], 0)
        self.assertEqual((self.disk, self.ours("servers")["status"]), ("work", "running"))

    def test_another_address_of_this_computer(self):
        self.main("up", "--yes")
        hetzner.own_address = lambda: "198.51.100.99"
        self.assertEqual(self.main("up")[0], 0)
        self.assertEqual({a for r in self.ours("firewalls")["rules"] for a in r["source_ips"]}, {"198.51.100.99/32"})

    def test_another_type_in_the_config_is_refused(self):
        self.main("up", "--yes")
        (cluster.CONFIG / "cluster.toml").write_text('server = "cx53"\nlocation = "hel1"\nowner = "ann@example.com"\n')
        code, said = self.main("up")
        self.assertEqual(code, 2)
        self.assertIn("The server is a cpx42", said)

    def test_another_location_in_the_config_is_refused_and_the_bucket_is_still_found(self):
        self.main("up", "--yes")
        self.ours("servers")["labels"]["towpath-bucket"] = "towpath-1"
        (cluster.CONFIG / "cluster.toml").write_text('server = "cpx42"\nlocation = "fsn1"\nowner = "ann@example.com"\n')
        code, said = self.main("up")
        self.assertEqual(code, 2)
        self.assertIn("The server stands in hel1", said)
        self.assertEqual(hetzner.Storage().values()["endpoint"], "https://hel1.your-objectstorage.com")

    def test_down_from_another_address_says_how_to_see_the_threads(self):
        self.main("up", "--yes")
        Path(cluster.ENV["KUBECONFIG"]).write_text("")
        hetzner.own_address = lambda: "198.51.100.99"
        real = self.program
        self.fake(lambda argv: cluster.Failed("no answer") if "kubectl" in argv[0] else real(argv))
        code, said = self.main("down", typed="n\n")
        self.assertEqual(code, 2)
        self.assertIn("answer no and run that again", said)

    def test_down_takes_only_its_own(self):
        self.main("up", "--yes")
        self.ours("servers")["labels"]["towpath-bucket"] = "towpath-1"
        self.buckets.add("towpath-1")
        code, said = self.main("down", typed="n\n")
        self.assertEqual((code, self.buckets), (2, {"hers", "towpath-1"}))
        for words in ("203.0.113.9", "the bucket towpath-1", "the firewall towpath"):
            self.assertIn(words, said)
        self.assertEqual(self.main("down", typed="y\n")[0], 0)
        self.assertEqual((self.there, self.buckets), (self.HERS, {"hers"}))
        self.assertFalse(cluster.STATE.exists())
        self.assertIn("Nothing of the cluster is here", self.main("down")[1])

    def test_it_joins_the_tailnet_and_leaves_it(self):
        self.assertEqual(cluster.Tailnet().values(), {"tailnet": "towpath", "owner": "ann@example.com"})
        self.secrets(f'tailscale = "{TOKEN}"\n')
        there = {}
        def says(argv):
            if "exec" in argv:
                if "DELETE" in argv:
                    return json.dumps({"left": there.pop("address")})
                return json.dumps({"tailnet": there})
            if "apply" in argv:
                there["address"] = "https://towpath.example.ts.net"
            return cluster.Failed("") if argv[0] == "git" else ""
        self.fake(says)
        part = cluster.Tailnet()
        self.assertFalse(part.ok())
        part.do()
        self.assertTrue(part.ok())
        self.assertFalse([a for a, _ in self.calls if TOKEN in " ".join(a)])
        self.assertTrue(part.leave())
        self.assertFalse(part.ok())

    def test_no_token_in_an_argument(self):
        self.main("up", "--yes")
        self.ours("servers")["labels"]["towpath-bucket"] = "towpath-1"
        self.main("down", "--yes")
        self.assertFalse([a for a, _ in self.calls if TOKEN in " ".join(a)])

    def test_the_config_is_needed(self):
        (cluster.CONFIG / "cluster.toml").unlink()
        code, said = self.main("up")
        self.assertEqual(code, 2)
        self.assertIn("cluster.toml is not there", said)


class Files(Case):
    @unittest.skipUnless(shutil.which("talosctl"), "needs talosctl")
    def test_talos_takes_the_settings_of_the_server(self):
        """The real program, which needs no server for it."""
        part, made = hetzner.Talos(), cluster.STATE / "machine"
        cluster.STATE.mkdir(parents=True, exist_ok=True)
        part.config("203.0.113.9", made)
        cluster.run("talosctl", "validate", "--strict", "--mode", "metal", "--config", made / "controlplane.yaml")
        self.assertEqual((made / "controlplane.yaml").stat().st_mode & 0o777, 0o600)

    def test_all_values_are_known(self):
        for name in [p.file for p in cluster.UP + cluster.DEPLOY if isinstance(p, cluster.Manifest)] + ["substrate/secrets.yaml", "substrate/storage-here.yaml", hetzner.Registry.manifest]:
            self.assertNotIn("${", cluster.fill(name))
        self.assertNotIn("${", cluster.Storage.bucket.manifest())

    def test_every_image_is_pinned(self):
        self.assertTrue(all("@sha256:" in v for k, v in cluster.VERSIONS.items() if k.endswith("_image")))


if __name__ == "__main__":
    unittest.main()
