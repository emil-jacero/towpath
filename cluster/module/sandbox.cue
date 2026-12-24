package towpath

// A sandbox: one session. It holds a stand-in where a token belongs, and the gateway puts the real one in on the way. The
// manager gives it a name after its content, because Substrate cannot change one that is there.
#template: {
	workerSelector: matchLabels: towpath: "sandboxes"
	containers: [{
		name:  "session"
		image: #config.images.sandbox
		env: [
			{name: "NODE_EXTRA_CA_CERTS", value: _roots},
			{name: "SSL_CERT_FILE", value: _roots},
			{name: "GIT_SSL_CAINFO", value: _roots},
		]
		wakeupProbe: httpGet: {path: "/readyz", port: 80}
		volumeMounts: [{name: "ca", mountPath: "/run/ate"}]
	}]
	resources: limits: {
		cpuMillicores: 2000
		memoryBytes:   (#config.memory - 256) * 1024 * 1024
	}
	snapshotConfig: preferredFidelity: "SNAPSHOT_FIDELITY_MEMORY"
	volumes: [{
		name: "ca"
		systemInfo: dataSources: [{trustBundle: {names: ["egress-mitm.ate.dev", "system-roots.ate.dev"], path: "trust-bundle.pem"}}]
	}]
}
_roots: "/run/ate/trust-bundle.pem"

// Every address over HTTPS. Only the ones that get a login are opened on the way.
#egress: rules: [
	{https: {
		hostnames: ["api.anthropic.com"]
		effects: replaceHeaders: [{
			header:        "Authorization"
			prefix:        "Bearer "
			credentialUri: "ate-secret://k8s.io/default/\(_tokens)/claude/token"
		}]
	}},
	{tls_passthrough: {hostnames: ["*"], ports: numbers: [443]}},
]
