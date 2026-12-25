package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_18. */
public final class CsBenign18 {
    private CsBenign18() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_18", "benign", "checkpoint_map_reset",
                "A checkpoint map is explicitly retired at a fixed generation boundary.", "Bounded epoch fill and reset.",
                "Bounded epoch fill and reset.", "benign_checkpoint_map_reset",
                43, 2048, 52, 1800,
                14.0, 4.0, 13018L, "sawtooth");
    }
}
