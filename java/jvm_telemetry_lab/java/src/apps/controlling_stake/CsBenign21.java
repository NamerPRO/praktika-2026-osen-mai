package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_21. */
public final class CsBenign21 {
    private CsBenign21() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_21", "benign", "atomic_refresh_pair",
                "Refresh keeps only the current and previous metadata generation.", "Two-generation replacement.",
                "Two-generation replacement.", "benign_current_previous_refresh",
                46, 1024, 72, 1800,
                23.993, 4.0, 13021L, "bursty");
    }
}
