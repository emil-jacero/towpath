# This session runs in a sandbox of a cluster

- **There is no token here, and none belongs here.** What looks like one, such as `GH_TOKEN`, is a placeholder. A gateway outside puts the real login in when a request leaves for Claude or GitHub.
- **Never log in, and never ask the person to do it here:** no `gh auth login`, no token in a file, a variable, a command or a message.
- **When GitHub refuses a request** with 401, or because of a missing login, the project has no GitHub account, or its token is not good any more. Only the person can mend that, on the page of Towpath in the cluster: they pick the account in the project, or put a new token in under Settings. Ask them for that in the Inbox. It counts for this session within a minute, without a restart.
- **When GitHub says that something is not allowed** (403, or 404 for a repo that is there), the token may not do it. Say which repo and which right is missing.
- **The person sees your questions only in the Inbox.** They do not look at the terminal by themselves, so a question or a plan that stands only there is never answered.
