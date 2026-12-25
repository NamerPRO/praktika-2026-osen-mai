package apps.a_bullet_reverse_f6_stress_20261222;

/**
 * Minimal class-file generator (class file version 52) used by the metaspace
 * scenarios. Each generated class has a public no-arg constructor and a static
 * method {@code payload()} whose Code attribute contains {@code payloadBytes}
 * bytes (NOPs + RETURN), so the class file and its metaspace footprint are
 * dominated by an exactly controlled payload.
 */
final class ClassGen {

    private ClassGen() {
    }

    static byte[] generate(String internalName, int payloadBytes) {
        if (payloadBytes < 1) {
            payloadBytes = 1;
        }
        if (payloadBytes > 60000) {
            payloadBytes = 60000;
        }
        byte[] name = internalName.getBytes(java.nio.charset.StandardCharsets.UTF_8);
        byte[] obj = "java/lang/Object".getBytes(java.nio.charset.StandardCharsets.UTF_8);

        int code1Len = 5;
        int code2Len = payloadBytes;
        int attr1Len = 12 + code1Len;   // Code attribute info length
        int attr2Len = 12 + code2Len;

        int cpBytes = (1 + 2 + name.length)     // #1 Utf8 internalName
                + 3                             // #2 Class #1
                + (1 + 2 + obj.length)          // #3 Utf8 java/lang/Object
                + 3                             // #4 Class #3
                + (1 + 2 + 6)                   // #5 Utf8 <init>
                + (1 + 2 + 3)                   // #6 Utf8 ()V
                + 5                             // #7 NameAndType #5:#6
                + 5                             // #8 Methodref #4.#7
                + (1 + 2 + 4)                   // #9 Utf8 Code
                + (1 + 2 + 7);                  // #10 Utf8 payload

        int method1 = 2 + 2 + 2 + 2 + 2 + 4 + attr1Len;
        int method2 = 2 + 2 + 2 + 2 + 2 + 4 + attr2Len;
        int body = 2 + 2 + 2 + 2 + 2 + 2 + method1 + method2 + 2;
        int total = 8 + 2 + cpBytes + body;

        byte[] out = new byte[total];
        int p = 0;

        // header
        p = u1(out, p, 0xCA);
        p = u1(out, p, 0xFE);
        p = u1(out, p, 0xBA);
        p = u1(out, p, 0xBE);
        p = u2(out, p, 0);
        p = u2(out, p, 52);
        p = u2(out, p, 11);

        // constant pool
        p = utf8(out, p, name, 0, name.length);   // #1
        p = u1(out, p, 7);
        p = u2(out, p, 1);                        // #2
        p = utf8(out, p, obj, 0, obj.length);     // #3
        p = u1(out, p, 7);
        p = u2(out, p, 3);                        // #4
        p = utf8Ascii(out, p, "<init>");          // #5
        p = utf8Ascii(out, p, "()V");             // #6
        p = u1(out, p, 12);                       // #7 NameAndType
        p = u2(out, p, 5);
        p = u2(out, p, 6);
        p = u1(out, p, 10);                       // #8 Methodref
        p = u2(out, p, 4);
        p = u2(out, p, 7);
        p = utf8Ascii(out, p, "Code");            // #9
        p = utf8Ascii(out, p, "payload");         // #10

        // class header
        p = u2(out, p, 0x0031);  // public final super
        p = u2(out, p, 2);       // this
        p = u2(out, p, 4);       // super
        p = u2(out, p, 0);       // interfaces
        p = u2(out, p, 0);       // fields
        p = u2(out, p, 2);       // methods

        // <init>()V
        p = u2(out, p, 0x0001);
        p = u2(out, p, 5);
        p = u2(out, p, 6);
        p = u2(out, p, 1);
        p = u2(out, p, 9);
        p = u4(out, p, attr1Len);
        p = u2(out, p, 1);       // max_stack
        p = u2(out, p, 1);       // max_locals
        p = u4(out, p, code1Len);
        p = u1(out, p, 0x2A);    // aload_0
        p = u1(out, p, 0xB7);    // invokespecial
        p = u2(out, p, 8);
        p = u1(out, p, 0xB1);    // return
        p = u2(out, p, 0);       // exception table length
        p = u2(out, p, 0);       // code attributes

        // public static void payload()
        p = u2(out, p, 0x0009);
        p = u2(out, p, 10);
        p = u2(out, p, 6);
        p = u2(out, p, 1);
        p = u2(out, p, 9);
        p = u4(out, p, attr2Len);
        p = u2(out, p, 0);       // max_stack
        p = u2(out, p, 0);       // max_locals
        p = u4(out, p, code2Len);
        for (int i = 0; i < code2Len - 1; i++) {
            out[p++] = 0;        // nop
        }
        out[p++] = (byte) 0xB1;  // return
        p = u2(out, p, 0);       // exception table length
        p = u2(out, p, 0);       // code attributes

        p = u2(out, p, 0);       // class attributes
        if (p != total) {
            throw new IllegalStateException("ClassGen size mismatch: " + p + " != " + total);
        }
        return out;
    }

    private static int utf8(byte[] out, int p, byte[] b, int off, int len) {
        out[p++] = 1;
        p = u2(out, p, len);
        System.arraycopy(b, off, out, p, len);
        return p + len;
    }

    private static int utf8Ascii(byte[] out, int p, String s) {
        int len = s.length();
        out[p++] = 1;
        p = u2(out, p, len);
        for (int i = 0; i < len; i++) {
            out[p++] = (byte) s.charAt(i);
        }
        return p;
    }

    private static int u1(byte[] out, int p, int v) {
        out[p] = (byte) v;
        return p + 1;
    }

    private static int u2(byte[] out, int p, int v) {
        out[p] = (byte) (v >>> 8);
        out[p + 1] = (byte) v;
        return p + 2;
    }

    private static int u4(byte[] out, int p, int v) {
        out[p] = (byte) (v >>> 24);
        out[p + 1] = (byte) (v >>> 16);
        out[p + 2] = (byte) (v >>> 8);
        out[p + 3] = (byte) v;
        return p + 4;
    }
}
