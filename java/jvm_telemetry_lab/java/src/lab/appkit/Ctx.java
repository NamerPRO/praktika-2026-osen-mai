package lab.appkit;

import java.util.Map;
import java.util.Random;

/**
 * Контекст сценария: детерминированный генератор, управление интенсивностью,
 * реестр диагностических величин и учёт нагрузки.
 */
public interface Ctx {

    Random rng();

    /** Текущая нормированная интенсивность [0..1], задаваемая извне. */
    double intensity();

    boolean running();

    long now();

    Map<String, Object> params();

    double param(String k, double dflt);

    int paramI(String k, int dflt);

    String paramS(String k, String dflt);

    /** Зарегистрировать «запрос» — используется для расчёта RPS/Conc/Queue. */
    void recordRequest();

    /** Публикация диагностической величины (видна в /telemetry/snapshot). */
    void report(String key, double value);

    /** Установить текущую наблюдаемую нагрузку (отражается в телеметрии). */
    void setLoad(double rps, double concurrency, double queue);
}
