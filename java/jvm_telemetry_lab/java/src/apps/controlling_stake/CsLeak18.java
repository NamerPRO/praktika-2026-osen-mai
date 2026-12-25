package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_18. */
public final class CsLeak18 {
    private CsLeak18() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_18", "leak", "tenant_state_archive",
                "One-time tenant keys retain nested attribute maps after tenant shutdown.", "Monotone nested-map growth.",
                "Monotone nested-map growth.", "unretired_tenant_attribute_maps",
                18, 2048, 0, 1800,
                14.0, 4.0, 12018L, "sawtooth");
    }
}
