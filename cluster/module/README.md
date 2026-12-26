# Towpath as an OPM module

Puts Towpath into a Kubernetes cluster that exists already: a page and an Inbox in one pod, and each thread as a session of
Claude Code in a sandbox of its own. For a throwaway cluster on your own computer, `towpath cluster up --here` and
`towpath cluster deploy --here` do all of this by themselves.

## What must be there

- **[Substrate](https://github.com/agent-substrate/substrate) v1.1.0** in the namespace `ate-system`, installed with
  `--credential-provider='{"name":"k8s.io"}'`. It needs three features of Kubernetes that are not on by default; its own guide names them.
- **A network that enforces NetworkPolicies**, such as Cilium or Calico. Without one, a session reaches the inside of the
  cluster. The page tries it and warns.
- **[OPM](https://opmodel.dev) on your computer.** It was tried with 1.0.0-beta.18.
- **The two images** in a registry that the cluster reaches. `cluster/images/build pod <name>` and `cluster/images/build sandbox <name>`
  make them. Neither holds a token or Claude Code, which each sandbox fetches from its makers.

## Put it in

```cue
// values.cue
package values

values: {
	images: {
		pod:     "registry.example.com/towpath-pod@sha256:…"
		sandbox: "registry.example.com/towpath-sandbox@sha256:…"
	}
	open:     true
	inboxURL: "http://localhost:4939"
}
```

```sh
opm controller install --crds-only          # once in a cluster: the objects in which OPM remembers what it made
opm module apply cluster/module --name towpath --namespace towpath --values values.cue
kubectl port-forward --namespace towpath deployment/towpath 4938:8080 4939:8081
```

`opm` takes the cluster that `kubectl` takes. Name another one with `--kubeconfig` and `--context`.

When `opm` says that the kind `WorkerPool` "is not served by the cluster" and that the namespace `ate-system` is not found, Substrate
is missing. Install it, and give the second command again. Until then there is no page, because the pod waits for its
identity, which it gets from Substrate.

Then open <http://localhost:4938>. The page says what is still missing, and shows the command for it.

## What whoever runs Substrate allows

Substrate gives nobody a right by an object in Kubernetes that this module could bring. So one person who may do it gives
the command from the page. It holds only what is missing of these three:

| What | Why | What it means for others |
| --- | --- | --- |
| The atespace `towpath`, and in it the role `editor` for the manager | The manager makes the sandboxes there | Nothing: the role holds only there |
| The manager on the list of Substrate's router | It talks with its sandboxes through it | **The manager could reach every sandbox of this Substrate,** because the router knows no difference between them |
| The namespace `towpath-tokens` for that atespace, in the rule `k8s-credential-provider-namespace-policy` | The gateway puts the tokens in, so that no sandbox holds one | Nothing: what others have in the rule stays |

Whoever installs Substrate anew does this again, or names the manager there with
`--ingress-allowed-spiffe-ids=…,spiffe://cluster.local/ns/towpath/sa/manager`. The page says so within a minute.

**The module changes one thing for all who use this Substrate:** the NetworkPolicy `gateway-out` lets Substrate's gateway reach
public addresses only, and no longer the inside of the cluster. When others need that, set `substrate.wall: false`, and
make a rule of your own that keeps the sandboxes of Towpath out.

## Settings

| Setting | By default | |
| --- | --- | --- |
| `images.pod`, `images.sandbox` | | Both are needed |
| `open` | `false` | `true`: everybody who reaches the pod's loopback may use the page, as with `kubectl port-forward`. Needed without `tailnet` |
| `tailnet`, `owner` | | The name of the page in your tailnet, and the login at Tailscale of the one person whom it answers there. See below |
| `places` | `3` | How many sessions work at once. Two workers more are made: one for reading, and one that stays empty |
| `memory` | `3072` | MiB for each session |
| `idle` | `"5m"` | How long a session does nothing before it sleeps |
| `inboxURL` | | Where your browser finds the Inbox without a tailnet |
| `storage.size`, `storage.class` | `"10Gi"`, the cluster's own | For the Inbox and what the manager keeps |
| `substrate.version` | `"v1.1.0"` | The one in the cluster |
| `substrate.wall` | `true` | See above |
| `substrate.notReached` | `[]` | Public addresses that no sandbox shall reach, such as those of your servers |
| `about` | | What the page says about the versions |

There is one Towpath in a cluster, in the namespace `towpath`.

## In your tailnet

With `tailnet: "towpath"` and `owner: "ann@example.com"` the page and the Inbox are a device of their own in your
[Tailscale](https://tailscale.com) network, at `https://towpath.<your tailnet>.ts.net` and at port 8443 there. They answer that one
person on all their devices, also on the phone, and everybody else gets "belongs to somebody else". No other port of the pod is
reachable. It needs MagicDNS and HTTPS, which you switch on in Tailscale's console under DNS.

The device joins once with an auth key, which you make in the console under Settings → Keys, without tags:

```sh
read -rsp 'Auth key: ' T; printf %s "$T" | kubectl create secret generic tailnet --namespace towpath --from-file=key=/dev/stdin
```

The name stands in the public list of certificates, as for every HTTPS address of Tailscale. A new device with the same name gets a
certificate five times in a week at most.

## Take it away

```sh
opm instance delete towpath --namespace towpath
```

This ends Towpath and keeps what is yours: the projects and threads, the tokens, the disk with the Inbox, and the sleeping
sessions in Substrate. The second command above brings all of it back.

To remove everything, **with all threads and what their sessions did not bring out**, give these instead, in this order, because
the manager itself removes its sandboxes:

```sh
kubectl delete threads,projects --all --namespace towpath
opm instance delete towpath --namespace towpath --delete-data
kubectl delete namespace towpath towpath-sandboxes towpath-tokens
kubectl delete crd projects.towpath.jacero.se threads.towpath.jacero.se
```

Whoever runs Substrate then takes back what they allowed: `kubectl ate get actor-templates --atespace towpath` names what is left
there, `kubectl ate delete actor-template <name> --atespace towpath` removes each, and `kubectl ate delete atespace towpath` the
space. The entry on the router's list and the one in the rule for the tokens they remove by hand.
