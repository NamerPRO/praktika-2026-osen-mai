package apps.a_bullet_load_matched_train_20261222;

import java.lang.invoke.MethodHandle;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Map;

import lab.appkit.Ctx;
import lab.appkit.Mechanism;

/**
 * 8 bounded metaspace mechanisms (25 scenarios via parameters/schedules).
 * All class generation is lazy (first active step) and capped by a project
 * capacity; after the cap is reached no new classes are defined.
 */
public final class MetaBenignMechanisms {

    private MetaBenignMechanisms() {
    }

    public static final class BoundedClassWarmup implements Mechanism {
        private Pacing pacing;
        private GenLoader loader;
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private long nextId;
        private long errors;
        private int shapeSeed;

        @Override
        public void start(Ctx c) {
            int total = Math.max(1, c.paramI("totalClasses", 2000));
            int maxPerTick = Math.max(1, c.paramI("maxPerTick", 8));
            shapeSeed = c.paramI("shapeSeed", 1);
            pacing = new Pacing(c, total, 1, maxPerTick);
            loader = new GenLoader();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                for (int i = 0; i < n; i++) {
                    long id = nextId++;
                    String name = "BW" + shapeSeed + "_" + id;
                    try {
                        byte[] b = MetaSupport.bytes(c, name, id);
                        classes.add(loader.define(name, b));
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                Mechanism.hold(classes.size());
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("classes", classes.size(), "errors", errors,
                        "target", pacing == null ? 0L : pacing.targetBytes());
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                classes.clear();
                loader = null;
            }
        }
    }

    public static final class StaggeredClassWarmup implements Mechanism {
        private Pacing pacing;
        private final ArrayList<GenLoader> loaders = new ArrayList<>();
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private GenLoader current;
        private int inBatch;
        private int batchSize = 32;
        private long nextId;
        private long errors;
        private int shapeSeed;

        @Override
        public void start(Ctx c) {
            int total = Math.max(1, c.paramI("totalClasses", 2000));
            int maxPerTick = Math.max(1, c.paramI("maxPerTick", 12));
            batchSize = Math.max(1, c.paramI("batchSize", 32));
            shapeSeed = c.paramI("shapeSeed", 1);
            pacing = new Pacing(c, total, 1, maxPerTick);
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                for (int i = 0; i < n; i++) {
                    long id = nextId++;
                    String name = "SG" + shapeSeed + "_" + id;
                    try {
                        if (current == null || inBatch >= batchSize) {
                            current = new GenLoader();
                            loaders.add(current);
                            inBatch = 0;
                        }
                        byte[] b = MetaSupport.bytes(c, name, id);
                        classes.add(current.define(name, b));
                        inBatch++;
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                Mechanism.hold(classes.size());
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("classes", classes.size(), "loaders", loaders.size(), "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                classes.clear();
                loaders.clear();
                current = null;
            }
        }
    }

    public static final class FixedPluginRegistry implements Mechanism {
        private Pacing pacing;
        private GenLoader[] loaders;
        private final ArrayList<Class<?>> registry = new ArrayList<>();
        private long nextId;
        private long seq;
        private long errors;
        private int shapeSeed;

        @Override
        public void start(Ctx c) {
            int total = Math.max(1, c.paramI("totalClasses", 2000));
            int maxPerTick = Math.max(1, c.paramI("maxPerTick", 12));
            int loaderCount = Math.max(1, c.paramI("loadersCount", 8));
            shapeSeed = c.paramI("shapeSeed", 1);
            loaders = new GenLoader[loaderCount];
            for (int i = 0; i < loaderCount; i++) {
                loaders[i] = new GenLoader();
            }
            pacing = new Pacing(c, total, 1, maxPerTick);
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null || loaders == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                for (int i = 0; i < n; i++) {
                    long id = nextId++;
                    String name = "PLG" + shapeSeed + "_" + id;
                    try {
                        byte[] b = MetaSupport.bytes(c, name, id);
                        GenLoader l = loaders[(int) Math.floorMod(id, (long) loaders.length)];
                        registry.add(l.define(name, b));
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!registry.isEmpty()) {
                    Class<?> cls = registry.get(Pacing.index(seq++, registry.size()));
                    Mechanism.hold(cls.hashCode());
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("classes", registry.size(), "loaders", loaders == null ? 0 : loaders.length,
                        "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                registry.clear();
                loaders = null;
            }
        }
    }

    public static final class BoundedProxyRegistry implements Mechanism {
        private static final InvocationHandler HANDLER = (proxy, method, args) -> {
            String n = method.getName();
            if ("toString".equals(n)) {
                return "absth-proxy";
            }
            if ("hashCode".equals(n)) {
                return System.identityHashCode(proxy);
            }
            if ("equals".equals(n)) {
                return proxy == (args != null && args.length > 0 ? args[0] : null);
            }
            return 0;
        };

        private Pacing pacing;
        private GenLoader loader;
        private final ArrayList<Object> proxies = new ArrayList<>();
        private long nextId;
        private long errors;
        private int shapeSeed;

        @Override
        public void start(Ctx c) {
            int total = Math.max(1, c.paramI("totalClasses", 1500));
            int maxPerTick = Math.max(1, c.paramI("maxPerTick", 8));
            shapeSeed = c.paramI("shapeSeed", 1);
            pacing = new Pacing(c, total, 1, maxPerTick);
            loader = new GenLoader();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null || loader == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                for (int i = 0; i < n; i++) {
                    long id = nextId++;
                    String name = "PI" + shapeSeed + "_" + id;
                    try {
                        byte[] ib = BytecodeGen.interfaceBytes(name);
                        Class<?> iface = loader.define(name, ib);
                        Object proxy = Proxy.newProxyInstance(loader, new Class<?>[]{iface}, HANDLER);
                        proxies.add(proxy);
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                Mechanism.hold(proxies.size());
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("proxies", proxies.size(), "errors", errors,
                        "target", pacing == null ? 0L : pacing.targetBytes());
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                proxies.clear();
                loader = null;
            }
        }
    }

    public static final class HiddenClassWarmup implements Mechanism {
        private Pacing pacing;
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private long nextId;
        private long errors;
        private int shapeSeed;

        @Override
        public void start(Ctx c) {
            int total = Math.max(1, c.paramI("totalClasses", 2000));
            int maxPerTick = Math.max(1, c.paramI("maxPerTick", 12));
            shapeSeed = c.paramI("shapeSeed", 1);
            pacing = new Pacing(c, total, 1, maxPerTick);
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                for (int i = 0; i < n; i++) {
                    long id = nextId++;
                    String name = BytecodeGen.PKG + "HW" + shapeSeed + "_" + id;
                    try {
                        byte[] b = MetaSupport.bytes(c, name, id);
                        classes.add(BytecodeGen.defineHidden(name, b));
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                Mechanism.hold(classes.size());
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("classes", classes.size(), "errors", errors,
                        "target", pacing == null ? 0L : pacing.targetBytes());
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                classes.clear();
            }
        }
    }

    public static final class ReflectionMetadataWarmup implements Mechanism {
        private Pacing pacing;
        private GenLoader loader;
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private final ArrayList<Method[]> methods = new ArrayList<>();
        private final ArrayList<Field[]> fieldsList = new ArrayList<>();
        private long nextId;
        private long errors;
        private int shapeSeed;

        @Override
        public void start(Ctx c) {
            int total = Math.max(1, c.paramI("totalClasses", 2000));
            int maxPerTick = Math.max(1, c.paramI("maxPerTick", 12));
            shapeSeed = c.paramI("shapeSeed", 1);
            pacing = new Pacing(c, total, 1, maxPerTick);
            loader = new GenLoader();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null || loader == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                for (int i = 0; i < n; i++) {
                    long id = nextId++;
                    String name = "RF" + shapeSeed + "_" + id;
                    try {
                        byte[] b = MetaSupport.bytes(c, name, id);
                        Class<?> cls = loader.define(name, b);
                        classes.add(cls);
                        methods.add(cls.getDeclaredMethods());
                        fieldsList.add(cls.getDeclaredFields());
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                Mechanism.hold(classes.size());
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("classes", classes.size(), "methods", methods.size(),
                        "fields", fieldsList.size(), "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                classes.clear();
                methods.clear();
                fieldsList.clear();
                loader = null;
            }
        }
    }

    public static final class ClassValueScratch implements Mechanism {
        private static final ClassValue<long[]> CV = new ClassValue<>() {
            @Override
            protected long[] computeValue(Class<?> type) {
                return new long[]{type.hashCode(), 1L};
            }
        };

        private Pacing pacing;
        private GenLoader loader;
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private long nextId;
        private long seq;
        private long errors;
        private int shapeSeed;

        @Override
        public void start(Ctx c) {
            int total = Math.max(1, c.paramI("totalClasses", 2000));
            int maxPerTick = Math.max(1, c.paramI("maxPerTick", 12));
            shapeSeed = c.paramI("shapeSeed", 1);
            pacing = new Pacing(c, total, 1, maxPerTick);
            loader = new GenLoader();
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null || loader == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                for (int i = 0; i < n; i++) {
                    long id = nextId++;
                    String name = "CV" + shapeSeed + "_" + id;
                    try {
                        byte[] b = MetaSupport.bytes(c, name, id);
                        Class<?> cls = loader.define(name, b);
                        CV.get(cls);
                        classes.add(cls);
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                if (!classes.isEmpty()) {
                    Class<?> cls = classes.get(Pacing.index(seq++, classes.size()));
                    long[] v = CV.get(cls);
                    Mechanism.hold(v == null ? 0L : v[0]);
                }
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("classes", classes.size(), "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                classes.clear();
                loader = null;
            }
        }
    }

    public static final class MethodHandleWarmup implements Mechanism {
        private Pacing pacing;
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private final ArrayList<MethodHandle> handles = new ArrayList<>();
        private long nextId;
        private long errors;
        private int shapeSeed;

        @Override
        public void start(Ctx c) {
            int total = Math.max(1, c.paramI("totalClasses", 2000));
            int maxPerTick = Math.max(1, c.paramI("maxPerTick", 12));
            shapeSeed = c.paramI("shapeSeed", 1);
            pacing = new Pacing(c, total, 1, maxPerTick);
        }

        @Override
        public void step(Ctx c) {
            synchronized (this) {
                if (pacing == null) {
                    return;
                }
                int n = pacing.nextChunk(pacing.activateMs());
                for (int i = 0; i < n; i++) {
                    long id = nextId++;
                    String name = BytecodeGen.PKG + "MHW" + shapeSeed + "_" + id;
                    try {
                        byte[] b = MetaSupport.bytes(c, name, id);
                        Class<?> cls = BytecodeGen.defineAppClass(name, b);
                        MethodHandle mh = BytecodeGen.findStaticInt(cls, "m0");
                        classes.add(cls);
                        handles.add(mh);
                    } catch (Throwable t) {
                        errors++;
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                Mechanism.hold(handles.size());
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of("classes", classes.size(), "handles", handles.size(), "errors", errors);
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                classes.clear();
                handles.clear();
            }
        }
    }
}
