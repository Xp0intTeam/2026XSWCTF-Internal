FROM eclipse-temurin:17-jdk
WORKDIR /app
COPY src/Main.java /app/Main.java
COPY src/index.html /app/index.html
RUN javac -encoding UTF-8 -d /app /app/Main.java
EXPOSE 8080
CMD ["java", "-cp", "/app", "Main"]
