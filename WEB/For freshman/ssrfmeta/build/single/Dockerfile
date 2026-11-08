FROM eclipse-temurin:17-jdk AS build
WORKDIR /src
COPY web/src/Main.java /src/Main.java
RUN javac -encoding UTF-8 -d /out /src/Main.java

FROM eclipse-temurin:17-jre
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY --from=build /out /app
COPY web/src/index.html /app/index.html
COPY imds/server.py /app/imds.py
COPY sts/server.py /app/sts.py
COPY oss/server.py /app/oss.py
COPY single/entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh
EXPOSE 8080
ENTRYPOINT ["/app/entrypoint.sh"]
