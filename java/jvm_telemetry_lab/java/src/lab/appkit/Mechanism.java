package lab.appkit;

import java.util.Map;

/**
 * Механизм сценария: воспроизводимая единица поведения памяти.
 *
 * <p>Хук {@link #onRequest(Ctx)} вызывается рабочими потоками при обработке
 * «запроса» (для per-request-утечек), {@link #step(Ctx)} — периодически
 * планировщиком (для фоновых структур). Один механизм может использовать оба
 * хука. Реализации обязаны быть детерминированы при данном seed и параметрах.</p>
 */
public interface Mechanism {

    default void start(Ctx c) {
    }

    default void onRequest(Ctx c) {
    }

    default void step(Ctx c) {
    }

    default void setIntensity(double v) {
    }

    default void stop() {
    }

    default Map<String, Object> stats() {
        return Map.of();
    }

    /** Подавление устранения мёртвого кода: удерживаем вычисленное значение. */
    static void hold(Object o) {
        Hold.BLACKHOLE = o;
    }

    final class Hold {
        static volatile Object BLACKHOLE;
    }
}
