package lab.common;

import java.util.ArrayList;
import java.util.List;

/**
 * Детерминированные статистические примитивы, ровно в той форме, которая
 * зафиксирована в Final2.md §2 и §5.2:
 *
 * <ul>
 *   <li>{@code median} чётного числа элементов = среднее двух центральных
 *       порядковых статистик;</li>
 *   <li>{@code MAD(X) = median{|x_i − median(X)|}};</li>
 *   <li>{@code P_q(X)} — квантиль уровня q, тип 7 (линейная интерполяция,
 *       Hyndman–Fan), как требует §2;</li>
 *   <li>{@code TS} — оценка Theil–Sen (медиана попарных наклонов), §5.2.</li>
 * </ul>
 *
 * <p>Все функции чистые и не зависят от порядка входного массива, кроме {@code TS},
 * который предполагает, что точки уже хронологически упорядочены (см. §5.2:
 * «сортировки устойчивые, порядок хронологический»).</p>
 */
public final class Stats {

    private Stats() {
    }

    /** Медиана. Пустой массив → NaN (вызывающий код обязан проверять). */
    public static double median(double[] x) {
        if (x.length == 0) {
            return Double.NaN;
        }
        double[] c = x.clone();
        java.util.Arrays.sort(c);
        int n = c.length;
        if (n % 2 == 1) {
            return c[n / 2];
        }
        return 0.5 * (c[n / 2 - 1] + c[n / 2]);
    }

    public static double median(List<Double> x) {
        double[] a = new double[x.size()];
        for (int i = 0; i < a.length; i++) {
            a[i] = x.get(i);
        }
        return median(a);
    }

    /** MAD(X) = median{|x_i − median(X)|}. */
    public static double mad(double[] x) {
        if (x.length == 0) {
            return Double.NaN;
        }
        double med = median(x);
        double[] dev = new double[x.length];
        for (int i = 0; i < x.length; i++) {
            dev[i] = Math.abs(x[i] - med);
        }
        return median(dev);
    }

    public static double mean(double[] x) {
        if (x.length == 0) {
            return Double.NaN;
        }
        double s = 0;
        for (double v : x) {
            s += v;
        }
        return s / x.length;
    }

    /**
     * Квантиль уровня q, тип 7 (Hyndman–Fan). q ∈ [0,1].
     * Для n = 1 возвращает единственный элемент. Для пустого массива — NaN.
     */
    public static double quantile7(double[] values, double q) {
        if (values.length == 0) {
            return Double.NaN;
        }
        if (q <= 0) {
            double m = Double.POSITIVE_INFINITY;
            for (double v : values) {
                m = Math.min(m, v);
            }
            return m;
        }
        if (q >= 1) {
            double m = Double.NEGATIVE_INFINITY;
            for (double v : values) {
                m = Math.max(m, v);
            }
            return m;
        }
        double[] c = values.clone();
        java.util.Arrays.sort(c);
        int n = c.length;
        double h = (n - 1) * q;             // 0-based позиция
        int lo = (int) Math.floor(h);
        int hi = (int) Math.ceil(h);
        if (lo == hi) {
            return c[lo];
        }
        double frac = h - lo;
        return c[lo] + frac * (c[hi] - c[lo]);
    }

    public static double clip01(double z) {
        if (Double.isNaN(z)) {
            return Double.NaN;
        }
        return Math.min(1.0, Math.max(0.0, z));
    }

    public static double clip(double z, double lo, double hi) {
        return Math.min(hi, Math.max(lo, z));
    }

    /**
     * Оценка Theil–Sen: медиана попарных наклонов (y_j − y_i)/(t_j − t_i) для всех
     * i &lt; j с t_j &gt; t_i. Требует n ≥ 3 точек (иначе — исключение, §5.2).
     */
    public static double theilSen(double[] t, double[] y) {
        if (t.length != y.length) {
            throw new IllegalArgumentException("length mismatch");
        }
        if (t.length < 3) {
            throw new IllegalArgumentException("Theil-Sen requires n >= 3 points");
        }
        // Верхняя граница числа пар i<j с t_j > t_i. При больших n (десятки тысяч
        // точек) попарный список достигает сотен миллионов элементов, поэтому
        // работаем с примитивным массивом известного размера: без боксинга
        // (List<Double>) и без клона под сортировку (median(double[]) копирует).
        long cap = (long) t.length * (t.length - 1) / 2;
        if (cap > Integer.MAX_VALUE - 8L) {
            throw new IllegalStateException("Theil-Sen input too large: n=" + t.length);
        }
        long cnt = 0;
        for (int i = 0; i < t.length; i++) {
            for (int j = i + 1; j < t.length; j++) {
                if (t[j] > t[i]) {
                    cnt++;
                }
            }
        }
        if (cnt == 0) {
            return Double.NaN;   // все t_i совпадают — наклон не определён
        }
        double[] a = new double[(int) cnt];
        int m = 0;
        for (int i = 0; i < t.length; i++) {
            for (int j = i + 1; j < t.length; j++) {
                if (t[j] > t[i]) {
                    a[m++] = (y[j] - y[i]) / (t[j] - t[i]);
                }
            }
        }
        return medianInPlace(a);
    }

    /**
     * Медиана массива, который вызывающий код больше не использует: сортирует
     * переданный массив на месте (без клона). Для очень больших входов экономит
     * память вдвое по сравнению с {@link #median(double[])}.
     */
    static double medianInPlace(double[] c) {
        if (c.length == 0) {
            return Double.NaN;
        }
        java.util.Arrays.sort(c);
        int n = c.length;
        if (n % 2 == 1) {
            return c[n / 2];
        }
        return 0.5 * (c[n / 2 - 1] + c[n / 2]);
    }

    /** Число точек серии, если её можно использовать (n ≥ 3), иначе {@code null}. */
    public static Double theilSenOrNull(double[] t, double[] y) {
        if (t == null || y == null || t.length < 3 || t.length != y.length) {
            return null;
        }
        return theilSen(t, y);
    }

    /** Ранняя треть индексов {0..ceil(n/3)−1} (0-based). */
    public static int[] earlyThird(int n) {
        int k = (int) Math.ceil(n / 3.0);
        int[] r = new int[k];
        for (int i = 0; i < k; i++) {
            r[i] = i;
        }
        return r;
    }

    /** Поздняя треть индексов {floor(2n/3)..n−1} (0-based). */
    public static int[] lateThird(int n) {
        int from = (int) Math.floor(2.0 * n / 3.0);
        if (from < 0) {
            from = 0;
        }
        int[] r = new int[n - from];
        for (int i = 0; i < r.length; i++) {
            r[i] = from + i;
        }
        return r;
    }

    public static double[] pick(double[] src, int[] idx) {
        double[] out = new double[idx.length];
        for (int i = 0; i < idx.length; i++) {
            out[i] = src[idx[i]];
        }
        return out;
    }

    public static boolean approx(double a, double b, double eps) {
        if (Double.isNaN(a) || Double.isNaN(b)) {
            return false;
        }
        return Math.abs(a - b) <= eps;
    }
}
