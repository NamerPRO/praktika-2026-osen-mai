package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_23. */
public final class CsLeak23 {
    private CsLeak23() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_23", "leak", "serializer_plan_versions",
                "Serializer field plans are retained per distinct payload revision.", "Monotone serializer-metadata growth.",
                "Monotone serializer-metadata growth.", "per_revision_serializer_plans",
                23, 1024, 0, 1800,
                7, 4.0, 12023L, "bursty");
    }
}
