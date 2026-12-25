package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_06. */
public final class CsLeak06 {
    private CsLeak06() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_06", "leak", "identity_memoization",
                "Request identity keys and memoized results remain in an identity map.", "Monotone identity-map growth.",
                "Monotone identity-map growth.", "identity_map_without_clear",
                6, 1024, 0, 1800,
                28.0, 4.0, 12006L, "sawtooth");
    }
}
