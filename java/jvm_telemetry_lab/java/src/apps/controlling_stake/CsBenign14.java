package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_14. */
public final class CsBenign14 {
    private CsBenign14() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_14", "benign", "weak_metadata_index",
                "Weak metadata wrappers are tracked through a ReferenceQueue and drained.", "Transient referents and reclaimed wrappers.",
                "Transient referents and reclaimed wrappers.", "benign_drained_weak_metadata",
                39, 3072, 4, 300,
                7, 4.0, 13014L, "decay");
    }
}
