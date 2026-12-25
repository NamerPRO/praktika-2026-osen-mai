package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_05. */
public final class CsLeak05 {
    private CsLeak05() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_05", "leak", "ad_hoc_query_plans",
                "Generated query plans are cached by ever-changing SQL keys without eviction.", "Monotone optimizer-cache growth.",
                "Monotone optimizer-cache growth.", "unique_query_plan_catalog",
                5, 4096, 0, 1800,
                8.235, 4.0, 12005L, "decay");
    }
}
