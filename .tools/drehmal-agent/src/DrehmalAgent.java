/**
 * Punkt wejścia agenta Javy. Ten sam jar podaje się w parametrach JVM dwa razy, wokół unsup:
 *
 *   -javaagent:drehmal-agent.jar=backup -javaagent:unsup.jar -javaagent:drehmal-agent.jar
 *
 * Z argumentem "backup" (przed unsup) robi kopię folderu mods, a bez argumentu (po unsup) usuwa duplikaty.
 * Żaden błąd agenta nie może zablokować startu gry, więc wszystko jest w try/catch.
 */
public final class DrehmalAgent {

    private DrehmalAgent() {
    }

    public static void premain(String argument) {
        try {
            if ("backup".equals(argument)) {
                ModsBackup.run();
            } else {
                DuplicateMods.run();
            }
        } catch (Exception error) {
            Log.info("blad, pomijam (" + argument + "): " + error);
        }
    }
}
