package main

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"slices"
	"strings"
	"time"

	apierrors "k8s.io/apimachinery/pkg/api/errors"
	metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
	"k8s.io/apimachinery/pkg/apis/meta/v1/unstructured"
	"k8s.io/apimachinery/pkg/runtime/schema"
	"k8s.io/apimachinery/pkg/types"
)

// Account is a login that sessions use without seeing it. The token itself lies in a Secret, which the gateway reads and
// the manager cannot: it may only write there. So what it knows of a token is noted beside it.
type Account struct {
	Name  string    `json:"name"` // "" is the one of Claude, and else a login of GitHub
	Added time.Time `json:"added"`
	Ends  time.Time `json:"ends,omitzero"` // as GitHub says it. Zero: not known
}

type Accounts interface {
	Accounts(ctx context.Context) ([]Account, error)
	// SaveAccount puts a token in the place of the one before.
	SaveAccount(ctx context.Context, a Account, token string) error
	RemoveAccount(ctx context.Context, name string) error
}

const (
	tokensNamespace = "towpath-tokens"
	notedAccounts   = "accounts"
)

var (
	secrets    = schema.GroupVersionResource{Version: "v1", Resource: "secrets"}
	configMaps = schema.GroupVersionResource{Version: "v1", Resource: "configmaps"}
)

// secretOf is the name of its Secret, and also the key of its note. GitHub does not tell large letters from small ones,
// and an account that a company manages has a _ in it, which no Secret may have. No account has a dot.
func secretOf(account string) string {
	if account == "" {
		return "claude"
	}
	return "github-" + strings.ReplaceAll(strings.ToLower(account), "_", ".")
}

func (k *kubernetes) Accounts(ctx context.Context) ([]Account, error) {
	found, err := k.client.Resource(configMaps).Namespace(k.namespace).Get(ctx, notedAccounts, metav1.GetOptions{})
	if apierrors.IsNotFound(err) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	data, _, _ := unstructured.NestedStringMap(found.Object, "data")
	out := []Account{}
	for key, text := range data {
		var a Account
		if err := json.Unmarshal([]byte(text), &a); err != nil || secretOf(a.Name) != key {
			return nil, fmt.Errorf("the note about the account %s cannot be read", key)
		}
		out = append(out, a)
	}
	slices.SortFunc(out, func(a, b Account) int { return strings.Compare(a.Name, b.Name) })
	return out, nil
}

func (k *kubernetes) SaveAccount(ctx context.Context, a Account, token string) error {
	data := map[string]any{"token": token}
	if a.Name != "" {
		// Git wants the token in another form than the API does, and the gateway can only put words before it.
		data["basic"] = base64.StdEncoding.EncodeToString([]byte("x-access-token:" + token))
	}
	// To change a Secret one must be allowed to read it, or gets it back as the answer. So the old one is removed.
	if err := k.dropSecret(ctx, a.Name); err != nil {
		return err
	}
	_, err := k.client.Resource(secrets).Namespace(tokensNamespace).Create(ctx, &unstructured.Unstructured{Object: map[string]any{
		"apiVersion": "v1", "kind": "Secret", "metadata": map[string]any{"name": secretOf(a.Name)}, "stringData": data}}, metav1.CreateOptions{FieldManager: "towpath-page"})
	if err != nil {
		// The one before is gone, so the page must not name it any more.
		return errors.Join(fmt.Errorf("the token could not be kept, and the one before is removed. Put it in again: %w", err), k.note(context.WithoutCancel(ctx), a.Name, nil))
	}
	return k.note(ctx, a.Name, &a)
}

func (k *kubernetes) RemoveAccount(ctx context.Context, name string) error {
	if err := k.dropSecret(ctx, name); err != nil {
		return err
	}
	return k.note(ctx, name, nil)
}

func (k *kubernetes) dropSecret(ctx context.Context, account string) error {
	err := k.client.Resource(secrets).Namespace(tokensNamespace).Delete(ctx, secretOf(account), metav1.DeleteOptions{})
	if apierrors.IsNotFound(err) {
		return nil
	}
	return err
}

func (k *kubernetes) note(ctx context.Context, name string, a *Account) error {
	var text any // null takes the line away
	if a != nil {
		data, err := json.Marshal(a)
		if err != nil {
			return err
		}
		text = string(data)
	}
	all := k.client.Resource(configMaps).Namespace(k.namespace)
	body, err := json.Marshal(map[string]any{"data": map[string]any{secretOf(name): text}})
	if err != nil {
		return err
	}
	_, err = all.Patch(ctx, notedAccounts, types.MergePatchType, body, metav1.PatchOptions{FieldManager: "towpath-page"})
	if apierrors.IsNotFound(err) && a != nil {
		_, err = all.Create(ctx, &unstructured.Unstructured{Object: map[string]any{"apiVersion": "v1", "kind": "ConfigMap",
			"metadata": map[string]any{"name": notedAccounts}, "data": map[string]any{secretOf(name): text}}}, metav1.CreateOptions{FieldManager: "towpath-page"})
	}
	return err
}

var claudeToken = regexp.MustCompile(`^sk-ant-oat01-[A-Za-z0-9_-]{20,}$`)

// known finds out whose token this is. Only GitHub can be asked without cost.
func known(ctx context.Context, github, kind, token string) (Account, error) {
	a := Account{Added: time.Now().UTC().Truncate(time.Second)}
	if kind == "claude" {
		if !claudeToken.MatchString(token) {
			return a, Refused("this is not a token of a Claude subscription. `claude setup-token` makes one, and it begins with sk-ant-oat01-")
		}
		return a, nil
	}
	if token == "" || strings.ContainsFunc(token, func(r rune) bool { return r <= ' ' || r > '~' }) {
		return a, Refused("this is not a token of GitHub")
	}
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, "GET", github+"/user", nil)
	if err != nil {
		return a, err
	}
	req.Header.Set("Authorization", "Bearer "+token)
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return a, fmt.Errorf("GitHub cannot be asked whose token this is: %w", err)
	}
	defer res.Body.Close()
	if res.StatusCode == 401 {
		return a, Refused("GitHub refuses this token")
	}
	var user struct{ Login string }
	if err := json.NewDecoder(io.LimitReader(res.Body, 1<<20)).Decode(&user); err != nil || res.StatusCode != 200 || user.Login == "" {
		return a, fmt.Errorf("GitHub does not say whose token this is (%d)", res.StatusCode)
	}
	a.Name = user.Login
	for _, form := range []string{"2006-01-02 15:04:05 MST", "2006-01-02 15:04:05 -0700"} {
		if ends, err := time.Parse(form, res.Header.Get("github-authentication-token-expiration")); err == nil {
			a.Ends = ends.UTC()
		}
	}
	return a, nil
}
