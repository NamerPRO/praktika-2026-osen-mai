package apps.metaspace;

/**
 * Шаблон класса для сценариев утечек Metaspace.
 *
 * <p>Класс намеренно не имеет статических полей и тяжёлых зависимостей: его
 * байткод определяется в дочерних загрузчиках или как hidden-класс. Каждое
 * определение создаёт отдельные метаданные класса в Metaspace, поэтому рост
 * Metaspace не сопровождается ростом кучи.</p>
 */
public class MetaTemplate {
    public int a;
    public long b;
    public String c = "metaspace-template";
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
