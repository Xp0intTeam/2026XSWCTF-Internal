FROM debian:12-slim AS builder

ARG CUPS_VERSION=2.4.16
ARG CUPS_SHA256=0339587204b4f9428dd0592eb301dec0bf9ea6ea8dce5d9690d56be585aba92d
ARG DEBIAN_MIRROR=mirrors.tuna.tsinghua.edu.cn
ENV DEBIAN_FRONTEND=noninteractive

RUN sed -i "s|deb.debian.org|${DEBIAN_MIRROR}|g; s|security.debian.org|${DEBIAN_MIRROR}|g" /etc/apt/sources.list.d/debian.sources \
 && apt-get update && apt-get install -y --no-install-recommends \
    build-essential pkg-config ca-certificates libgnutls28-dev \
    libavahi-client-dev zlib1g-dev libpam0g-dev libusb-1.0-0-dev \
    libpaper-dev && rm -rf /var/lib/apt/lists/*

WORKDIR /usr/src
COPY vendor/cups-${CUPS_VERSION}-source.tar.gz ./
RUN echo "${CUPS_SHA256}  cups-${CUPS_VERSION}-source.tar.gz" | sha256sum -c - \
 && tar xzf cups-${CUPS_VERSION}-source.tar.gz \
 && cd cups-${CUPS_VERSION} \
 && ./configure --prefix=/usr --sysconfdir=/etc --localstatedir=/var \
      --libdir=/usr/lib/x86_64-linux-gnu --with-dnssd=no \
      --disable-systemd --enable-static=no --with-pdftops=pdftops \
      >/tmp/configure.log 2>&1 \
 && make -j"$(nproc)" >/tmp/make.log 2>&1 \
 && make install DESTDIR=/stage >/tmp/makeinstall.log 2>&1 \
 && test -x /stage/usr/sbin/cupsd

COPY src/ /src/
RUN install -d /stage/opt/printer/bin /stage/usr/lib/cups/backend \
 && gcc -O2 -Wall -Wextra -D_FORTIFY_SOURCE=2 -fstack-protector-strong \
      -fPIE -pie -Wl,-z,relro,-z,now \
      -o /stage/opt/printer/bin/vendor-diagnostic /src/vendor-diagnostic.c \
 && gcc -O2 -Wall -Wextra -D_FORTIFY_SOURCE=2 -fstack-protector-strong \
      -fPIE -pie -Wl,-z,relro,-z,now \
      -o /stage/usr/lib/cups/backend/vresult /src/vresult.c \
 && strip /stage/opt/printer/bin/vendor-diagnostic /stage/usr/lib/cups/backend/vresult

FROM debian:12-slim
ARG DEBIAN_MIRROR=mirrors.tuna.tsinghua.edu.cn
ENV DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN sed -i "s|deb.debian.org|${DEBIAN_MIRROR}|g; s|security.debian.org|${DEBIAN_MIRROR}|g" /etc/apt/sources.list.d/debian.sources \
 && apt-get update && apt-get install -y --no-install-recommends \
    libgnutls30 libavahi-client3 zlib1g libpam0g libusb-1.0-0 libpaper1 \
    libcrypt1 ca-certificates tini python3 nginx-light gosu \
 && rm -rf /var/lib/apt/lists/*

COPY --from=builder /stage/usr/sbin/ /usr/sbin/
COPY --from=builder /stage/usr/bin/ /usr/bin/
COPY --from=builder /stage/usr/lib/ /usr/lib/
COPY --from=builder /stage/usr/share/ /usr/share/
COPY --from=builder /stage/etc/cups/ /etc/cups/
COPY --from=builder /stage/opt/printer/ /opt/printer/

RUN echo /usr/lib64 > /etc/ld.so.conf.d/cups-lib64.conf \
 && ldconfig && ldd /usr/sbin/cupsd | grep -q 'libcups.so.2'

COPY cupsd.conf /etc/cups/cupsd.conf
COPY office-matrix-631.ppd /usr/share/cups/model/office-matrix-631.ppd
COPY init-printer.sh factory-reset.sh reset-watch.sh entrypoint.sh /usr/local/sbin/
COPY preview.py /usr/local/lib/office-matrix/preview.py
COPY nginx.conf /etc/nginx/nginx.conf
RUN chmod 755 /usr/local/sbin/*.sh \
 && chmod 644 /usr/share/cups/model/office-matrix-631.ppd \
 && install -d -m 0750 -o root -g lp /run/ctf \
 && install -d -m 0770 -o lp -g lp /results /resetctl \
 && install -d -m 0755 /run/cups /var/spool/cups /var/log/cups /var/cache/cups \
 && install -d -m 0755 /run/nginx \
 && chown root:root /opt/printer/bin/vendor-diagnostic /usr/lib/cups/backend/vresult \
 && chmod 755 /opt/printer/bin/vendor-diagnostic /usr/lib/cups/backend/vresult

# GZCTF maps the configured container port. Do not add EXPOSE here.
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=4 \
  CMD python3 -c "import urllib.request; u=urllib.request.urlopen('http://127.0.0.1:8888/healthz',timeout=3); assert u.status==200" \
   && lpstat -r >/dev/null 2>&1
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/sbin/entrypoint.sh"]
