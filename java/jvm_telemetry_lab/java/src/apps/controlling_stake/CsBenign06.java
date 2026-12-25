package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_06. */
public final class CsBenign06 {
    private CsBenign06() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_06", "benign", "double_buffer_checkpoint",
                "A double-buffered checkpoint table is cleared/reused at epoch boundaries.", "Bounded generation, then reset/reuse.",
                "Bounded generation, then reset/reuse.", "benign_double_buffer_checkpoint",
                31, 1024, 36, 1800,
                28.0, 4.0, 13006L, "sawtooth");
    }
}
