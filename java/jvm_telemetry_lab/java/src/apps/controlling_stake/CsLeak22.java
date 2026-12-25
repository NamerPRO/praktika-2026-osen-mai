package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_22. */
public final class CsLeak22 {
    private CsLeak22() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_22", "leak", "outbound_frame_registry",
                "Read-only buffer views and their heap backing arrays remain indexed after send.", "Monotone frame-index growth.",
                "Monotone frame-index growth.", "retained_heap_buffer_views",
                22, 768, 0, 1800,
                10, 4.0, 12022L, "step");
    }
}
