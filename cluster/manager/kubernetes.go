package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"slices"
	"strings"
	"time"

	apierrors "k8s.io/apimachinery/pkg/api/errors"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/apis/meta/v1/unstructured"
	"k8s.io/apimachinery/pkg/labels"
	"k8s.io/apimachinery/pkg/runtime"
	"k8s.io/apimachinery/pkg/runtime/schema"
	"k8s.io/apimachinery/pkg/types"
	"k8s.io/client-go/dynamic"
	"k8s.io/client-go/dynamic/dynamicinformer"
	"k8s.io/client-go/rest"
	"k8s.io/client-go/tools/cache"
)

// The two objects of ../deploy/objects.yaml, as far as the manager reads them.
var (
	group    = schema.GroupVersion{Group: "towpath.jacero.se", Version: "v1alpha1"}
	projects = group.WithResource("projects")
	threads  = group.WithResource("threads")
)

type projectObject struct {
	metav1.ObjectMeta `json:"metadata"`
	Spec              struct {
		Account string `json:"account"`
		Repos   []struct {
			Name   string `json:"name"`
			Folder string `json:"folder"`
		} `json:"repos"`
	} `json:"spec"`
	Status struct {
		ObservedGeneration int64              `json:"observedGeneration"`
		Conditions         []metav1.Condition `json:"conditions"`
	} `json:"status"`
}

type threadObject struct {
	metav1.ObjectMeta `json:"metadata"`
	Spec              struct {
		Project string `json:"project"`
		Idea    string `json:"idea"`
		Model   string `json:"model"`
		Closed  bool   `json:"closed"`
	} `json:"spec"`
	Status struct {
		State   string      `json:"state"`
		Since   metav1.Time `json:"since"`
		Awake   bool        `json:"awake"`
		Phase   string      `json:"phase"`
		Title   string      `json:"title"`
		Step    string      `json:"step"`
		Error   string      `json:"error"`
		Notes   []string    `json:"notes"`
		Sandbox string      `json:"sandbox"`
		Port    int         `json:"port"`
		Linked  bool        `json:"linked"`
	} `json:"status"`
}

// Kubernetes keeps an object with one of these until the manager lets go of it. So a thread is never gone while its
// sandbox still runs, and a project never while a thread of it is open. That holds with `kubectl delete` too.
const (
	hasSandbox = "towpath.jacero.se/sandbox"
	hasThreads = "towpath.jacero.se/threads"
)

// kubernetes holds a copy of both kinds, which the cluster keeps up to date. A copy can be a moment old, so everything here
// can be done twice without harm.
type kubernetes struct {
	client           dynamic.Interface
	namespace        string
	projects, thread cache.GenericNamespaceLister
}

func newKubernetes(ctx context.Context) (Store, error) {
	config, err := rest.InClusterConfig()
	if err != nil {
		return nil, err
	}
	client, err := dynamic.NewForConfig(config)
	if err != nil {
		return nil, err
	}
	namespace, err := os.ReadFile("/var/run/secrets/kubernetes.io/serviceaccount/namespace")
	if err != nil {
		return nil, err
	}
	return watch(ctx, client, strings.TrimSpace(string(namespace)))
}

func watch(ctx context.Context, client dynamic.Interface, namespace string) (*kubernetes, error) {
	all := dynamicinformer.NewFilteredDynamicSharedInformerFactory(client, 0, namespace, nil)
	k := &kubernetes{client: client, namespace: namespace,
		projects: all.ForResource(projects).Lister().ByNamespace(namespace), thread: all.ForResource(threads).Lister().ByNamespace(namespace)}
	all.Start(ctx.Done())
	first, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	for kind, there := range all.WaitForCacheSync(first.Done()) {
		if !there {
			return nil, fmt.Errorf("the cluster does not list its %s for the manager. Was all of Towpath installed?", kind.Resource)
		}
	}
	return k, nil
}

func read[T any](from cache.GenericNamespaceLister) ([]T, error) {
	found, err := from.List(labels.Everything())
	if err != nil {
		return nil, err
	}
	out := make([]T, len(found))
	for i, o := range found {
		if err := runtime.DefaultUnstructuredConverter.FromUnstructured(o.(*unstructured.Unstructured).Object, &out[i]); err != nil {
			return nil, err
		}
	}
	return out, nil
}

func (k *kubernetes) Project(_ context.Context, name string) (Project, bool, error) {
	found, err := k.projects.Get(name)
	if apierrors.IsNotFound(err) {
		return Project{}, false, nil
	}
	if err != nil {
		return Project{}, false, err
	}
	var o projectObject
	if err := runtime.DefaultUnstructuredConverter.FromUnstructured(found.(*unstructured.Unstructured).Object, &o); err != nil {
		return Project{}, false, err
	}
	p := Project{Name: o.Name, Account: o.Spec.Account}
	for _, r := range o.Spec.Repos {
		if r.Folder == "" {
			_, r.Folder, _ = strings.Cut(r.Name, "/")
		}
		p.Repos = append(p.Repos, Repo{Name: r.Name, Folder: r.Folder})
	}
	return p, true, nil
}

func (k *kubernetes) Threads(ctx context.Context) ([]Thread, error) {
	found, err := read[threadObject](k.thread)
	if err != nil {
		return nil, err
	}
	out := make([]Thread, 0, len(found))
	for _, o := range found {
		s := o.Status
		t := Thread{
			Name: o.Name, Project: o.Spec.Project, Idea: o.Spec.Idea, Model: o.Spec.Model, Began: o.CreationTimestamp.UTC(),
			Closed: o.Spec.Closed || o.DeletionTimestamp != nil,
			Status: Status{Sandbox: s.Sandbox, Port: s.Port, Linked: s.Linked, Awake: s.Awake, State: s.State, Since: s.Since.UTC(),
				Step: s.Step, Error: s.Error, Title: s.Title, Phase: s.Phase, Notes: s.Notes},
		}
		if !t.Closed {
			// Before it gets a sandbox. Else it could be gone while nobody looks, and the sandbox would be left over.
			if err := k.hold(ctx, threads, o.ObjectMeta, hasSandbox, true); err != nil {
				return nil, err
			}
		}
		out = append(out, t)
	}
	return out, nil
}

func (k *kubernetes) SaveStatus(ctx context.Context, thread string, s Status) error {
	// What is empty has to be named too. Left out, the old value would stay.
	or := func(is bool, v any) any {
		if is {
			return v
		}
		return nil
	}
	return k.patch(ctx, threads, thread, map[string]any{"status": map[string]any{
		"state": or(s.State != "", s.State), "since": or(!s.Since.IsZero(), s.Since.UTC().Format(time.RFC3339)), "awake": s.Awake,
		"phase": or(s.Phase != "", s.Phase), "title": or(s.Title != "", s.Title), "step": or(s.Step != "", s.Step),
		"error": or(s.Error != "", s.Error), "notes": or(len(s.Notes) > 0, s.Notes), "sandbox": or(s.Sandbox != "", s.Sandbox),
		"port": or(s.Port != 0, s.Port), "linked": s.Linked,
	}}, "status")
}

func (k *kubernetes) Forget(ctx context.Context, thread string) error {
	found, err := k.thread.Get(thread)
	if apierrors.IsNotFound(err) {
		return nil
	}
	if err != nil {
		return err
	}
	var o threadObject
	if err := runtime.DefaultUnstructuredConverter.FromUnstructured(found.(*unstructured.Unstructured).Object, &o); err != nil {
		return err
	}
	return k.hold(ctx, threads, o.ObjectMeta, hasSandbox, false)
}

// Tend keeps each project as long as a thread of it is open, and says so in the project.
func (k *kubernetes) Tend(ctx context.Context) error {
	all, err := read[projectObject](k.projects)
	if err != nil {
		return err
	}
	threads, err := read[threadObject](k.thread)
	if err != nil {
		return err
	}
	open := map[string][]string{}
	for _, t := range threads {
		if t.Status.State != Closed {
			open[t.Spec.Project] = append(open[t.Spec.Project], t.Name)
		}
	}
	var errs []error
	for _, p := range all {
		ready := metav1.Condition{Type: "Ready", Status: metav1.ConditionTrue, Reason: "Ready", Message: "threads can be started"}
		switch names := open[p.Name]; {
		case p.DeletionTimestamp == nil:
			errs = append(errs, k.hold(ctx, projects, p.ObjectMeta, hasThreads, true))
		case len(names) == 0:
			errs = append(errs, k.hold(ctx, projects, p.ObjectMeta, hasThreads, false))
			continue
		default:
			slices.Sort(names)
			ready.Status, ready.Reason = metav1.ConditionFalse, "OpenThreads"
			ready.Message = "it goes once these threads are closed: " + strings.Join(names, ", ")
		}
		errs = append(errs, k.say(ctx, p, ready))
	}
	return errors.Join(errs...)
}

func (k *kubernetes) say(ctx context.Context, p projectObject, now metav1.Condition) error {
	now.ObservedGeneration, now.LastTransitionTime = p.Generation, metav1.Now()
	for _, was := range p.Status.Conditions {
		if was.Type != now.Type {
			continue
		}
		if was.Status == now.Status {
			now.LastTransitionTime = was.LastTransitionTime
		}
		if was.Status == now.Status && was.Reason == now.Reason && was.Message == now.Message && was.ObservedGeneration == now.ObservedGeneration {
			return nil
		}
	}
	return k.patch(ctx, projects, p.Name, map[string]any{"status": map[string]any{"observedGeneration": p.Generation, "conditions": []metav1.Condition{now}}}, "status")
}

// hold puts a mark on an object or takes it away.
func (k *kubernetes) hold(ctx context.Context, kind schema.GroupVersionResource, o metav1.ObjectMeta, mark string, on bool) error {
	if slices.Contains(o.Finalizers, mark) == on {
		return nil
	}
	marks := slices.DeleteFunc(slices.Clone(o.Finalizers), func(m string) bool { return m == mark })
	if on {
		marks = append(marks, mark)
	}
	// With its version, because others may have marks there too, and the whole list is written.
	err := k.patch(ctx, kind, o.Name, map[string]any{"metadata": map[string]any{"finalizers": marks, "resourceVersion": o.ResourceVersion}})
	if apierrors.IsConflict(err) {
		return nil // our copy was old. The next turn sees the new one
	}
	return err
}

func (k *kubernetes) patch(ctx context.Context, kind schema.GroupVersionResource, name string, change map[string]any, part ...string) error {
	body, err := json.Marshal(change)
	if err != nil {
		return err
	}
	_, err = k.client.Resource(kind).Namespace(k.namespace).Patch(ctx, name, types.MergePatchType, body, metav1.PatchOptions{FieldManager: "towpath-manager"}, part...)
	if apierrors.IsNotFound(err) {
		return nil // somebody removed it, and there is nothing left to say
	}
	if err != nil {
		return fmt.Errorf("%s %s: %w", kind.Resource, name, err)
	}
	return nil
}
