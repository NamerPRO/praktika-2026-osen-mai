package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_22. */
public final class CsBenign22 {
    private CsBenign22() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_22", "benign", "fixed_histogram",
                "Raw events are reduced to a fixed 64-bin histogram.", "Fixed-size counters; no retained request payloads.",
                "Fixed-size counters", "benign_fixed_histogram_counters",
                47, 4096, 4, 300,
                8, 4.0, 13022L, "step");
    }
}
