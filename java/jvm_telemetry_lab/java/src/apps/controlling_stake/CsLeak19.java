package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_19. */
public final class CsLeak19 {
    private CsLeak19() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_19", "leak", "document_fragment_catalog",
                "Search fragments and token offsets remain indexed after source documents expire.", "Monotone sorted-fragment growth.",
                "Monotone sorted-fragment growth.", "tokenized_document_fragments",
                19, 3072, 0, 1800,
                10.0, 4.0, 12019L, "constant");
    }
}
