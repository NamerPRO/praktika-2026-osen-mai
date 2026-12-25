package apps.a_bullet_load_matched_train_20261222;

import lab.appkit.Ctx;

/** Common generated-class bytecode shape helper for Meta mechanisms. */
final class MetaSupport {

    private MetaSupport() {
    }

    static byte[] bytes(Ctx c, String internalName, long id) {
        int methods = Math.max(1, c.paramI("methodsPerClass", 3));
        int nops = Math.max(0, c.paramI("nopsPerMethod", 300));
        int fields = Math.max(0, c.paramI("fieldsPerClass", 2));
        int padStrings = Math.max(0, c.paramI("padStrings", 16));
        int padLen = Math.max(8, c.paramI("padStringLen", 40));
        long base = (long) c.paramI("shapeSeed", 12345) * 1_000_003L;
        return BytecodeGen.classBytes(internalName, methods, nops, fields, padStrings, padLen, base + id * 97L);
    }
}
