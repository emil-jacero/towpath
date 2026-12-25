package towpath

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"

	exp "opmodel.dev/catalogs/opm/resources/v1alpha1"
)

// The namespaces have fixed names, because Substrate knows the manager by its namespace, and there is one Towpath in a
// cluster: an instance belongs into the first one.
_home:      "towpath"
_sandboxes: "towpath-sandboxes"
_tokens:    "towpath-tokens"

#components: {

	/////////////////////////////////////////////////////////////////
	//// What a person writes
	/////////////////////////////////////////////////////////////////

	objects: {
		exp.#Objects
		spec: objects: #crds
	}

	/////////////////////////////////////////////////////////////////
	//// The workers of Substrate, in which the sandboxes run
	/////////////////////////////////////////////////////////////////

	workers: {
		exp.#Objects
		spec: objects: {
			// They need more rights than a namespace gets by itself.
			(_sandboxes): {
				apiVersion: "v1"
				kind:       "Namespace"
				metadata: labels: "pod-security.kubernetes.io/enforce": "privileged"
			}
			sandboxes: {
				apiVersion: "ate.dev/v1"
				kind:       "WorkerPool"
				#scope:     "Namespaced"
				metadata: {
					namespace: _sandboxes
					labels: towpath: "sandboxes"
				}
				spec: {
					replicas:    #config.places + 2
					workerImage: "ghcr.io/agent-substrate/substrate/ateworker-gvisor:\(#config.substrate.version)"
					sandboxClasses: [{name: "gvisor"}]
					template: resources: {
						limits: {cpu: "2", memory: "\(#config.memory)Mi"}
						requests: {cpu: "250m", memory: "512Mi"}
					}
				}
			}
		}
	}

	/////////////////////////////////////////////////////////////////
	//// The rights of the manager
	/////////////////////////////////////////////////////////////////

	rights: {
		exp.#Objects

		let _manager = {kind: "ServiceAccount", name: "manager", namespace: _home}
		let _bound = {
			apiVersion: "rbac.authorization.k8s.io/v1"
			kind:       "RoleBinding"
			metadata: name: "manager"
			roleRef: {apiGroup: "rbac.authorization.k8s.io", kind: "Role", name: "manager"}
			subjects: [_manager]
		}

		spec: objects: {
			manager: {apiVersion: "v1", kind: "ServiceAccount", metadata: namespace: _home}

			// It reads and changes projects and threads, and notes what it knows of the accounts.
			"home-role": {
				apiVersion: "rbac.authorization.k8s.io/v1"
				kind:       "Role"
				metadata: {name: "manager", namespace: _home}
				rules: [
					{apiGroups: ["towpath.jacero.se"], resources: ["projects", "threads"], verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]},
					{apiGroups: ["towpath.jacero.se"], resources: ["projects/status", "threads/status"], verbs: ["get", "update", "patch"]},
					{apiGroups: [""], resources: ["configmaps"], verbs: ["create"]},
					{apiGroups: [""], resources: ["configmaps"], resourceNames: ["accounts"], verbs: ["get", "patch"]},
				]
			}
			"home-binding": _bound & {metadata: namespace: _home}

			// The tokens lie in a namespace of their own. The manager puts them in and takes them away, and can read none: not
			// even `update` or `patch` is here, because they answer with what stands there.
			(_tokens): {apiVersion: "v1", kind: "Namespace"}
			"tokens-role": {
				apiVersion: "rbac.authorization.k8s.io/v1"
				kind:       "Role"
				metadata: {name: "manager", namespace: _tokens}
				rules: [{apiGroups: [""], resources: ["secrets"], verbs: ["create", "delete"]}]
			}
			"tokens-binding": _bound & {metadata: namespace: _tokens}

			// Which secrets the gateway may read for whom. The manager looks whether its own are named there, and can only say so
			// when they are not: the list belongs to whoever runs Substrate.
			"substrate-role": {
				apiVersion: "rbac.authorization.k8s.io/v1"
				kind:       "Role"
				metadata: {name: "towpath-manager", namespace: "ate-system"}
				rules: [{apiGroups: [""], resources: ["configmaps"], resourceNames: ["k8s-credential-provider-namespace-policy"], verbs: ["get"]}]
			}
			"substrate-binding": {
				apiVersion: "rbac.authorization.k8s.io/v1"
				kind:       "RoleBinding"
				metadata: {name: "towpath-manager", namespace: "ate-system"}
				roleRef: {apiGroup: "rbac.authorization.k8s.io", kind: "Role", name: "towpath-manager"}
				subjects: [_manager]
			}
		}
	}

	/////////////////////////////////////////////////////////////////
	//// The walls
	/////////////////////////////////////////////////////////////////

	walls: {
		exp.#Objects
		spec: objects: {
			// Nobody in the cluster talks to the pod: its programs listen on loopback only.
			"nobody-in": {
				apiVersion: "networking.k8s.io/v1"
				kind:       "NetworkPolicy"
				metadata: namespace: _home
				spec: {podSelector: {}, policyTypes: ["Ingress"]}
			}
			if #config.substrate.wall {
				// Of the two neighbours that the gateway asks itself, a sandbox can knock at the control API too, because that
				// listens on 443. It lets nobody in without a login.
				"gateway-out": {
					apiVersion: "networking.k8s.io/v1"
					kind:       "NetworkPolicy"
					metadata: namespace: "ate-system"
					spec: {
						podSelector: matchLabels: app: "atenet-egress"
						policyTypes: ["Egress"]
						egress: [
							{to: [{podSelector: matchLabels: app: "ate-api-server"}], ports: [{port: 443, protocol: "TCP"}]},
							{to: [{podSelector: matchLabels: app: "k8s-credential-provider"}], ports: [{port: 50051, protocol: "TCP"}]},
							{
								to: [{
									namespaceSelector: matchLabels: "kubernetes.io/metadata.name": "kube-system"
									podSelector: matchLabels: "k8s-app":                           "kube-dns"
								}]
								ports: [{port: 53, protocol: "UDP"}, {port: 53, protocol: "TCP"}]
							},
							{to: [{ipBlock: {
								cidr: "0.0.0.0/0"
								except: ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "169.254.0.0/16", for a in #config.substrate.notReached {a}]
							}}]},
						]
					}
				}
			}
		}
	}

	/////////////////////////////////////////////////////////////////
	//// The pod: the Inbox that the person reads, and the manager with the page
	/////////////////////////////////////////////////////////////////

	pod: {
		exp.#Objects

		let _files = {
			"template.json": json.Marshal(#template)
			"egress.json":   json.Marshal(#egress)
		}
		let _env = [{name: "PLANNOTATOR_DATA_DIR", value: "/data/plannotator"}, {name: "PLANNOTATOR_INBOX_PORT", value: "3939"}]
		let _locked = {allowPrivilegeEscalation: false, capabilities: drop: ["ALL"]}

		spec: objects: {
			home: {
				apiVersion: "v1"
				kind:       "Namespace"
				metadata: {name: _home, labels: "ate.dev/api-access": "true"}
			}
			data: {
				apiVersion: "v1"
				kind:       "PersistentVolumeClaim"
				metadata: namespace: _home
				spec: {
					accessModes: ["ReadWriteOnce"]
					resources: requests: storage: #config.storage.size
					if #config.storage.class != _|_ {
						storageClassName: #config.storage.class
					}
				}
			}
			sandbox: {
				apiVersion: "v1"
				kind:       "ConfigMap"
				metadata: namespace: _home
				data: _files
			}
			towpath: {
				apiVersion: "apps/v1"
				kind:       "Deployment"
				metadata: namespace: _home
				spec: {
					selector: matchLabels: app: "towpath"
					strategy: type: "Recreate"
					template: {
						metadata: {
							labels: app: "towpath"
							// Another sandbox starts the pod anew.
							annotations: "towpath.jacero.se/sandbox": hex.Encode(sha256.Sum256(json.Marshal(_files)))
						}
						spec: {
							serviceAccountName:           "manager"
							automountServiceAccountToken: false
							// `plannotator inbox link` looks for the process of the Inbox, which runs in the other container.
							shareProcessNamespace: true
							securityContext: {runAsUser: 1001, runAsGroup: 1001, runAsNonRoot: true, fsGroup: 1001, seccompProfile: type: "RuntimeDefault"}
							initContainers: [{
								name:  "rights"
								image: #config.images.pod
								// A folder of the node belongs to root, and fsGroup does not change that for a local volume in every cluster.
								securityContext: {runAsUser: 0, runAsNonRoot: false, allowPrivilegeEscalation: false, capabilities: {drop: ["ALL"], add: ["CHOWN"]}}
								command: ["chown", "1001:1001", "/data"]
								volumeMounts: [{name: "data", mountPath: "/data"}]
							}]
							containers: [{
								name:  "inbox"
								image: #config.images.pod
								command: ["plannotator", "inbox", "--no-open", "--no-connect"]
								env:             _env
								securityContext: _locked
								resources: {requests: {cpu: "50m", memory: "256Mi"}, limits: memory: "1Gi"}
								volumeMounts: [{name: "data", mountPath: "/data"}]
							}, {
								name:  "manager"
								image: #config.images.pod
								command: [
									"manager", "-idle", #config.idle, "-places", "\(#config.places)", "-memory", "\(#config.memory)",
									if #config.open {"-open"},
									if #config.tailnet != _|_ {"-tailnet=\(#config.tailnet)"},
									if #config.tailnet != _|_ {"-owner=\(#config.owner)"},
									"-inbox-url", #config.inboxURL, "-version", #config.about,
								]
								env:             _env
								securityContext: _locked
								resources: {requests: {cpu: "50m", memory: "64Mi"}, limits: memory: "512Mi"}
								readinessProbe: {exec: command: ["curl", "-fsS", "http://127.0.0.1:8080/healthz"], periodSeconds: 5}
								volumeMounts: [
									{name: "data", mountPath: "/data"},
									{name: "substrate", mountPath: "/var/run/ate", readOnly: true},
									// Only this container gets the login to Kubernetes, and not the Inbox beside it.
									{name: "kubernetes", mountPath: "/var/run/secrets/kubernetes.io/serviceaccount", readOnly: true},
									{name: "sandbox", mountPath: "/etc/towpath", readOnly: true},
									{name: "tailnet", mountPath: "/etc/tailnet", readOnly: true},
								]
							}]
							volumes: [
								{name: "data", persistentVolumeClaim: claimName: "data"},
								{name: "sandbox", configMap: name: "sandbox"},
								{name: "tailnet", secret: {secretName: "tailnet", optional: true}},
								{name: "kubernetes", projected: sources: [
									{serviceAccountToken: {path: "token", expirationSeconds: 3600}},
									{configMap: {name: "kube-root-ca.crt", items: [{key: "ca.crt", path: "ca.crt"}]}},
									{downwardAPI: items: [{path: "namespace", fieldRef: fieldPath: "metadata.namespace"}]},
								]},
								{name: "substrate", projected: sources: [
									{serviceAccountToken: {audience: "api.ate-system.svc", path: "token", expirationSeconds: 3600}},
									{clusterTrustBundle: {signerName: "servicedns.podcert.ate.dev/identity", labelSelector: matchLabels: "podcert.ate.dev/canarying": "live", path: "ca.crt"}},
									{podCertificate: {signerName: "podidentity.podcert.ate.dev/identity", keyType: "ECDSAP256", credentialBundlePath: "credential-bundle.pem"}},
								]},
							]
						}
					}
				}
			}
		}
	}
}
