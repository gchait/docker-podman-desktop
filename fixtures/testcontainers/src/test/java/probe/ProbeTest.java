package probe;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.testcontainers.DockerClientFactory;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.postgresql.PostgreSQLContainer;

import java.sql.DriverManager;
import java.sql.ResultSet;

@Testcontainers
class ProbeTest {

    @Container static PostgreSQLContainer pg = new PostgreSQLContainer("postgres:17-alpine");

    @Test
    void queriesPostgres() throws Exception {
        System.out.println(
                "ENGINE="
                        + DockerClientFactory.instance()
                                .client()
                                .versionCmd()
                                .exec()
                                .getComponents());
        try (var c =
                        DriverManager.getConnection(
                                pg.getJdbcUrl(), pg.getUsername(), pg.getPassword());
                ResultSet rs = c.createStatement().executeQuery("select 1")) {
            rs.next();
            assertEquals(1, rs.getInt(1));
        }
    }
}
