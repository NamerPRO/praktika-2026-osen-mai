package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_02. */
public final class CsLeak02 {
    private CsLeak02() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_02", "leak", "diagnostic_exception_archive",
                "A diagnostics archive retains failed decode exceptions and request payload context.", "Monotone exception/context archive growth.",
                "Monotone exception/context archive growth.", "failed_decode_envelopes",
                2, 1536, 0, 1800,
                19.0, 4.0, 12002L, "periodic");
    }
}
