package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_16. */
public final class CsBenign16 {
    private CsBenign16() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_16", "benign", "decode_workspace_reuse",
                "One decode workspace is overwritten on every request.", "Fixed workspace; high allocation churn.",
                "Fixed workspace", "benign_reused_decode_workspace",
                41, 2048, 4, 300,
                12, 4.0, 13016L, "periodic");
    }
}
