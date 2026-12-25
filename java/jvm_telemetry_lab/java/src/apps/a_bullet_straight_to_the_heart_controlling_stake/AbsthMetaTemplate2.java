package apps.a_bullet_straight_to_the_heart_controlling_stake;

/**
 * Larger template class B for the ABSTH controlling-stake metaspace scenarios.
 * It carries more methods and constants so class metadata size differs from A.
 */
public class AbsthMetaTemplate2 {
    public int a;
    public long b;
    public String c = "absth-metaspace-template-b";
    public double d = 2.5;
    public int[] e = new int[] {1, 2, 3, 5, 8, 13};
    public String f = "secondary-payload-constant";

    public int m1(int x) {
        return (x + a) ^ 0x55;
    }

    public long m2(long x) {
        return (x + b) * 3L;
    }

    public String m3() {
        return f + ":" + c;
    }

    public double m4(double x) {
        return x * 2.5 + a + d;
    }

    public int m5(int x, int y) {
        return (x ^ y) + a + (x & 7);
    }

    public long m6(long x, long y) {
        return (x + y) ^ b ^ (x << 3);
    }

    public int m7(int x) {
        return (x * 31) ^ (a + 7);
    }

    public long m8(long x) {
        return (x * 17L) + b - 11L;
    }

    public int m9(int x) {
        int r = x;
        for (int i = 0; i < e.length; i++) {
            r = r * 3 + e[i] + i;
        }
        return r ^ a;
    }

    public long m10(long x) {
        long r = x + b;
        for (int i = 1; i <= 5; i++) {
            r += (r << 2) ^ (i * 0x9E37L);
        }
        return r;
    }

    public String m11(int x) {
        switch (x & 3) {
            case 0:
                return "alpha";
            case 1:
                return "beta";
            case 2:
                return "gamma";
            default:
                return "delta";
        }
    }

    public double m12(double x, double y) {
        double s = 0.0;
        for (int i = 0; i < e.length; i++) {
            s += x * e[i] + y / (i + 1.0);
        }
        return s + d;
    }

    public int m13(int x, int y, int z) {
        return (x * y) ^ (z * 13) ^ a;
    }

    public long m14(long x, int y) {
        return (x << (y & 7)) + b;
    }

    public String m15(int x, String s) {
        return s + "-" + x + "-" + c;
    }

    public int m16() {
        return e[0] + e[e.length - 1] + a;
    }
}
