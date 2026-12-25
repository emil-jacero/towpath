package main

import (
	"context"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	ateapi "go.ate.dev/substrate/api/ateapi/v1"
	"google.golang.org/grpc"
	"google.golang.org/grpc/codes"
	"google.golang.org/grpc/status"
	"sigs.k8s.io/yaml"
)

func TestAllowTokensKeepsTheOthers(t *testing.T) {
	for _, before := range []string{"", "policies: []\n", "# none yet\npolicies:\n", "policies:\n  - atespace: a\n    allowedNamespaces: [x, y]\n", "policies:\n- {atespace: towpath, allowedNamespaces: [other]}\n"} {
		with, there, err := allowTokens(before, "towpath")
		if there || err != nil {
			t.Fatal(before, there, err)
		}
		var was, is struct {
			Policies []struct {
				Atespace          string
				AllowedNamespaces []string
			}
		}
		if err := errors.Join(yaml.Unmarshal([]byte(before), &was), yaml.Unmarshal([]byte(with), &is)); err != nil {
			t.Fatal(err)
		}
		for i, p := range was.Policies {
			if p.Atespace != is.Policies[i].Atespace || !strings.HasPrefix(strings.Join(is.Policies[i].AllowedNamespaces, " "), strings.Join(p.AllowedNamespaces, " ")) {
				t.Errorf("%q became %q", before, with)
			}
		}
		if again, there, err := allowTokens(with, "towpath"); !there || err != nil || again != with {
			t.Errorf("%q is not enough: %v", with, err)
		}
	}
	if _, _, err := allowTokens("policies: [", "towpath"); err == nil {
		t.Error("what cannot be read was replaced")
	}
}

// control stands for the API of Substrate.
type control struct {
	ateapi.ControlClient
	space, template, create error
	status                  *ateapi.ActorTemplateStatus
	made, gone              int
}

func (c *control) GetAtespace(context.Context, *ateapi.GetAtespaceRequest, ...grpc.CallOption) (*ateapi.Atespace, error) {
	return &ateapi.Atespace{}, c.space
}
func (c *control) GetActorTemplate(context.Context, *ateapi.GetActorTemplateRequest, ...grpc.CallOption) (*ateapi.ActorTemplate, error) {
	return &ateapi.ActorTemplate{Status: c.status}, c.template
}
func (c *control) CreateActorTemplate(_ context.Context, r *ateapi.CreateActorTemplateRequest, _ ...grpc.CallOption) (*ateapi.ActorTemplate, error) {
	c.made++
	return r.ActorTemplate, c.create
}

func (c *control) DeleteActorTemplate(context.Context, *ateapi.DeleteActorTemplateRequest, ...grpc.CallOption) (*ateapi.ActorTemplate, error) {
	c.gone++
	return nil, nil
}

func TestAFailedFirstStartIsTriedAgain(t *testing.T) {
	c := &control{status: &ateapi.ActorTemplateStatus{GoldenSnapshotStatus: &ateapi.GoldenSnapshotStatus{ErrorMessage: "no storage"}}}
	s := &substrate{control: c, atespace: "towpath", template: &ateapi.ActorTemplate{Metadata: &ateapi.ResourceMetadata{Name: "session-1"}}}
	for range 3 {
		if need := s.makeTemplate(t.Context()); need == nil || !strings.Contains(need.What, "no storage") {
			t.Error(need)
		}
	}
	if c.gone != 1 {
		t.Errorf("made anew %d times at once", c.gone)
	}
	s.anew = time.Now().Add(-2 * time.Minute)
	if s.makeTemplate(t.Context()); c.gone != 2 {
		t.Error("it is not tried again later")
	}
}

func TestWhatSubstrateStillHasToAllow(t *testing.T) {
	code, said := 404, "actor towpath/nobody not found"
	router := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Ate-Target-Actor") != "towpath/nobody" {
			t.Error("it asked for", r.Header.Get("Ate-Target-Actor"))
		}
		w.WriteHeader(code)
		_, _ = io.WriteString(w, said)
	}))
	defer router.Close()
	started := &ateapi.ActorTemplateStatus{GoldenSnapshotStatus: &ateapi.GoldenSnapshotStatus{GoldenTag: &ateapi.ObjectRef{Name: "x"}}}
	broken := &ateapi.ActorTemplateStatus{GoldenSnapshotStatus: &ateapi.GoldenSnapshotStatus{ErrorMessage: "ImagePull: no such image"}}
	no := func(c codes.Code) error { return status.Error(c, "no") }
	for name, c := range map[string]struct {
		control
		refused bool
		want    []string // of each need: words, and a word of its command
		made    int
	}{
		"all is there":         {control: control{status: started}},
		"no space":             {control: control{space: no(codes.PermissionDenied)}, want: []string{"no space", "create atespace towpath"}},
		"no space, no router":  {control: control{space: no(codes.NotFound)}, refused: true, want: []string{"no space", "create access-policy", "router", "patch deployment atenet-router"}},
		"it does not answer":   {control: control{space: no(codes.Unavailable)}, refused: true, want: []string{"does not answer", ""}},
		"the first start":      {control: control{template: no(codes.NotFound)}, want: []string{"first time", ""}, made: 1},
		"it still starts":      {control: control{status: &ateapi.ActorTemplateStatus{}}, want: []string{"first time", ""}},
		"it does not start":    {control: control{status: broken}, want: []string{"no such image", ""}},
		"only a viewer":        {control: control{template: no(codes.NotFound), create: no(codes.PermissionDenied)}, want: []string{"role editor", "delete access-policy"}, made: 1},
		"it refuses the image": {control: control{template: no(codes.NotFound), create: no(codes.InvalidArgument)}, want: []string{"does not take", ""}, made: 1},
	} {
		code, said = 404, "actor towpath/nobody not found"
		if c.refused {
			code, said = 403, "RBAC: access denied"
		}
		s := &substrate{control: &c.control, atespace: "towpath", template: &ateapi.ActorTemplate{Metadata: &ateapi.ResourceMetadata{Name: "session-1"}},
			router: strings.TrimPrefix(router.URL, "https://"), web: router.Client().Transport.(*http.Transport)}
		needs := s.Missing(context.Background())
		if len(needs) != len(c.want)/2 || c.made != c.control.made {
			t.Errorf("%s: %+v, made %d", name, needs, c.control.made)
			continue
		}
		for i, n := range needs {
			if !strings.Contains(n.What, c.want[2*i]) || !strings.Contains(n.Do, c.want[2*i+1]) || (n.Do == "") != (c.want[2*i+1] == "") {
				t.Errorf("%s: %+v", name, n)
			}
		}
	}
}

func TestNothingStartsBeforeAllIsThere(t *testing.T) {
	w := build(t)
	w.box.said = `[{"name":"o/r","clone":true}]`
	hole := `"certificate"`
	w.box.walls = func() string {
		return `{"knocks":[{"answered":true,"said":` + hole + `},{"answered":true,"said":"no"}]}`
	}
	missing := make(chan []Need, 1)
	missing <- []Need{{What: "a right", Do: "do it"}}
	var now []Need
	ctx, stop := context.WithCancel(context.Background())
	defer stop()
	go w.Watch(ctx, func(context.Context) []Need {
		select {
		case now = <-missing:
		default:
		}
		return now
	})
	wait := func(why string, is func([]Need, bool) bool) {
		t.Helper()
		for end := time.Now().Add(8 * time.Second); time.Now().Before(end); time.Sleep(5 * time.Millisecond) {
			if is(w.Ready()) {
				return
			}
		}
		needs, ready := w.Ready()
		t.Fatalf("%s: %+v %t", why, needs, ready)
	}
	wait("it is missing", func(n []Need, ready bool) bool { return !ready && len(n) == 1 && n[0].Do == "do it" })
	l := w.thread()
	w.are("a right is missing", map[*live]place{l: asleep})
	if s := w.state(l); s.State == Failed || s.Sandbox != "" {
		t.Errorf("%+v", s)
	}
	if _, err := w.Walls(ctx, "", "", nil); err == nil || !strings.Contains(err.Error(), "a right") {
		t.Error(err)
	}
	missing <- nil
	wait("the wall is open", func(n []Need, ready bool) bool { return ready && len(n) == 1 && n[0].Warn })
	w.turns(1)
	w.are("sessions run all the same", map[*live]place{l: working})
}
