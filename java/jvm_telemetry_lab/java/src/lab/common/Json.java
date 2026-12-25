package lab.common;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Минимальный самодостаточный парсер/сериализатор JSON.
 *
 * <p>Стенд по требованию к минимуму зависимостей не использует сторонние JSON-библиотеки.
 * Модель значений: {@code null}, {@link Boolean}, {@link Long}, {@link Double},
 * {@link String}, {@link List List&lt;Object&gt;}, {@link Map Map&lt;String,Object&gt;}.</p>
 *
 * <p>Порядок ключей в объектах сохраняется (LinkedHashMap) — это важно для
 * воспроизводимости артефактов эксперимента.</p>
 */
public final class Json {

    private Json() {
    }

    /** Создать упорядоченный JSON-объект. */
    public static Map<String, Object> obj() {
        return new LinkedHashMap<>();
    }

    /** Создать JSON-массив. */
    public static List<Object> arr() {
        return new ArrayList<>();
    }

    // ------------------------------------------------------------------ parse

    public static Object parse(String s) {
        Parser p = new Parser(s);
        p.skipWs();
        Object v = p.value();
        p.skipWs();
        if (!p.eof()) {
            throw new JsonException("Trailing content at position " + p.pos);
        }
        return v;
    }

    public static class JsonException extends RuntimeException {
        public JsonException(String m) {
            super(m);
        }
    }

    private static final class Parser {
        final String s;
        int pos;

        Parser(String s) {
            this.s = s;
            this.pos = 0;
        }

        boolean eof() {
            return pos >= s.length();
        }

        void skipWs() {
            while (pos < s.length() && Character.isWhitespace(s.charAt(pos))) {
                pos++;
            }
        }

        char peek() {
            if (eof()) {
                throw new JsonException("Unexpected end of input");
            }
            return s.charAt(pos);
        }

        void expect(char c) {
            if (eof() || s.charAt(pos) != c) {
                throw new JsonException("Expected '" + c + "' at position " + pos);
            }
            pos++;
        }

        Object value() {
            skipWs();
            char c = peek();
            switch (c) {
                case '{':
                    return object();
                case '[':
                    return array();
                case '"':
                    return string();
                case 't':
                    literal("true");
                    return Boolean.TRUE;
                case 'f':
                    literal("false");
                    return Boolean.FALSE;
                case 'n':
                    literal("null");
                    return null;
                default:
                    return number();
            }
        }

        void literal(String lit) {
            if (!s.startsWith(lit, pos)) {
                throw new JsonException("Invalid literal at position " + pos);
            }
            pos += lit.length();
        }

        Map<String, Object> object() {
            expect('{');
            Map<String, Object> m = new LinkedHashMap<>();
            skipWs();
            if (peek() == '}') {
                pos++;
                return m;
            }
            while (true) {
                skipWs();
                String k = string();
                skipWs();
                expect(':');
                Object v = value();
                m.put(k, v);
                skipWs();
                char c = peek();
                if (c == ',') {
                    pos++;
                    continue;
                }
                if (c == '}') {
                    pos++;
                    return m;
                }
                throw new JsonException("Expected ',' or '}' at position " + pos);
            }
        }

        List<Object> array() {
            expect('[');
            List<Object> a = new ArrayList<>();
            skipWs();
            if (peek() == ']') {
                pos++;
                return a;
            }
            while (true) {
                a.add(value());
                skipWs();
                char c = peek();
                if (c == ',') {
                    pos++;
                    continue;
                }
                if (c == ']') {
                    pos++;
                    return a;
                }
                throw new JsonException("Expected ',' or ']' at position " + pos);
            }
        }

        String string() {
            expect('"');
            StringBuilder sb = new StringBuilder();
            while (true) {
                if (eof()) {
                    throw new JsonException("Unterminated string");
                }
                char c = s.charAt(pos++);
                if (c == '"') {
                    return sb.toString();
                }
                if (c == '\\') {
                    if (eof()) {
                        throw new JsonException("Unterminated escape");
                    }
                    char e = s.charAt(pos++);
                    switch (e) {
                        case '"': sb.append('"'); break;
                        case '\\': sb.append('\\'); break;
                        case '/': sb.append('/'); break;
                        case 'b': sb.append('\b'); break;
                        case 'f': sb.append('\f'); break;
                        case 'n': sb.append('\n'); break;
                        case 'r': sb.append('\r'); break;
                        case 't': sb.append('\t'); break;
                        case 'u':
                            if (pos + 4 > s.length()) {
                                throw new JsonException("Bad unicode escape");
                            }
                            sb.append((char) Integer.parseInt(s.substring(pos, pos + 4), 16));
                            pos += 4;
                            break;
                        default:
                            throw new JsonException("Bad escape \\" + e);
                    }
                } else {
                    sb.append(c);
                }
            }
        }

        Object number() {
            int start = pos;
            if (peek() == '-') {
                pos++;
            }
            while (!eof() && (Character.isDigit(s.charAt(pos)) || s.charAt(pos) == '.'
                    || s.charAt(pos) == 'e' || s.charAt(pos) == 'E' || s.charAt(pos) == '+'
                    || s.charAt(pos) == '-')) {
                pos++;
            }
            String raw = s.substring(start, pos);
            if (raw.isEmpty() || "-".equals(raw)) {
                throw new JsonException("Invalid number at position " + start);
            }
            try {
                if (raw.indexOf('.') < 0 && raw.indexOf('e') < 0 && raw.indexOf('E') < 0) {
                    // Целочисленные значения держим как Double для единообразия
                    // арифметики детектора, но сохраняем точность целых.
                    return Double.valueOf(raw);
                }
                return Double.valueOf(raw);
            } catch (NumberFormatException nfe) {
                throw new JsonException("Invalid number: " + raw);
            }
        }
    }

    // ------------------------------------------------------------------ write

    public static String write(Object v) {
        return write(v, false);
    }

    public static String write(Object v, boolean pretty) {
        StringBuilder sb = new StringBuilder();
        writeValue(sb, v, pretty, 0);
        return sb.toString();
    }

    @SuppressWarnings("unchecked")
    private static void writeValue(StringBuilder sb, Object v, boolean pretty, int indent) {
        if (v == null) {
            sb.append("null");
        } else if (v instanceof String) {
            writeString(sb, (String) v);
        } else if (v instanceof Boolean) {
            sb.append(v.toString());
        } else if (v instanceof Double || v instanceof Float) {
            double d = ((Number) v).doubleValue();
            if (Double.isNaN(d) || Double.isInfinite(d)) {
                // JSON не поддерживает NaN/Infinity — фиксируем как null, чтобы артефакт
                // оставался валидным и проблема была видна явно.
                sb.append("null");
            } else {
                sb.append(formatDouble(d));
            }
        } else if (v instanceof Number) {
            sb.append(v.toString());
        } else if (v instanceof Map) {
            Map<String, Object> m = (Map<String, Object>) v;
            if (m.isEmpty()) {
                sb.append("{}");
                return;
            }
            sb.append('{');
            boolean first = true;
            for (Map.Entry<String, Object> e : m.entrySet()) {
                if (!first) {
                    sb.append(',');
                }
                first = false;
                if (pretty) {
                    sb.append('\n');
                    indent(sb, indent + 1);
                }
                writeString(sb, e.getKey());
                sb.append(':');
                if (pretty) {
                    sb.append(' ');
                }
                writeValue(sb, e.getValue(), pretty, indent + 1);
            }
            if (pretty) {
                sb.append('\n');
                indent(sb, indent);
            }
            sb.append('}');
        } else if (v instanceof List) {
            List<Object> a = (List<Object>) v;
            if (a.isEmpty()) {
                sb.append("[]");
                return;
            }
            sb.append('[');
            boolean first = true;
            for (Object o : a) {
                if (!first) {
                    sb.append(',');
                }
                first = false;
                if (pretty) {
                    sb.append('\n');
                    indent(sb, indent + 1);
                }
                writeValue(sb, o, pretty, indent + 1);
            }
            if (pretty) {
                sb.append('\n');
                indent(sb, indent);
            }
            sb.append(']');
        } else if (v.getClass().isArray()) {
            // Примитивные массивы (double[] в journal.t_interval и т.п.) обязаны
            // стать JSON-массивом, а не строкой вида "[D@1a2b3c".
            int n = java.lang.reflect.Array.getLength(v);
            if (n == 0) {
                sb.append("[]");
                return;
            }
            sb.append('[');
            for (int i = 0; i < n; i++) {
                if (i > 0) {
                    sb.append(',');
                }
                if (pretty) {
                    sb.append('\n');
                    indent(sb, indent + 1);
                }
                writeValue(sb, java.lang.reflect.Array.get(v, i), pretty, indent + 1);
            }
            if (pretty) {
                sb.append('\n');
                indent(sb, indent);
            }
            sb.append(']');
        } else {
            writeString(sb, v.toString());
        }
    }

    private static void indent(StringBuilder sb, int n) {
        for (int i = 0; i < n; i++) {
            sb.append("  ");
        }
    }

    /** Компактное, но однозначное представление числа: без потери нужных цифр. */
    static String formatDouble(double d) {
        if (d == Math.rint(d) && Math.abs(d) < 1e15) {
            long l = (long) d;
            return Long.toString(l);
        }
        String s = Double.toString(d);
        return s;
    }

    private static void writeString(StringBuilder sb, String s) {
        sb.append('"');
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': sb.append("\\\""); break;
                case '\\': sb.append("\\\\"); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                case '\b': sb.append("\\b"); break;
                case '\f': sb.append("\\f"); break;
                default:
                    if (c < 0x20) {
                        sb.append(String.format("\\u%04x", (int) c));
                    } else {
                        sb.append(c);
                    }
            }
        }
        sb.append('"');
    }

    // ------------------------------------------------------------------ access

    @SuppressWarnings("unchecked")
    public static Map<String, Object> asMap(Object o) {
        return o == null ? null : (Map<String, Object>) o;
    }

    @SuppressWarnings("unchecked")
    public static List<Object> asList(Object o) {
        return o == null ? null : (List<Object>) o;
    }

    /**
     * Достать вложенное поле по пути {@code "a.b.c"} или {@code "gc[0].t"}.
     * Возвращает {@code null}, если путь отсутствует.
     */
    public static Object get(Object root, String path) {
        Object cur = root;
        int i = 0;
        while (i < path.length()) {
            char c = path.charAt(i);
            if (c == '.') {
                i++;
            } else if (c == '[') {
                int end = path.indexOf(']', i);
                if (end < 0 || !(cur instanceof List)) {
                    return null;
                }
                Integer idx = parseIndex(path.substring(i + 1, end));
                if (idx == null) {
                    return null;
                }
                List<Object> l = (List<Object>) cur;
                cur = idx >= 0 && idx < l.size() ? l.get(idx) : null;
                i = end + 1;
            } else {
                int end = i;
                while (end < path.length() && path.charAt(end) != '.' && path.charAt(end) != '[') {
                    end++;
                }
                String field = path.substring(i, end);
                if (cur instanceof Map) {
                    cur = ((Map<String, Object>) cur).get(field);
                } else if (cur instanceof List) {
                    Integer idx = parseIndex(field);
                    if (idx == null) {
                        return null;
                    }
                    List<Object> l = (List<Object>) cur;
                    cur = idx >= 0 && idx < l.size() ? l.get(idx) : null;
                } else {
                    return null;
                }
                i = end;
            }
        }
        return cur;
    }

    private static Integer parseIndex(String text) {
        try {
            return Integer.valueOf(text.trim());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    public static Double dbl(Object root, String path, Double dflt) {
        Object v = get(root, path);
        if (v == null) {
            return dflt;
        }
        if (v instanceof Number) {
            return ((Number) v).doubleValue();
        }
        try {
            return Double.valueOf(v.toString());
        } catch (NumberFormatException e) {
            return dflt;
        }
    }

    public static String str(Object root, String path, String dflt) {
        Object v = get(root, path);
        return v == null ? dflt : v.toString();
    }

    public static Boolean bool(Object root, String path, Boolean dflt) {
        Object v = get(root, path);
        if (v instanceof Boolean) {
            return (Boolean) v;
        }
        if (v instanceof String) {
            return Boolean.valueOf((String) v);
        }
        return dflt;
    }

    public static Long lng(Object root, String path, Long dflt) {
        Object v = get(root, path);
        if (v instanceof Number) {
            return ((Number) v).longValue();
        }
        return dflt;
    }
}
