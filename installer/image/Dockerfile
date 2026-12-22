# Plannotator in a container. The version comes from outside:
#   docker build --build-arg BASE=<image> --target on-a-computer <folder with this file and the program `plannotator`>
ARG BASE
FROM ${BASE} AS plannotator
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates curl git lsof openssl procps xz-utils > /dev/null \
 && rm -rf /var/lib/apt/lists/*
COPY --chmod=755 plannotator /opt/plannotator/plannotator
# Only an administrator can change this file, so nothing in a session can switch the sending or the updating on again.
COPY managed-settings.json /etc/plannotator/managed-settings.json
# Plannotator goes on without the lock when it cannot read it, so the build stops here instead.
RUN chmod 755 /etc/plannotator && chmod 644 /etc/plannotator/managed-settings.json \
 && setpriv --reuid=65534 --regid=65534 --clear-groups grep -q '"offline": true' /etc/plannotator/managed-settings.json
ENV NO_ANON_PING=1 PLANNOTATOR_UPDATE_CHECK=0 PLANNOTATOR_AUTO_UPDATE=0

# The way out: on a person's computer, programs that the image does not have run on the computer itself.
FROM plannotator AS on-a-computer
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends systemd > /dev/null && rm -rf /var/lib/apt/lists/* \
 && mkdir -p /opt/outside/bin && chmod 1777 /opt/outside/bin && mv /usr/bin/systemd-run /opt/outside/systemd-run
COPY --chmod=755 call outside start until-gone /opt/outside/
RUN rm /usr/bin/bash && ln -s /opt/outside/outside /usr/bin/bash && ln -s /opt/outside/outside /usr/bin/zsh
ENV PATH=/opt/outside/bin:/usr/local/bin:/usr/bin:/bin
CMD ["/opt/outside/start"]
