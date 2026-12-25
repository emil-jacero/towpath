package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"slices"
	"strings"
	"time"

	ateapi "go.ate.dev/substrate/api/ateapi/v1"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"
	apierrors "k8s.io/apimachinery/pkg/api/errors"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/apis/meta/v1/unstructured"
	"sigs.k8s.io/yaml"
)

// Need is something that is missing around Towpath. Most of it belongs to whoever runs Substrate, so the page says what it
// is and with which command they mend it.
type Need struct {
	What string `json:"what"`
	Do   string `json:"do,omitempty"` // a command for a shell. Without one it only takes a while, or the words say more
	Warn bool   `json:"warn"`         // sessions run all the same
}

// Ready says whether sessions can run here, and what is missing.
func (m *Manager) Ready() ([]Need, bool) {
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.needs, m.ready
}

// Watch looks again and again what is missing: soon while something is, and else once in a minute.
func (m *Manager) Watch(ctx context.Context, look func(context.Context) []Need) {
	var tried time.Time // when the walls were
	var hole []Need
	m.setNeeds([]Need{{What: "Towpath is asking Substrate whether all is there."}}, false)
	for {
		turn, cancel := context.WithTimeout(ctx, 30*time.Second)
		needs := look(turn)
		cancel()
		if ctx.Err() != nil {
			return
		}
		m.setNeeds(append(slices.Clone(needs), hole...), len(needs) == 0)
		again := 24 * time.Hour // somebody may take the rule away
		if len(hole) > 0 {
			again = 5 * time.Minute
		}
		if len(needs) == 0 && (tried.IsZero() || time.Since(tried) > again) {
			switch open, err := m.reachesKubernetes(ctx); {
			case err != nil:
				if !errors.As(err, new(Refused)) { // no place is free for it now
					log.Printf("the walls were not tried: %v", err)
				}
			case open:
				tried, hole = time.Now(), []Need{{Warn: true, What: "A session can reach the inside of this cluster. Its network does not enforce NetworkPolicies, or the rule gateway-out in ate-system is missing. " +
					"Use a network that enforces them, such as Cilium or Calico."}}
			default:
				tried, hole = time.Now(), nil
			}
			m.setNeeds(hole, true)
		}
		pause := time.Minute
		if len(needs) > 0 || tried.IsZero() {
			pause = 5 * time.Second
		}
		select {
		case <-ctx.Done():
			return
		case <-time.After(pause):
		}
	}
}

func (m *Manager) setNeeds(needs []Need, ready bool) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if !slices.Equal(needs, m.needs) || ready != m.ready {
		for _, n := range needs {
			log.Printf("missing: %s", n.What)
		}
		if ready {
			log.Print("sessions can run")
		}
	}
	m.needs, m.ready = needs, ready
}

// reachesKubernetes tries from a sandbox what no sandbox may reach. The gateway itself answers for an address that nobody
// has, so the same answer means no.
func (m *Manager) reachesKubernetes(ctx context.Context) (bool, error) {
	said, err := m.try(ctx, "", "", map[string]any{"targets": []string{"kubernetes.default.svc.cluster.local:443", "192.0.2.1:443"}, "doors": true})
	if err != nil {
		return false, err
	}
	var out struct {
		Knocks []struct {
			Answered bool   `json:"answered"`
			Said     string `json:"said"`
		} `json:"knocks"`
	}
	if err := json.Unmarshal(said, &out); err != nil {
		return false, err
	}
	if len(out.Knocks) != 2 {
		return false, fmt.Errorf("the sandbox answered %q", said)
	}
	return out.Knocks[0].Answered && out.Knocks[0].Said != out.Knocks[1].Said, nil
}

// Missing says what Substrate still has to allow. It makes the template of the sandboxes itself, once it may.
func (s *substrate) Missing(ctx context.Context) (needs []Need) {
	if _, err := s.control.GetAtespace(ctx, &ateapi.GetAtespaceRequest{Atespace: &ateapi.ObjectRef{Name: s.atespace}}); err != nil {
		switch status.Code(err) {
		case codes.PermissionDenied, codes.NotFound:
			needs = append(needs, Need{What: "Substrate has no space for Towpath, or does not let Towpath work in it.",
				Do: fmt.Sprintf(`kubectl ate create atespace %s; %s`, s.atespace, s.policy())})
		default:
			return []Need{{What: "Substrate does not answer: " + status.Convert(err).Message()}}
		}
	} else if need := s.makeTemplate(ctx); need != nil {
		needs = append(needs, *need)
	}
	if err := s.routed(ctx); err != nil {
		log.Printf("the router of Substrate: %v", err)
		needs = append(needs, Need{What: "The router of Substrate does not let Towpath through to its sessions. It knows no difference between sandboxes: whoever stands on its list reaches all of this Substrate. " +
			"Who installs Substrate anew has to name Towpath there too, with --ingress-allowed-spiffe-ids.",
			Do: fmt.Sprintf(`kubectl patch deployment atenet-router --namespace ate-system --type json --patch '[{"op": "add", "path": "/spec/template/spec/containers/0/args/-", "value": "--ingress-allowed-spiffe-ids=spiffe://cluster.local/ns/%s/sa/manager"}]'`, homeNamespace)})
	}
	return needs
}

// policy is the command that lets the manager work in its space.
func (s *substrate) policy() string {
	return fmt.Sprintf(`echo '{"bindings": [{"role": "editor", "members": ["user:system:serviceaccount:%s:manager"]}]}' | kubectl ate create access-policy --atespace %s --filename -`, homeNamespace, s.atespace)
}

// makeTemplate gives nil once a sandbox can be made from it.
func (s *substrate) makeTemplate(ctx context.Context) *Need {
	is, err := s.control.GetActorTemplate(ctx, &ateapi.GetActorTemplateRequest{ActorTemplate: s.ref(s.template.GetMetadata().GetName())})
	if status.Code(err) == codes.NotFound {
		is, err = s.control.CreateActorTemplate(ctx, &ateapi.CreateActorTemplateRequest{ActorTemplate: s.template})
	}
	if status.Code(err) == codes.PermissionDenied {
		return &Need{What: "Towpath may look into its space in Substrate, and not work there. It needs the role editor in the atespace " + s.atespace + ". The command replaces the rule of that space, which is Towpath's alone.",
			Do: fmt.Sprintf(`kubectl ate delete access-policy --atespace %s; %s`, s.atespace, s.policy())}
	}
	if err != nil {
		return &Need{What: "Substrate does not take the sandbox of Towpath: " + status.Convert(err).Message()}
	}
	// Substrate starts it once and keeps that start, before the first session can use it.
	if why := is.GetStatus().GetGoldenSnapshotStatus().GetErrorMessage(); why != "" {
		// Substrate starts a template only once. What was in the way may be gone, so it gets another one.
		if time.Since(s.anew) > time.Minute {
			s.anew = time.Now()
			if _, err := s.control.DeleteActorTemplate(ctx, &ateapi.DeleteActorTemplateRequest{ActorTemplate: s.ref(s.template.GetMetadata().GetName())}); err != nil {
				log.Printf("the template that does not start: %v", err)
			}
		}
		return &Need{What: "The sandbox of Towpath does not start in Substrate. It is tried again each minute. Substrate says: " + why}
	}
	if is.GetStatus().GetGoldenSnapshotStatus().GetGoldenTag() == nil {
		return &Need{What: "The sandbox is started for the first time. That takes a minute or two."}
	}
	return nil
}

// routed asks the router for a sandbox that is not there. Who may ask hears just that.
func (s *substrate) routed(ctx context.Context) error {
	req, err := http.NewRequestWithContext(ctx, "GET", "https://sandbox/", nil)
	if err != nil {
		return err
	}
	res, err := s.Do("nobody", req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	said, _ := io.ReadAll(io.LimitReader(res.Body, 300))
	if res.StatusCode != http.StatusNotFound || !strings.Contains(string(said), "not found") {
		return fmt.Errorf("it answers %d %s", res.StatusCode, said)
	}
	return nil
}

const (
	homeNamespace      = "towpath" // Substrate knows the manager by it
	substrateNamespace = "ate-system"
	secretsRule        = "k8s-credential-provider-namespace-policy"
	secretsRuleKey     = "namespace-policy.yaml"
)

// Missing says whether the gateway may put in the tokens. The list says which secrets it reads for whom, it belongs to
// whoever runs Substrate, and others stand in it. So the command holds all that is there already.
func (k *kubernetes) Missing(ctx context.Context, atespace string) []Need {
	found, err := k.client.Resource(configMaps).Namespace(substrateNamespace).Get(ctx, secretsRule, metav1.GetOptions{})
	if apierrors.IsNotFound(err) {
		return []Need{{What: "The gateway of Substrate cannot put in any token. Substrate has to be installed with --credential-provider='{\"name\":\"k8s.io\"}'."}}
	}
	if err != nil {
		return []Need{{What: "Kubernetes does not say which tokens the gateway may put in: " + err.Error()}}
	}
	text, _, _ := unstructured.NestedString(found.Object, "data", secretsRuleKey)
	with, there, err := allowTokens(text, atespace)
	if err != nil {
		return []Need{{What: "The rule " + secretsRule + " in " + substrateNamespace + " cannot be read: " + err.Error()}}
	}
	if there {
		return nil
	}
	patch, _ := json.Marshal(map[string]any{"data": map[string]string{secretsRuleKey: with}})
	return []Need{{What: "The gateway of Substrate may not put in the tokens of Towpath. After the command it takes up to two minutes until it does.",
		Do: "kubectl patch configmap " + secretsRule + " --namespace " + substrateNamespace + " --type merge --patch '" + strings.ReplaceAll(string(patch), "'", `'\''`) + "'"}}
}

// allowTokens adds Towpath to the rule, unless it stands there.
func allowTokens(text, atespace string) (with string, there bool, err error) {
	var rule map[string]any
	if err := yaml.Unmarshal([]byte(text), &rule); err != nil {
		return "", false, err
	}
	if rule == nil {
		rule = map[string]any{}
	}
	list, _ := rule["policies"].([]any)
	for _, p := range list {
		p, _ := p.(map[string]any)
		spaces, _ := p["allowedNamespaces"].([]any)
		if p["atespace"] != atespace {
			continue
		}
		if slices.Contains(spaces, any(tokensNamespace)) {
			return text, true, nil
		}
		p["allowedNamespaces"] = append(spaces, tokensNamespace)
		out, err := yaml.Marshal(rule)
		return string(out), false, err
	}
	rule["policies"] = append(list, map[string]any{"atespace": atespace, "allowedNamespaces": []any{tokensNamespace}})
	out, err := yaml.Marshal(rule)
	return string(out), false, err
}
