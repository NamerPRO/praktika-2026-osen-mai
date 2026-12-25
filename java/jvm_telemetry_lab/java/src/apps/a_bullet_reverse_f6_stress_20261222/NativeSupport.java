package apps.a_bullet_reverse_f6_stress_20261222;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

/** Helpers for direct / memory-mapped buffer scenarios. */
final class NativeSupport {

    static final Path TMP_DIR = Path.of(System.getProperty("java.io.tmpdir"), "absth_rev_native_20261222");

    private NativeSupport() {
    }

    static Path newTempFile(String tag) {
        try {
            Files.createDirectories(TMP_DIR);
            Path p = Files.createTempFile(TMP_DIR, "absth_" + tag + "_", ".bin");
            p.toFile().deleteOnExit();
            return p;
        } catch (IOException e) {
            throw new IllegalStateException("cannot create native temp file", e);
        }
    }

    /** Open (create/truncate) a file and ensure it is at least {@code length} bytes long. */
    static FileChannel openSized(Path p, long length) {
        try {
            FileChannel ch = FileChannel.open(p, StandardOpenOption.CREATE,
                    StandardOpenOption.READ, StandardOpenOption.WRITE);
            if (ch.size() < length) {
                ch.position(length - 1);
                ch.write(ByteBuffer.allocate(1));
            }
            return ch;
        } catch (IOException e) {
            throw new IllegalStateException("cannot open mapped backing file", e);
        }
    }

    static MappedByteBuffer map(FileChannel ch, long offset, int length) {
        try {
            return ch.map(FileChannel.MapMode.READ_WRITE, offset, length);
        } catch (IOException e) {
            throw new IllegalStateException("cannot map buffer", e);
        }
    }

    /** Touch every 4 KiB page with an absolute write so pages are really committed. */
    static void touch(ByteBuffer b) {
        int len = b.capacity();
        if (len <= 0) {
            return;
        }
        b.put(0, (byte) 0x11);
        for (int i = 4096; i < len; i += 4096) {
            b.put(i, (byte) ((i >>> 12) | 0x21));
        }
        b.put(len - 1, (byte) 0x5a);
    }

    /** Touch a 4 KiB window (cyclic) inside a buffer. */
    static void touchWindow(ByteBuffer b, long seq) {
        int len = b.capacity();
        if (len <= 0) {
            return;
        }
        int pages = Math.max(1, (len + 4095) >>> 12);
        int page = (int) Math.floorMod(seq, pages);
        int start = page << 12;
        int end = Math.min(len, start + 4096);
        byte v = (byte) (seq & 0x7f);
        for (int i = start; i < end; i += 128) {
            b.put(i, v);
        }
        b.put(end - 1, (byte) (v ^ 0x33));
    }
}
