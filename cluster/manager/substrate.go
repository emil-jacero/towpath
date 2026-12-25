package main

import (
	"context"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/hex"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"

	ateapi "go.ate.dev/substrate/api/ateapi/v1"
	"google.golang.org/grpc"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/credentials"
	"google.golang.org/grpc/status"
	"google.golang.org/protobuf/encoding/protojson"
	"google.golang.org/protobuf/proto"
)

// errFull says that no place is free for a sandbox now.
var errFull = errors.New("no place is free")

// Sandboxes is all that the manager wants from the cluster. Substrate does it, and a stand-in in the tests.
type Sandboxes interface {
	// Create makes one that sleeps. Its calls to GitHub get the token of the account, when one is named.
	Create(ctx context.Context, name, account string) error
	// Act lets one that is there act as another account, or as none.
	Act(ctx context.Context, name, account string) error
	// Wake comes back when the sandbox runs. It gives errFull when there is no room.
	Wake(ctx context.Context, name string) error
	Sleep(ctx context.Context, name string) error
	Revert(ctx context.Context, name string) error
	Delete(ctx context.Context, name string) error
	// Look says of each sandbox what it does.
	Look(ctx context.Context) (map[string]Found, error)
	// Do sends a request to a sandbox. Ask only one that is awake: Substrate wakes a sleeping one for any request.
	Do(name string, r *http.Request) (*http.Response, error)
}

// Found is a sandbox as Substrate has it. One that was to fall asleep or to wake can stay halfway, when the one who asked
// was cut off. It holds its place then, and goes on once it is asked again.
type Found struct {
	Is    int
	Why   string // with what words it broke
	Saved bool   // a sleep of this session is in the storage, and not only on the server
}

const (
	sleeps = iota
	runs
	fallsAsleep
	wakesUp
	broken
)

type substrate struct {
	control  ateapi.ControlClient
	atespace string
	template *ateapi.ActorTemplate
	egress   *ateapi.EgressPolicy
	router   string
	web      *http.Transport
	anew     time.Time // when the template was made anew, because its first start had failed
}

// newSubstrate logs in with the files that Kubernetes puts into the pod: ca.crt, token and credential-bundle.pem. It
// renews them, so they are read again for each connection.
func newSubstrate(dir, atespace, sandbox string) (*substrate, error) {
	roots := func() (*x509.CertPool, error) {
		pem, err := os.ReadFile(filepath.Join(dir, "ca.crt"))
		pool := x509.NewCertPool()
		if err == nil && !pool.AppendCertsFromPEM(pem) {
			err = errors.New("ca.crt holds no certificate")
		}
		return pool, err
	}
	pool, err := roots()
	if err != nil {
		return nil, err
	}
	conn, err := grpc.NewClient("dns:///api.ate-system.svc:443",
		grpc.WithTransportCredentials(credentials.NewTLS(&tls.Config{RootCAs: pool, ServerName: "api.ate-system.svc"})),
		grpc.WithPerRPCCredentials(tokenFile(filepath.Join(dir, "token"))),
		grpc.WithDefaultServiceConfig(`{"loadBalancingConfig":[{"round_robin":{}}]}`))
	if err != nil {
		return nil, err
	}
	policy, template := &ateapi.EgressPolicy{}, &ateapi.ActorTemplate{}
	if _, err := readInto(filepath.Join(sandbox, "egress.json"), policy); err != nil {
		return nil, err
	}
	data, err := readInto(filepath.Join(sandbox, "template.json"), template)
	if err != nil {
		return nil, err
	}
	// Substrate cannot change a template, so each content has a name of its own.
	sum := sha256.Sum256(data)
	template.Metadata = &ateapi.ResourceMetadata{Atespace: atespace, Name: "session-" + hex.EncodeToString(sum[:5])}
	bundle := filepath.Join(dir, "credential-bundle.pem")
	return &substrate{
		control: ateapi.NewControlClient(conn), atespace: atespace, template: template, egress: policy,
		router: "atenet-router.ate-system.svc",
		web: &http.Transport{
			TLSClientConfig: &tls.Config{RootCAs: pool, GetClientCertificate: func(*tls.CertificateRequestInfo) (*tls.Certificate, error) {
				c, err := tls.LoadX509KeyPair(bundle, bundle)
				return &c, err
			}},
			IdleConnTimeout: 90 * time.Second,
		},
	}, nil
}

func readInto(file string, into proto.Message) ([]byte, error) {
	data, err := os.ReadFile(file)
	if err == nil {
		if err = protojson.Unmarshal(data, into); err != nil {
			err = fmt.Errorf("%s: %w", file, err)
		}
	}
	return data, err
}

type tokenFile string

func (t tokenFile) GetRequestMetadata(context.Context, ...string) (map[string]string, error) {
	data, err := os.ReadFile(string(t))
	return map[string]string{"authorization": "Bearer " + strings.TrimSpace(string(data))}, err
}
func (tokenFile) RequireTransportSecurity() bool { return true }

func (s *substrate) ref(name string) *ateapi.ObjectRef {
	return &ateapi.ObjectRef{Atespace: s.atespace, Name: name}
}

// gitHubRules put the token of an account in on the way to GitHub. Git sends a login of name and password, the API a token.
const gitHubRules = `{"rules": [
  {"https": {"hostnames": ["github.com"], "effects": {"replaceHeaders": [
    {"header": "Authorization", "prefix": "Basic ", "credentialUri": "ate-secret://k8s.io/default/SECRET/basic"}]}}},
  {"https": {"hostnames": ["api.github.com"], "effects": {"replaceHeaders": [
    {"header": "Authorization", "prefix": "Bearer ", "credentialUri": "ate-secret://k8s.io/default/SECRET/token"}]}}}
]}`

func (s *substrate) Create(ctx context.Context, name, account string) error {
	_, err := s.control.CreateActor(ctx, &ateapi.CreateActorRequest{Actor: &ateapi.Actor{
		Metadata: &ateapi.ResourceMetadata{Atespace: s.atespace, Name: name}, ActorTemplate: s.ref(s.template.GetMetadata().GetName())}})
	if err != nil {
		return err
	}
	// Without a policy of its own a sandbox reaches nothing at all.
	policy, err := s.policyFor(account)
	if err == nil {
		_, err = s.control.CreateActorEgressPolicy(ctx, &ateapi.CreateActorEgressPolicyRequest{Actor: s.ref(name), EgressPolicy: policy})
	}
	if err != nil {
		return errors.Join(err, s.Delete(context.WithoutCancel(ctx), name))
	}
	return nil
}

func (s *substrate) policyFor(account string) (*ateapi.EgressPolicy, error) {
	policy := proto.Clone(s.egress).(*ateapi.EgressPolicy)
	if account != "" {
		rules := &ateapi.EgressPolicy{}
		if err := protojson.Unmarshal([]byte(strings.ReplaceAll(gitHubRules, "SECRET", tokensNamespace+"/"+secretOf(account))), rules); err != nil {
			return nil, err
		}
		policy.Rules = append(rules.Rules, policy.Rules...)
	}
	policy.Metadata = &ateapi.ResourceMetadata{Atespace: s.atespace, Name: "default"}
	return policy, nil
}

func (s *substrate) Act(ctx context.Context, name, account string) error {
	policy, err := s.policyFor(account)
	if err != nil {
		return err
	}
	is, err := s.control.GetActorEgressPolicy(ctx, &ateapi.GetActorEgressPolicyRequest{Actor: s.ref(name), Name: "default"})
	if err != nil {
		return err
	}
	policy.Metadata = is.GetMetadata() // Substrate replaces one only when its number is given
	if proto.Equal(is, policy) {
		return nil
	}
	_, err = s.control.UpdateActorEgressPolicy(ctx, &ateapi.UpdateActorEgressPolicyRequest{Actor: s.ref(name), EgressPolicy: policy})
	if err == nil {
		log.Printf("%s acts as %q on GitHub now", name, account)
	}
	return err
}

func (s *substrate) Wake(ctx context.Context, name string) error {
	_, err := s.control.ResumeActor(ctx, &ateapi.ResumeActorRequest{Actor: s.ref(name)})
	if status.Code(err) == codes.ResourceExhausted {
		return errFull
	}
	return err
}

func (s *substrate) Sleep(ctx context.Context, name string) error {
	_, err := s.control.SuspendActor(ctx, &ateapi.SuspendActorRequest{Actor: s.ref(name)})
	return err
}

// Revert takes a broken sandbox back to the last sleep that is in the storage. Substrate wakes none that is broken.
func (s *substrate) Revert(ctx context.Context, name string) error {
	_, err := s.control.RevertActor(ctx, &ateapi.RevertActorRequest{Actor: s.ref(name)})
	return err
}

func (s *substrate) Delete(ctx context.Context, name string) error {
	_, err := s.control.DeleteActor(ctx, &ateapi.DeleteActorRequest{Actor: s.ref(name)})
	if status.Code(err) == codes.NotFound {
		return nil
	}
	return err
}

func (s *substrate) Look(ctx context.Context) (map[string]Found, error) {
	found, page := map[string]Found{}, ""
	for {
		list, err := s.control.ListActors(ctx, &ateapi.ListActorsRequest{Atespace: s.atespace, Options: &ateapi.ListOptions{PageToken: page}})
		if err != nil {
			return nil, err
		}
		for _, a := range list.GetActors() {
			f := Found{Is: sleeps}
			switch a.GetStatus().GetState() {
			case ateapi.ActorState_ACTOR_STATE_RUNNING:
				f.Is = runs
			case ateapi.ActorState_ACTOR_STATE_SUSPENDING:
				f.Is = fallsAsleep
			case ateapi.ActorState_ACTOR_STATE_RESUMING:
				f.Is = wakesUp
			case ateapi.ActorState_ACTOR_STATE_CRASHED:
				f = Found{Is: broken, Why: a.GetStatus().GetCrash().GetMessage()}
			}
			for _, copied := range a.GetStatus().GetSnapshots() {
				// The first one belongs to the template: there no session has begun yet.
				if copied.GetOwner() == ateapi.SnapshotOwner_SNAPSHOT_OWNER_ACTOR && copied.GetDurableSnapshot().GetState() == ateapi.SnapshotStorageState_SNAPSHOT_STORAGE_STATE_COMPLETED {
					f.Saved = true
				}
			}
			found[a.GetMetadata().GetName()] = f
		}
		if page = list.GetNextPageToken(); page == "" {
			return found, nil
		}
	}
}

func (s *substrate) Do(name string, r *http.Request) (*http.Response, error) {
	r = r.Clone(r.Context())
	r.URL.Scheme, r.URL.Host, r.Host, r.RequestURI = "https", s.router, "", ""
	r.Header.Set("ate-target-actor", s.atespace+"/"+name)
	return s.web.RoundTrip(r)
}
