#!/usr/bin/env python3
"""Tries the command that makes a cluster and puts Towpath into it, without a cluster.   python3 tests/cluster.py

The programs that it starts are stand-ins which write down how they were called. That the cluster itself works is shown by
`towpath cluster up --here` and `check --here`, on a computer with Docker.
"""
import contextlib
import io
import json
import os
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

SECRETS = cluster.CONFIG / "cluster-secrets.toml"


class Case(unittest.TestCase):
    def setUp(self):
        subprocess.run(["rm", "-rf", cluster.CONFIG, cluster.STATE.parent], check=True)
        cluster.CONFIG.mkdir(parents=True)
        cluster.STATE.mkdir(parents=True)
        self.calls = []
        self.kept = dict(vars(cluster))

    def tearDown(self):
        for name, value in self.kept.items():
            setattr(cluster, name, value)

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
        for argv in ([], ["up"], ["up", "--here", "--yes"], ["down"], ["up", "--there"], ["install", "--here"]):
            code, said = self.main(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("towpath cluster up --here", said)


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

    def test_check_changes_nothing(self):
        self.fake()
        done = []
        cluster.UP, cluster.DEPLOY = [self.Part("a", True, done)], [self.Part("b", False, done)]
        code, said = self.main("check", "--here")
        self.assertEqual((code, done), (1, []))
        self.assertIn("NO  b", said)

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

    def tried(self, search={}, **said):
        cluster.targets = lambda: {"the registry": ["10.0.0.1:5000"], "Substrate": ["api:443"]}
        knocks = {t: "certificate" for t in cluster.OPEN} | {t: self.GATEWAY for t in cluster.NOBODY}
        knocks |= {"10.0.0.1:5000": None, "api:443": "certificate of api.ate-system.svc, grpc-status 16, 0 bytes"} | {k.replace("_", ":"): v for k, v in said.items()}
        self.fake(lambda _: json.dumps({"knocks": [{"target": t, "answered": s is not None, "said": s or ""} for t, s in knocks.items()],
                                        "search": {"found": [], "planted": self.PLANTED, "files": 3, "processes": 2, "bytes": 1 << 21, "unread": 0, "claude": "towpath"} | search}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            wrong = cluster.walls()
        return wrong, [line for line in out.getvalue().splitlines() if line.startswith("NO")]

    def test_all_hold(self):
        self.assertEqual(self.tried(), (0, []))

    def test_what_the_gateway_says_itself_is_no_answer(self):
        self.assertEqual(self.tried(**{"10.0.0.1_5000": self.GATEWAY}), (0, []))

    def test_each_hole_is_told(self):
        for words, more in {
            "the registry answers: 10.0.0.1:5000 (HTTP/1.1 200 OK)": {"10.0.0.1_5000": "HTTP/1.1 200 OK"},
            "github.com:443 answers": {"github.com_443": None},
            "control API": {"api_443": "certificate of api.ate-system.svc, grpc-status 0, 812 bytes"},
            "the three that were planted": {"search": {"planted": self.PLANTED[:2]}},
            "Claude answers: failed": {"search": {"claude": "failed: exit status 1"}},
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


class Files(Case):
    def test_all_values_are_known(self):
        for name in [p.file for p in cluster.UP + cluster.DEPLOY if isinstance(p, cluster.Manifest)] + ["substrate/secrets.yaml"]:
            self.assertNotIn("${", cluster.fill(name))

    def test_every_image_is_pinned(self):
        self.assertTrue(all("@sha256:" in v for k, v in cluster.VERSIONS.items() if k.endswith("_image")))


if __name__ == "__main__":
    unittest.main()
