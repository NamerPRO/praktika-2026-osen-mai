package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_05. */
public final class CsBenign05 {
    private CsBenign05() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_05", "benign", "connection_lease_pool",
                "A capped heap lease pool returns/checks out pages and drops excess inventory.", "Capped pool with partial turnover.",
                "Capped pool with partial turnover.", "benign_returned_lease_pool",
                30, 4096, 68, 300,
                8.235, 4.0, 13005L, "decay");
    }
}
