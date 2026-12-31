FROM maven:3.9-eclipse-temurin-17 AS builder
WORKDIR /workspace
COPY pom.xml .
RUN mvn -e -B dependency:resolve
RUN mvn -e -B dependency:resolve-plugins
COPY src/main/java ./src/main/java
COPY src/main/resources ./src/main/resources
RUN mvn -e -B clean package


FROM gcr.io/distroless/java17-debian12
COPY --from=builder /workspace/target/*.jar /workspace/service.jar
WORKDIR /workspace
USER nonroot
EXPOSE 8080
ENTRYPOINT ["java","-jar","service.jar"]