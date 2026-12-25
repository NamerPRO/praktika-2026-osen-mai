package apps.a_bullet_load_matched_extended_20261223;

/** Minimal isolated ClassLoader for defining generated classes. */
final class ExtGenLoader extends ClassLoader {

    ExtGenLoader() {
        super(ClassLoader.getPlatformClassLoader());
    }

    Class<?> define(String name, byte[] bytes) {
        return defineClass(name, bytes, 0, bytes.length);
    }
}
