package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_12. */
public final class CsLeak12 {
    private CsLeak12() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_12", "leak", "route_revisions",
                "Each route publication retains a compiled immutable routing snapshot.", "Monotone route-version growth.",
                "Monotone route-version growth.", "stale_route_snapshots",
                12, 1536, 0, 1800,
                19.0, 4.0, 12012L, "sawtooth");
    }
}
