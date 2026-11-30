/** Komunikaty agenta. Tylko ASCII — agent pisze do konsoli, zanim gra ustawi kodowanie. */
final class Log {

    private static final String PREFIX = "[drehmal-agent] ";

    private Log() {
    }

    static void info(String message) {
        System.out.println(PREFIX + message);
    }
}
