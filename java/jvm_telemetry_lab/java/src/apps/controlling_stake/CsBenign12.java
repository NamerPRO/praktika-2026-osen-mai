package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_12. */
public final class CsBenign12 {
    private CsBenign12() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_12", "benign", "two_checkpoint_banks",
                "Only current and immediately previous checkpoint banks remain reachable.", "Bounded dual-bank rotation.",
                "Bounded dual-bank rotation.", "benign_two_bank_rotation",
                37, 1536, 88, 1800,
                19.0, 4.0, 13012L, "sawtooth");
    }
}
