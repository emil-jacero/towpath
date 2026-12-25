"""The parts of `towpath cluster` that differ when the cluster is at Hetzner: the server, its firewall and the storage.

All that it makes there carries the label `towpath-cluster`, and it touches nothing without it."""
import concurrent.futures, json, os, secrets, socket, subprocess, time, tomllib, urllib.error, urllib.parse, urllib.request

LABEL, UNFINISHED, BUCKET = "towpath-cluster", "towpath-unfinished", "towpath-bucket"
NAME = "towpath"
API = "https://api.hetzner.cloud/v1"
# Hetzner's metadata, and with it all that is private, is closed to the sandboxes by the rule gateway-out.
DOORS = {"50000": "Talos", "6443": "Kubernetes"}

c = None  # cluster.py, with all that both places share


def use(cluster):
    global c
    c = cluster


def config():
    f = c.CONFIG / "cluster.toml"
    if not f.exists():
        raise c.Refused(f'{f} is not there. It holds three lines: server = "cpx42", location = "hel1", and owner = "…", your login at Tailscale')
    try:
        found = tomllib.loads(f.read_text())
    except tomllib.TOMLDecodeError as e:
        raise c.Refused(f"{f} cannot be read as TOML: {e}")
    for key in ("server", "location", "owner"):
        if not isinstance(found.get(key), str) or not found[key].strip():
            raise c.Refused(f'{f} has no line {key} = "…"')
    return found


def call(method, path, body=None):
    """Asks Hetzner. Nothing there gives {}. The token stands in no argument and no message."""
    ask = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + c.tokens("hetzner")["hetzner"], "Content-Type": "application/json"})
    for again in range(5, -1, -1):
        try:
            with urllib.request.urlopen(ask, timeout=30) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return {}
            try:
                error = json.loads(e.read())["error"]
            except (ValueError, KeyError, TypeError):
                error = {"message": f"answered {e.code}", "code": ""}
            if error["code"] in ("locked", "conflict", "rate_limit_exceeded") and again:
                time.sleep(5)
                continue
            if e.code == 401:
                raise c.Refused("Hetzner does not take the token `hetzner` in cluster-secrets.toml")
            raise c.Failed(f"Hetzner says to {method} {path}: {error['message']} ({error['code']})")
        except OSError as e:
            # What was asked for may have happened. So only a question is asked again, and the next run looks what is there.
            if method != "GET" or not again:
                raise c.Failed(f"Hetzner cannot be reached: {e}")
            time.sleep(3)


def act(path, body=None, seconds=180):
    """Asks for something that takes a while, and waits for it."""
    answer = call("POST", path, body or {})
    return waited(answer, seconds)


def waited(answer, seconds=180):
    for a in [answer.get("action"), *answer.get("next_actions", []), *answer.get("actions", [])]:
        end = time.monotonic() + seconds
        while a and a["status"] == "running":
            if time.monotonic() > end:
                raise c.Failed(f"Hetzner did not finish {a['command']} within {seconds} s")
            time.sleep(1)
            a = call("GET", f"/actions/{a['id']}").get("action")
        if a and a["status"] == "error":
            raise c.Failed(f"Hetzner could not {a['command']}: {a['error']['message']}")
    return answer


def mine(kind):
    """What we made of a kind: servers, firewalls or ssh_keys."""
    return call("GET", f"/{kind}?" + urllib.parse.urlencode({"label_selector": LABEL, "per_page": 50})).get(kind, [])


def only(kind):
    """The one of a kind that is ours, or None."""
    found = mine(kind)
    if len(found) > 1:
        raise c.Refused(f"There are {len(found)} {kind} with the label {LABEL} in this project. This command makes one, so look what they are")
    return found[0] if found else None


def address():
    server = only("servers")
    return server["public_net"]["ipv4"]["ip"] if server else ""


def own_address():
    """Where this computer comes from, as the server sees it."""
    try:
        with urllib.request.urlopen("https://1.1.1.1/cdn-cgi/trace", timeout=15) as r:
            said = dict(line.split("=", 1) for line in r.read().decode().splitlines() if "=" in line)
    except OSError as e:
        raise c.Failed(f"This computer's own address on the internet cannot be found: {e}")
    return said["ip"]


# ---- the parts of `up`

class Firewall:
    """`Server` makes it, after the yes and before the server. Without a rule for a port, Hetzner's firewall is closed."""
    name = "firewall"

    def rules(self, *more):
        here = own_address() + "/32"
        return [{"direction": "in", "protocol": "tcp", "port": p, "source_ips": [here], "description": what} for p, what in [*DOORS.items(), *more]]

    def ok(self):
        found = only("firewalls")
        key = lambda rules: sorted((r["direction"], r["protocol"], r["port"], *sorted(r["source_ips"])) for r in rules)
        return bool(found) and key(found["rules"]) == key(self.rules()) and self.stands(found)

    def stands(self, firewall):
        """Whether it stands before the server."""
        server = only("servers")
        return not server or any(f["id"] == firewall["id"] and f["status"] == "applied" for f in server["public_net"]["firewalls"])

    def do(self, *more):
        if found := only("firewalls"):
            act(f"/firewalls/{found['id']}/actions/set_rules", {"rules": self.rules(*more)})
            if not self.stands(found):
                act(f"/firewalls/{found['id']}/actions/apply_to_resources", {"apply_to": [{"type": "server", "server": {"id": only("servers")["id"]}}]})
                c.until("the firewall before the server", lambda: self.stands(found), 60)
        else:
            waited(call("POST", "/firewalls", {"name": NAME, "labels": {LABEL: ""}, "rules": self.rules(*more)}))


def where(server):
    return server["location"]["name"]


class Server:
    name = "server"

    def ok(self):
        server = only("servers")
        if server and server["server_type"]["name"] != config()["server"]:
            raise c.Refused(f"The server is a {server['server_type']['name']}, and cluster.toml says {config()['server']}. Take the cluster away first: towpath cluster down")
        if server and where(server) != config()["location"]:
            raise c.Refused(f"The server stands in {where(server)}, and cluster.toml says {config()['location']}. Take the cluster away first: towpath cluster down")
        return bool(server) and UNFINISHED not in server["labels"] and server["status"] == "running"

    def do(self):
        server = only("servers") or self.order()
        if UNFINISHED in server["labels"]:
            self.write_talos(server)
        act(f"/servers/{server['id']}/actions/poweron")

    def order(self):
        want = config()
        kind = next(iter(call("GET", "/server_types?" + urllib.parse.urlencode({"name": want["server"]}))["server_types"]), None)
        if not kind:
            raise c.Refused(f"Hetzner has no server type {want['server']}")
        if kind["architecture"] != "x86":
            raise c.Refused(f"{kind['name']} is an ARM server. The images are made for x86")
        place = next((p for p in kind["locations"] if p["name"] == want["location"]), None)
        if not place:
            raise c.Refused(f"Hetzner does not offer {kind['name']} in {want['location']}")
        if not place["available"]:
            raise c.Refused(f"{kind['name']} is sold out in {want['location']} now. Nothing was made. Try later, or name another type in cluster.toml")
        needs = c.PLACES * c.MEMORY / 1024 + 3
        if kind["memory"] < needs:
            raise c.Refused(f"{kind['name']} has {kind['memory']:.0f} GB, and Towpath needs {needs:.0f}")
        Storage().answers()
        self.agreed(kind, want["location"])
        Firewall().do()
        key = Key().make()
        firewall = only("firewalls")
        answer = waited(call("POST", "/servers", {
            "name": NAME, "server_type": kind["name"], "location": want["location"], "image": "debian-13", "start_after_create": False,
            "ssh_keys": [key], "firewalls": [{"firewall": firewall["id"]}], "public_net": {"enable_ipv4": True, "enable_ipv6": False},
            "labels": {LABEL: "", UNFINISHED: ""}}))
        return answer["server"]

    def agreed(self, kind, location):
        """Says the price, and goes on only after a yes."""
        price = call("GET", "/pricing")["pricing"]
        here = lambda prices: next(p for p in prices if p["location"] == location)
        server = here(kind["prices"])
        ip = here(next(p for p in price["primary_ips"] if p["type"] == "ipv4")["prices"])
        euro = lambda x: f"{float(x):.2f} {price['currency']}"
        print(f"  This orders at Hetzner, with {float(price['vat_rate']):.0f} % tax:\n"
              f"  - the server {kind['name']} in {location}, {kind['cores']} cores, {kind['memory']:.0f} GB: {float(server['price_hourly']['gross']):.3f} {price['currency']} an hour, at most {euro(server['price_monthly']['gross'])} a month\n"
              f"  - its address: {euro(ip['price_monthly']['gross'])} a month\n"
              f"  - a bucket. Object Storage has one price for all buckets of your account, so it costs only when you have none yet: hetzner.com/storage/object-storage\n"
              f"  It costs until `towpath cluster down` has removed it, also while it is switched off.", flush=True)
        if not c.asked("  Order it?"):
            raise c.Refused("Nothing was ordered")

    def write_talos(self, server):
        """The server starts once in Hetzner's rescue system, which writes Talos to its disk. Until that is done it carries a
        label. So a run that was cut off is taken up, and a server without the label is never written to."""
        path, key, firewall = f"/servers/{server['id']}", Key(), Firewall()
        ip = server["public_net"]["ipv4"]["ip"]
        number = key.make()
        act(path + "/actions/poweroff")
        firewall.do(("22", "the rescue system"))
        act(path + "/actions/enable_rescue", {"type": "linux64", "ssh_keys": [number]})
        act(path + "/actions/poweron")
        print("  waits for the rescue system …", flush=True)
        c.until("the start of the rescue system", lambda: key.ssh(ip, "hostname", wait=20, quiet=True) == "rescue", 300)
        print("  writes Talos to the disk …", flush=True)
        image = f"https://factory.talos.dev/image/{c.VERSIONS['talos_schematic']}/{c.VERSIONS['talos']}/hcloud-amd64.raw.xz"
        key.ssh(ip, f'set -eu; [ "$(hostname)" = rescue ]; cd /tmp; curl -fsSL -o talos.xz {image}; '
                    f'echo "{c.VERSIONS["talos_image_sha256"]}  talos.xz" | sha256sum --check --quiet; '
                    'xz -dc talos.xz | dd of=/dev/sda bs=4M conv=fsync status=none; echo written', wait=600)
        act(path + "/actions/poweroff")
        firewall.do()
        key.remove()
        labels = {k: v for k, v in server["labels"].items() if k != UNFINISHED}
        call("PUT", path, {"labels": labels})


class Key:
    """The key for the rescue system. It lives only while Talos is written."""

    def make(self):
        self.remove()
        f = c.STATE / "rescue-key"
        c.run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "towpath-cluster", "-f", f)
        return call("POST", "/ssh_keys", {"name": NAME + "-rescue", "labels": {LABEL: ""}, "public_key": f.with_suffix(".pub").read_text().strip()})["ssh_key"]["id"]

    def remove(self):
        for k in mine("ssh_keys"):
            call("DELETE", f"/ssh_keys/{k['id']}")
        for f in ("rescue-key", "rescue-key.pub"):
            (c.STATE / f).unlink(missing_ok=True)

    def ssh(self, ip, script, wait, quiet=False):
        # The server is new, so nobody knows its key. Nothing secret goes there.
        try:
            return c.run("ssh", "-i", c.STATE / "rescue-key", "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-F", "/dev/null",
                         "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR", f"root@{ip}", script, wait=wait).strip()
        except c.Failed:
            if quiet:
                return ""
            raise


class Talos:
    name = "Kubernetes on Talos"

    def mark(self):
        return c.digest(c.TOP / "talos/node.yaml", c.TOP / "talos/hetzner.yaml", more=c.VERSIONS["talos"] + c.VERSIONS["kubernetes"])

    def talosctl(self, *argv, **more):
        ip = address()
        return c.run("talosctl", *argv, "--nodes", ip, "--endpoints", ip, env=c.ENV, **more)

    def answers(self):
        return c.works("kubectl", "get", "--raw", "/readyz", "--request-timeout=5s", env=c.ENV)

    def ok(self):
        made = c.remembered("talos")
        if made and made != self.mark():
            raise c.Refused("The cluster was made with other settings of Talos. Take it away first: towpath cluster down")
        return bool(made) and self.answers()

    def config(self, ip, made):
        # Its secrets go straight to Talos. As user data of the server they would lie in Hetzner's metadata.
        c.run("talosctl", "gen", "config", NAME, f"https://{ip}:6443", "--kubernetes-version", c.VERSIONS["kubernetes"], "--install-disk", "/dev/sda",
              "--config-patch-control-plane", f"@{c.TOP / 'talos/node.yaml'}", "--config-patch-control-plane", f"@{c.TOP / 'talos/hetzner.yaml'}",
              "--with-docs=false", "--with-examples=false", "--output-types", "controlplane,talosconfig", "--output", made, "--force", env=c.ENV)
        (made / "controlplane.yaml").chmod(0o600)
        (made / "talosconfig").replace(c.ENV["TALOSCONFIG"])

    def do(self):
        if c.remembered("talos"):  # the server has just been started
            c.until("the answer of Kubernetes", self.answers, 300)
            return
        ip, made = address(), c.STATE / "machine"
        if not (made / "controlplane.yaml").exists() or c.remembered("talos-for") != ip:
            self.config(ip, made)
            c.remember("talos-for", ip)
        knows_us = lambda: c.works("talosctl", "version", "--nodes", ip, "--endpoints", ip, env=c.ENV, wait=20)
        waits = lambda: c.works("talosctl", "get", "machinestatus", "--insecure", "--nodes", ip, env=c.ENV, wait=20)
        c.until("the start of Talos", lambda: knows_us() or waits(), 300)
        if not knows_us():
            c.run("talosctl", "apply-config", "--insecure", "--nodes", ip, "--file", made / "controlplane.yaml", env=c.ENV)
            c.until("the new start of Talos", knows_us, 300)

        def begun():
            try:
                self.talosctl("bootstrap", wait=30)
            except c.Failed as e:
                return "AlreadyExists" in str(e)
            return True
        c.until("the begin of the cluster", begun, 180)
        c.until("the login to Kubernetes", lambda: c.works("talosctl", "kubeconfig", c.ENV["KUBECONFIG"], "--force", "--merge=false", "--nodes", ip, "--endpoints", ip, env=c.ENV, wait=30), 180)
        c.until("the answer of Kubernetes", self.answers, 300)
        c.until("the node", lambda: c.works("kubectl", "wait", "node", "--all", "--for=condition=Ready", "--timeout=5s", env=c.ENV), 300)
        c.remember("talos", self.mark())


class Storage:
    """A bucket of our own, for the sessions that sleep. The name of a bucket is taken once in all of Hetzner."""
    name = "storage"

    def bucket(self):
        server = only("servers")
        return server["labels"].get(BUCKET, "") if server else ""

    def values(self):
        t = c.tokens("storage_key", "storage_secret")
        server = only("servers")
        place = where(server) if server else config()["location"]  # the bucket was made beside the server, whatever the config says by now
        return dict(bucket=self.bucket(), endpoint=f"https://{place}.your-objectstorage.com", region=place, key=t["storage_key"], secret=t["storage_secret"])

    def ok(self):
        return bool(self.bucket()) and c.Bucket(self.values()).ok()

    def do(self):
        if not self.bucket():
            server = only("servers")
            call("PUT", f"/servers/{server['id']}", {"labels": server["labels"] | {BUCKET: "towpath-" + secrets.token_hex(6)}})
        c.Bucket(self.values()).do()

    def aws(self, *argv, **more):
        v = self.values()
        login = {"AWS_ACCESS_KEY_ID": v["key"], "AWS_SECRET_ACCESS_KEY": v["secret"], "AWS_REGION": v["region"], "AWS_ENDPOINT_URL": v["endpoint"]}
        return c.run("docker", "run", "--rm", *(x for k in login for x in ("--env", k)), c.VERSIONS["aws_image"], *argv, env=login, **more)

    def names(self):
        return self.aws("s3api", "list-buckets", "--query", "Buckets[].Name", "--output", "text").split()

    def answers(self):
        """Before anything is ordered."""
        try:
            self.names()
        except c.Failed as e:
            raise c.Refused(f"The storage at {self.values()['endpoint']} does not answer to `storage_key` and `storage_secret`. Nothing was made. "
                            f"The keys must belong to the same project, and not every location of Hetzner has Object Storage. It says: {e}")

    def remove(self):
        """Empties the bucket and removes it."""
        v, aws = self.values(), self.aws
        there = lambda: v["bucket"] in self.names()
        if there():
            aws("s3", "rm", "--recursive", "--only-show-errors", f"s3://{v['bucket']}", wait=1800)
            aws("s3", "rb", f"s3://{v['bucket']}")
            if there():
                raise c.Failed(f"The bucket {v['bucket']} is still there")


class Registry:
    """In the cluster, because our images are not public yet. This computer reaches it only while it brings an image."""
    name = "registry for our images"
    manifest = "substrate/registry.yaml"

    def part(self):
        return c.Manifest(self.name, self.manifest, ("rollout", "status", "deployment/registry", "--namespace", "registry"))

    def ok(self):
        return self.part().ok()

    def do(self):
        self.part().do()


class Door:
    """Lets this computer reach the registry, for as long as it stands open."""

    def __enter__(self):
        if self.answers():
            raise c.Refused(f"Something else answers at {c.IMAGES} on this computer")
        self.forward = subprocess.Popen(["kubectl", "port-forward", "--namespace", "registry", "service/registry", c.IMAGES.split(":")[1] + ":5000"],
                                        env={**os.environ, **c.ENV}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            c.until("the way to the registry", self.answers, 30)
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_):
        self.forward.terminate()
        self.forward.wait()

    def answers(self):
        return c.works("curl", "-fsS", "--max-time", "5", f"http://{c.IMAGES}/v2/")


# ---- check

# What Talos, Kubernetes, Substrate and we listen on, and what others often try.
USUAL = [21, 22, 25, 53, 80, 111, 179, 443, 2379, 2380, 3939, 4101, 4240, 5000, 5432, 6443, 8080, 8081, 8443, 9000, 9090, 9100, 10248, 10249, 10250, 10256, 10257, 10259, 50000, 50001]


def outside(ports=USUAL):
    """The ports of the server that answer this computer, besides the two that are open to it alone. That nobody else gets
    these two is what `Firewall` compares."""
    ip = address()
    def answers(port):
        try:
            socket.create_connection((ip, port), timeout=3).close()
            return True
        except ConnectionRefusedError:
            return True  # nobody listens, but the firewall let it through
        except OSError:
            return False
    with concurrent.futures.ThreadPoolExecutor(256) as many:
        return [p for p, yes in zip(ports, many.map(answers, ports)) if yes and str(p) not in DOORS]


# ---- down

def there():
    """What `down` would remove, in words."""
    out = []
    if s := only("servers"):
        out.append(f"the server {s['name']} ({s['server_type']['name']}, {s['public_net']['ipv4']['ip']}) with its disk and its address")
        if b := s["labels"].get(BUCKET):
            out.append(f"the bucket {b} with all sleeping sessions")
    out += [f"the firewall {f['name']}" for f in mine("firewalls")] + [f"the key {k['name']}" for k in mine("ssh_keys")]
    return out


def remove():
    server = only("servers")
    if server:
        act(f"/servers/{server['id']}/actions/poweroff")
        if server["labels"].get(BUCKET):
            Storage().remove()  # before the server, because its label is the only place that knows the name
        waited(call("DELETE", f"/servers/{server['id']}"))
        c.until("the end of the server", lambda: not only("servers"), 120)
    for f in mine("firewalls"):
        call("DELETE", f"/firewalls/{f['id']}")
    Key().remove()
    if left := there():
        raise c.Failed("Still there: " + ", ".join(left))
