package apps.controlling_stake;

import lab.appkit.AppDefinition;

/** Generated package entrypoint for CS_LEAK_21. */
public final class CsLeak21 {
    private CsLeak21() { }
    public static void main(String[] args) {
        CSScenario.run(define());
    }
    public static AppDefinition define() {
        return CSScenario.define(
                "CS_LEAK_21", "leak", "ast_root_index",
                "Parsed AST roots retain child/parent links after query completion.", "Monotone graph-root growth.",
                "Monotone graph-root growth.", "cross_linked_ast_roots",
                21, 512, 0, 1800,
                8, 4.0, 12021L, "periodic");
    }
}
