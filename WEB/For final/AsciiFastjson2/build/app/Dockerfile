FROM eclipse-temurin:8-jre
WORKDIR /app
COPY target/ascii-fastjson-0.0.1.jar /app/app.jar
COPY entrypoint.sh /app/entrypoint.sh
RUN chmod +x /app/entrypoint.sh && mkdir -p /tmp/static
EXPOSE 1313
ENTRYPOINT ["/app/entrypoint.sh"]
