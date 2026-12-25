package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_BENIGN_13. */
public final class CsBenign13 {
    private CsBenign13() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_BENIGN_13", "benign", "diagnostic_sample_ring",
                "A diagnostic history stores a fixed number of sampled error contexts.", "Bounded history with oldest-entry retirement.",
                "Bounded history with oldest-entry retirement.", "benign_bounded_error_samples",
                38, 2048, 52, 300,
                14.0, 4.0, 13013L, "constant");
    }
}
