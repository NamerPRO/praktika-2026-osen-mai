package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_16. */
public final class CsLeak16 {
    private CsLeak16() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_16", "leak", "publisher_callback_registry",
                "Publisher registrations are never removed and callbacks capture request state.", "Monotone callback-registry growth.",
                "Monotone callback-registry growth.", "unreleased_callback_captures",
                16, 1024, 0, 1800,
                20.513, 4.0, 12016L, "step");
    }
}
