package apps.a_bullet_load_matched_extended_20261223;

import java.io.RandomAccessFile;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

/** Native/off-heap helpers: page touching, private mappings, Cleaner release. */
final class ExtNative {

    private ExtNative() {
    }

    static final long MIB = 1024L * 1024L;
    static final int PAGE = 4096;

    static void touch(ByteBuffer b) {
        if (b == null) {
            return;
        }
        int cap = b.capacity();
        if (cap <= 0) {
            return;
        }
        byte v = 1;
        for (int i = 0; i < cap; i += PAGE) {
            b.put(i, v);
            v = (byte) (v + 1);
        }
        b.put(cap - 1, (byte) 7);
    }

    static void touchFirst(ByteBuffer b) {
        if (b == null || b.capacity() <= 0) {
            return;
        }
        byte cur = b.get(0);
        b.put(0, (byte) (cur + 1));
    }

    static Path tempFile(String prefix) throws Exception {
        Path p = Files.createTempFile(prefix, ".bin");
        p.toFile().deleteOnExit();
        return p;
    }

    static void ensureLength(Path file, long length) throws Exception {
        try (RandomAccessFile raf = new RandomAccessFile(file.toFile(), "rw")) {
            if (raf.length() < length) {
                raf.setLength(length);
            }
        }
    }

    static MappedByteBuffer mapPrivate(Path file, long offset, long size) throws Exception {
        ensureLength(file, offset + size);
        try (FileChannel ch = FileChannel.open(file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
            return ch.map(FileChannel.MapMode.PRIVATE, offset, size);
        }
    }

    static void free(ByteBuffer b) {
        if (b == null) {
            return;
        }
        try {
            CleanerHolder.free(b);
        } catch (Throwable ignored) {
            // best effort; the GC cleaner will release eventually
        }
    }

    static void deleteQuietly(Path p) {
        if (p == null) {
            return;
        }
        try {
            Files.deleteIfExists(p);
        } catch (Throwable ignored) {
            // Windows may keep a mapped file busy until unmapped
        }
    }

    private static final class CleanerHolder {
        private static final Object UNSAFE;
        private static final Method INVOKE_CLEANER;

        static {
            Object u = null;
            Method m = null;
            try {
                Class<?> uc = Class.forName("sun.misc.Unsafe");
                Field f = uc.getDeclaredField("theUnsafe");
                f.setAccessible(true);
                u = f.get(null);
                m = uc.getMethod("invokeCleaner", ByteBuffer.class);
                m.setAccessible(true);
            } catch (Throwable ignored) {
                u = null;
                m = null;
            }
            UNSAFE = u;
            INVOKE_CLEANER = m;
        }

        static void free(ByteBuffer b) throws Exception {
            if (UNSAFE != null && INVOKE_CLEANER != null) {
                INVOKE_CLEANER.invoke(UNSAFE, b);
            }
        }
    }
}
