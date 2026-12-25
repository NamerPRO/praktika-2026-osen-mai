package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_03. */
public final class CsLeak03 {
    private CsLeak03() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_03", "leak", "pending_async_stage",
                "Uncompleted futures retain callback closures and captured payloads.", "Monotone growth in pending asynchronous stages.",
                "Monotone growth in pending asynchronous stages.", "unresolved_future_callbacks",
                3, 2048, 0, 1800,
                11.997, 4.0, 12003L, "bursty");
    }
}
