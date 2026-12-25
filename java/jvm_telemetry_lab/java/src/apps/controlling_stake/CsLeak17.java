package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_17. */
public final class CsLeak17 {
    private CsLeak17() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_17", "leak", "fingerprint_index",
                "A fingerprint index keeps source arrays alongside each bitset.", "Monotone index plus source-retention growth.",
                "Monotone index plus source-retention growth.", "retained_fingerprint_sources",
                17, 1536, 0, 1800,
                22.353, 4.0, 12017L, "decay");
    }
}
