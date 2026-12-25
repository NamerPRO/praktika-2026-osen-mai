package apps.a_bullet_straight_to_the_heart_controlling_stake;

/**
 * Local template class A for the ABSTH controlling-stake metaspace scenarios.
 * Bytecode is loaded from this class's resource by child ClassLoaders or
 * MethodHandles.Lookup.defineHiddenClass.
 */
public class AbsthMetaTemplate {
    public int a;
    public long b;
    public String c = "absth-metaspace-template-a";
    public double d = 1.0;

    public int m1(int x) {
        return x + a;
    }

    public long m2(long x) {
        return x + b;
    }

    public String m3() {
        return c;
    }

    public double m4(double x) {
        return x * 1.5 + a + d;
    }

    public int m5(int x, int y) {
        return (x ^ y) + a;
    }

    public long m6(long x, long y) {
        return (x + y) ^ b;
    }

    public int m7(int x) {
        return (x * 31) ^ a;
    }

    public long m8(long x) {
        return (x * 17L) + b;
    }
}
