package main

import (
	"context"
	"crypto/tls"
	"crypto/x509"
	"errors"
	"fmt"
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
	Create(ctx context.Context, name string) error
	// Wake comes back when the sandbox runs. It gives errFull when there is no room.
	Wake(ctx context.Context, name string) error
	Sleep(ctx context.Context, name string) error
	Delete(ctx context.Context, name string) error
	// Awake names the sandboxes that run.
	Awake(ctx context.Context) (map[string]bool, error)
	// Do sends a request to a sandbox. Ask only one that is awake: Substrate wakes a sleeping one for any request.
	Do(name string, r *http.Request) (*http.Response, error)
}

type substrate struct {
	control            ateapi.ControlClient
	atespace, template string
	egress             *ateapi.EgressPolicy
	router             string
	web                *http.Transport
}

// newSubstrate logs in with the files that Kubernetes puts into the pod: ca.crt, token and credential-bundle.pem. It
// renews them, so they are read again for each connection.
func newSubstrate(dir, atespace, template, egressFile string) (*substrate, error) {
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
	data, err := os.ReadFile(egressFile)
	if err != nil {
		return nil, err
	}
	policy := &ateapi.EgressPolicy{}
	if err := protojson.Unmarshal(data, policy); err != nil {
		return nil, fmt.Errorf("%s: %w", egressFile, err)
	}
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

type tokenFile string

func (t tokenFile) GetRequestMetadata(context.Context, ...string) (map[string]string, error) {
	data, err := os.ReadFile(string(t))
	return map[string]string{"authorization": "Bearer " + strings.TrimSpace(string(data))}, err
}
func (tokenFile) RequireTransportSecurity() bool { return true }

func (s *substrate) ref(name string) *ateapi.ObjectRef {
	return &ateapi.ObjectRef{Atespace: s.atespace, Name: name}
}

func (s *substrate) Create(ctx context.Context, name string) error {
	_, err := s.control.CreateActor(ctx, &ateapi.CreateActorRequest{Actor: &ateapi.Actor{
		Metadata: &ateapi.ResourceMetadata{Atespace: s.atespace, Name: name}, ActorTemplate: s.ref(s.template)}})
	if err != nil {
		return err
	}
	// Without a policy of its own a sandbox reaches nothing at all.
	policy := proto.Clone(s.egress).(*ateapi.EgressPolicy)
	policy.Metadata = &ateapi.ResourceMetadata{Atespace: s.atespace, Name: "default"}
	if _, err = s.control.CreateActorEgressPolicy(ctx, &ateapi.CreateActorEgressPolicyRequest{Actor: s.ref(name), EgressPolicy: policy}); err != nil {
		return errors.Join(err, s.Delete(context.WithoutCancel(ctx), name))
	}
	return nil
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

func (s *substrate) Delete(ctx context.Context, name string) error {
	_, err := s.control.DeleteActor(ctx, &ateapi.DeleteActorRequest{Actor: s.ref(name)})
	if status.Code(err) == codes.NotFound {
		return nil
	}
	return err
}

func (s *substrate) Awake(ctx context.Context) (map[string]bool, error) {
	awake, page := map[string]bool{}, ""
	for {
		list, err := s.control.ListActors(ctx, &ateapi.ListActorsRequest{Atespace: s.atespace, Options: &ateapi.ListOptions{PageToken: page}})
		if err != nil {
			return nil, err
		}
		for _, a := range list.GetActors() {
			if a.GetStatus().GetState() == ateapi.ActorState_ACTOR_STATE_RUNNING {
				awake[a.GetMetadata().GetName()] = true
			}
		}
		if page = list.GetNextPageToken(); page == "" {
			return awake, nil
		}
	}
}

func (s *substrate) Do(name string, r *http.Request) (*http.Response, error) {
	r = r.Clone(r.Context())
	r.URL.Scheme, r.URL.Host, r.Host, r.RequestURI = "https", s.router, "", ""
	r.Header.Set("ate-target-actor", s.atespace+"/"+name)
	return s.web.RoundTrip(r)
}
