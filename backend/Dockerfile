# Verified executable JAR workflow: mvn -B clean verify on the workstation first.
FROM eclipse-temurin:21.0.13.1_2-jre-jammy
WORKDIR /app
COPY --chown=10001:10001 target/ecommerce-backend.jar /app/ecommerce-backend.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-Xms64m", "-Xmx256m", "-XX:MaxMetaspaceSize=128m", "-jar", "/app/ecommerce-backend.jar"]
