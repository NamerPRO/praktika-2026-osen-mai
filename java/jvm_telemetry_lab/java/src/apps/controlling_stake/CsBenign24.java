package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_24. */
public final class CsBenign24 {
    private CsBenign24() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_24", "benign", "schema_generation_pair",
                "The schema registry retires generations older than the previous one.", "Bounded two-generation metadata.",
                "Bounded two-generation metadata.", "benign_two_generation_schema_registry",
                49, 3072, 120, 1800,
                10.0, 4.0, 13024L, "sawtooth");
    }
}
