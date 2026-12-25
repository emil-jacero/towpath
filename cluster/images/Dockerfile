# The two images of Towpath in a cluster, built from the top folder of the repo:
#   sandbox   what a session runs in. Claude Code is not in it, because it may not be passed on: `inside` fetches it
#   pod       the manager, and the Inbox that the person reads
ARG GO
ARG DEBIAN
ARG NODE
FROM ${GO} AS programs
WORKDIR /src
COPY cluster/go.mod cluster/go.sum ./
RUN go mod download
COPY cluster/inside inside
COPY cluster/manager manager
RUN CGO_ENABLED=0 go build -trimpath -ldflags=-s -o /out/ ./inside ./manager

# Git can ask Towpath's guard only from 2.54 on, and Debian has an older one.
FROM ${DEBIAN} AS git
ARG GIT
ARG GIT_SHA256
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates curl gcc libc6-dev libcurl4-openssl-dev \
    libexpat1-dev libssl-dev make xz-utils zlib1g-dev > /dev/null
RUN curl -fsSL --retry 3 --retry-all-errors "https://mirrors.edge.kernel.org/pub/software/scm/git/git-${GIT}.tar.xz" -o /git.tar.xz \
 && echo "${GIT_SHA256}  /git.tar.xz" | sha256sum -c --quiet && mkdir /src && tar xf /git.tar.xz -C /src --strip-components=1 \
 && make -C /src -s -j"$(nproc)" prefix=/usr/local NO_GETTEXT=1 NO_PERL=1 NO_PYTHON=1 NO_RUST=1 NO_TCLTK=1 INSTALL_SYMLINKS=1 DESTDIR=/out install > /dev/null

FROM ${DEBIAN} AS plannotator
ARG PLANNOTATOR
ARG PLANNOTATOR_SHA256
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates curl > /dev/null
RUN curl -fsSL --retry 3 --retry-all-errors "https://github.com/backnotprop/plannotator/releases/download/v${PLANNOTATOR}/plannotator-linux-x64" -o /plannotator \
 && echo "${PLANNOTATOR_SHA256}  /plannotator" | sha256sum -c --quiet && chmod 755 /plannotator

# The one of Debian is too old for `gh pr edit`.
FROM ${DEBIAN} AS gh
ARG GH
ARG GH_SHA256
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates curl > /dev/null
RUN curl -fsSL --retry 3 --retry-all-errors "https://github.com/cli/cli/releases/download/v${GH}/gh_${GH}_linux_amd64.tar.gz" -o /gh.tar.gz \
 && echo "${GH_SHA256}  /gh.tar.gz" | sha256sum -c --quiet && tar xf /gh.tar.gz -C / --strip-components=1 "gh_${GH}_linux_amd64/bin/gh"

# With it, the setup of a repo can fetch tools such as Go or Task without being root.
FROM ${DEBIAN} AS mise
ARG MISE
ARG MISE_SHA256
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates curl xz-utils > /dev/null
RUN curl -fsSL --retry 3 --retry-all-errors "https://github.com/jdx/mise/releases/download/${MISE}/mise-${MISE}-linux-x64.tar.xz" -o /mise.tar.xz \
 && echo "${MISE_SHA256}  /mise.tar.xz" | sha256sum -c --quiet && tar xf /mise.tar.xz -C / mise/bin/mise

# The terminal. The program runs in the sandbox, and the files that a browser loads for it come from the pod.
FROM ${DEBIAN} AS gotty
ARG GOTTY
ARG GOTTY_SHA256
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates curl > /dev/null
RUN curl -fsSL --retry 3 --retry-all-errors "https://github.com/sorenisanerd/gotty/releases/download/${GOTTY}/gotty_${GOTTY}_linux_amd64.tar.gz" -o /gotty.tar.gz \
 && echo "${GOTTY_SHA256}  /gotty.tar.gz" | sha256sum -c --quiet && tar xf /gotty.tar.gz -C /usr/local/bin && gotty --version \
 && { gotty --address 127.0.0.1 --port 7001 cat 2> /dev/null & } \
 && mkdir -p /files/js /files/css && cd /files \
 && curl -fsS --retry 20 --retry-delay 1 --retry-connrefused "http://127.0.0.1:7001/{js/gotty.js,js/gotty.licenses.txt,css/xterm.css,css/xterm_customize.css}" -o "#1"

FROM ${NODE} AS tools
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates curl jq less libcurl4t64 libexpat1 procps \
    python3 ripgrep tmux > /dev/null && rm -rf /var/lib/apt/lists/*
COPY --from=git /out/usr/local /usr/local
COPY --from=plannotator /plannotator /usr/local/bin/plannotator
COPY --from=gh /bin/gh /usr/local/bin/gh
# The same lock as on the person's computer: it sends nothing to its makers and does not update itself.
COPY --chmod=644 installer/image/managed-settings.json /etc/plannotator/managed-settings.json
RUN useradd -m -u 1001 -s /bin/bash agent && chmod 755 /etc/plannotator
ENV NO_ANON_PING=1 PLANNOTATOR_UPDATE_CHECK=0 PLANNOTATOR_AUTO_UPDATE=0 PLANNOTATOR_BROWSER=none \
    DISABLE_TELEMETRY=1 DISABLE_ERROR_REPORTING=1 CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1 DISABLE_AUTOUPDATER=1 \
    LANG=C.UTF-8 NPM_CONFIG_PREFIX=/home/agent/.local PATH=/home/agent/.local/bin:/usr/local/bin:/usr/bin:/bin
USER agent
WORKDIR /home/agent

# The settings of Claude Code, the guides and the plugin. Claude Code itself is needed here only to fetch the plugin.
FROM tools AS home
ARG CLAUDE
ARG PLANNOTATOR
ARG PLANNOTATOR_COMMIT
COPY guides /towpath/guides
COPY installer /towpath/installer
COPY --chown=agent:agent cluster/images/settings.json cluster/images/CLAUDE.md .claude/
USER root
RUN chown agent:agent .claude
USER agent
RUN npm install --global --no-fund --no-audit --loglevel=error "@anthropic-ai/claude-code@${CLAUDE}" \
 && /towpath/installer/guides \
 && /towpath/installer/settings .claude/settings.json guards put "$HOME/.claude/skills/towpath-guards" "$HOME/.towpath/sessions" \
 && claude plugin marketplace add "backnotprop/plannotator#v${PLANNOTATOR}" \
 && [ "$(git -C .claude/plugins/marketplaces/plannotator rev-parse HEAD)" = "${PLANNOTATOR_COMMIT}" ] \
 && claude plugin install plannotator@plannotator \
 && cp -r .claude/plugins/marketplaces/plannotator/apps/skills/core/plannotator* .claude/skills/ \
 && rm -rf .claude/backups

FROM tools AS sandbox
ARG CLAUDE
COPY --from=mise /mise/bin/mise /usr/local/bin/mise
COPY --from=gotty /usr/local/bin/gotty /usr/local/bin/gotty
COPY --chmod=644 cluster/images/tmux.conf /etc/tmux.conf
COPY --from=home --chown=agent:agent /home/agent/.claude .claude
COPY --from=programs /out/inside /usr/local/bin/inside
RUN mkdir -p work .towpath/sessions .plannotator \
 && printf '{"starAsk":{"answer":"not-now","answeredAt":"2026-12-24T00:00:00Z","surface":"inbox"}}' > .plannotator/config.json \
 && git config --global credential.https://github.com.helper '!f() { echo username=x-access-token; echo password=placeholder; }; f' \
 && git config --global init.defaultBranch main
# A repo may name its tools in a file for mise. In here its own commands run anyway, so mise need not ask whether to trust it.
ENV MISE_TRUSTED_CONFIG_PATHS=/home/agent/work MISE_YES=1 PATH=/home/agent/.local/bin:/home/agent/.local/share/mise/shims:/usr/local/bin:/usr/bin:/bin
# The two tokens are none. The programs ask for one before they start, and the gateway puts the real one into each request.
# TOWPATH_ALONE: the program for large work starts no further agents here. The manager would not know of them.
ENV TOWPATH_ALONE=1 CLAUDE_VERSION=${CLAUDE} CLAUDE_CODE_OAUTH_TOKEN=placeholder-not-a-token GH_TOKEN=placeholder-not-a-token TERM=xterm-256color
CMD ["inside", "serve"]

FROM tools AS pod
COPY --from=programs /out/manager /usr/local/bin/manager
COPY --from=gotty /files /usr/local/share/gotty
CMD ["manager"]
