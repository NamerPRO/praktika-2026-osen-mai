package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_04. */
public final class CsBenign04 {
    private CsBenign04() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_04", "benign", "expiring_query_plans",
                "Query plans have an explicit time-to-live and are removed after expiry.", "Bounded fill over a finite TTL.",
                "Bounded fill over a finite TTL.", "benign_ttl_plan_cache",
                29, 3072, 60, 2400,
                7.326, 4.0, 13004L, "step");
    }
}
