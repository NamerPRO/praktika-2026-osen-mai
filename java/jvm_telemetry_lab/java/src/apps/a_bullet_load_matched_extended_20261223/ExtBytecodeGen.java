package apps.a_bullet_load_matched_extended_20261223;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.HashMap;

/**
 * Minimal JDK-only classfile generator (no javac, no external libraries).
 * Emits straight-line methods only (NOP padding + iconst_0 + ireturn), so no
 * StackMapTable frames are required (class file version 61, implicit empty
 * stack map table; same shape javac uses for branch-free methods).
 */
final class ExtBytecodeGen {

    private ExtBytecodeGen() {
    }

    static final String PKG = "apps/a_bullet_load_matched_extended_20261223/";

    static byte[] classBytes(String internalName, int methods, int nops, int fields,
                             int padStrings, int padLen, long classSeed) {
        try {
            int m = Math.max(0, methods);
            int pad = Math.max(0, Math.min(65000, nops));
            int f = Math.max(0, fields);
            int ps = Math.max(0, padStrings);
            int pl = Math.max(8, Math.min(512, padLen));

            Cp cp = new Cp();
            int thisCls = cp.cls(internalName);
            int superCls = cp.cls("java/lang/Object");
            int initName = cp.utf8("<init>");
            int voidDesc = cp.utf8("()V");
            int codeName = cp.utf8("Code");
            int intDesc = cp.utf8("()I");
            int fieldDesc = cp.utf8("I");
            int objInit = cp.methodref("java/lang/Object", "<init>", "()V");
            int[] methodNames = new int[m];
            for (int i = 0; i < m; i++) {
                methodNames[i] = cp.utf8("m" + i);
            }
            int[] fieldNames = new int[f];
            for (int i = 0; i < f; i++) {
                fieldNames[i] = cp.utf8("f" + i);
            }
            for (int j = 0; j < ps; j++) {
                cp.utf8(padString(classSeed, j, pl));
            }

            ByteArrayOutputStream all = new ByteArrayOutputStream(4096 + pad * m + pl * ps);
            DataOutputStream out = new DataOutputStream(all);
            out.writeInt(0xCAFEBABE);
            out.writeShort(0);
            out.writeShort(61);
            out.writeShort(cp.count);
            out.write(cp.buf.toByteArray());
            out.writeShort(0x0031); // ACC_PUBLIC | ACC_FINAL | ACC_SUPER
            out.writeShort(thisCls);
            out.writeShort(superCls);
            out.writeShort(0); // interfaces_count
            out.writeShort(f); // fields_count
            for (int i = 0; i < f; i++) {
                out.writeShort(0x0009); // ACC_PUBLIC | ACC_STATIC
                out.writeShort(fieldNames[i]);
                out.writeShort(fieldDesc);
                out.writeShort(0); // attributes_count
            }
            out.writeShort(1 + m); // methods_count: <init> + static methods
            // <init>()V
            out.writeShort(0x0001); // ACC_PUBLIC
            out.writeShort(initName);
            out.writeShort(voidDesc);
            out.writeShort(1);
            byte[] initCode = {
                    (byte) 0x2a, (byte) 0xb7,
                    (byte) ((objInit >>> 8) & 0xff), (byte) (objInit & 0xff),
                    (byte) 0xb1
            };
            writeCodeAttribute(out, codeName, initCode, 1, 1);
            // public static int mX() { nop... nop; return 0; }
            for (int i = 0; i < m; i++) {
                byte[] code = new byte[pad + 2];
                code[pad] = 0x03;       // iconst_0
                code[pad + 1] = (byte) 0xac; // ireturn
                out.writeShort(0x0009); // ACC_PUBLIC | ACC_STATIC
                out.writeShort(methodNames[i]);
                out.writeShort(intDesc);
                out.writeShort(1);
                writeCodeAttribute(out, codeName, code, 1, 0);
            }
            out.writeShort(0); // class attributes_count
            out.flush();
            return all.toByteArray();
        } catch (IOException e) {
            throw new RuntimeException(e);
        }
    }

    private static void writeCodeAttribute(DataOutputStream out, int codeNameIdx,
                                           byte[] code, int maxStack, int maxLocals) throws IOException {
        out.writeShort(codeNameIdx);
        out.writeInt(12 + code.length);
        out.writeShort(maxStack);
        out.writeShort(maxLocals);
        out.writeInt(code.length);
        out.write(code);
        out.writeShort(0); // exception_table_length
        out.writeShort(0); // attributes_count (implicit empty StackMapTable)
    }

    /** Interface with a single abstract method: int id(); */
    static byte[] interfaceBytes(String internalName) {
        try {
            Cp cp = new Cp();
            int thisCls = cp.cls(internalName);
            int superCls = cp.cls("java/lang/Object");
            int idName = cp.utf8("id");
            int intDesc = cp.utf8("()I");

            ByteArrayOutputStream all = new ByteArrayOutputStream(256);
            DataOutputStream out = new DataOutputStream(all);
            out.writeInt(0xCAFEBABE);
            out.writeShort(0);
            out.writeShort(61);
            out.writeShort(cp.count);
            out.write(cp.buf.toByteArray());
            out.writeShort(0x0601); // ACC_PUBLIC | ACC_INTERFACE | ACC_ABSTRACT
            out.writeShort(thisCls);
            out.writeShort(superCls);
            out.writeShort(0); // interfaces_count
            out.writeShort(0); // fields_count
            out.writeShort(1); // methods_count
            out.writeShort(0x0401); // ACC_PUBLIC | ACC_ABSTRACT
            out.writeShort(idName);
            out.writeShort(intDesc);
            out.writeShort(0); // attributes_count
            out.writeShort(0); // class attributes_count
            out.flush();
            return all.toByteArray();
        } catch (IOException e) {
            throw new RuntimeException(e);
        }
    }

    private static String padString(long seed, int j, int len) {
        int L = Math.max(8, len);
        StringBuilder sb = new StringBuilder(L);
        sb.append('p').append(j).append('_');
        long x = seed * 0x9E3779B97F4A7C15L + j * 0xBF58476D1CE4E5B9L + 0x94D049BB133111EBL;
        while (sb.length() < L) {
            x ^= (x << 13);
            x ^= (x >>> 7);
            x ^= (x << 17);
            sb.append((char) ('a' + (int) Math.floorMod(x, 26L)));
        }
        return sb.substring(0, L);
    }

    static Class<?> defineHidden(String internalName, byte[] bytes) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodHandles.Lookup hidden = lookup.defineHiddenClass(bytes, true);
        return hidden.lookupClass();
    }

    static Class<?> defineHiddenNoInit(String internalName, byte[] bytes) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodHandles.Lookup hidden = lookup.defineHiddenClass(bytes, false);
        return hidden.lookupClass();
    }

    static Class<?> defineAppClass(String internalName, byte[] bytes) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        return lookup.defineClass(bytes);
    }

    static MethodHandle findStaticInt(Class<?> cls, String name) throws Throwable {
        return MethodHandles.lookup().findStatic(cls, name, MethodType.methodType(int.class));
    }

    private static final class Cp {
        final ByteArrayOutputStream buf = new ByteArrayOutputStream(2048);
        final DataOutputStream out = new DataOutputStream(buf);
        final HashMap<String, Integer> utf8Cache = new HashMap<>();
        final HashMap<String, Integer> clsCache = new HashMap<>();
        int count = 1;

        int utf8(String s) {
            Integer old = utf8Cache.get(s);
            if (old != null) {
                return old;
            }
            int idx = count++;
            try {
                out.writeByte(1);
                out.writeUTF(s);
            } catch (IOException e) {
                throw new RuntimeException(e);
            }
            utf8Cache.put(s, idx);
            return idx;
        }

        int cls(String name) {
            Integer old = clsCache.get(name);
            if (old != null) {
                return old;
            }
            int ni = utf8(name);
            int idx = count++;
            try {
                out.writeByte(7);
                out.writeShort(ni);
            } catch (IOException e) {
                throw new RuntimeException(e);
            }
            clsCache.put(name, idx);
            return idx;
        }

        int nameAndType(String name, String desc) {
            int n = utf8(name);
            int d = utf8(desc);
            int idx = count++;
            try {
                out.writeByte(12);
                out.writeShort(n);
                out.writeShort(d);
            } catch (IOException e) {
                throw new RuntimeException(e);
            }
            return idx;
        }

        int methodref(String owner, String name, String desc) {
            int c = cls(owner);
            int nt = nameAndType(name, desc);
            int idx = count++;
            try {
                out.writeByte(10);
                out.writeShort(c);
                out.writeShort(nt);
            } catch (IOException e) {
                throw new RuntimeException(e);
            }
            return idx;
        }
    }
}
