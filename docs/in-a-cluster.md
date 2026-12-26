# Towpath in a cluster

Each thread is a session of Claude Code in a sandbox of its own, on a server and not on your computer. You start it on a page, answer it in an Inbox, and open its terminal when you want to see what it does. All of this also works from a phone. No sandbox holds a token of yours.

```mermaid
flowchart LR
  YOU[You, in a browser] --> PAGE
  subgraph pod [One pod]
    PAGE[Manager and its page] --- IN[Plannotator's Inbox]
  end
  PAGE -->|starts, wakes, puts to sleep| S
  subgraph substrate [Substrate]
    S[A sandbox for each thread: Claude Code, your repos]
    G[Gateway: puts the tokens in]
  end
  S --> G --> OUT[Claude, GitHub, websites over HTTPS]
```

[Substrate](https://github.com/agent-substrate/substrate) runs the sandboxes. It can save one with its memory and wake it later, so a session that waits for you takes no place.

## Which way is yours

| You want | Do this |
| --- | --- |
| To try it on your own computer, at no cost | [A throwaway cluster](#on-your-own-computer) |
| A server that runs without your computer | [A server at Hetzner](#on-a-server-at-hetzner) |
| Towpath in a cluster that you have | [The module](../cluster/module/README.md) |

The first two use the command `towpath cluster`. When Towpath is not installed on your computer, `./installer/towpath cluster` in a clone of this repo is the same.

## On your own computer

**It needs** Linux on an Intel or AMD processor with 6 cores and 14 GB of memory to spare, and these programs: Docker that you may use without a password, git, curl, `kubectl`, `talosctl` and [`opm`](https://opmodel.dev). `talosctl` must have the version that stands in [`cluster/versions`](../cluster/versions). `opm` was tried with 1.0.0-beta.18. The command names what is missing.

1. Make a token of your Claude subscription. This opens a browser, and prints the token at the end:

   ```sh
   claude setup-token
   ```

2. Write it into `~/.config/towpath/cluster-secrets.toml`, a file that only you may read:

   ```sh
   mkdir -p ~/.config/towpath
   (umask 077; touch ~/.config/towpath/cluster-secrets.toml)
   ```

   ```toml
   claude = "…"
   github = "…"   # may be left out, see below
   ```

3. Make the cluster, and put Towpath into it:

   ```sh
   towpath cluster up --here
   towpath cluster deploy --here
   ```

   In our trials the first took four minutes and the second one and a half. The first time takes longer, because all images are fetched.

4. Open the way to it, and leave this running:

   ```sh
   towpath cluster open --here
   ```

The page is at <http://localhost:4938> and the Inbox at <http://localhost:4939>. Go on with [the first thread](#the-first-thread).

`towpath cluster down --here` takes all of it away, with the threads in it. It lists them first and waits for your yes.

**A token for GitHub** lets sessions read private repos, push branches and open pull requests. Make it on GitHub under Settings, Developer settings, Fine-grained tokens. Give it only the repos that you want to work on, with Contents and Pull requests to read and write. You can also enter it later, on the page under Settings.

## On a server at Hetzner

The same programs are needed, and `ssh`. You also need an account at [Hetzner](https://www.hetzner.com/cloud) and one at [Tailscale](https://tailscale.com), because the page is reached only through your tailnet.

1. **Hetzner.** Use a project for this alone, because its token may do everything in that project. Make an API token there with Read & Write, and S3 credentials for Object Storage.
2. **Tailscale.** Switch on MagicDNS and HTTPS in the console under DNS. Then make an auth key under Settings, Keys: reusable, ephemeral, without tags, and pre-approved if your tailnet asks for approval of new devices.
3. Write the four keys into `~/.config/towpath/cluster-secrets.toml`, beside `claude` and `github`:

   ```toml
   hetzner = "…"
   storage_key = "…"
   storage_secret = "…"
   tailscale = "tskey-auth-…"
   ```

4. Say in `~/.config/towpath/cluster.toml` what to order, and who you are:

   ```toml
   server = "cpx42"            # at least 15 GB of memory, and an Intel or AMD processor
   location = "hel1"
   owner = "ann@example.com"   # your login at Tailscale. The page answers nobody else
   ```

5. Make the server, and put Towpath into it. The first command says the price and waits for your yes:

   ```sh
   towpath cluster up
   towpath cluster deploy
   ```

From the order to the page it took seven and a half minutes in our trials. The last line is the address of the page, `https://towpath.<your tailnet>.ts.net`. The Inbox is at port 8443 there. Both work on each of your devices that is in the tailnet.

**The server costs until `towpath cluster down` has removed it,** also while it is switched off. That command lists what goes away and waits for your yes. It removes only what `towpath cluster` made.

- **When the server type is sold out,** nothing is made. Try later, or name another one.
- **The two ports for its administration** answer only the address that you gave the last command from. When your address has changed, run `up` again. It changes only that.
- **A new version of Talos, Kubernetes or Substrate** comes with `down` and `up`, and the threads go with the old server. A new version of Towpath itself needs only `deploy`.

## The commands

| Command | What it does |
| --- | --- |
| `towpath cluster up` | Makes the cluster. A second run changes nothing, and a run that was cut off is finished by the next one |
| `towpath cluster deploy` | Puts Towpath into it, in the same way |
| `towpath cluster open` | Lets this computer reach the page without a tailnet, until you press Ctrl+C |
| `towpath cluster check` | Says what differs. Then it tries from inside a sandbox what it can reach, and looks for your tokens there |
| `towpath cluster down` | Removes all that the others made |

With `--here` each is about the cluster on your computer. They end with 0 done, 1 failed, 2 refused.

## The first thread

1. **Make a project:** Projects, Add a project. It has a name, and one or more repos such as `owner/repo`. The page says of each repo whether a session can clone it and push to it. For a public repo you need no GitHub account, but then a session cannot push.
2. **Start:** Threads, pick the project and the model, write what you want to have at the end, and press Start. Your own settings of Claude Code are not in the cluster, so without a pick the session takes the model that Claude Code starts with by itself. The session gets a fresh copy of the repos and begins with the phase [Idea](what-towpath-is.md).
3. **Answer** its questions: press Answer, pick a choice in the Inbox, and then **Send** at the bottom. A choice alone is only a draft. A session sleeps after five minutes in which neither it nor you do anything there, and wakes when you open its question.
4. **Look in** with Terminal. There you also answer when the page says "asks permission". A session does not sleep while its terminal is open.
5. **Merge** its pull request on GitHub, and press Close. Its sandbox goes then, with the thread's journal, plan and evidence, and all work that was not pushed.

| The page says | What it means |
| --- | --- |
| starts | The sandbox starts, gets the repos, and runs their command for the tools. Half a minute without such a command |
| works | Claude answers, or a command of it runs |
| waits for you | A question stands in the Inbox, or your answer is not sent yet |
| waits for a place | Three sessions work already. The next one gets its turn in the order of the answers |
| asks permission | Open the terminal |
| has nothing to do, sleeps | It is done and asked nothing. Write to it in the Inbox, or open its terminal. Else press Close |
| has stopped | It never wrote to the Inbox, and may have asked something in its terminal. Open that |
| failed | The reason stands beside it. Where another try can help, there is a button for it |

**Tools for a repo:** a sandbox has git, gh, python3, Node.js and [mise](https://mise.jdx.dev). Whatever else your repo needs, a command of yours can bring at the start of each thread. Name it in [`towpath.toml`](configuration.md#cluster).

**Projects and threads are objects of Kubernetes,** `projects.towpath.jacero.se` and `threads.towpath.jacero.se` in the namespace `towpath`. A change with `kubectl` shows on the page, and the other way round. `towpath cluster` leaves your own `~/.kube/config` alone. For `kubectl` in its cluster, give this first, with `hetzner` in place of `here` for the server:

```sh
export KUBECONFIG=~/.local/share/towpath-cluster/here/kubeconfig
```

## The threads of your laptop in the same Inbox

This needs the page in your tailnet, and Plannotator on the laptop.

1. On the laptop: `plannotator inbox link --offer --tailscale`. It lets your tailnet reach the Inbox of the laptop, and prints a code that holds for 10 minutes.
2. On the page: Settings, Your other Inboxes, enter the code, and press Link.

The threads stay on the laptop and are shown only while it is awake. The laptop's own Inbox does not show the threads of the cluster.

**Whoever gets into the cluster can then read and answer the threads of your laptop,** and an answer can make an agent there do something. Leave this out if that is too much. To end it, press Unlink on the page. When your phone reaches the laptop's Inbox already, linking only saves you a second address.

This part was tried against a stand-in, and not yet with a real laptop.

## What a session can do, and what not

| | |
| --- | --- |
| **Your tokens** | They are not in the sandbox. The gateway puts them in on the way out. `check` looks for them in the files, the environment and the memory |
| **Websites** | Every one over HTTPS. So a session that was tricked by a text it read can send the code of its repos anywhere |
| **GitHub** | All that its token may do, although it never sees the token. A session never needs a login of its own: when one asks for that, pick the account in the project on the page, or put a new token in under Settings. That counts for its open threads too |
| **The cluster, other sessions, the server, your tailnet** | Closed |

**A token that may push may also merge.** The guides tell a session not to, and [a guard](guards.md) stops the usual commands for it, as on your own computer. Both protect against mistakes. A session that was tricked can get round them, and only GitHub can refuse it. Make a rule on GitHub for the main branch that takes changes only by a pull request, with an approval when somebody else can give it. Without an approval, a session could still merge its own pull request. The page warns when there is no rule.

## When something goes wrong

| What happens | What is lost |
| --- | --- |
| The server or the pod starts anew | What a session did since it last slept. When you had answered a question after that, answer it once more. Sleeping sessions go on |
| A session takes more than 3 GB of memory | The same: its sandbox breaks, and goes back to its last sleep |
| It breaks before its first sleep | All that it did not push. The button for another try begins with the idea |
| The cluster is gone | All that was not pushed |

- **After a restart of the server,** the page was back within two minutes and all questions within four, in our trials.
- **In a cluster of your own,** Substrate copies a sleeping session to the storage only after five minutes by default. A server that is lost or starts anew before that has no copy. `towpath cluster` sets 10 seconds, with `--snapshot-upload-delay=10s` at Substrate's `atelet`.
- **Making the cluster often:** a name in the tailnet gets a new certificate five times in a week at most. After that, the page has none until the week is over.
- **The first request through `open`** can fail right after a `deploy`. Load the page again.

## What it does not do

- Large work [with several parts](large-work.md). In a cluster a thread is one agent.
- Work that needs Docker inside the sandbox.
- Keep work for the time after the cluster is gone. Push what matters.
- Serve several people. One install has one owner.
- Move a thread between your computer and the cluster.
