#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Генератор корпуса экспериментальных приложений (§6–§9 задания).

Из авторской таблицы сценариев (ниже) порождает:
  * 100 самостоятельных Java-приложений с утечками/истощениями — java/src/apps/leak/LeakNNN.java
  * 100 самостоятельных доброкачественных Java-приложений — java/src/apps/benign/BenignNNN.java
  * машиночитаемый каталог сценариев — catalog/scenarios/<ID>.yaml
  * сводные индексы — catalog/index.json, catalog/apps.tsv

Каждый сценарий задаётся явно (механизмы, параметры, профиль роста, нагрузка,
описание, ожидаемое поведение); генератор лишь механически разворачивает
таблицу в исходники и метаданные, устраняя ручное копирование.
"""

import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JAVA_LEAK = os.path.join(ROOT, "java", "src", "apps", "leak")
JAVA_BENIGN = os.path.join(ROOT, "java", "src", "apps", "benign")
CATALOG = os.path.join(ROOT, "catalog")
SCEN = os.path.join(CATALOG, "scenarios")

# ----------------------------------------------------------------------------
# Метаданные механизмов: класс сценария, тип(ы) утечки, домен памяти,
# механизм удержания и обоснование классификации (§9 задания).
# ----------------------------------------------------------------------------
MECH_META = {
    # --- утечки: удержание ненужных объектов ---------------------------------
    "LongStackFrame": ("heap_retention", ["Long Stack Frame"], ["heap"],
                       "локальная переменная метода удерживает крупный DTO до выхода из метода",
                       "объект, ненужный после извлечения полей, остаётся достижимым из GC root-стека"),
    "InnerClassReference": ("heap_retention", ["Inner Class Reference"], ["heap"],
                            "нестатический внутренний класс неявно держит this$0 -> большое поле",
                            "утечка через скрытую ссылку на внешний экземпляр"),
    "ShutdownHookLeak": ("heap_retention", ["Shutdown Hook"], ["heap"],
                         "поток shutdown-хука замыкает крупный объект и живёт вечно",
                         "зарегистрированные хуки — GC root; замыкание удерживает объект навсегда"),
    "SubListView": ("heap_retention", ["SubList View"], ["heap"],
                    "subList-представление хранит ссылку на весь исходный список",
                    "логически 10 элементов удерживают миллион исторических элементов"),
    "XmlDomNodes": ("heap_retention", ["XML DOM Nodes"], ["heap"],
                    "узел DOM держит родительский Document целиком",
                    "сохранение Node удерживает всё дерево"),
    "ThreadLocalReused": ("heap_retention", ["ThreadLocal"], ["heap"],
                          "ThreadLocal не очищается на переиспользуемых потоках",
                          "контекст предыдущего запроса остаётся на потоке пула"),
    "ThreadLocalVirtualThreads": ("heap_retention", ["ThreadLocal"], ["heap"],
                                  "ThreadLocal-кэш библиотеки на виртуальных потоках не переиспользуется",
                                  "каждый поток создаёт заново и удерживает объект до завершения"),
    "TimerSseLeak": ("heap_retention", ["Timer / SSE Leak"], ["heap"],
                     "задача scheduleAtFixedRate никогда не отменяется",
                     "зомби-задача удерживает emitter и связанные объекты"),
    "PersistenceContext": ("heap_retention", ["Hibernate Persistence Context"], ["heap"],
                           "кэш первого уровня не очищается до конца транзакции",
                           "все прочитанные сущности остаются в персистентном контексте"),
    "TimerRetention": ("heap_retention", ["Timer / SSE Leak"], ["heap"],
                       "Timer не отменяется и удерживает замыкание",
                       "поток Timer-а держит payload до конца процесса"),
    "ObserverLeak": ("heap_retention", ["Observer Leak"], ["heap"],
                     "слушатель на долгоживущем окне захватывает состояние и не снимается",
                     "не снятый listener удерживает захваченный объект"),
    "ListenerChain": ("heap_retention", ["Observer Leak"], ["heap"],
                      "цепочка PropertyChangeListener не отписывается",
                      "каждый listener замыкает payload и остаётся в общем списке"),
    "SessionBloat": ("heap_retention", ["Session Bloat"], ["heap"],
                     "сессия создаётся на каждый запрос и живёт до таймаута",
                     "накопленные атрибуты сессий исчерпывают память под нагрузкой"),
    "ReferenceQueueBacklog": ("heap_retention", ["Reference Queue Backlog"], ["heap"],
                              "ReferenceQueue не вычитывается",
                              "референсы накапливаются, очередь растёт"),
    "ArrayResizeLeak": ("heap_retention", ["Array Resize"], ["heap"],
                        "старые массивы при перевыделении удерживаются",
                        "исторические копии массива остаются достижимыми"),

    # --- утечки: неограниченный рост структур --------------------------------
    "UnboundedKeySet": ("unbounded_growth", ["Unbounded Key Set"], ["heap"],
                        "множество ключей идемпотентности без лимита и TTL",
                        "это не утечка ссылки, а неограниченный рост структуры"),
    "UnboundedAsyncQueue": ("unbounded_growth", ["Unbounded Async Queue"], ["heap"],
                            "неограниченная очередь задач удерживает крупные payload",
                            "производитель быстрее потребителя — очередь растёт"),
    "DiyCache": ("unbounded_growth", ["DIY Cache"], ["heap"],
                 "HashMap-кэш без вытеснения и TTL",
                 "карта растёт неограниченно и удерживает крупные значения"),
    "CacheKeyProblems": ("unbounded_growth", ["Cache Key Problems"], ["heap"],
                         "мутирующий ключ ломает равенство, кэш наполняется дубликатами",
                         "нужное значение не находится, кэш бесконтрольно растёт"),
    "HighCardinalityTags": ("unbounded_growth", ["High-Cardinality Tags"], ["heap"],
                            "реестр метрик с уникальным значением тега на запрос",
                            "число временных серий растёт неограниченно"),
    "SoftRefCacheAbuse": ("unbounded_growth", ["SoftReference Cache"], ["heap"],
                          "SoftReference-кэш без вытеснения",
                          "записи освобождаются только под давлением, структура растёт"),
    "StaticCollectionGrowth": ("unbounded_growth", ["Static Collection"], ["heap"],
                               "статическая коллекция с постоянным ростом",
                               "структура не имеет предела роста"),
    "WeakHashMapMisuse": ("unbounded_growth", ["WeakHashMap Misuse"], ["heap"],
                          "ключи WeakHashMap сильно удерживаются в другом месте",
                          "записи никогда не вытесняются"),
    "ByteArrayOutputStreamGrowth": ("unbounded_growth", ["Stream Growth"], ["heap"],
                                    "ByteArrayOutputStream только дописывается",
                                    "буфер потока растёт без reset()"),
    "PropertiesGrowth": ("unbounded_growth", ["Properties Growth"], ["heap"],
                         "долгоживущий Properties с постоянным добавлением ключей",
                         "структура растёт неограниченно"),
    "InternerGrowth": ("unbounded_growth", ["String Interner"], ["heap"],
                       "ручной interner строк с сильными ссылками",
                       "пул интернированных строк растёт неограниченно"),

    # --- утечки потоков и ресурсов, истощение ---------------------------------
    "ThreadLeak": ("thread_leak", ["Thread Leak"], ["threads"],
                   "пул потоков создаётся на запрос и не закрывается",
                   "рабочие потоки — GC roots, накапливаются без shutdown()"),
    "ConnectionLeak": ("resource_leak", ["Connection Leak"], ["native", "heap"],
                       "соединение не возвращается в пул при исключении",
                       "пул исчерпывается, удержанные соединения держат сокеты и буферы"),
    "HttpClientLeak": ("resource_leak", ["HttpClient Leak"], ["threads", "native"],
                       "новый HttpClient на каждый запрос",
                       "каждый клиент поднимает пул потоков и NIO-селектор вне кучи"),
    "ExecutorQueueGrowth": ("resource_leak", ["Executor Queue Growth"], ["heap", "threads"],
                            "пул создаётся на запрос, задачи удерживаются в очереди",
                            "незакрытые executors и их очереди накапливаются"),
    "StreamLeak": ("resource_leak", ["Stream Leak"], ["heap"],
                   "потоки не закрываются и удерживают буферы",
                   "незакрытые ресурсы остаются достижимыми"),
    "ResultSetLeak": ("resource_leak", ["ResultSet Leak"], ["heap"],
                      "ResultSet-подобные наборы не закрываются",
                      "крупные наборы строк удерживаются в статическом списке"),
    "Deadlock": ("resource_exhaustion", ["Deadlock"], ["threads"],
                 "циклическое ожидание через вложенные synchronized",
                 "формально не утечка памяти, а истощение потоков"),
    "ConcurrentHashMapComputeDeadlock": ("resource_exhaustion", ["Deadlock Pro"], ["threads"],
                                         "вложенные compute двух карт — скрытый deadlock",
                                         "циклический захват блокировок внутри библиотечного метода"),
    "ThreadStarvation": ("resource_exhaustion", ["Thread Starvation"], ["threads"],
                         "долгие синхронные операции исчерпывают пул",
                         "не утечка памяти, а истощение ограниченного ресурса — потоков"),
    "ThreadPoolSelfSubmit": ("resource_exhaustion", ["Thread Pool Self-Submit"], ["threads"],
                             "подзадачи отправляются в тот же пул",
                             "свободных потоков нет — очередь не обрабатывается"),

    # --- вне-кучная память, Metaspace, фрагментация ---------------------------
    "DirectByteBufferLeak": ("offheap_accumulation", ["Direct ByteBuffer"], ["offheap"],
                             "прямой буфер удерживается ссылкой, Cleaner не срабатывает",
                             "память вне кучи ограничена MaxDirectMemorySize и не видна GC"),
    "NativeFragmentation": ("native_fragmentation", ["Native Fragmentation"], ["native"],
                            "чередующиеся выделения/освобождения буферов разных размеров",
                            "освобождённые блоки дробят память на дырки; RSS не падает"),
    "MappedBufferLeak": ("offheap_accumulation", ["Mapped ByteBuffer"], ["offheap", "native"],
                         "MappedByteBuffer удерживается ссылкой",
                         "отображаемая память остаётся занятой"),
    "ClassLoaderLeak": ("metaspace_growth", ["ClassLoader Leak"], ["metaspace"],
                        "URLClassLoader не собирается, пока живы его классы/экземпляры",
                        "каждая загрузка навсегда оставляет свой ClassLoader и метаданные"),
    "MetaspaceClassGrowth": ("metaspace_growth", ["Metaspace Growth"], ["metaspace"],
                             "retained Class-объекты удерживают Metaspace",
                             "классы не выгружаются, Metaspace растёт"),

    # --- внешний ввод ---------------------------------------------------------
    "XmlBillionLaughs": ("input_driven", ["XML Billion Laughs"], ["heap"],
                         "рекурсивное разворачивание сущностей при разборе XML",
                         "крошечный вход экспоненциально разворачивается в память"),
    "NumberParse": ("input_driven", ["Number Parse"], ["heap"],
                    "BigDecimal.toPlainString для 1E999999",
                    "один вход порождает строку астрономической длины"),
    "InputRetention": ("input_driven", ["Input Retention"], ["heap"],
                       "сырые входные данные накапливаются без ограничения",
                       "объём памяти пропорционален накопленному входу"),

    # --- доброкачественные ----------------------------------------------------
    "StableWork": ("benign_stable", [], ["heap"],
                   "короткоживущие объекты, постоянный рабочий набор",
                   "память стабильна: объекты умирают молодыми"),
    "WarmupThenStable": ("benign_warmup", [], ["heap"],
                         "интенсивный прогрев с последующей стабилизацией",
                         "рост только в прогрев, затем плато"),
    "BoundedLruCache": ("benign_bounded_cache", [], ["heap"],
                        "LRU-кэш с вытеснением по maximumSize",
                        "размер ограничен, память стабилизируется"),
    "BoundedTtlCache": ("benign_bounded_cache", [], ["heap"],
                        "кэш с истечением записей по TTL",
                        "записи удаляются, объём ограничен"),
    "LegitCacheGrowthPlateau": ("benign_bounded_cache", [], ["heap"],
                                "кэш заполняется до проектной ёмкости и стабилизируется",
                                "легитимный рост до плато, затем без роста"),
    "LoadChangeNoLeak": ("benign_load_change", [], ["heap"],
                         "память не зависит от интенсивности запросов",
                         "аллокация и освобождение, память стабильна"),
    "PeriodicWorkingSet": ("benign_periodic", [], ["heap"],
                           "периодический рабочий набор: окно берётся и освобождается",
                           "пилообразный профиль без накопления"),
    "TempSpikeThenRelease": ("benign_spike_release", [], ["heap"],
                             "временный большой пик с последующим освобождением",
                             "heap возвращается к базовому уровню"),
    "AllocationChurn": ("benign_churn", [], ["heap"],
                        "циклы интенсивных аллокаций с молодыми объектами",
                        "высокий темп аллокаций, но не рост live set"),
    "ThreadPoolNormal": ("benign_pool_normal", [], ["threads"],
                         "один управляемый пул, корректное завершение",
                         "число потоков ограничено"),
    "ConnectionPoolNormal": ("benign_pool_normal", [], ["native"],
                             "соединения берутся и возвращаются в пул",
                             "размер пула фиксирован"),
    "BoundedQueue": ("benign_bounded_queue", [], ["heap"],
                     "ограниченная очередь с back-pressure",
                     "глубина очереди не превышает ёмкость"),
    "DirectBufferPool": ("benign_offheap_pool", [], ["offheap"],
                         "ограниченный пул прямых буферов, возврат в пул",
                         "объём вне кучи стабилен"),
    "MappedBufferReleased": ("benign_offheap_pool", [], ["offheap", "native"],
                             "отображаемые регионы освобождаются при перевыделении",
                             "активен один регион за раз"),
    "WeakRefUsage": ("benign_reference", [], ["heap"],
                     "слабые ссылки: объекты освобождаются сразу",
                     "собранные ссылки не удерживают память"),
    "SoftRefRelease": ("benign_reference", [], ["heap"],
                       "SoftReference-кэш освобождается под давлением",
                       "записи вычищаются, объём ограничен"),
    "IdempotencyCacheTtl": ("benign_bounded_cache", [], ["heap"],
                            "окно дедупликации ограничено по времени",
                            "ключи истекают и удаляются"),
    "MetricsBoundedTags": ("benign_stable", [], ["heap"],
                           "метрики с ограниченным набором значений тегов",
                           "кардинальность ограничена"),
    "TimerTaskCancelled": ("benign_timer", [], ["heap", "threads"],
                           "периодические задачи корректно отменяются",
                           "число активных задач ограничено"),
    "ObserverListenerRemoved": ("benign_stable", [], ["heap"],
                                "наблюдатель подключается и снимается в том же запросе",
                                "захваченное состояние освобождается"),
    "ThreadLocalRemoved": ("benign_stable", [], ["heap"],
                           "ThreadLocal очищается через remove() в finally",
                           "контекст не остаётся на потоке"),
    "VirtualThreadsFinish": ("benign_stable", [], ["heap", "threads"],
                             "виртуальные потоки завершаются и не закрепляются",
                             "число живых потоков ограничено"),
    "StreamingParse": ("benign_streaming", [], ["heap"],
                       "потоковая обработка по чанкам без удержания входа",
                       "память пропорциональна одному чанку"),
    "BatchProcessingClear": ("benign_streaming", [], ["heap"],
                             "пакетная обработка с периодической очисткой",
                             "объём ограничен размером пакета"),
    "NumberParseBounded": ("benign_streaming", [], ["heap"],
                           "валидация диапазона до разбора числа",
                           "большие входы отклоняются"),
    "SlidingWindowDeque": ("benign_streaming", [], ["heap"],
                           "скользящее окно на ArrayDeque фиксированного размера",
                           "окно ограничено, старое вытесняется"),
    "ReportGeneration": ("benign_spike_release", [], ["heap"],
                         "генерация отчёта с освобождением промежуточных структур",
                         "память возвращается после запроса"),
    "ReusedHttpClient": ("benign_pool_normal", [], ["threads"],
                         "один переиспользуемый HttpClient",
                         "число потоков и селекторов стабильно"),
    "InputValidated": ("benign_streaming", [], ["heap"],
                       "слишком большой вход отклоняется до обработки",
                       "объём памяти ограничен валидацией"),
    "StartupClassloadStable": ("benign_stable", [], ["metaspace"],
                               "классы загружаются один раз при старте",
                               "Metaspace стабильна"),
    "FileRoundTrip": ("benign_pool_normal", [], ["native"],
                      "файловые каналы закрываются через try-with-resources",
                      "дескрипторы не накапливаются"),
}


def render_num(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    return json.dumps(str(v), ensure_ascii=False)


def render_profile(prof):
    k = prof[0]
    if k == "constant":
        return "GrowthProfile.constant()"
    if k == "linear":
        return "GrowthProfile.linear(%s)" % render_num(prof[1])
    if k == "step":
        return "GrowthProfile.step(%s, %s)" % (render_num(prof[1]), render_num(prof[2]))
    if k == "periodic":
        return "GrowthProfile.periodic(%s, %s)" % (render_num(prof[1]), render_num(prof[2]))
    if k == "delayed":
        return "GrowthProfile.delayed(%s, %s)" % (render_num(prof[1]), render_num(prof[2]))
    if k == "accelerated":
        return "GrowthProfile.accelerated(%s, %s)" % (render_num(prof[1]), render_num(prof[2]))
    if k == "bursty":
        return "GrowthProfile.bursty(%s, %s, %s)" % (render_num(prof[1]), render_num(prof[2]), render_num(prof[3]))
    if k == "ramp_plateau":
        return "GrowthProfile.rampThenPlateau(%s, %s, %s)" % (render_num(prof[1]), render_num(prof[2]), render_num(prof[3]))
    if k == "sawtooth":
        return "GrowthProfile.sawtooth(%s, %s)" % (render_num(prof[1]), render_num(prof[2]))
    if k == "decay":
        return "GrowthProfile.decay(%s)" % render_num(prof[1])
    raise ValueError("unknown profile " + k)


def escape(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def java_string(s):
    return '"' + escape(s) + '"'


def java_doc(s):
    return s.replace("*/", "* /")


# ----------------------------------------------------------------------------
# Авторская таблица 100 leak/resource-сценариев.
# Формат: (mechs, profile, load, growth, desc, expected, detect)
#   mechs   — список (имя_механизма, {параметры})
# ----------------------------------------------------------------------------
def L(mechs, profile, load, growth, desc, expected, detect):
    return dict(mechs=mechs, profile=profile, load=load, growth=growth,
                desc=desc, expected=expected, detect=detect)


LEAK_APPS = [
    L([("LongStackFrame", {"dtoMiB": 8, "slowMs": 400})], ("constant",), (40, 8), "linear",
      "Long Stack Frame: большой DTO читается в локальную переменную и удерживается на время медленной постобработки",
      "heap растёт ступенями, пропорционально числу одновременных потоков, затем GC не снижает базовый уровень",
      "G1: медленный устойчивый рост used-кучи между сборками; G2: кандидат — объект DTO/byte[]"),
    L([("LongStackFrame", {"dtoMiB": 16, "slowMs": 1000})], ("constant",), (60, 16), "linear",
      "Long Stack Frame: увеличенный DTO 16 МиБ и длительная задержка увеличивают объём удержания",
      "высокая занятая куча при небольшом числе потоков; базовый уровень высокий",
      "G1: устойчивый положительный наклон; риск OOM конечен"),
    L([("LongStackFrame", {"dtoMiB": 4, "slowMs": 50})], ("constant",), (120, 4), "linear",
      "Long Stack Frame: короткая задержка и малый DTO — медленная форма удержания",
      "медленный рост, видимый только на длинном окне наблюдения",
      "G1: малый наклон, нужен длительный интервал для валидной серии"),
    L([("InnerClassReference", {"warehouseKiB": 6})], ("constant",), (30, 6), "linear",
      "Inner Class Reference: нестатический внутренний класс удерживает this$0 с большим каталогом",
      "каждый запрос оставляет Picker, удерживающий 32 МиБ Warehouse",
      "G1 + G2: кандидат — Picker; удержание через неявную ссылку"),
    L([("InnerClassReference", {"warehouseKiB": 5})], ("constant",), (20, 4), "linear",
      "Inner Class Reference: крупный внешний объект 64 МиБ удерживается через this$0",
      "быстрый рост при низком RPS",
      "G1: крутой наклон; G2: концентрация на классе внутреннего класса"),
    L([("InnerClassReference", {"warehouseBytes": 224})], ("linear", 0.005), (40, 8), "linear",
      "Inner Class Reference с постепенным разгоном нагрузки",
      "рост ускоряется вместе с RPS, но базовый уровень после GC тоже растёт",
      "проверка сопоставления окон по нагрузке (matched load)"),
    L([("ShutdownHookLeak", {"cacheMiB": 24})], ("constant",), (25, 4), "linear",
      "Shutdown Hook: каждый запрос регистрирует хук, замыкающий кэш",
      "число хуков растёт; память не освобождается ни одним GC",
      "G1: необратимый рост; лейбл retention via GC root"),
    L([("ShutdownHookLeak", {"cacheMiB": 8})], ("bursty", 20, 3, 120), (50, 6), "step",
      "Shutdown Hook с пачками запросов",
      "ступенчатый рост, синхронный пачкам нагрузки",
      "G3: рост по классам, если включено ObjectCount"),
    L([("SubListView", {"eventKiB": 8, "eventsPerRequest": 4})], ("constant",), (60, 6), "linear",
      "SubList View: subList хранит ссылку на весь список событий",
      "логически 10 элементов удерживают всю историю",
      "G1: устойчивый рост удерживаемой родительской структуры"),
    L([("SubListView", {"eventKiB": 16, "eventsPerRequest": 20})], ("constant",), (30, 8), "linear",
      "SubList View с крупными событиями и большим числом подписок",
      "быстрый рост родительского списка",
      "G2: кандидат — ArrayList родительского списка"),
    L([("XmlDomNodes", {"nodesPerRequest": 50})], ("constant",), (40, 4), "linear",
      "XML DOM Nodes: узлы удерживают весь Document",
      "каждый узел держит документ 400 КиБ, удержание быстро растёт",
      "G1: рост; G2: узлы DOM как кандидаты"),
    L([("XmlDomNodes", {"nodesPerRequest": 200})], ("constant",), (20, 4), "linear",
      "XML DOM Nodes: много узлов на запрос",
      "быстрое накопление узлов и документов",
      "G2: высокая концентрация на классе узлов"),
    L([("XmlDomNodes", {"nodesPerRequest": 20})], ("periodic", 0.5, 90), (60, 4), "periodic",
      "XML DOM Nodes с периодической нагрузкой",
      "пилообразный рост с общим положительным трендом",
      "G1: тренд на фоне периодичности"),
    L([("UnboundedKeySet", {"keysPerRequest": 20})], ("constant",), (80, 4), "linear",
      "Unbounded Key Set: фильтр идемпотентности без политики вытеснения",
      "множество растёт неограниченно; это не утечка ссылки, а рост структуры",
      "G1: рост; детектор должен отметить отсутствие вытеснения"),
    L([("UnboundedKeySet", {"keysPerRequest": 200})], ("constant",), (50, 8), "linear",
      "Unbounded Key Set: много ключей на запрос",
      "ускоренный рост множества",
      "G1: крутой наклон; риск OOM"),
    L([("ThreadLocalReused", {"contextKiB": 256})], ("constant",), (60, 8), "linear",
      "ThreadLocal на переиспользуемых потоках: remove() не вызывается",
      "рост ограничен числом потоков пула, но базовый уровень не снижается",
      "G1: ступенчатый рост к потолку числа потоков; G2: кандидат — byte[] контекста"),
    L([("ThreadLocalReused", {"contextKiB": 1024})], ("constant",), (40, 8), "linear",
      "ThreadLocal с крупным контекстом 1 МиБ",
      "объём удержания = потоки × контекст",
      "G1: рост пропорционален числу потоков"),
    L([("ThreadLocalReused", {"contextKiB": 64})], ("delayed", 60, 1.0), (100, 8), "linear",
      "ThreadLocal с отложенным проявлением",
      "первые 60 секунд медленно, затем стабилизация на удержании",
      "Warmup: отложенный рост после прогрева"),
    L([("ThreadLocalVirtualThreads", {"threads": 200, "schemaKiB": 100})], ("constant",), (40, 4), "step",
      "ThreadLocal-кэш на виртуальных потоках: схема создаётся заново",
      "пилообразный рост с удержанием активных виртуальных потоков",
      "G1: рост; домен heap"),
    L([("ThreadLocalVirtualThreads", {"threads": 500, "schemaKiB": 50})], ("constant",), (60, 6), "step",
      "ThreadLocal-кэш на большом числе виртуальных потоков",
      "большое число «потоков-держателей», удержание растёт с числом потоков",
      "телекоммуникация потоков: рост threadCount"),
    L([("ThreadLeak", {"threadsPerRequest": 4})], ("constant",), (20, 4), "linear",
      "Thread Leak: пул потоков на запрос без shutdown()",
      "число потоков растёт неограниченно, потоковые стеки вне кучи",
      "G1: рост кучи; container telemetry: рост RSS/threads"),
    L([("ThreadLeak", {"threadsPerRequest": 8})], ("constant",), (10, 4), "linear",
      "Thread Leak с большим числом потоков на запрос",
      "быстрый рост числа потоков, риск исчерпания потоков хоста",
      "container telemetry: резкий рост threads и native memory"),
    L([("UnboundedAsyncQueue", {"payloadKiB": 32, "consumerFrac": 1.0, "consumerMs": 75})], ("constant",), (30, 2), "linear",
      "Unbounded Async Queue: производитель быстрее потребителя",
      "крупные payload накапливаются в очереди",
      "G1: рост; G2: кандидат — byte[] payload"),
    L([("UnboundedAsyncQueue", {"payloadBytes": 512, "consumerFrac": 0.1667, "consumerMs": 10})], ("constant",), (80, 2), "linear",
      "Unbounded Async Queue с медленным потребителем",
      "очередь растёт очень быстро",
      "G1: крутой наклон; queue depth растёт в телеметрии нагрузки"),
    L([("Deadlock", {"heldMiB": 8})], ("constant",), (20, 4), "step",
      "Deadlock: циклическое ожидание двух мониторов",
      "память стабильна, истощаются потоки; не утечка памяти",
      "классификация resource_exhaustion; G1 не должен давать leak"),
    L([("ConcurrentHashMapComputeDeadlock", {})], ("constant",), (20, 4), "step",
      "Deadlock Pro: вложенные compute двух карт",
      "потоки залипают, память стабильна",
      "resource_exhaustion, без ложного heap-вердикта"),
    L([("ThreadStarvation", {"longOps": 4, "slowMs": 3000})], ("constant",), (40, 8), "constant",
      "Thread Starvation: долгие синхронные операции исчерпывают пул",
      "растёт глубина очереди, память стабильна",
      "resource_exhaustion; ожидаемый суточный вердикт — не leak"),
    L([("ThreadPoolSelfSubmit", {"poolSize": 3, "subtasks": 2})], ("constant",), (30, 4), "constant",
      "Thread Pool Self-Submit: подзадачи в тот же пул",
      "задачи зависают в очереди, объекты удерживаются",
      "resource_exhaustion с удержанием задач"),
    L([("DiyCache", {"valueKiB": 64, "keySpace": 2000000})], ("constant",), (80, 6), "linear",
      "DIY Cache: HashMap-кэш без вытеснения, мелкие значения",
      "медленный рост при высоком RPS",
      "G1: устойчивый рост; G2: кандидат — byte[] значения"),
    L([("DiyCache", {"valueKiB": 512, "keySpace": 1000000})], ("constant",), (40, 6), "linear",
      "DIY Cache с крупными значениями 512 КиБ",
      "быстрый рост объёма кэша",
      "G1: крутой наклон; риск OOM конечен"),
    L([("DiyCache", {"valueKiB": 2048, "keySpace": 500000})], ("constant",), (20, 4), "linear",
      "DIY Cache с очень крупными значениями",
      "очень быстрый рост, короткое время до OOM (в безопасном режиме)",
      "G1: наклон высок; watchdog должен сработать"),
    L([("CacheKeyProblems", {"valueKiB": 256, "bucket": 10000})], ("constant",), (50, 6), "linear",
      "Cache Key Problems: мутирующий ключ ломает равенство",
      "кэш наполняется дубликатами, нужное значение не находится",
      "G2: рост числа объектов-ключей без роста попаданий"),
    L([("CacheKeyProblems", {"valueKiB": 64, "bucket": 1000})], ("constant",), (80, 6), "linear",
      "Cache Key Problems с малым пространством ключей",
      "все ключи мутируют, кэш растёт без повторного использования",
      "G2: дубликаты ключей; G1: рост"),
    L([("HighCardinalityTags", {"seriesPerRequest": 50})], ("constant",), (60, 4), "linear",
      "High-Cardinality Tags: UUID в значении тега метрики",
      "реестр метрик растёт неограниченно",
      "G2: кандидат — Map$Node / double[] серий"),
    L([("HighCardinalityTags", {"seriesPerRequest": 200})], ("constant",), (40, 4), "linear",
      "High-Cardinality Tags с высокой кардинальностью",
      "очень быстрое число временных серий",
      "G1: рост; G2: концентрация на классах реестра"),
    L([("TimerSseLeak", {"payloadKiB": 128, "periodMs": 1000})], ("constant",), (30, 4), "linear",
      "Timer / SSE Leak: периодические задачи не отменяются",
      "зомби-задачи удерживают emitter",
      "G1: рост; G2: кандидат — emitter byte[]"),
    L([("TimerSseLeak", {"payloadKiB": 512, "periodMs": 500})], ("constant",), (50, 4), "linear",
      "Timer / SSE Leak с крупными emitter",
      "быстрый рост задолженности планировщика",
      "G1 + container: RAM растёт вместе с heap"),
    L([("PersistenceContext", {"entitiesPerTransaction": 500, "entityKiB": 4})], ("constant",), (30, 4), "linear",
      "Hibernate Persistence Context: кэш первого уровня не очищается",
      "объём пропорционален числу обработанных сущностей",
      "G2: кандидат — сущности/byte[] контекста"),
    L([("PersistenceContext", {"entitiesPerTransaction": 200, "entityKiB": 8})], ("constant",), (50, 4), "linear",
      "Persistence Context с крупными сущностями",
      "рост объёма контекста",
      "G1: устойчивый рост"),
    L([("ClassLoaderLeak", {"classesPerStep": 3, "classPayloadKiB": 8})], ("constant",), (5, 2), "linear",
      "ClassLoader Leak: новый URLClassLoader на каждую загрузку плагина",
      "Metaspace и число классов растут, ClassLoader не собирается",
      "H_meta: рост Metaspace; classLoad растёт, classUnload отсутствует"),
    L([("ClassLoaderLeak", {"classesPerStep": 10, "classPayloadKiB": 4})], ("constant",), (4, 2), "linear",
      "ClassLoader Leak с высокой скоростью загрузки",
      "быстрый рост Metaspace",
      "H_meta: VALID с ростом used; домен metaspace"),
    L([("MetaspaceClassGrowth", {"classesPerStep": 5})], ("constant",), (4, 2), "linear",
      "Metaspace Class Growth: retained Class-объекты",
      "Metaspace растёт без выгрузки классов",
      "H_meta: рост; G1 может быть нейтрален"),
    L([("MetaspaceClassGrowth", {"classesPerStep": 20})], ("constant",), (3, 2), "linear",
      "Metaspace Class Growth с высокой скоростью",
      "очень быстрый рост Metaspace",
      "H_meta: крутой тренд; риск OOM по Metaspace"),
    L([("ConnectionLeak", {"poolSize": 256, "connBufferKiB": 128, "failureRate": 0.5})], ("constant",), (60, 8), "linear",
      "Connection Leak: соединение не возвращается в пул при исключении",
      "пул исчерпывается, удержанные соединения держат буферы",
      "G1: рост; container: рост native/RSS"),
    L([("ConnectionLeak", {"poolSize": 512, "connBufferKiB": 256, "failureRate": 0.9})], ("constant",), (40, 8), "linear",
      "Connection Leak с высокой долей отказов",
      "быстрое исчерпание пула",
      "G1: крутой рост; G2: кандидат — Connection"),
    L([("HttpClientLeak", {"clientsPerRequest": 2})], ("constant",), (40, 4), "linear",
      "HttpClient Leak: новый клиент на каждый запрос",
      "растут потоки, селекторы и внекучные структуры",
      "container telemetry: рост threads и native memory"),
    L([("HttpClientLeak", {"clientsPerRequest": 4})], ("constant",), (30, 4), "linear",
      "HttpClient Leak с несколькими клиентами на запрос",
      "быстрый рост числа потоков вне кучи",
      "G1: слабый рост, container: сильный рост RSS"),
    L([("TimerRetention", {"payloadKiB": 64})], ("constant",), (40, 4), "linear",
      "Timer Retention: Timer не отменяется",
      "каждый Timer держит payload и поток",
      "G1: рост; threads растёт"),
    L([("TimerRetention", {"payloadKiB": 256})], ("constant",), (30, 4), "linear",
      "Timer Retention с крупными payload",
      "быстрый рост удерживаемой памяти",
      "G1: рост; G2: кандидат — Timer"),
    L([("DirectByteBufferLeak", {"bufferMiB": 4})], ("constant",), (40, 4), "linear",
      "Direct ByteBuffer: прямой буфер удерживается ссылкой",
      "прямая память растёт, heap стабилен",
      "H_native: residual growth при стабильном heap"),
    L([("DirectByteBufferLeak", {"bufferMiB": 16})], ("constant",), (30, 4), "linear",
      "Direct ByteBuffer с крупными буферами",
      "быстрый рост off-heap",
      "container: RSS растёт, heap стабилен"),
    L([("DirectByteBufferLeak", {"bufferMiB": 1})], ("constant",), (100, 6), "linear",
      "Direct ByteBuffer с мелкими буферами и высоким RPS",
      "медленный, но устойчивый рост off-heap",
      "container: медленный residual growth"),
    L([("NativeFragmentation", {"opsPerStep": 40, "minKiB": 16, "maxKiB": 4096, "liveLimit": 2000})], ("constant",), (60, 4), "constant",
      "Native Fragmentation: чередующиеся выделения/освобождения разных размеров",
      "живые данные ~50% RSS, остальное — дырки; heap стабилен",
      "container: RSS выше ожидаемого при стабильном heap"),
    L([("NativeFragmentation", {"opsPerStep": 200, "minKiB": 8, "maxKiB": 8192, "liveLimit": 4000})], ("constant",), (80, 4), "constant",
      "Native Fragmentation с интенсивным чередованием",
      "высокая фрагментация, RSS растёт без роста heap",
      "container: residual growth, G1 нейтрален"),
    L([("MappedBufferLeak", {"mapMiB": 8})], ("constant",), (30, 4), "linear",
      "Mapped Byte Buffer: отображаемый регион удерживается ссылкой",
      "mapped memory растёт, heap стабилен",
      "container + BufferPool mapped: рост вне кучи"),
    L([("MappedBufferLeak", {"mapMiB": 32})], ("constant",), (20, 4), "linear",
      "Mapped Byte Buffer с крупными регионами",
      "быстрый рост mapped-памяти",
      "H_native: residual growth"),
    L([("XmlBillionLaughs", {"depth": 8, "perLevel": 10, "leafKiB": 32, "expansionCap": 20000})], ("constant",), (10, 2), "bursty",
      "XML Billion Laughs: рекурсивное разворачивание сущностей",
      "короткие всплески огромного потребления кучи",
      "G1: всплески; input-driven leak"),
    L([("XmlBillionLaughs", {"depth": 10, "perLevel": 12, "leafKiB": 16, "expansionCap": 30000})], ("bursty", 10, 4, 60), (8, 2), "bursty",
      "XML Billion Laughs с глубокой вложенностью",
      "периодические пики памяти, управляемые входом",
      "Warmup: возможно WARMUP_UNCERTAIN на всплесках"),
    L([("NumberParse", {"exponent": 999999, "capChars": 5000000})], ("constant",), (20, 2), "bursty",
      "Number Parse: 1E999999 разворачивается в огромную строку",
      "один запрос порождает десятки-сотни МБ",
      "G1: крупные пики; input-driven"),
    L([("NumberParse", {"exponent": 100000, "capChars": 1000000})], ("constant",), (40, 2), "bursty",
      "Number Parse с меньшей экспонентой",
      "умеренные пики памяти",
      "G1: всплески без устойчивого тренда"),
    L([("InputRetention", {"inputKiB": 64})], ("constant",), (50, 4), "linear",
      "Input Retention: сырые входные данные накапливаются",
      "объём памяти пропорционален числу запросов",
      "G1: рост; G2: кандидат — byte[] входов"),
    L([("InputRetention", {"inputKiB": 256})], ("constant",), (30, 4), "linear",
      "Input Retention с крупными входами",
      "быстрый рост",
      "G1: крутой наклон"),
    L([("ObserverLeak", {"stateMiB": 4})], ("constant",), (40, 4), "linear",
      "Observer Leak: слушатель не снимается и захватывает состояние",
      "каждый listener удерживает state",
      "G1: рост; G2: кандидат — listener/Runnable"),
    L([("ObserverLeak", {"stateMiB": 8})], ("constant",), (30, 4), "linear",
      "Observer Leak с крупным состоянием",
      "быстрый рост",
      "G1: крутой наклон"),
    L([("ListenerChain", {"payloadKiB": 256})], ("constant",), (50, 4), "linear",
      "Listener Chain: PropertyChangeListener не отписывается",
      "цепочка слушателей держит payload",
      "G2: кандидат — лямбда/listener"),
    L([("ListenerChain", {"payloadKiB": 64})], ("constant",), (80, 4), "linear",
      "Listener Chain с мелкими payload и высоким RPS",
      "много слушателей, умеренный объём",
      "G2: рост числа объектов-слушателей"),
    L([("SessionBloat", {"attrs": 100, "attrKiB": 1})], ("constant",), (50, 4), "linear",
      "Session Bloat: сессия на каждый запрос с сотнями атрибутов",
      "сессии живут до таймаута, память растёт под нагрузкой",
      "G1: рост; G2: кандидат — HashMap сессии"),
    L([("SessionBloat", {"attrs": 500, "attrKiB": 2})], ("constant",), (30, 4), "linear",
      "Session Bloat с крупными сессиями",
      "быстрое накопление сессионных данных",
      "G1: крутой рост"),
    L([("ReferenceQueueBacklog", {"refsPerRequest": 500, "referentBytes": 256})], ("constant",), (60, 4), "linear",
      "Reference Queue Backlog: ReferenceQueue не вычитывается",
      "референсы накапливаются, очередь растёт",
      "G2: кандидат — WeakReference"),
    L([("ReferenceQueueBacklog", {"refsPerRequest": 2000, "referentBytes": 128})], ("constant",), (40, 4), "linear",
      "Reference Queue Backlog с большим числом референсов",
      "быстрый рост очереди",
      "G1: рост; G2: WeakReference"),
    L([("SoftRefCacheAbuse", {"valueKiB": 128})], ("constant",), (50, 4), "linear",
      "SoftReference Cache без вытеснения",
      "структура растёт, значения освобождаются только под давлением",
      "G1: рост; G2: SoftReference"),
    L([("SoftRefCacheAbuse", {"valueKiB": 1024})], ("constant",), (30, 4), "linear",
      "SoftReference Cache с крупными значениями",
      "быстрый рост под давлением памяти",
      "G1: крутой рост"),
    L([("StaticCollectionGrowth", {"perRequest": 64, "bytes": 4096})], ("constant",), (60, 4), "linear",
      "Static Collection Growth: статический список с постоянным ростом",
      "простой устойчивый рост структуры",
      "G1: рост; G2: кандидат — Object[] массива списка"),
    L([("StaticCollectionGrowth", {"perRequest": 16, "bytes": 32768})], ("constant",), (40, 4), "linear",
      "Static Collection Growth с крупными элементами",
      "быстрый рост при малом числе объектов",
      "G2: кандидат — byte[]"),
    L([("WeakHashMapMisuse", {"valueKiB": 64})], ("constant",), (60, 4), "linear",
      "WeakHashMap Misuse: ключи сильно удерживаются в другом списке",
      "записи никогда не вытесняются",
      "G2: рост WeakHashMap-записей"),
    L([("WeakHashMapMisuse", {"valueKiB": 256})], ("constant",), (40, 4), "linear",
      "WeakHashMap Misuse с крупными значениями",
      "быстрый рост",
      "G1: крутой рост"),
    L([("ByteArrayOutputStreamGrowth", {"chunkKiB": 32})], ("constant",), (60, 4), "linear",
      "ByteArrayOutputStream Growth: поток только дописывается",
      "буфер внутри потока растёт без reset()",
      "G2: кандидат — byte[] внутреннего буфера"),
    L([("ByteArrayOutputStreamGrowth", {"chunkKiB": 256})], ("constant",), (30, 4), "linear",
      "ByteArrayOutputStream Growth с крупными чанками",
      "быстрый рост внутреннего буфера",
      "G1: крутой рост"),
    L([("ExecutorQueueGrowth", {"tasksPerRequest": 100, "payloadKiB": 64})], ("constant",), (30, 4), "linear",
      "Executor Queue Growth: пул на запрос, задачи удерживаются в очереди",
      "незакрытые executors и очереди накапливаются",
      "G1: рост; container: threads"),
    L([("ExecutorQueueGrowth", {"tasksPerRequest": 500, "payloadKiB": 32})], ("constant",), (20, 4), "linear",
      "Executor Queue Growth с крупными очередями",
      "быстрое накопление задач и потоков",
      "resource-контекст: рост heap и threads"),
    L([("ArrayResizeLeak", {"growBytes": 65536, "oldLimit": 100000})], ("constant",), (100, 4), "linear",
      "Array Resize: старые массивы удерживаются при перевыделении",
      "каждая итерация оставляет предыдущий массив",
      "G2: кандидат — byte[] исторических массивов"),
    L([("ArrayResizeLeak", {"growBytes": 262144, "oldLimit": 50000})], ("constant",), (60, 4), "linear",
      "Array Resize с крупным шагом роста",
      "быстрый рост при высокой доле удерживаемых копий",
      "G1: крутой рост"),
    L([("StreamLeak", {"bufferKiB": 256})], ("constant",), (50, 4), "linear",
      "Stream Leak: незакрытые потоки удерживают буферы",
      "незакрытые ресурсы остаются достижимыми",
      "G2: кандидат — FakeInputStream"),
    L([("StreamLeak", {"bufferKiB": 1024})], ("constant",), (30, 4), "linear",
      "Stream Leak с крупными буферами",
      "быстрый рост",
      "G1: крутой рост"),
    L([("PropertiesGrowth", {"perRequest": 200, "valueChars": 512})], ("constant",), (50, 4), "linear",
      "Properties Growth: долгоживущий Properties растёт",
      "структура растёт неограниченно",
      "G2: кандидат — Hashtable$Node"),
    L([("PropertiesGrowth", {"perRequest": 1000, "valueChars": 128})], ("constant",), (40, 4), "linear",
      "Properties Growth с большим числом ключей",
      "много мелких записей",
      "G2: рост числа записей"),
    L([("InternerGrowth", {"perRequest": 100, "len": 256})], ("constant",), (60, 4), "linear",
      "String Interner Growth: ручной interner с сильными ссылками",
      "пул строк растёт неограниченно",
      "G2: кандидат — String"),
    L([("InternerGrowth", {"perRequest": 500, "len": 64})], ("constant",), (40, 4), "linear",
      "String Interner Growth с короткими строками",
      "много мелких строк",
      "G2: String как кандидат"),
    L([("ResultSetLeak", {"rows": 10000, "rowBytes": 512})], ("constant",), (30, 4), "linear",
      "Result Set Leak: наборы строк не закрываются",
      "крупные наборы удерживаются в статическом списке",
      "G2: кандидат — ArrayList/byte[]"),
    L([("ResultSetLeak", {"rows": 50000, "rowBytes": 128})], ("constant",), (20, 4), "linear",
      "Result Set Leak с большим числом строк",
      "быстрое накопление строк",
      "G1: крутой рост"),
    L([("DiyCache", {"valueKiB": 256, "keySpace": 800000})], ("delayed", 120, 1.0), (60, 4), "delayed_linear",
      "Утечка с отложенным проявлением: кэш начинает расти после периода прогрева",
      "первые ~120 с медленный рост, затем устойчивая линейная утечка",
      "проверка взаимодействия прогрев/G1: тренд должен проявиться после Tw"),
    L([("HighCardinalityTags", {"seriesPerRequest": 100})], ("step", 0.3, 45), (70, 4), "step",
      "High-Cardinality Tags со ступенчатым ростом нагрузки",
      "ступенчатый рост числа метрических серий",
      "G1: ступенчатый тренд; G2: рост реестра"),
    # --- комбинации -----------------------------------------------------------
    L([("ThreadLocalReused", {"contextKiB": 128}), ("DiyCache", {"valueKiB": 256, "keySpace": 500000})], ("constant",), (50, 8), "linear",
      "Комбинация: ThreadLocal на пуле + неограниченный кэш",
      "растут два независимых показателя: контекст потоков и кэш",
      "G1: рост; G2: несколько кандидатов с ростом"),
    L([("ThreadLeak", {"threadsPerRequest": 2}), ("ExecutorQueueGrowth", {"tasksPerRequest": 50, "payloadKiB": 64})], ("constant",), (20, 4), "linear",
      "Комбинация: утечка потоков + накопление задач в очередях",
      "растут потоки и удерживаемые задачи",
      "container: threads и heap растут одновременно"),
    L([("HighCardinalityTags", {"seriesPerRequest": 20}), ("DiyCache", {"valueKiB": 128, "keySpace": 800000})], ("constant",), (60, 4), "linear",
      "Комбинация: высококардинальные метки + рост кэша",
      "растут реестр метрик и кэш",
      "G2: два кандидата роста"),
    L([("ClassLoaderLeak", {"classesPerStep": 3, "classPayloadKiB": 8}), ("ThreadLeak", {"threadsPerRequest": 2})], ("constant",), (8, 2), "linear",
      "Комбинация: утечка ClassLoader + утечка потоков",
      "растут Metaspace и число потоков",
      "H_meta + container: metaspace и threads"),
    L([("DirectByteBufferLeak", {"bufferMiB": 8}), ("StaticCollectionGrowth", {"perRequest": 32, "bytes": 8192})], ("constant",), (40, 4), "linear",
      "Комбинация: рост вне кучи + рост кучи",
      "растут и heap, и off-heap",
      "G1 + H_native: оба канала показывают рост"),
    L([("UnboundedAsyncQueue", {"payloadKiB": 1, "consumerFrac": 1.0, "consumerMs": 60}), ("InputRetention", {"inputKiB": 1})], ("constant",), (40, 4), "linear",
      "Комбинация: очередь крупных объектов + удержание входов",
      "двойное удержание крупных буферов",
      "G1: рост; G2: кандидат — byte[] payload"),
    L([("StaticCollectionGrowth", {"perRequest": 16, "bytes": 4096}), ("ByteArrayOutputStreamGrowth", {"chunkKiB": 16}), ("PropertiesGrowth", {"perRequest": 100, "valueChars": 256})], ("constant",), (50, 4), "linear",
      "Комбинация: несколько независимо растущих структур",
      "три структуры растут параллельно",
      "G2: несколько кандидатов с ростом"),
    L([("DirectByteBufferLeak", {"bufferMiB": 4}), ("NativeFragmentation", {"opsPerStep": 40, "minKiB": 16, "maxKiB": 4096})], ("constant",), (50, 4), "linear",
      "Комбинация: удержание прямых буферов + фрагментация нативной памяти",
      "off-heap растёт и фрагментируется, heap стабилен",
      "H_native: residual growth + фрагментация"),
]

# ----------------------------------------------------------------------------
# Авторская таблица 100 доброкачественных сценариев.
# ----------------------------------------------------------------------------
BENIGN_APPS = [
    L([("StableWork", {"workingKiB": 16})], ("constant",), (60, 4), "constant",
      "Стабильная работа: короткоживущие объекты, постоянный рабочий набор",
      "heap стабилен, объекты умирают молодыми",
      "ожидается CLEAN_CASE; G1 наклон ~0"),
    L([("StableWork", {"workingKiB": 128})], ("constant",), (40, 4), "constant",
      "Стабильная работа с крупным рабочим набором на запрос",
      "память стабильна при большем объёме временных объектов",
      "G1: нет устойчивого тренда"),
    L([("WarmupThenStable", {"warmupSec": 15, "warmKiB": 512, "stableKiB": 4})], ("constant",), (60, 4), "warmup_then_flat",
      "Нормальный прогрев 15 с с последующей стабилизацией",
      "рост только в прогрев, затем плато",
      "Warmup: CLEAN_CASE, Tw около прогрева"),
    L([("WarmupThenStable", {"warmupSec": 45, "warmKiB": 1024, "stableKiB": 8})], ("constant",), (50, 4), "warmup_then_flat",
      "Прогрев 45 с с интенсивной JIT-компиляцией",
      "длинный прогрев, затем ровное плато",
      "Warmup: Tw ≈ 45 с; G1 после Tw нейтрален"),
    L([("WarmupThenStable", {"warmupSec": 90, "warmKiB": 256, "stableKiB": 2})], ("constant",), (40, 4), "warmup_then_flat",
      "Затяжной прогрев 90 с (типичный для тяжёлого сервиса)",
      "долгий период прогрева; важно не принять его за утечку",
      "Warmup: Tw большой; короткая запись даст INSUFFICIENT_WARMUP"),
    L([("BoundedLruCache", {"maxEntries": 4096, "valueKiB": 32, "keySpace": 20000})], ("constant",), (60, 4), "fill_then_flat",
      "Ограниченный LRU-кэш: заполнение до ёмкости и стабилизация",
      "рост до плато проектной ёмкости, затем без роста",
      "G1: рост в начале, затем плато; не утечка"),
    L([("BoundedLruCache", {"maxEntries": 16384, "valueKiB": 16, "keySpace": 50000})], ("constant",), (50, 4), "fill_then_flat",
      "Большой LRU-кэш с длительным заполнением",
      "долгий период заполнения, затем стабилизация",
      "G1: ранний рост, позднее плато"),
    L([("BoundedLruCache", {"maxEntries": 1024, "valueKiB": 128, "keySpace": 8000})], ("constant",), (60, 4), "fill_then_flat",
      "Малый LRU-кэш с крупными значениями",
      "быстрое заполнение до ёмкости",
      "G1: короткий рост, затем плато"),
    L([("BoundedTtlCache", {"ttlSec": 10, "valueKiB": 32, "keySpace": 20000})], ("constant",), (60, 4), "fill_then_flat",
      "Кэш с TTL 10 с: записи быстро истекают",
      "объём колеблется вокруг уровня, память ограничена",
      "G1: стабильный уровень с колебаниями"),
    L([("BoundedTtlCache", {"ttlSec": 60, "valueKiB": 16, "keySpace": 50000})], ("constant",), (50, 4), "fill_then_flat",
      "Кэш с TTL 60 с",
      "стабильный объём с периодической очисткой",
      "G1: плато после заполнения"),
    L([("BoundedTtlCache", {"ttlSec": 120, "valueKiB": 8, "keySpace": 100000})], ("constant",), (40, 4), "fill_then_flat",
      "Кэш с длинным TTL 120 с",
      "медленное заполнение с последующей стабилизацией",
      "G1: медленный рост, затем плато"),
    L([("LegitCacheGrowthPlateau", {"plateauEntries": 60000, "valueKiB": 4})], ("constant",), (80, 4), "fill_then_flat",
      "Легитимный рост кэша до проектного размера",
      "рост до проектной ёмкости, затем остановка",
      "проверка FPR: рост кэша не должен считаться утечкой"),
    L([("LegitCacheGrowthPlateau", {"plateauEntries": 20000, "valueKiB": 8})], ("constant",), (60, 4), "fill_then_flat",
      "Легитимный рост кэша до малой ёмкости",
      "быстрый выход на плато",
      "G1: ранний рост, затем плато"),
    L([("LegitCacheGrowthPlateau", {"plateauEntries": 25000, "valueKiB": 4})], ("constant",), (70, 4), "fill_then_flat",
      "Легитимный рост кэша до большой ёмкости",
      "долгий рост до плато",
      "G1: длинный рост, затем плато — важно не путать с утечкой"),
    L([("LoadChangeNoLeak", {"perRequestKiB": 8})], ("step", 0.5, 60), (60, 4), "constant",
      "Изменение нагрузки без утечки",
      "память не зависит от RPS",
      "G1: наклон ~0 при изменении нагрузки"),
    L([("LoadChangeNoLeak", {"perRequestKiB": 64})], ("periodic", 0.7, 90), (50, 4), "periodic",
      "Периодическое изменение нагрузки без утечки",
      "память колеблется, но тренд нулевой",
      "G1: списание на периодичность, не утечка"),
    L([("PeriodicWorkingSet", {"periodSec": 15, "windowMiB": 16})], ("constant",), (50, 4), "periodic",
      "Периодический рабочий набор 16 МиБ",
      "пилообразный профиль с освобождением окна",
      "G1: периодичность без устойчивого тренда"),
    L([("PeriodicWorkingSet", {"periodSec": 30, "windowMiB": 64})], ("constant",), (40, 4), "periodic",
      "Крупный периодический рабочий набор",
      "высокие пики с полным освобождением",
      "Warmup: пики не должны давать REPEATED_LOADING_BURSTS"),
    L([("PeriodicWorkingSet", {"periodSec": 60, "windowMiB": 32})], ("constant",), (40, 4), "periodic",
      "Редкий периодический рабочий набор",
      "длинный период, чёткая пилообразность",
      "G1: периодичность"),
    L([("TempSpikeThenRelease", {"spikeMiB": 64, "cooldownSec": 20})], ("constant",), (40, 4), "spike_release",
      "Временный пик heap с освобождением",
      "heap возвращается к базовому уровню",
      "Warmup/G1: пик не должен трактоваться как тренд"),
    L([("TempSpikeThenRelease", {"spikeMiB": 128, "cooldownSec": 45})], ("constant",), (30, 4), "spike_release",
      "Крупный временный пик",
      "сильные пики с полным освобождением",
      "робustность к пикам"),
    L([("TempSpikeThenRelease", {"spikeMiB": 32, "cooldownSec": 10})], ("constant",), (50, 4), "spike_release",
      "Частые небольшие пики",
      "частые колебания с освобождением",
      "G1: колебания без тренда"),
    L([("AllocationChurn", {"objects": 200, "objectBytes": 2048})], ("constant",), (80, 4), "constant",
      "Циклы интенсивных аллокаций",
      "высокий темп аллокаций, live set стабилен",
      "G1: наклон ~0 при высоком alloc rate"),
    L([("AllocationChurn", {"objects": 2000, "objectBytes": 256})], ("constant",), (60, 4), "constant",
      "Интенсивный churn мелкими объектами",
      "очень высокий темп аллокаций",
      "GC_FREES_LITTLE не должен ложно срабатывать устойчиво"),
    L([("ThreadPoolNormal", {"poolSize": 4, "taskKiB": 16})], ("constant",), (60, 4), "constant",
      "Нормальный пул потоков с корректным завершением",
      "число потоков ограничено",
      "container: threads стабильно"),
    L([("ThreadPoolNormal", {"poolSize": 16, "taskKiB": 64})], ("constant",), (50, 8), "constant",
      "Большой пул потоков, нормальная работа",
      "потоки ограничены размером пула",
      "threads стабильно"),
    L([("ConnectionPoolNormal", {"poolSize": 64, "connBufferKiB": 64})], ("constant",), (60, 8), "constant",
      "Нормальный пул соединений",
      "размер пула фиксирован, соединения возвращаются",
      "container: стабильно"),
    L([("ConnectionPoolNormal", {"poolSize": 32, "connBufferKiB": 128})], ("constant",), (80, 8), "constant",
      "Малый пул соединений с крупными буферами",
      "корректный отказ при исчерпании пула без утечки",
      "G1: стабильный уровень"),
    L([("ConnectionPoolNormal", {"poolSize": 256, "connBufferKiB": 32})], ("constant",), (60, 8), "constant",
      "Большой пул соединений",
      "стабильный объём буферов пула",
      "стабильно"),
    L([("BoundedQueue", {"payloadKiB": 8})], ("constant",), (100, 4), "constant",
      "Ограниченная очередь с back-pressure",
      "глубина очереди не превышает ёмкость",
      "queue depth ограничена"),
    L([("BoundedQueue", {"payloadKiB": 64})], ("bursty", 10, 3, 60), (120, 4), "constant",
      "Ограниченная очередь под пачками нагрузки",
      "очередь заполняется, но не растёт неограниченно",
      "queue depth ограничена, heap стабилен"),
    L([("DirectBufferPool", {"poolSize": 32, "bufferMiB": 2})], ("constant",), (60, 4), "constant",
      "Нормальное использование прямых буферов",
      "объём вне кучи стабилен",
      "container: RSS стабилен"),
    L([("DirectBufferPool", {"poolSize": 8, "bufferMiB": 8})], ("constant",), (50, 4), "constant",
      "Малый пул крупных прямых буферов",
      "стабильный объём off-heap",
      "стабильно"),
    L([("DirectBufferPool", {"poolSize": 128, "bufferMiB": 1})], ("constant",), (80, 4), "constant",
      "Большой пул мелких прямых буферов",
      "стабильный объём off-heap, много буферов",
      "BufferPool count стабилен"),
    L([("MappedBufferReleased", {"mapMiB": 8})], ("constant",), (40, 4), "constant",
      "Отображаемые регионы освобождаются при перевыделении",
      "активен один регион за раз",
      "mapped memory ограничена"),
    L([("MappedBufferReleased", {"mapMiB": 32})], ("constant",), (30, 4), "constant",
      "Крупные переиспользуемые отображаемые регионы",
      "объём mapped постоянен",
      "стабильно"),
    L([("WeakRefUsage", {"valueKiB": 16})], ("constant",), (60, 4), "constant",
      "Слабые ссылки: объекты освобождаются",
      "собранные ссылки не удерживают память",
      "G2: WeakReference без роста live set"),
    L([("WeakRefUsage", {"valueKiB": 128})], ("constant",), (40, 4), "constant",
      "Слабые ссылки с крупными объектами",
      "объекты быстро собираются",
      "стабильно"),
    L([("SoftRefRelease", {"valueKiB": 32})], ("constant",), (50, 4), "constant",
      "SoftReference-кэш освобождается под давлением",
      "записи вычищаются при нехватке памяти",
      "G1: стабильный уровень"),
    L([("SoftRefRelease", {"valueKiB": 256})], ("constant",), (30, 4), "constant",
      "SoftReference-кэш с крупными значениями",
      "записи освобождаются под давлением",
      "стабильно"),
    L([("IdempotencyCacheTtl", {"ttlSec": 30})], ("constant",), (80, 4), "constant",
      "Окно дедупликации с TTL 30 с",
      "ключи истекают и удаляются",
      "G1: плато"),
    L([("IdempotencyCacheTtl", {"ttlSec": 10})], ("constant",), (100, 4), "constant",
      "Короткое окно дедупликации",
      "очень устойчивый объём",
      "стабильно"),
    L([("IdempotencyCacheTtl", {"ttlSec": 120})], ("constant",), (60, 4), "constant",
      "Длинное окно дедупликации",
      "медленное накопление с истечением",
      "G1: плато"),
    L([("MetricsBoundedTags", {})], ("constant",), (80, 4), "constant",
      "Метрики с ограниченным набором значений тегов",
      "кардинальность ограничена четырьмя сериями",
      "стабильно"),
    L([("TimerTaskCancelled", {"payloadKiB": 16})], ("constant",), (60, 4), "constant",
      "Периодические задачи корректно отменяются",
      "число активных задач ограничено",
      "threads и heap стабильны"),
    L([("TimerTaskCancelled", {"payloadKiB": 128})], ("constant",), (50, 4), "constant",
      "Отменяемые задачи с крупными payload",
      "завершённые задачи не удерживаются",
      "стабильно"),
    L([("ObserverListenerRemoved", {"stateKiB": 8})], ("constant",), (60, 4), "constant",
      "Наблюдатель подключается и снимается",
      "захваченное состояние освобождается",
      "G2: нет роста listeners"),
    L([("ObserverListenerRemoved", {"stateKiB": 64})], ("constant",), (50, 4), "constant",
      "Снятие наблюдателя с крупным состоянием",
      "память освобождается",
      "стабильно"),
    L([("ThreadLocalRemoved", {"contextKiB": 64})], ("constant",), (60, 8), "constant",
      "ThreadLocal очищается через remove()",
      "контекст не остаётся на потоке",
      "G1: стабильно"),
    L([("ThreadLocalRemoved", {"contextKiB": 256})], ("constant",), (50, 8), "constant",
      "ThreadLocal с крупным контекстом и очисткой",
      "память освобождается каждый запрос",
      "стабильно"),
    L([("ThreadLocalRemoved", {"contextKiB": 1024})], ("constant",), (40, 8), "constant",
      "ThreadLocal с очень крупным контекстом",
      "высокий темп временных аллокаций без удержания",
      "G1: наклон ~0"),
    L([("VirtualThreadsFinish", {"schemaKiB": 32})], ("constant",), (80, 8), "constant",
      "Виртуальные потоки завершаются",
      "число живых потоков ограничено",
      "threads стабильно"),
    L([("VirtualThreadsFinish", {"schemaKiB": 100})], ("constant",), (60, 8), "constant",
      "Виртуальные потоки с крупной схемой",
      "схема освобождается при завершении потока",
      "стабильно"),
    L([("StreamingParse", {"chunks": 32, "chunkKiB": 8})], ("constant",), (60, 4), "constant",
      "Потоковая обработка по чанкам",
      "память пропорциональна одному чанку",
      "G1: стабильно"),
    L([("StreamingParse", {"chunks": 128, "chunkKiB": 16})], ("constant",), (40, 4), "constant",
      "Потоковая обработка длинного входa",
      "чанки обрабатываются и отбрасываются",
      "стабильно"),
    L([("BatchProcessingClear", {"batchSize": 64000, "itemKiB": 1})], ("constant",), (80, 4), "fill_then_flat",
      "Батчевая обработка с очисткой пакета",
      "память ограничена размером пакета",
      "G1: пилообразный с плато"),
    L([("BatchProcessingClear", {"batchSize": 16000, "itemKiB": 4})], ("constant",), (60, 4), "fill_then_flat",
      "Батч с крупными элементами",
      "объём ограничен размером пакета",
      "стабильно"),
    L([("BatchProcessingClear", {"batchSize": 250000, "itemKiB": 1})], ("constant",), (40, 4), "fill_then_flat",
      "Большой период пакета",
      "длинные пилообразные циклы с ограниченным максимумом",
      "G1: периодичность с плато"),
    L([("NumberParseBounded", {"maxExponent": 1000})], ("constant",), (80, 2), "constant",
      "Валидация чисел до разбора",
      "большие входы отклоняются",
      "G1: стабильно"),
    L([("NumberParseBounded", {"maxExponent": 100})], ("constant",), (60, 2), "constant",
      "Строгая валидация чисел",
      "почти все большие входы отклоняются",
      "стабильно"),
    L([("SlidingWindowDeque", {"maxWindow": 64, "eventKiB": 4})], ("constant",), (80, 4), "constant",
      "Скользящее окно фиксированного размера",
      "окно ограничено, старое вытесняется",
      "G1: стабильно"),
    L([("SlidingWindowDeque", {"maxWindow": 256, "eventKiB": 8})], ("constant",), (60, 4), "fill_then_flat",
      "Большое скользящее окно",
      "заполнение окна и стабилизация",
      "G1: ранний рост, затем плато"),
    L([("ReportGeneration", {"rows": 5000})], ("constant",), (50, 4), "spike_release",
      "Генерация отчёта с освобождением",
      "память возвращается после запроса",
      "G1: пики без тренда"),
    L([("ReportGeneration", {"rows": 50000})], ("constant",), (30, 4), "spike_release",
      "Крупный отчёт с освобождением",
      "большие пики, полное освобождение",
      "устойчивость к пикам"),
    L([("ReusedHttpClient", {})], ("constant",), (80, 4), "constant",
      "Один переиспользуемый HttpClient",
      "число потоков и селекторов стабильно",
      "threads стабильно"),
    L([("ReusedHttpClient", {})], ("linear", 0.01), (60, 4), "constant",
      "Переиспользуемый клиент при росте нагрузки",
      "потоки стабильны при росте RPS",
      "G1: наклон ~0"),
    L([("InputValidated", {"maxInputKiB": 256})], ("constant",), (60, 4), "constant",
      "Валидация размера входа",
      "большие входы отклоняются",
      "стабильно"),
    L([("InputValidated", {"maxInputKiB": 64})], ("constant",), (80, 4), "constant",
      "Строгое ограничение входа",
      "высокая доля отказов без утечки",
      "стабильно"),
    L([("StartupClassloadStable", {})], ("constant",), (60, 4), "constant",
      "Классы загружаются один раз при старте",
      "Metaspace стабильна",
      "H_meta: наклон ~0"),
    L([("FileRoundTrip", {"chunkKiB": 16})], ("constant",), (60, 4), "constant",
      "Чтение/запись файла с корректным закрытием",
      "дескрипторы не накапливаются",
      "container: стабильно"),
    L([("FileRoundTrip", {"chunkKiB": 256})], ("constant",), (40, 4), "constant",
      "Файловые операции с крупными чанками",
      "стабильный объём буферов",
      "стабильно"),
    # --- комбинации -----------------------------------------------------------
    L([("WarmupThenStable", {"warmupSec": 20, "warmKiB": 256, "stableKiB": 4}), ("BoundedLruCache", {"maxEntries": 8192, "valueKiB": 16, "keySpace": 30000})], ("constant",), (60, 4), "warmup_fill_flat",
      "Комбинация: прогрев + ограниченный кэш",
      "рост во время прогрева и заполнения, затем плато",
      "G1: ранний рост, затем плато; не утечка"),
    L([("BoundedLruCache", {"maxEntries": 8192, "valueKiB": 16, "keySpace": 30000}), ("ThreadPoolNormal", {"poolSize": 8, "taskKiB": 32})], ("constant",), (60, 8), "fill_then_flat",
      "Комбинация: ограниченный кэш + нормальный пул потоков",
      "стабилизация кэша и потоков",
      "FPR-проверка"),
    L([("BoundedTtlCache", {"ttlSec": 30, "valueKiB": 8, "keySpace": 40000}), ("IdempotencyCacheTtl", {"ttlSec": 30})], ("constant",), (70, 4), "constant",
      "Комбинация: TTL-кэш + окно дедупликации",
      "оба ограничены по времени",
      "стабильно"),
    L([("ConnectionPoolNormal", {"poolSize": 64, "connBufferKiB": 64}), ("ReusedHttpClient", {})], ("constant",), (70, 8), "constant",
      "Комбинация: пул соединений + переиспользуемый клиент",
      "ресурсы ограничены и переиспользуются",
      "стабильно"),
    L([("DirectBufferPool", {"poolSize": 32, "bufferMiB": 2}), ("BoundedQueue", {"payloadKiB": 8})], ("constant",), (70, 4), "constant",
      "Комбинация: пул прямых буферов + ограниченная очередь",
      "off-heap и очередь ограничены",
      "стабильно"),
    L([("PeriodicWorkingSet", {"periodSec": 20, "windowMiB": 16}), ("AllocationChurn", {"objects": 500, "objectBytes": 1024})], ("constant",), (60, 4), "periodic",
      "Комбинация: периодический набор + аллокационный churn",
      "периодические пики с освобождением",
      "G1: периодичность без тренда"),
    L([("TempSpikeThenRelease", {"spikeMiB": 64, "cooldownSec": 30}), ("ReportGeneration", {"rows": 10000})], ("constant",), (40, 4), "spike_release",
      "Комбинация: временный пик + генерация отчётов",
      "высокие пики с освобождением",
      "устойчивость к пикам"),
    L([("StreamingParse", {"chunks": 64, "chunkKiB": 8}), ("SlidingWindowDeque", {"maxWindow": 128, "eventKiB": 4})], ("constant",), (60, 4), "fill_then_flat",
      "Комбинация: потоковый разбор + скользящее окно",
      "ограниченные буферы и окно",
      "стабильно"),
    L([("BatchProcessingClear", {"batchSize": 32000, "itemKiB": 2}), ("ThreadLocalRemoved", {"contextKiB": 64})], ("constant",), (60, 8), "fill_then_flat",
      "Комбинация: батчи + очищаемый ThreadLocal",
      "память ограничена размером пакета и очищается",
      "стабильно"),
    L([("MetricsBoundedTags", {}), ("TimerTaskCancelled", {"payloadKiB": 32})], ("constant",), (70, 4), "constant",
      "Комбинация: ограниченные метрики + отменяемые задачи",
      "кардинальность и число задач ограничены",
      "стабильно"),
    L([("WeakRefUsage", {"valueKiB": 32}), ("SoftRefRelease", {"valueKiB": 64})], ("constant",), (60, 4), "constant",
      "Комбинация: слабые и мягкие ссылки",
      "объекты освобождаются",
      "стабильно"),
    L([("VirtualThreadsFinish", {"schemaKiB": 64}), ("ThreadPoolNormal", {"poolSize": 8, "taskKiB": 16})], ("constant",), (70, 8), "constant",
      "Комбинация: завершающиеся виртуальные потоки + обычный пул",
      "потоки ограничены",
      "threads стабильно"),
    L([("BoundedLruCache", {"maxEntries": 4096, "valueKiB": 32, "keySpace": 20000}), ("DirectBufferPool", {"poolSize": 16, "bufferMiB": 4})], ("constant",), (60, 4), "fill_then_flat",
      "Комбинация: ограниченный кэш + пул прямых буферов",
      "heap и off-heap ограничены",
      "стабильно"),
    L([("WarmupThenStable", {"warmupSec": 30, "warmKiB": 512, "stableKiB": 4}), ("LoadChangeNoLeak", {"perRequestKiB": 16})], ("step", 0.5, 90), (60, 4), "warmup_then_flat",
      "Комбинация: прогрев + изменение нагрузки",
      "прогрев, затем стабильность при меняющейся нагрузке",
      "G1: наклон после Tw ~0"),
    L([("BoundedTtlCache", {"ttlSec": 30, "valueKiB": 16, "keySpace": 40000}), ("MetricsBoundedTags", {})], ("constant",), (70, 4), "constant",
      "Комбинация: TTL-кэш + ограниченные метрики",
      "ограниченные структуры",
      "стабильно"),
    L([("ConnectionPoolNormal", {"poolSize": 128, "connBufferKiB": 64}), ("BoundedQueue", {"payloadKiB": 32})], ("constant",), (70, 8), "constant",
      "Комбинация: пул соединений + ограниченная очередь",
      "ресурсы ограничены",
      "стабильно"),
    L([("SlidingWindowDeque", {"maxWindow": 64, "eventKiB": 8}), ("ReportGeneration", {"rows": 8000})], ("constant",), (50, 4), "spike_release",
      "Комбинация: скользящее окно + генерация отчёта",
      "пики с освобождением",
      "стабильно"),
    L([("IdempotencyCacheTtl", {"ttlSec": 20}), ("TimerTaskCancelled", {"payloadKiB": 16})], ("constant",), (70, 4), "constant",
      "Комбинация: окно дедупликации + отменяемые задачи",
      "ограничено по времени и числу задач",
      "стабильно"),
    L([("BatchProcessingClear", {"batchSize": 48000, "itemKiB": 1}), ("AllocationChurn", {"objects": 500, "objectBytes": 1024})], ("constant",), (60, 4), "fill_then_flat",
      "Комбинация: батчи + churn",
      "высокий темп аллокаций при ограниченном live set",
      "стабильно"),
    L([("ObserverListenerRemoved", {"stateKiB": 32}), ("TimerTaskCancelled", {"payloadKiB": 32})], ("constant",), (60, 4), "constant",
      "Комбинация: снятие наблюдателей + отмена задач",
      "захваченные объекты освобождаются",
      "стабильно"),
    L([("DirectBufferPool", {"poolSize": 16, "bufferMiB": 4}), ("MappedBufferReleased", {"mapMiB": 8})], ("constant",), (50, 4), "constant",
      "Комбинация: пул прямых буферов + переиспользуемые mapped-регионы",
      "off-heap ограничен",
      "container: стабильно"),
    L([("VirtualThreadsFinish", {"schemaKiB": 48}), ("StreamingParse", {"chunks": 48, "chunkKiB": 8})], ("constant",), (70, 8), "constant",
      "Комбинация: виртуальные потоки + потоковый разбор",
      "потоки завершаются, чанки освобождаются",
      "стабильно"),
    L([("BoundedLruCache", {"maxEntries": 4096, "valueKiB": 16, "keySpace": 20000}), ("BoundedTtlCache", {"ttlSec": 30, "valueKiB": 8, "keySpace": 40000}), ("MetricsBoundedTags", {})], ("constant",), (70, 4), "fill_then_flat",
      "Комбинация: LRU + TTL + ограниченные метрики",
      "три ограниченные структуры",
      "стабильно"),
    L([("ConnectionPoolNormal", {"poolSize": 64, "connBufferKiB": 64}), ("DirectBufferPool", {"poolSize": 16, "bufferMiB": 2}), ("BoundedQueue", {"payloadKiB": 16})], ("constant",), (70, 8), "constant",
      "Комбинация: пул соединений + прямые буферы + очередь",
      "все ресурсы ограничены",
      "стабильно"),
    L([("WarmupThenStable", {"warmupSec": 25, "warmKiB": 256, "stableKiB": 4}), ("BoundedLruCache", {"maxEntries": 8192, "valueKiB": 16, "keySpace": 30000}), ("ThreadPoolNormal", {"poolSize": 8, "taskKiB": 16})], ("constant",), (60, 8), "warmup_fill_flat",
      "Комбинация: прогрев + кэш + пул потоков",
      "прогрев и заполнение, затем плато",
      "FPR-проверка"),
    L([("PeriodicWorkingSet", {"periodSec": 25, "windowMiB": 16}), ("BoundedTtlCache", {"ttlSec": 30, "valueKiB": 8, "keySpace": 40000}), ("SlidingWindowDeque", {"maxWindow": 64, "eventKiB": 4})], ("constant",), (60, 4), "periodic",
      "Комбинация: периодический набор + TTL + окно",
      "периодичность и ограниченные структуры",
      "стабильно"),
    L([("TempSpikeThenRelease", {"spikeMiB": 48, "cooldownSec": 30}), ("WeakRefUsage", {"valueKiB": 32}), ("SoftRefRelease", {"valueKiB": 64})], ("constant",), (50, 4), "spike_release",
      "Комбинация: пики + слабые и мягкие ссылки",
      "пики с освобождением, ссылки чистятся",
      "стабильно"),
    L([("LoadChangeNoLeak", {"perRequestKiB": 32}), ("ThreadPoolNormal", {"poolSize": 12, "taskKiB": 32}), ("ReusedHttpClient", {})], ("step", 0.4, 80), (60, 8), "constant",
      "Комбинация: изменение нагрузки + пул + клиент",
      "память не зависит от нагрузки",
      "G1: наклон ~0 при меняющейся нагрузке"),
    L([("BatchProcessingClear", {"batchSize": 48000, "itemKiB": 2}), ("BoundedQueue", {"payloadKiB": 16}), ("InputValidated", {"maxInputKiB": 128})], ("constant",), (70, 4), "fill_then_flat",
      "Комбинация: батчи + очередь + валидация входа",
      "все структуры ограничены",
      "стабильно"),
]


# v9: переклассификация механизмов, которые НЕ создают неограниченной утечки
# (доказано в LEAK-ARGUMENTS.md). scenario_class + scenario_type (non_leak_*).
# SoftRefCacheAbuse остаётся leak, но отдельный подтип pressure-dependent.
MECH_RECLASS = {
    "LongStackFrame": ("transient_retention", "non_leak_transient",
        "временное удержание DTO на время запроса; после выхода объект недостижим — базовый уровень heap не растёт",
        "G1: базовая линия плоская; возможны кратковременные пики"),
    "XmlBillionLaughs": ("input_burst_transient", "non_leak_transient",
        "пик памяти при разборе входа, затем освобождение; удерживается только счётчик — не утечка",
        "G1: пик и возврат, без устойчивого роста"),
    "NumberParse": ("input_burst_transient", "non_leak_transient",
        "временная строка при парсинге; статическое поле перезаписывается — не накопление",
        "G1: плоский; возможен кратковременный пик"),
    "ThreadLocalReused": ("bounded_context", "non_leak_bounded",
        "удержание контекста ограничено числом потоков пула — не неограниченная утечка",
        "G1: стабильный уровень; роста с запросами нет"),
    "ThreadLocalVirtualThreads": ("bounded_context", "non_leak_bounded",
        "временные виртуальные потоки завершаются; постоянная часть ограничена числом из start()",
        "G1: ограниченное плато"),
    "SoftRefCacheAbuse": ("pressure_dependent_retention", None,
        "удержание зависит от давления heap; JVM очищает soft-ссылки под давлением",
        "G1: рост до давления, затем возможна очистка"),
}


def build_java(app_id, idx, spec, is_leak):
    pkg = "apps.leak" if is_leak else "apps.benign"
    cls = ("Leak" if is_leak else "Benign") + ("%03d" % idx)
    stype = spec.get("stype")
    mechs = spec["mechs"]
    primary = mechs[0][0]
    meta = MECH_META[primary]
    scenario_class, leak_types, domain, retention, rationale = meta
    if len(mechs) == 1 and primary in MECH_RECLASS:
        _rc = MECH_RECLASS[primary]
        scenario_class = _rc[0]
        if stype is None and _rc[1] is not None:
            stype = _rc[1]
        spec = dict(spec, expected=_rc[2], detect=_rc[3])
    if stype is None:
        stype = "benign" if not is_leak else ("resource_exhaustion" if scenario_class == "resource_exhaustion" else "leak")
    names = [m[0] for m in mechs]
    all_leak_types = []
    all_domain = []
    for n in names:
        mm = MECH_META[n]
        for lt in mm[1]:
            if lt not in all_leak_types:
                all_leak_types.append(lt)
        for dm in mm[2]:
            if dm not in all_domain:
                all_domain.append(dm)
    rationale_all = " | ".join(MECH_META[n][4] for n in names)
    retention_all = " + ".join(MECH_META[n][3] for n in names)
    combination = ", ".join(names) if len(names) > 1 else "single:" + primary

    src_pkg = "Leaks" if is_leak else "Benign"
    lines = []
    lines.append("package %s;" % pkg)
    lines.append("")
    lines.append("import lab.appkit.App;")
    lines.append("import lab.appkit.AppDefinition;")
    lines.append("import lab.appkit.GrowthProfile;")
    if is_leak:
        lines.append("import lab.appkit.mech.Leaks;")
    else:
        lines.append("import lab.appkit.mech.Benign;")
    lines.append("")
    lines.append("/**")
    lines.append(" * %s (%s)" % (spec["desc"], app_id))
    lines.append(" *")
    lines.append(" * <p>Тип сценария: %s; класс: %s." % (stype, scenario_class))
    lines.append(" * Домен памяти: %s." % ", ".join(all_domain))
    lines.append(" * Механизм: %s.</p>" % retention_all)
    lines.append(" *")
    lines.append(" * <p>Ожидаемое поведение: %s</p>" % spec["expected"])
    lines.append(" * <p>Ожидаемые телеметрические признаки: %s</p>" % spec["detect"])
    lines.append(" *")
    lines.append(" * <p>Авторская разметка сгенерирована tools/gen_apps.py; логика сценария"
                 " задаётся исключительно составом механизмов и параметрами.</p>")
    lines.append(" */")
    lines.append("public final class %s {" % cls)
    lines.append("    public static void main(String[] args) {")
    lines.append("        App.run(define());")
    lines.append("    }")
    lines.append("")
    lines.append("    public static AppDefinition define() {")
    lines.append("        return AppDefinition.of(%s, %s, %s)" % (
        java_string(app_id), java_string(stype), java_string(scenario_class)))
    lines.append("                .description(%s)" % java_string(spec["desc"]))
    lines.append("                .expected(%s)" % java_string(spec["expected"]))
    lines.append("                .expectedGrowthPattern(%s)" % java_string(spec["growth"]))
    lines.append("                .expectedMemoryDomain(%s)" % java_string(",".join(all_domain)))
    lines.append("                .expectedDetection(%s)" % java_string(spec["detect"]))
    lines.append("                .retentionMechanism(%s)" % java_string(retention_all))
    lines.append("                .classificationRationale(%s)" % java_string(rationale_all))
    lines.append("                .leakTypes(%s)" % java_string(",".join(all_leak_types)))
    lines.append("                .combination(%s)" % java_string(combination))
    for (mn, params) in mechs:
        for k in sorted(params.keys()):
            lines.append("                .param(%s, %s)" % (java_string(k), render_num(params[k])))
    lines.append("                .profile(%s)" % render_profile(spec["profile"]))
    lines.append("                .load(%s, %s)" % (render_num(float(spec["load"][0])), render_num(float(spec["load"][1]))))
    lines.append("                .seed(%dL)" % (idx * 17 + (1000 if not is_leak else 0)))
    for (mn, params) in mechs:
        lines.append("                .mechanism(%s.%s::new)" % (src_pkg, mn))
    lines.append("                .build();")
    lines.append("    }")
    lines.append("}")
    lines.append("")
    return cls, "\n".join(lines), scenario_class, all_leak_types, all_domain, retention_all, rationale_all, stype, combination


def yaml_escape(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def build_yaml(app_id, cls, pkg, spec, scenario_class, leak_types, domain,
               retention, rationale, stype, combination):
    out = []
    out.append("scenario_id: %s" % app_id)
    out.append("scenario_type: %s" % stype)
    out.append("scenario_class: %s" % scenario_class)
    out.append("entrypoint: %s.%s" % (pkg, cls))
    out.append("leak_types:")
    if leak_types:
        for lt in leak_types:
            out.append("  - %s" % lt)
    else:
        out.append("  []")
    out.append("description: %s" % yaml_escape(spec["desc"]))
    out.append("expected_behavior: %s" % yaml_escape(spec["expected"]))
    out.append("expected_memory_domain:")
    for dm in domain:
        out.append("  - %s" % dm)
    out.append("expected_growth_pattern: %s" % spec["growth"])
    out.append("expected_detection_characteristics: %s" % yaml_escape(spec["detect"]))
    out.append("retention_mechanism: %s" % yaml_escape(retention))
    out.append("classification_rationale: %s" % yaml_escape(rationale))
    out.append("combination: %s" % yaml_escape(combination))
    out.append("parameters:")
    for (mn, params) in spec["mechs"]:
        for k in sorted(params.keys()):
            out.append("  %s: %s" % (k, render_num(params[k])))
    out.append("load:")
    out.append("  base_rps: %s" % render_num(float(spec["load"][0])))
    out.append("  base_concurrency: %s" % render_num(float(spec["load"][1])))
    out.append("profile: %s" % spec["profile"][0])
    out.append("mechanisms:")
    for (mn, _p) in spec["mechs"]:
        out.append("  - %s" % mn)
    # Сид должен совпадать с тем, что реально записан в Java-приложение
    # (см. build_java): idx*17 для leak и 1000+idx*17 для benign. Иначе
    # метаданные каталога/result.json расходятся с фактическим поведением.
    num = int(app_id.rsplit("_", 1)[1])
    seed = num * 17 + (1000 if app_id.startswith("BENIGN_") else 0)
    out.append("seed: %d" % seed)
    return "\n".join(out)


def main():
    os.makedirs(JAVA_LEAK, exist_ok=True)
    os.makedirs(JAVA_BENIGN, exist_ok=True)
    os.makedirs(SCEN, exist_ok=True)

    assert len(LEAK_APPS) == 100, "leak table must have 100 entries, has %d" % len(LEAK_APPS)
    assert len(BENIGN_APPS) == 100, "benign table must have 100 entries, has %d" % len(BENIGN_APPS)

    # v9: применить переклассификацию к спецификациям (expected/detect + stype),
    # чтобы и Java, и YAML отражали фактическое поведение.
    for spec in LEAK_APPS:
        if len(spec["mechs"]) == 1:
            mn = spec["mechs"][0][0]
            if mn in MECH_RECLASS:
                rc = MECH_RECLASS[mn]
                spec["expected"] = rc[2]
                spec["detect"] = rc[3]
                if rc[1] is not None:
                    spec["stype"] = rc[1]

    index = []

    # Проверка допустимости имён механизмов.
    for spec in LEAK_APPS:
        for (mn, _p) in spec["mechs"]:
            assert mn in MECH_META, "unknown leak mechanism " + mn
    for spec in BENIGN_APPS:
        for (mn, _p) in spec["mechs"]:
            assert mn in MECH_META, "unknown benign mechanism " + mn

    # Leak corpus.
    for i, spec in enumerate(LEAK_APPS, start=1):
        app_id = "LEAK_%03d" % i
        cls, src, scenario_class, lt, domain, retention, rationale, stype, comb = build_java(app_id, i, spec, True)
        with open(os.path.join(JAVA_LEAK, cls + ".java"), "w", encoding="utf-8") as f:
            f.write(src)
        pkg = "apps.leak"
        with open(os.path.join(SCEN, app_id + ".yaml"), "w", encoding="utf-8") as f:
            f.write(build_yaml(app_id, cls, pkg, spec, scenario_class, lt, domain, retention, rationale, stype, comb))
        index.append(dict(scenario_id=app_id, entrypoint=pkg + "." + cls, scenario_type=stype,
                          scenario_class=scenario_class, leak_types=lt, expected_memory_domain=domain,
                          growth=spec["growth"], combination=comb, description=spec["desc"]))

    # Benign corpus.
    for i, spec in enumerate(BENIGN_APPS, start=1):
        app_id = "BENIGN_%03d" % i
        cls, src, scenario_class, lt, domain, retention, rationale, stype, comb = build_java(app_id, i, spec, False)
        with open(os.path.join(JAVA_BENIGN, cls + ".java"), "w", encoding="utf-8") as f:
            f.write(src)
        pkg = "apps.benign"
        with open(os.path.join(SCEN, app_id + ".yaml"), "w", encoding="utf-8") as f:
            f.write(build_yaml(app_id, cls, pkg, spec, scenario_class, lt, domain, retention, rationale, stype, comb))
        index.append(dict(scenario_id=app_id, entrypoint=pkg + "." + cls, scenario_type=stype,
                          scenario_class=scenario_class, leak_types=lt, expected_memory_domain=domain,
                          growth=spec["growth"], combination=comb, description=spec["desc"]))

    with open(os.path.join(CATALOG, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=2)

    with open(os.path.join(CATALOG, "apps.tsv"), "w", encoding="utf-8") as f:
        f.write("scenario_id\tentrypoint\tscenario_type\tscenario_class\tcombination\n")
        for e in index:
            f.write("%s\t%s\t%s\t%s\t%s\n" % (e["scenario_id"], e["entrypoint"],
                                              e["scenario_type"], e["scenario_class"], e["combination"]))

    print("generated %d leak + %d benign apps" % (len(LEAK_APPS), len(BENIGN_APPS)))
    print("catalog: %s" % CATALOG)


if __name__ == "__main__":
    main()
