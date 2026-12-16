FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /app
COPY pom.xml .
RUN mvn -q dependency:go-offline
COPY src ./src
# application.properties no se versiona: en un build desde el repo (Render) no
# existe y Spring arrancaba sin configuracion. El .example solo lee variables
# de entorno, asi que sirve tal cual.
RUN [ -f src/main/resources/application.properties ] || \
    cp src/main/resources/application.properties.example src/main/resources/application.properties
RUN mvn -q clean package -DskipTests

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /app/target/*.jar app.jar
EXPOSE 8080
# Render free da 512 MB: heap acotado, GC serial y menos hilos para no pasarse.
ENV JAVA_OPTS="-Xmx300m -Xss512k -XX:MaxMetaspaceSize=128m -XX:+UseSerialGC -XX:TieredStopAtLevel=1"
CMD ["sh", "-c", "exec java $JAVA_OPTS -jar app.jar"]
