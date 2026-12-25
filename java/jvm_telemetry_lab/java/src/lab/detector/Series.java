package lab.detector;

import lab.common.Stats;

/**
 * Ряд точек (t_i, y_i) в одной шкале времени JFR (секунды, эпоха JFR) и в
 * собственных единицах y. Ряды — основа всех каналов Final2.md.
 */
public final class Series {

    public final String name;
    public final double[] t;
    public final double[] y;

    public Series(String name, double[] t, double[] y) {
        if (t.length != y.length) {
            throw new IllegalArgumentException("Series length mismatch for " + name);
        }
        this.name = name;
        this.t = t;
        this.y = y;
    }

    public int size() {
        return t.length;
    }

    public boolean enough(int n) {
        return t.length >= n;
    }

    /** Наклон Theil–Sen или NaN, если точек меньше 3. */
    public double slope() {
        return t.length < 3 ? Double.NaN : Stats.theilSen(t, y);
    }

    public double firstT() {
        return t[0];
    }

    public double lastT() {
        return t[t.length - 1];
    }

    public double span() {
        return t.length < 2 ? 0 : t[t.length - 1] - t[0];
    }

    public double lastY() {
        return y[y.length - 1];
    }

    /** Подряд идущие точки со временем в [from, to). */
    public Series window(double from, double to) {
        int a = -1;
        int b = -1;
        for (int i = 0; i < t.length; i++) {
            if (t[i] >= from && t[i] < to) {
                if (a < 0) {
                    a = i;
                }
                b = i + 1;
            }
        }
        if (a < 0) {
            return new Series(name, new double[0], new double[0]);
        }
        return slice(a, b);
    }

    public Series slice(int from, int toExclusive) {
        int n = Math.max(0, toExclusive - from);
        double[] nt = new double[n];
        double[] ny = new double[n];
        System.arraycopy(t, from, nt, 0, n);
        System.arraycopy(y, from, ny, 0, n);
        return new Series(name, nt, ny);
    }

    /** Ранняя треть (индексы {0..ceil(n/3)−1}). */
    public double[] earlyY() {
        return Stats.pick(y, Stats.earlyThird(y.length));
    }

    /** Поздняя треть. */
    public double[] lateY() {
        return Stats.pick(y, Stats.lateThird(y.length));
    }

    public static double medianOf(double[] a) {
        return Stats.median(a);
    }
}
