import io.gatling.javaapi.core.*;
import io.gatling.javaapi.http.*;

import static io.gatling.javaapi.core.CoreDsl.*;
import static io.gatling.javaapi.http.HttpDsl.*;

public class ApiPerformance extends Simulation {

    private static String env(String key, String def) {
        String v = System.getenv(key);
        return (v == null || v.isBlank()) ? def : v;
    }

    String baseUrl = env("BASE_URL", "http://127.0.0.1:8000");
    String user    = env("API_USER", "admin");
    String pass    = env("API_PASS", "cambia_esto");
    int usersPerSec = Integer.parseInt(env("USERS_PER_SEC", "5"));
    int durationSec = Integer.parseInt(env("DURATION_SEC", "30"));
    int maxP95Ms    = Integer.parseInt(env("MAX_P95_MS", "800"));

    HttpProtocolBuilder httpProtocol = http
            .baseUrl(baseUrl)
            .acceptHeader("application/json")
            .contentTypeHeader("application/x-www-form-urlencoded");

    ScenarioBuilder scn = scenario("Login y listado de usuarios")
            .exec(http("Login")
                    .post("/login")
                    .formParam("username", user)
                    .formParam("password", pass)
                    .check(status().is(200))
                    .check(jsonPath("$.access_token").saveAs("miToken")))
            .pause(1)
            .exec(http("Listar usuarios")
                    .get("/users?limit=200")
                    .header("Authorization", "Bearer #{miToken}")
                    .check(status().is(200)));

    {
        setUp(
                scn.injectOpen(
                        rampUsersPerSec(1).to(usersPerSec).during(10),
                        constantUsersPerSec(usersPerSec).during(durationSec)
                )
        ).protocols(httpProtocol)
         .assertions(
                 global().failedRequests().percent().lt(1.0),
                 details("Listar usuarios").responseTime().percentile3().lt(maxP95Ms)
         );
    }
}
