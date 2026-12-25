package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_20. */
public final class CsLeak20 {
    private CsLeak20() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_20", "leak", "validation_error_archive",
                "Validation failures retain exception stack traces and bounded request context.", "Monotone error archive growth.",
                "Monotone error archive growth.", "retained_validation_contexts",
                20, 4096, 0, 1800,
                7.0, 4.0, 12020L, "periodic");
    }
}
