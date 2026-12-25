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
 * 10 metaspace-retention leak mechanisms (25 scenarios via parameters/schedules).
 * Generated classes are retained via Class/ClassLoader/Proxy/MethodHandle/ClassValue
 * strong roots, so they cannot be unloaded; class count grows monotonically
 * according to Pacing and stops only when the run stops.
 */
public final class MetaLeakMechanisms {

    private MetaLeakMechanisms() {
    }

    abstract static class ClassLeakBase implements Mechanism {
        protected Pacing pacing;
        protected long nextId;
        protected long errors;
        protected int shapeSeed;
        protected int batchSize = 8;

        protected abstract void defineNext(Ctx c, long id) throws Throwable;

        protected abstract long entries();

        protected abstract void clearAll();

        @Override
        public void start(Ctx c) {
            int total = Math.max(1, c.paramI("totalClasses", 3000));
            int maxPerTick = Math.max(1, c.paramI("maxPerTick", 12));
            shapeSeed = c.paramI("shapeSeed", 1);
            batchSize = Math.max(1, c.paramI("batchSize", 8));
            pacing = new Pacing(c, total, 1, maxPerTick);
            nextId = 0L;
            errors = 0L;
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
                    try {
                        defineNext(c, id);
                    } catch (Throwable t) {
                        errors++;
                        if (errors <= 3L) {
                            c.report("meta_define_error_" + getClass().getSimpleName(), errors);
                        }
                    }
                }
            }
        }

        @Override
        public void onRequest(Ctx c) {
            synchronized (this) {
                Mechanism.hold(entries());
            }
        }

        @Override
        public Map<String, Object> stats() {
            synchronized (this) {
                return Map.of(
                        "classes", entries(),
                        "errors", errors,
                        "target", pacing == null ? 0L : pacing.targetBytes());
            }
        }

        @Override
        public void stop() {
            synchronized (this) {
                clearAll();
            }
        }
    }

    public static final class ClassLoaderBatchLeak extends ClassLeakBase {
        private final ArrayList<GenLoader> loaders = new ArrayList<>();
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private GenLoader loader;
        private int inBatch;

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            if (loader == null || inBatch >= batchSize) {
                loader = new GenLoader();
                loaders.add(loader);
                inBatch = 0;
            }
            String name = "GL" + shapeSeed + "_" + id;
            byte[] b = MetaSupport.bytes(c, name, id);
            classes.add(loader.define(name, b));
            inBatch++;
        }

        @Override
        protected long entries() {
            return classes.size();
        }

        @Override
        protected void clearAll() {
            classes.clear();
            loaders.clear();
            loader = null;
            inBatch = 0;
        }
    }

    public static final class PerClassLoaderLeak extends ClassLeakBase {
        private final ArrayList<GenLoader> loaders = new ArrayList<>();
        private final ArrayList<Class<?>> classes = new ArrayList<>();

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            GenLoader l = new GenLoader();
            String name = "PL" + shapeSeed + "_" + id;
            byte[] b = MetaSupport.bytes(c, name, id);
            Class<?> cls = l.define(name, b);
            loaders.add(l);
            classes.add(cls);
        }

        @Override
        protected long entries() {
            return classes.size();
        }

        @Override
        protected void clearAll() {
            classes.clear();
            loaders.clear();
        }
    }

    public static final class HiddenClassLeak extends ClassLeakBase {
        private final ArrayList<Class<?>> classes = new ArrayList<>();

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            String name = BytecodeGen.PKG + "HL" + shapeSeed + "_" + id;
            byte[] b = MetaSupport.bytes(c, name, id);
            classes.add(BytecodeGen.defineHidden(name, b));
        }

        @Override
        protected long entries() {
            return classes.size();
        }

        @Override
        protected void clearAll() {
            classes.clear();
        }
    }

    public static final class HiddenNoInitClassLeak extends ClassLeakBase {
        private final ArrayList<Class<?>> classes = new ArrayList<>();

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            String name = BytecodeGen.PKG + "HN" + shapeSeed + "_" + id;
            byte[] b = MetaSupport.bytes(c, name, id);
            classes.add(BytecodeGen.defineHiddenNoInit(name, b));
        }

        @Override
        protected long entries() {
            return classes.size();
        }

        @Override
        protected void clearAll() {
            classes.clear();
        }
    }

    public static final class AppLoaderClassLeak extends ClassLeakBase {
        private final ArrayList<Class<?>> classes = new ArrayList<>();

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            String name = BytecodeGen.PKG + "AL" + shapeSeed + "_" + id;
            byte[] b = MetaSupport.bytes(c, name, id);
            classes.add(BytecodeGen.defineAppClass(name, b));
        }

        @Override
        protected long entries() {
            return classes.size();
        }

        @Override
        protected void clearAll() {
            classes.clear();
        }
    }

    public static final class DynamicProxyLeak extends ClassLeakBase {
        private static final InvocationHandler HANDLER = (proxy, method, args) -> {
            String n = method.getName();
            if ("toString".equals(n)) {
                return "absth-leak-proxy";
            }
            if ("hashCode".equals(n)) {
                return System.identityHashCode(proxy);
            }
            if ("equals".equals(n)) {
                return proxy == (args != null && args.length > 0 ? args[0] : null);
            }
            return 0;
        };

        private GenLoader loader;
        private final ArrayList<Object> proxies = new ArrayList<>();

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            if (loader == null) {
                loader = new GenLoader();
            }
            String iname = "PI" + shapeSeed + "_" + id;
            Class<?> iface = loader.define(iname, BytecodeGen.interfaceBytes(iname));
            Object proxy = Proxy.newProxyInstance(loader, new Class<?>[]{iface}, HANDLER);
            proxies.add(proxy);
        }

        @Override
        protected long entries() {
            return proxies.size();
        }

        @Override
        protected void clearAll() {
            proxies.clear();
            loader = null;
        }
    }

    public static final class ReflectiveClassLeak extends ClassLeakBase {
        private GenLoader loader;
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private final ArrayList<Method[]> methods = new ArrayList<>();
        private final ArrayList<Field[]> fieldsList = new ArrayList<>();

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            if (loader == null) {
                loader = new GenLoader();
            }
            String name = "RFL" + shapeSeed + "_" + id;
            byte[] b = MetaSupport.bytes(c, name, id);
            Class<?> cls = loader.define(name, b);
            classes.add(cls);
            methods.add(cls.getDeclaredMethods());
            fieldsList.add(cls.getDeclaredFields());
        }

        @Override
        protected long entries() {
            return classes.size();
        }

        @Override
        protected void clearAll() {
            classes.clear();
            methods.clear();
            fieldsList.clear();
            loader = null;
        }
    }

    public static final class MethodHandleClassLeak extends ClassLeakBase {
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private final ArrayList<MethodHandle> handles = new ArrayList<>();

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            String name = BytecodeGen.PKG + "ML" + shapeSeed + "_" + id;
            byte[] b = MetaSupport.bytes(c, name, id);
            Class<?> cls = BytecodeGen.defineAppClass(name, b);
            MethodHandle mh = BytecodeGen.findStaticInt(cls, "m0");
            classes.add(cls);
            handles.add(mh);
        }

        @Override
        protected long entries() {
            return classes.size();
        }

        @Override
        protected void clearAll() {
            classes.clear();
            handles.clear();
        }
    }

    public static final class ClassValueClassLeak extends ClassLeakBase {
        private static final ClassValue<long[]> CV = new ClassValue<>() {
            @Override
            protected long[] computeValue(Class<?> type) {
                return new long[]{type.hashCode(), 2L};
            }
        };

        private final ArrayList<GenLoader> loaders = new ArrayList<>();
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private GenLoader loader;
        private int inBatch;

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            if (loader == null || inBatch >= batchSize) {
                loader = new GenLoader();
                loaders.add(loader);
                inBatch = 0;
            }
            String name = "CVL" + shapeSeed + "_" + id;
            byte[] b = MetaSupport.bytes(c, name, id);
            Class<?> cls = loader.define(name, b);
            CV.get(cls);
            classes.add(cls);
            inBatch++;
        }

        @Override
        protected long entries() {
            return classes.size();
        }

        @Override
        protected void clearAll() {
            classes.clear();
            loaders.clear();
            loader = null;
            inBatch = 0;
        }
    }

    public static final class LoaderWithInstancesLeak extends ClassLeakBase {
        private final ArrayList<GenLoader> loaders = new ArrayList<>();
        private final ArrayList<Class<?>> classes = new ArrayList<>();
        private final ArrayList<Object> instances = new ArrayList<>();
        private GenLoader loader;
        private int inBatch;

        @Override
        protected void defineNext(Ctx c, long id) throws Throwable {
            if (loader == null || inBatch >= batchSize) {
                loader = new GenLoader();
                loaders.add(loader);
                inBatch = 0;
            }
            String name = "LI" + shapeSeed + "_" + id;
            byte[] b = MetaSupport.bytes(c, name, id);
            Class<?> cls = loader.define(name, b);
            Object inst = cls.getDeclaredConstructor().newInstance();
            classes.add(cls);
            instances.add(inst);
            inBatch++;
        }

        @Override
        protected long entries() {
            return classes.size();
        }

        @Override
        protected void clearAll() {
            classes.clear();
            instances.clear();
            loaders.clear();
            loader = null;
            inBatch = 0;
        }
    }
}
