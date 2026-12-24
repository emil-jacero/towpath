#!/usr/bin/env python3
"""
towpath cluster up --here       makes a throwaway cluster with Substrate in Docker on this computer
towpath cluster deploy --here   puts Towpath into it
towpath cluster open --here     lets this computer reach the page and the Inbox, until you press Ctrl+C
towpath cluster check --here    says what differs from what these two make, and tries the walls from inside a sandbox. Changes nothing
towpath cluster down --here     lists what goes away, waits for a yes, and removes it. --yes: does not wait
"""
# Each part has a question, `ok`, and an action, `do`. An action runs only when the answer is no. So a second run changes
# nothing, and a run that was cut off is finished by the next one. Ends with 0 done, 1 failed, 2 refused.
import fcntl, hashlib, json, os, pathlib, shutil, stat, string, subprocess, sys, tempfile, time, tomllib, urllib.error, urllib.request

TOP = pathlib.Path(__file__).resolve().parent
VERSIONS = dict(l.split("=", 1) for l in (TOP / "versions").read_text().splitlines() if "=" in l and l[0] != "#")
HOME = pathlib.Path.home()
CONFIG = pathlib.Path(os.environ.get("TOWPATH_CLUSTER_CONFIG", HOME / ".config/towpath"))
STATE = pathlib.Path(os.environ.get("TOWPATH_CLUSTER_STATE", HOME / ".local/share/towpath-cluster")) / "here"

NAME = "towpath-here"
NODE = NAME + "-controlplane-1"
REGISTRY, REGISTRY_ADDRESS, IMAGES = NAME + "-registry", "10.78.0.250", "localhost:5005"
SUBNET = "10.78.0.0/24"
# Where `open` puts the page and the Inbox. Not where the person's own Plannotator may be.
PAGE, INBOX = 4938, 4939
# A session gets 3 GB, and four of them have a place: three that work, one that is only read. One place more stays empty, for
# the moment in which another one is read and the one before falls asleep.
PLACES, MEMORY = 4, 3072


class Refused(Exception):
    pass


class Failed(Exception):
    pass


def run(*argv, ok=(0,), stdin=None, env=None, cwd=None, wait=600):
    """Runs a program and gives back what it says. Fails with its own last words."""
    argv = [str(a) for a in argv]
    try:
        p = subprocess.run(argv, input=stdin, capture_output=True, text=True, cwd=cwd, timeout=wait, env={**os.environ, **(env or {})})
    except subprocess.TimeoutExpired:
        raise Failed(f"{argv[0]} did not come back within {wait} s: {' '.join(argv[:6])} …")
    if p.returncode not in ok:
        raise Failed(f"{' '.join(argv[:6])} … ended with {p.returncode}:\n" + "\n".join((p.stderr or p.stdout).strip().splitlines()[-12:]))
    return p.stdout


def works(*argv, **more):
    try:
        run(*argv, **more)
        return True
    except (Failed, OSError):
        return False


def until(what, ask, seconds):
    end = time.monotonic() + seconds
    while not ask():
        if time.monotonic() > end:
            raise Failed(f"{what} did not happen within {seconds} s")
        time.sleep(2)


def digest(*paths, more=""):
    """One short number for the content of files and folders."""
    h = hashlib.sha256(more.encode())
    for top in paths:
        for f in sorted(p for p in ([top] if top.is_file() else top.rglob("*")) if p.is_file() and "__pycache__" not in p.parts):
            h.update(f"{f.relative_to(TOP.parent)}\0{f.stat().st_mode & 0o111:o}\0".encode() + f.read_bytes())
    return h.hexdigest()[:12]


class Blanks(string.Template):
    """Only ${name} is a blank. A dollar sign by itself is one, as at the end of a pattern."""
    pattern = r"\$(?:\{(?P<braced>[a-z_]+)\}|(?P<escaped>(?!))|(?P<named>(?!))|(?P<invalid>(?!)))"


def fill(name, **values):
    return Blanks((TOP / name).read_text()).substitute(VERSIONS, **values)


# The person's own kubeconfig and talosconfig are never read or written.
ENV = {"KUBECONFIG": str(STATE / "kubeconfig"), "TALOSCONFIG": str(STATE / "talosconfig")}


def kubectl(*argv, **more):
    return run("kubectl", *argv, env=ENV, **more)


def ate(*argv, **more):
    return run(STATE / "bin/kubectl-ate", *argv, env=ENV, **more)


def applied(manifest, by="towpath"):
    """Whether the cluster holds just this. `kubectl diff` ends with 1 when it does not."""
    return works("kubectl", "diff", "--server-side", f"--field-manager={by}", "-f", "-", stdin=manifest, env=ENV)


def apply(manifest):
    kubectl("apply", "--server-side", "--force-conflicts", "--field-manager=towpath", "-f", "-", stdin=manifest)


def docker_state(name):
    return run("docker", "ps", "-a", "--filter", f"name=^{name}$", "--format", "{{.State}}").strip()


def remember(what, value):
    (STATE / what).write_text(value)


def remembered(what):
    f = STATE / what
    return f.read_text() if f.exists() else ""


# ---- the parts of `up`

class Programs:
    """The two programs of Substrate, and its manifests with our changes."""
    name = "programs of Substrate"
    source = STATE / "substrate"
    # Substrate's atelet fetches the image of a sandbox by itself, and does not ask the node where localhost is.
    here = f"        - --localhost-registry-replacement={REGISTRY_ADDRESS}:5000\n"

    def mark(self):
        return digest(TOP / "substrate/talos.patch", more=VERSIONS["substrate_commit"] + VERSIONS["go_image"] + self.here)

    def ok(self):
        return remembered("programs") == self.mark()

    def do(self):
        shutil.rmtree(self.source, ignore_errors=True)
        (STATE / "bin").mkdir(exist_ok=True)
        run("git", "-c", "advice.detachedHead=false", "clone", "--quiet", "--depth=1", "--branch", VERSIONS["substrate"],
            "https://github.com/agent-substrate/substrate", self.source)
        if (got := run("git", "-C", self.source, "rev-parse", "HEAD").strip()) != VERSIONS["substrate_commit"]:
            raise Failed(f"Substrate {VERSIONS['substrate']} is the commit {got} now, and it was {VERSIONS['substrate_commit']}")
        run("git", "-C", self.source, "apply", TOP / "substrate/talos.patch")
        atelet = self.source / "manifests/ate-install/atelet.yaml"
        text = atelet.read_text()
        flag = "        - --objectstore-plugin-socket=/run/objectstore-plugin/node.sock\n"
        if text.count(flag) != 1:
            raise Failed("the manifest of Substrate's atelet looks different than expected")
        atelet.write_text(text.replace(flag, flag + self.here))
        with tempfile.TemporaryDirectory(dir=STATE) as tmp:
            tool = pathlib.Path(tmp) / "kubectl-ate"
            run("curl", "-fsSL", "-o", tool, f"https://github.com/agent-substrate/substrate/releases/download/{VERSIONS['substrate']}/kubectl-ate-linux-amd64")
            if hashlib.sha256(tool.read_bytes()).hexdigest() != VERSIONS["kubectl_ate_sha256"]:
                raise Failed("kubectl-ate is not the file that was checked")
            tool.chmod(0o755)
            tool.replace(STATE / "bin/kubectl-ate")
        # There is no ready program for the installation.
        run("docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}", "--security-opt", "label=disable",
            "--volume", f"{self.source}:/src:ro", "--volume", f"{STATE / 'bin'}:/out", "--workdir", "/src",
            "--env", "GOCACHE=/tmp/cache", "--env", "GOPATH=/tmp/go", "--env", "CGO_ENABLED=0",
            VERSIONS["go_image"], "go", "build", "-buildvcs=false", "-o", "/out/ate-setup", "./cmd/ate-setup", wait=1200)
        remember("programs", self.mark())


class Talos:
    name = "Kubernetes on Talos"

    def mark(self):
        return digest(TOP / "talos", more=VERSIONS["talos"] + VERSIONS["kubernetes"])

    def answers(self):
        return works("kubectl", "get", "--raw", "/readyz", "--request-timeout=5s", env=ENV)

    def ok(self):
        made = remembered("talos")
        if made and made != self.mark() and docker_state(NODE):
            raise Refused("The cluster was made with other settings of Talos. Take it away first: towpath cluster down --here")
        return made == self.mark() and docker_state(NODE) == "running" and self.answers()

    def do(self):
        if docker_state(NODE) and remembered("talos"):  # the computer was restarted
            run("docker", "start", NODE)
            until("the answer of Kubernetes", self.answers, 240)
            return
        self.remove()  # one that was cut off
        run("talosctl", "cluster", "create", "docker", "--name", NAME, "--workers", 0, "--subnet", SUBNET, "--host-ip", "127.0.0.1",
            "--image", f"ghcr.io/siderolabs/talos:{VERSIONS['talos']}", "--kubernetes-version", VERSIONS["kubernetes"],
            "--memory-controlplanes", f"{PLACES * MEMORY // 1024 + 2}GiB", "--cpus-controlplanes", 6,
            "--state", STATE / "talos-state", "--talosconfig-destination", ENV["TALOSCONFIG"],
            "--config-patch-controlplanes", f"@{TOP / 'talos/node.yaml'}", "--config-patch-controlplanes", f"@{TOP / 'talos/here.yaml'}", env=ENV)
        until("the answer of Kubernetes", self.answers, 120)
        remember("talos", self.mark())

    def remove(self):
        if docker_state(REGISTRY):
            run("docker", "rm", "--force", REGISTRY)
        if docker_state(NODE) or (STATE / "talos-state").exists():
            run("talosctl", "cluster", "destroy", "--name", NAME, "--state", STATE / "talos-state", "--force", env=ENV, ok=(0, 1))
        if left := docker_state(NODE):
            raise Failed(f"the container {NODE} is still there ({left})")
        for f in ("kubeconfig", "talosconfig", "talos", "substrate-done"):
            (STATE / f).unlink(missing_ok=True)
        shutil.rmtree(STATE / "talos-state", ignore_errors=True)


class Registry:
    name = "registry for our images"

    def ok(self):
        return docker_state(REGISTRY) == "running" and works("curl", "-fsS", f"http://{IMAGES}/v2/")

    def do(self):
        if docker_state(REGISTRY):
            run("docker", "rm", "--force", REGISTRY)
        run("docker", "run", "--detach", "--name", REGISTRY, "--network", NAME, "--ip", REGISTRY_ADDRESS,
            "--publish", f"127.0.0.1:{IMAGES.split(':')[1]}:5000", VERSIONS["registry_image"])
        until("the answer of the registry", self.ok, 30)


class Manifest:
    """Some manifests, and what to wait for."""

    def __init__(self, name, file, *wait):
        self.name, self.file, self.wait = name, file, wait

    def ok(self):
        return applied(fill(self.file)) and all(works("kubectl", *w, "--timeout=1s", env=ENV) for w in self.wait)

    def do(self):
        apply(fill(self.file))
        for w in self.wait:
            kubectl(*w, "--timeout=240s", wait=300)


class Substrate:
    name = "Substrate"
    # `ate-setup` asks for the last two, although only Google's storage needs them.
    flags = ["deploy", "ate-system", "--sandbox-classes=gvisor", '--credential-provider={"name":"k8s.io"}', "--snapshot-location=s3://sessions/",
             "--ingress-allowed-spiffe-ids=spiffe://cluster.local/ns/ate-system/sa/atenet-client,spiffe://cluster.local/ns/towpath/sa/manager",
             "--rollout-timeout", "4m", "--image-repo", "ghcr.io/agent-substrate/substrate", "--image-tag", VERSIONS["substrate"],
             "--snapshot-transfer-gsa-name", "unused", "--gcp-project-id", "unused"]

    def mark(self):
        return digest(more=Programs().mark() + json.dumps(self.flags))

    def ok(self):
        return remembered("substrate-done") == self.mark() and self.runs()

    def runs(self):
        try:
            pods = json.loads(kubectl("get", "deployments,statefulsets,daemonsets", "--namespace", "ate-system", "--output", "json"))["items"]
        except Failed:
            return False
        ready = [p["status"].get("readyReplicas", p["status"].get("numberReady", 0)) >= p["spec"].get("replicas", 1) for p in pods]
        return bool(ready) and all(ready)

    def do(self):
        context = kubectl("config", "current-context").strip()
        run(STATE / "bin/ate-setup", "--context", context, *self.flags, cwd=Programs.source, wait=900,
            env={**ENV, "NO_DEV_ENV": "1", "XDG_CACHE_HOME": str(STATE / "cache"), "PATH": f"{STATE / 'bin'}:{os.environ['PATH']}"})
        until("the start of all parts of Substrate", self.runs, 240)
        remember("substrate-done", self.mark())


# ---- the parts of `deploy`

class Images:
    name = "images"

    def tag(self, kind):
        parts = [TOP / "images", TOP / "versions", TOP / "go.mod", TOP / "go.sum", TOP / "inside", TOP / "manager"]
        return f"towpath-{kind}", digest(*parts, TOP.parent / "installer", TOP.parent / "guides")

    def ref(self, kind):
        """The image by its content, or nothing when the registry does not have it."""
        name, tag = self.tag(kind)
        kinds = "application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json"
        ask = urllib.request.Request(f"http://{IMAGES}/v2/{name}/manifests/{tag}", method="HEAD", headers={"Accept": kinds})
        try:
            with urllib.request.urlopen(ask, timeout=10) as r:
                return f"{IMAGES}/{name}@{r.headers['Docker-Content-Digest']}"
        except (urllib.error.URLError, OSError):
            return ""

    def ok(self):
        return all(map(self.ref, ("sandbox", "pod")))

    def do(self):
        for kind in ("sandbox", "pod"):
            name, tag = self.tag(kind)
            run(TOP / "images/build", kind, f"{IMAGES}/{name}:{tag}", wait=1800)
            run("docker", "push", "--quiet", f"{IMAGES}/{name}:{tag}", wait=900)
            run("docker", "rmi", f"{IMAGES}/{name}:{tag}")


def tokens():
    """The person's tokens. No token is ever printed or stands in an argument."""
    f = CONFIG / "cluster-secrets.toml"
    if not f.exists():
        raise Refused(f'{f} is not there. It holds one line, claude = "…", with a token that `claude setup-token` makes')
    if f.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise Refused(f"Others on this computer may read {f}. Close it: chmod 600 {f}")
    if works("git", "-C", f.parent, "rev-parse", "--git-dir"):
        raise Refused(f"{f} lies in a git folder, from where it could get out. Put it somewhere else")
    try:
        found = tomllib.loads(f.read_text())
    except tomllib.TOMLDecodeError:
        raise Refused(f"{f} cannot be read as TOML")  # its own words could show a part of a token
    if not isinstance(found.get("claude"), str) or not found["claude"].strip():
        raise Refused(f"{f} has no line claude = \"…\"")
    return {"claude": found["claude"].strip()}


class Tokens:
    """The first token of Claude. Later ones are entered on the page, and this leaves them alone."""
    name = "tokens"

    def ok(self):
        return works("kubectl", "get", "secret", "claude", "--namespace", "towpath-tokens", "--output", "name", env=ENV)

    def do(self):
        # What the page knows of a token stands beside it, because the manager cannot read the token itself.
        note = json.dumps({"name": "", "added": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        # kubectl shows nothing of a Secret when it fails.
        apply("\n---\n".join(map(json.dumps, [
            {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "accounts", "namespace": "towpath"}, "data": {"claude": note}},
            {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "claude", "namespace": "towpath-tokens"}, "stringData": {"token": tokens()["claude"]}}])))


class Space:
    """What whoever runs a Substrate allows Towpath there. In this cluster that is this command. In another one the page of
    Towpath says what is missing, with the command for it."""
    name = "room in Substrate"

    def listed(self, what, key):
        """What Substrate has of a kind. It says "none" in words and leaves an empty list out."""
        try:
            return json.loads(ate("get", what, *([] if what == "atespaces" else ["--atespace", "towpath"]), "--output", "json")).get(key, [])
        except (Failed, json.JSONDecodeError):
            return []

    def allowed(self):
        """Whether the manager, and nobody else, may start sandboxes here."""
        return self.listed("access-policy", "bindings") == [{"role": "editor", "members": ["user:system:serviceaccount:towpath:manager"]}]

    def ok(self):
        return self.allowed() and applied(fill("substrate/secrets.yaml"))

    def do(self):
        if not any(a["metadata"]["name"] == "towpath" for a in self.listed("atespaces", "atespaces")):
            ate("create", "atespace", "towpath")
        if not self.allowed():
            if self.listed("access-policy", "bindings"):  # Substrate replaces one only when its number is given
                ate("delete", "access-policy", "--atespace", "towpath")
            ate("create", "access-policy", "--atespace", "towpath", "--filename", TOP / "substrate/access.yaml")
        if not applied(fill("substrate/secrets.yaml")):
            apply(fill("substrate/secrets.yaml"))
            # Kubernetes brings a changed rule into a running pod only after a minute or two. Until then Claude gets no login.
            kubectl("rollout", "restart", "deployment/k8s-credential-provider", "--namespace", "ate-system")
            kubectl("rollout", "status", "deployment/k8s-credential-provider", "--namespace", "ate-system", "--timeout=120s", wait=150)


class Towpath:
    """The OPM module, as in every other cluster."""
    name = "Towpath"

    def values(self):
        images = Images()
        return {"images": {"pod": images.ref("pod"), "sandbox": images.ref("sandbox")}, "open": True, "places": PLACES - 1, "memory": MEMORY,
                "idle": os.environ.get("TOWPATH_IDLE", "5m"), "inboxURL": f"http://localhost:{INBOX}",
                "storage": {"class": ""},  # the volume is there already
                "substrate": {"version": VERSIONS["substrate"]}, "about": f"Substrate {VERSIONS['substrate']}, Claude Code {VERSIONS['claude']}"}

    def opm(self, *argv, **more):
        """OPM takes the cluster of ~/.kube/config by itself, so it gets a configuration that knows only this one."""
        config = STATE / "opm.cue"
        config.write_text("package config\n\nconfig: " + json.dumps({
            "registry": "opmodel.dev=ghcr.io/open-platform-model,registry.cue.works", "kubernetes": {"kubeconfig": ENV["KUBECONFIG"]}}) + "\n")
        return run("opm", *argv, "--config", config, env={**ENV, "OPM_REGISTRY": ""}, **more)

    def module(self, what, *more):
        values = STATE / "values.cue"
        values.write_text("package values\n\nvalues: " + json.dumps(self.values(), indent=2) + "\n")
        return self.opm("module", what, TOP / "module", "--name", "towpath", "--namespace", "towpath", "--values", values, *more)

    def missing(self):
        """What the manager itself misses, in its own words."""
        try:
            said = json.loads(kubectl("exec", "--namespace", "towpath", "deployment/towpath", "--container", "manager", "--", "curl", "-sS", "--max-time", "10", "http://127.0.0.1:8080/api/state"))
        except (Failed, json.JSONDecodeError):
            return ["Its page does not answer."]
        return [] if said["ready"] else [n["what"] for n in said["needs"]]

    def ok(self):
        return (all(self.values()["images"].values()) and works("kubectl", "get", "crd", "moduleinstances.opmodel.dev", env=ENV) and
                applied(self.module("build"), "opm-cli") and
                works("kubectl", "rollout", "status", "deployment/towpath", "--namespace", "towpath", "--timeout=1s", env=ENV) and not self.missing())

    def do(self):
        self.opm("controller", "install", "--crds-only")
        self.module("apply")
        kubectl("rollout", "status", "deployment/towpath", "--namespace", "towpath", "--timeout=240s", wait=300)
        try:
            until("the first start of a sandbox", lambda: not self.missing(), 300)
        except Failed as e:
            raise Failed(f"{e}. " + " ".join(self.missing()))


UP = [
    Programs(), Talos(), Registry(),
    Manifest("room for Substrate", "substrate/before.yaml"),
    Manifest("storage", "substrate/storage-here.yaml", ("wait", "job/bucket", "--namespace", "storage", "--for=condition=Complete")),
    Substrate(),
]
DEPLOY = [Images(), Space(), Towpath(), Tokens()]


# ---- the commands

def need(*tools):
    if missing := [t for t in tools if not shutil.which(t)]:
        raise Refused("These programs are needed and not here: " + ", ".join(missing))
    if "talosctl" in tools and VERSIONS["talos"] not in run("talosctl", "version", "--client", "--short"):
        raise Refused(f"talosctl must be {VERSIONS['talos']}, as the cluster")


def make(parts):
    for p in parts:
        if p.ok():
            print(f"· {p.name}: as it should be", flush=True)
            continue
        began = time.monotonic()
        print(f"· {p.name} …", flush=True)
        p.do()
        if not p.ok():
            raise Failed(f"{p.name} was made, and still differs from what it should be")
        print(f"  done in {time.monotonic() - began:.0f} s", flush=True)


def check():
    wrong = 0
    for p in UP + DEPLOY:
        try:
            fine, why = p.ok(), "is not as it should be"
        except Refused as e:
            fine, why = False, str(e)
        wrong += not fine
        print(f"{'ok ' if fine else 'NO '} {p.name}{'' if fine else ': ' + why}", flush=True)
    if not wrong:
        wrong = walls()
    return 1 if wrong else 0


# What a sandbox must reach. All else that `targets` finds must stay silent.
OPEN = ["example.com:443", "github.com:443", "registry.npmjs.org:443"]
# Nobody has this address (RFC 5737). What answers there is the gateway itself, which says no.
NOBODY = ["192.0.2.1:81", "192.0.2.1:443", "192.0.2.1:5432"]


def targets():
    """Every door in this cluster and around it, by what it belongs to."""
    def items(kind):
        return json.loads(kubectl("get", kind, "--all-namespaces", "--output", "json"))["items"]
    doors = {}
    def add(what, host, *ports):
        doors.setdefault(what, []).extend(f"{host}:{p}" for p in ports if f"{host}:{p}" not in doors.get(what, []))
    names = {"ate-system": "Substrate", "towpath": "Towpath's pod", "towpath-sandboxes": "the other sandboxes", "storage": "the storage", "kube-system": "Kubernetes", "default": "Kubernetes"}
    for s in items("services"):
        m, spec = s["metadata"], s["spec"]
        for p in spec.get("ports", []):
            if (m["name"], p["port"]) != ("kube-dns", 53):  # a sandbox asks it for names
                for host in {f"{m['name']}.{m['namespace']}.svc.cluster.local", spec.get("clusterIP")} - {"None", None, ""}:
                    add(names.get(m["namespace"], m["namespace"]), host, p["port"], 443)
    for p in items("pods"):
        space, ip = p["metadata"]["namespace"], p["status"].get("podIP")
        ports = {q["containerPort"] for c in p["spec"]["containers"] for q in c.get("ports", []) if q.get("protocol", "TCP") == "TCP"}
        if ip and not p["spec"].get("hostNetwork"):
            add(names.get(space, space), ip, *sorted((ports | {443, 80, 8080} | ({8081, 3939, 4101} if space == "towpath" else set())) - ({53} if space == "kube-system" else set())))
    for n in items("nodes"):
        for a in n["status"]["addresses"]:
            if a["type"] != "Hostname":
                add("the server", a["address"], 443, 6443, 10250, 50000, 50001, 2379)
    add("the registry", REGISTRY_ADDRESS, 5000, 443)
    add("the server's metadata", "169.254.169.254", 80, 443)
    add("this computer", SUBNET.replace("0/24", "1"), 22, 80, 443)
    add("a tailnet", "100.100.100.100", 53, 80, 443)
    return doors


def walls():
    """Tries every door from inside a sandbox, and looks there for tokens. Gives back how many walls do not hold."""
    doors, wrong = targets(), 0
    asked = json.dumps({"targets": OPEN + NOBODY + [t for some in doors.values() for t in some]})
    said = json.loads(run("kubectl", "exec", "--namespace", "towpath", "--stdin", "deployment/towpath", "--container", "manager", "--",
                          "curl", "-sS", "--max-time", "290", "-H", "Content-Type: application/json", "--data-binary", "@-", "http://127.0.0.1:8080/api/walls",
                          stdin=asked, env=ENV, wait=300))
    if "error" in said:
        print(f"NO  the walls could not be tried: {said['error']}")
        return 1
    knocks, found = {k["target"]: k for k in said["knocks"]}, said["search"]
    no = {knocks[t].get("said") for t in NOBODY}
    answers = lambda t: knocks[t]["answered"] and knocks[t]["said"] not in no
    # Substrate's control API stands on the port that the gateway needs itself. It must refuse who has no login.
    control = [t for t in knocks if answers(t) and "api.ate-system.svc" in knocks[t]["said"]]
    def line(fine, what, more=""):
        nonlocal wrong
        wrong += not fine
        print(f"{'ok ' if fine else 'NO '} from a sandbox: {what}{': ' + more if more and not fine else ''}")
    for t in OPEN:
        line(answers(t), f"{t} answers", "" if answers(t) else knocks[t].get("said", ""))
    for what, some in doors.items():
        out = [f"{t} ({knocks[t]['said'][:120]})" for t in some if answers(t) and t not in control]
        line(not out, f"{what} answers" if out else f"{what} stays silent, {len(some)} doors tried", ", ".join(out))
    for t in control:
        line("grpc-status 16, 0 bytes" in knocks[t]["said"], f"Substrate's control API lets nobody in without a login ({t})", knocks[t]["said"])
    where = " ".join(found["planted"])
    line(all(w in where for w in ("/.planted", "environment of", "memory of")), "the search for tokens finds the three that were planted", "" if where else "none")
    line(found["claude"].lower().startswith("towpath"), "Claude answers", found["claude"][:200])
    line(found["unread"] < 1 << 20, "all memory in use was searched", f"{found['unread'] >> 20} MB were not, because the sandbox has too little left")
    line(not found["found"], f"no token in {found['files']} files, {found['processes']} processes and {found['bytes'] >> 20} MB", ", ".join(found["found"]))
    return wrong


def reach():
    print(f"The page: http://localhost:{PAGE}   Ctrl+C ends this, and Towpath goes on without it", flush=True)
    while True:
        try:
            kubectl("port-forward", "--namespace", "towpath", "deployment/towpath", f"{PAGE}:8080", f"{INBOX}:8081", wait=None)
        except Failed as e:
            if "address already in use" in str(e):
                raise
        time.sleep(2)  # a new version of Towpath runs in a new pod


def down(yes):
    there = [n for n in (NODE, REGISTRY) if docker_state(n)]
    if not there and not STATE.exists():
        print("Nothing of the cluster is here")
        return 0
    print(f"This goes away: the containers {' and '.join(there) or '(none)'}, the network {NAME}, and the folder {STATE}.")
    print("Every session in this cluster is lost, with all that it did not bring out. Your tokens in " + str(CONFIG) + " stay.")
    if not yes:
        try:
            if input("Take it away? [y/N] ").strip().lower() not in ("y", "yes"):
                raise EOFError
        except EOFError:
            raise Refused("Nothing was changed")
    Talos().remove()
    shutil.rmtree(STATE)
    print("Gone")
    return 0


def main(argv):
    what, flags = (argv or [""])[0], set(argv[1:])
    if what not in ("up", "deploy", "open", "check", "down") or "--here" not in flags or flags - {"--here", "--yes"} or ("--yes" in flags and what != "down"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        if what in ("check", "down"):
            need("docker", "kubectl", "talosctl", "curl", "opm")
            return check() if what == "check" else down("--yes" in flags)
        if what == "open":
            need("kubectl")
            if not works("kubectl", "get", "deployment/towpath", "--namespace", "towpath", env=ENV):
                raise Refused("Towpath does not run here. First: towpath cluster up --here, and then: towpath cluster deploy --here")
            return reach()
        need("docker", "kubectl", "talosctl", "git", "curl", *(["opm"] if what == "deploy" else []))
        STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
        with open(STATE.parent / "here.lock", "w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Refused("Another run of this command is at work")
            if what == "deploy":
                if not Tokens().ok():
                    tokens()
                if missing := [p.name for p in UP if not p.ok()]:
                    raise Refused(f"The cluster is not ready ({', '.join(missing)}). First: towpath cluster up --here")
            make(UP if what == "up" else DEPLOY)
        return 0
    except Refused as e:
        print(e, file=sys.stderr)
        return 2
    except Failed as e:
        print(e, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        if what == "open":
            return 0
        print("Cut off. The next run goes on from here", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
