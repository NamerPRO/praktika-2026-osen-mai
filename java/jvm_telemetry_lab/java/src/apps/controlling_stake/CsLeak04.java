package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_04. */
public final class CsLeak04 {
    private CsLeak04() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_04", "leak", "schema_metadata_catalog",
                "External schema revisions create distinct descriptor graphs with no retirement.", "Monotone metadata catalog growth.",
                "Monotone metadata catalog growth.", "unique_schema_descriptors",
                4, 3072, 0, 1800,
                7.326, 4.0, 12004L, "step");
    }
}
