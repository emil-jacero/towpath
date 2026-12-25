package main

import (
	"context"
	"errors"
	"reflect"
	"strings"
	"testing"
	"time"

	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/apis/meta/v1/unstructured"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/runtime/schema"
	"k8s.io/client-go/dynamic"
	standin "k8s.io/client-go/dynamic/fake"
	clienttesting "k8s.io/client-go/testing"
)

type fields = map[string]any

func object(kind, name string, spec, status fields, meta ...fields) *unstructured.Unstructured {
	m := fields{"name": name, "namespace": "towpath", "creationTimestamp": "2026-12-24T10:00:00Z"}
	for _, more := range meta {
		for k, v := range more {
			m[k] = v
		}
	}
	return &unstructured.Unstructured{Object: fields{"apiVersion": group.String(), "kind": kind, "metadata": m, "spec": spec, "status": status}}
}

func cluster(t *testing.T, objects ...runtime.Object) (*kubernetes, dynamic.Interface) {
	t.Helper()
	client := standin.NewSimpleDynamicClientWithCustomListKinds(runtime.NewScheme(), map[schema.GroupVersionResource]string{projects: "ProjectList", threads: "ThreadList"}, objects...)
	k, err := watch(t.Context(), client, "towpath")
	if err != nil {
		t.Fatal(err)
	}
	return k, client
}

func get(t *testing.T, c dynamic.Interface, kind schema.GroupVersionResource, name string) *unstructured.Unstructured {
	t.Helper()
	o, err := c.Resource(kind).Namespace("towpath").Get(t.Context(), name, metav1.GetOptions{})
	if err != nil {
		t.Fatal(err)
	}
	return o
}

func soon(t *testing.T, what string, ask func() bool) {
	t.Helper()
	for end := time.Now().Add(5 * time.Second); !ask(); time.Sleep(5 * time.Millisecond) {
		if time.Now().After(end) {
			t.Fatal("not within 5 s: " + what)
		}
	}
}

func TestProjectFromItsObject(t *testing.T) {
	k, _ := cluster(t, object("Project", "opm", fields{"account": "acme", "repos": []any{fields{"name": "acme/cli"}, fields{"name": "acme/modules", "folder": "mods"}}}, fields{}))
	got, there, err := k.Project(t.Context(), "opm")
	want := Project{Name: "opm", Version: ".0", Checked: Checked{At: time.Time{}.UTC()}, Account: "acme", Repos: []Repo{{"acme/cli", "cli"}, {"acme/modules", "mods"}}}
	if err != nil || !there || !reflect.DeepEqual(got, want) {
		t.Errorf("%+v %v %v", got, there, err)
	}
	if _, there, err := k.Project(t.Context(), "nobody"); there || err != nil {
		t.Errorf("a project that is not there: %v %v", there, err)
	}
}

func TestStatusGoesAndComesBack(t *testing.T) {
	k, c := cluster(t, object("Thread", "a", fields{"project": "opm", "idea": "Do it.", "model": "opus"}, fields{}))
	full := Status{Sandbox: "t-1", Port: 4101, Linked: true, Awake: true, State: Failed, Since: time.Date(2026, 12, 24, 11, 0, 0, 0, time.UTC),
		Step: "clone cli", Error: "no such repo", Title: "greeting", Phase: "idea", Notes: []string{"the setup failed"}}
	for _, want := range []Status{full, {State: Closed, Since: full.Since}} {
		if err := k.SaveStatus(t.Context(), "a", want); err != nil {
			t.Fatal(err)
		}
		var got []Thread
		soon(t, "the status in the copy", func() bool {
			var err error
			if got, err = k.Threads(t.Context()); err != nil {
				t.Fatal(err)
			}
			return got[0].Status.State == want.State
		})
		if !reflect.DeepEqual(got[0].Status, want) {
			t.Errorf("wrote %+v\nread  %+v", want, got[0].Status)
		}
		if got[0].Idea != "Do it." || got[0].Model != "opus" || got[0].Project != "opm" || got[0].Began.Hour() != 10 {
			t.Errorf("%+v", got[0])
		}
	}
	if s := get(t, c, threads, "a").Object["status"].(fields); s["sandbox"] != nil || s["error"] != nil {
		t.Errorf("an old value stayed: %v", s)
	}
	if err := k.SaveStatus(t.Context(), "gone", full); err != nil {
		t.Errorf("a thread that somebody removed: %v", err)
	}
}

func TestThreadIsHeldUntilItsSandboxIsGone(t *testing.T) {
	k, c := cluster(t, object("Thread", "a", fields{"project": "opm", "idea": "x"}, fields{}, fields{"finalizers": []any{"of/another"}}),
		object("Thread", "b", fields{"project": "opm", "idea": "x"}, fields{}, fields{"deletionTimestamp": "2026-12-24T10:00:00Z", "finalizers": []any{hasSandbox}}))
	all, err := k.Threads(t.Context())
	if err != nil || len(all) != 2 {
		t.Fatal(all, err)
	}
	for _, th := range all {
		if th.Closed != (th.Name == "b") {
			t.Errorf("%s: closed is %v. One that is being removed has to count as closed", th.Name, th.Closed)
		}
	}
	marks := func(n string) string { return strings.Join(get(t, c, threads, n).GetFinalizers(), " ") }
	if marks("a") != "of/another "+hasSandbox {
		t.Errorf("before it gets a sandbox: %s", marks("a"))
	}
	soon(t, "the mark in the copy", func() bool {
		o, err := k.thread.Get("a")
		return err == nil && len(o.(*unstructured.Unstructured).GetFinalizers()) == 2
	})
	for _, n := range []string{"a", "b", "gone"} {
		if err := k.Forget(t.Context(), n); err != nil {
			t.Fatal(err)
		}
	}
	if marks("a") != "of/another" || marks("b") != "" {
		t.Errorf("afterwards: %q %q", marks("a"), marks("b"))
	}
}

func TestProjectStaysWhileAThreadIsOpen(t *testing.T) {
	repos := fields{"repos": []any{fields{"name": "a/b"}}}
	going := fields{"deletionTimestamp": "2026-12-24T10:00:00Z", "finalizers": []any{hasThreads}}
	k, c := cluster(t, object("Project", "stays", repos, fields{}), object("Project", "waits", repos, fields{}, going), object("Project", "goes", repos, fields{}, going),
		object("Thread", "two", fields{"project": "waits", "idea": "x"}, fields{"state": Idle}),
		object("Thread", "one", fields{"project": "waits", "idea": "x"}, fields{}),
		object("Thread", "old", fields{"project": "goes", "idea": "x", "closed": true}, fields{"state": Closed}))
	if err := k.Tend(t.Context()); err != nil {
		t.Fatal(err)
	}
	for name, want := range map[string]string{"stays": hasThreads, "waits": hasThreads, "goes": ""} {
		if got := strings.Join(get(t, c, projects, name).GetFinalizers(), " "); got != want {
			t.Errorf("%s: %q", name, got)
		}
	}
	ready := func(name string) string {
		list, _, _ := unstructured.NestedSlice(get(t, c, projects, name).Object, "status", "conditions")
		if len(list) != 1 {
			return ""
		}
		one := list[0].(fields)
		return one["status"].(string) + " " + one["message"].(string)
	}
	if got := ready("waits"); got != "False it goes once these threads are closed: one, two" {
		t.Error(got)
	}
	if got := ready("stays"); got != "True threads can be started" {
		t.Error(got)
	}
	// What stands there already is not written again every two seconds.
	soon(t, "the copy", func() bool {
		o, err := k.projects.Get("stays")
		return err == nil && o.(*unstructured.Unstructured).Object["status"].(fields)["conditions"] != nil && len(o.(*unstructured.Unstructured).GetFinalizers()) == 1
	})
	soon(t, "the copy", func() bool {
		o, err := k.projects.Get("waits")
		return err == nil && o.(*unstructured.Unstructured).Object["status"].(fields)["conditions"] != nil
	})
	f := c.(*standin.FakeDynamicClient)
	f.ClearActions()
	if err := k.Tend(t.Context()); err != nil {
		t.Fatal(err)
	}
	for _, a := range f.Actions() {
		if a.GetVerb() == "patch" && !strings.Contains(string(patchOf(a)), `"finalizers":[]`) {
			t.Errorf("written again: %s", patchOf(a))
		}
	}
}

func patchOf(a any) []byte { return a.(interface{ GetPatch() []byte }).GetPatch() }

func TestWithoutTheObjectsItSaysSo(t *testing.T) {
	ctx, cancel := context.WithCancel(t.Context())
	cancel()
	client := standin.NewSimpleDynamicClientWithCustomListKinds(runtime.NewScheme(), map[schema.GroupVersionResource]string{projects: "ProjectList", threads: "ThreadList"})
	if _, err := watch(ctx, client, "towpath"); err == nil || !strings.Contains(err.Error(), "Was all of Towpath installed?") {
		t.Error(err)
	}
}

func TestATokenThatCouldNotBeKeptIsNotNamedAnyMore(t *testing.T) {
	k, client := cluster(t)
	a := Account{Name: "Ann_acme", Added: time.Now().UTC()}
	if err := k.SaveAccount(t.Context(), a, "one"); err != nil {
		t.Fatal(err)
	}
	// No name of a Secret may have a _ in it.
	if _, err := client.Resource(secrets).Namespace(tokensNamespace).Get(t.Context(), "github-ann.acme", metav1.GetOptions{}); err != nil {
		t.Error(err)
	}
	if all, err := k.Accounts(t.Context()); err != nil || len(all) != 1 || all[0].Name != a.Name {
		t.Error(all, err)
	}
	client.(*standin.FakeDynamicClient).PrependReactor("create", "secrets", func(clienttesting.Action) (bool, runtime.Object, error) { return true, nil, errors.New("no") })
	if err := k.SaveAccount(t.Context(), a, "two"); err == nil || !strings.Contains(err.Error(), "Put it in again") {
		t.Error(err)
	}
	if all, err := k.Accounts(t.Context()); err != nil || len(all) != 0 {
		t.Error("the page still names it:", all, err)
	}
}
