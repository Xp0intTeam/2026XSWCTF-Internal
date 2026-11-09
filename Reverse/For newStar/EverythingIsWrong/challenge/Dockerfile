FROM eclipse-temurin:21-jdk AS build
RUN apt-get update \
    && apt-get install -y --no-install-recommends proguard \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /build
COPY client/VaultClient.java client/proguard.pro ./
RUN mkdir -p classes \
    && javac --release 8 -d classes VaultClient.java \
    && jar cfe client.jar VaultClient -C classes . \
    && proguard @proguard.pro \
    && cp client-obf.jar /client.jar

FROM eclipse-temurin:21-jre
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates gdb gzip openssl passwd python3 xz-utils \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --user-group --uid 10001 vault \
    && mkdir -p /var/lib/vault /opt/vault \
    && chown -R vault:vault /var/lib/vault /opt/vault

COPY --from=build /client.jar /opt/vault/client.jar
COPY server/server.py /opt/server.py
COPY scripts/gen_certs.sh scripts/entrypoint.sh scripts/dump.gdb scripts/sanitize_core.py /opt/
RUN chmod 0755 /opt/gen_certs.sh /opt/entrypoint.sh \
    && chmod 0644 /opt/dump.gdb /opt/server.py /opt/sanitize_core.py

USER vault
EXPOSE 4433
ENTRYPOINT ["/opt/entrypoint.sh"]
