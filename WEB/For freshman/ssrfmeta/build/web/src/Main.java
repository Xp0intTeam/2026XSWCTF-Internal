import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetSocketAddress;
import java.net.URL;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Executors;

/**
 * LinkShot：抓取用户给的 URL，把结果导入对象存储，返回 OSS 地址。
 * 为了题目保持简单，这里没有任何 SSRF 防护，只挡了 file: 协议。
 *
 * 对外只暴露 8080：STS 和 OSS 通过 /sts/、/oss/ 反向代理到内网服务。
 */
public class Main {

    private static final int MAX_FETCH = 1024 * 1024;

    private static String indexHtml;
    private static String ossUrl;
    private static String stsUrl;
    private static String ossToken;

    public static void main(String[] args) throws Exception {
        indexHtml = loadResource("/index.html",
                "<!doctype html><meta charset=\"utf-8\"><title>LinkShot</title>"
                        + "<h1>LinkShot</h1><form action=\"/api/preview\">"
                        + "<input name=\"url\"><button>导入</button></form>");

        ossUrl = env("OSS_URL", "");
        stsUrl = env("STS_URL", "");
        ossToken = env("OSS_SERVICE_TOKEN", "");

        int port = Integer.parseInt(env("PORT", "8080"));
        HttpServer server = HttpServer.create(new InetSocketAddress(port), 64);
        server.createContext("/", Main::index);
        server.createContext("/api/preview", Main::preview);
        server.createContext("/health", ex -> send(ex, 200, "text/plain; charset=utf-8", "ok"));
        server.createContext("/sts/", ex -> proxy(ex, stsUrl, "/sts"));
        server.createContext("/oss/", ex -> proxy(ex, ossUrl, "/oss"));
        server.setExecutor(Executors.newFixedThreadPool(32));
        server.start();
        System.out.println("[web] LinkShot listening on :" + port);
    }

    private static String loadResource(String name, String fallback) {
        try (InputStream in = Main.class.getResourceAsStream(name)) {
            if (in == null) {
                return fallback;
            }
            return new String(readBytes(in), StandardCharsets.UTF_8);
        } catch (IOException e) {
            return fallback;
        }
    }

    private static void index(HttpExchange ex) throws IOException {
        send(ex, 200, "text/html; charset=utf-8", indexHtml);
    }

    private static void preview(HttpExchange ex) throws IOException {
        String target = param(ex.getRequestURI().getRawQuery(), "url");
        if (target == null || target.isEmpty()) {
            send(ex, 400, "application/json; charset=utf-8", "{\"error\":\"missing url\"}");
            return;
        }
        if (target.regionMatches(true, 0, "file:", 0, 5)) {
            send(ex, 403, "application/json; charset=utf-8", "{\"error\":\"file protocol not allowed\"}");
            return;
        }

        HttpURLConnection conn = null;
        try {
            URL url = new URL(target);
            // 单容器部署时 mock IMDS 监听在本机 80；对选手保持元数据地址不变。
            if ("169.254.169.254".equals(url.getHost())) {
                url = new URL("http", "127.0.0.1", url.getPort(), url.getFile());
            }
            conn = (HttpURLConnection) url.openConnection();
            conn.setConnectTimeout(3000);
            conn.setReadTimeout(3000);
            conn.setInstanceFollowRedirects(true);
            conn.setRequestProperty("User-Agent", "LinkShot/1.0");

            int code = conn.getResponseCode();
            InputStream in = code >= 400 ? conn.getErrorStream() : conn.getInputStream();
            byte[] data = in == null ? new byte[0] : readBytes(in);

            if (data.length > MAX_FETCH) {
                send(ex, 413, "application/json; charset=utf-8",
                        "{\"error\":\"response too large\"}");
                return;
            }

            String objectUrl = importToOss(data, publicHost(ex));
            if (objectUrl != null) {
                String json = "{\"object\":\"" + escape(objectUrl) + "\",\"size\":" + data.length + "}";
                send(ex, 200, "application/json; charset=utf-8", json);
            } else {
                // 没有配置 OSS 时退回直接回显，方便本地单独调试
                send(ex, 200, "text/plain; charset=utf-8",
                        new String(data, StandardCharsets.UTF_8));
            }
        } catch (Exception e) {
            String msg = escape(e.getClass().getSimpleName() + ": " + e.getMessage());
            send(ex, 502, "application/json; charset=utf-8", "{\"error\":\"" + msg + "\"}");
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    private static String importToOss(byte[] data, String publicHost) {
        if (ossUrl.isEmpty() || ossToken.isEmpty()) {
            return null;
        }
        String key = UUID.randomUUID().toString().replace("-", "").substring(0, 12);
        HttpURLConnection conn = null;
        try {
            URL url = new URL(ossUrl + "/upload?name=" + key);
            conn = (HttpURLConnection) url.openConnection();
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setConnectTimeout(3000);
            conn.setReadTimeout(3000);
            conn.setRequestProperty("X-Service-Token", ossToken);
            conn.setRequestProperty("Content-Type", "application/octet-stream");
            conn.setFixedLengthStreamingMode(data.length);
            try (OutputStream os = conn.getOutputStream()) {
                os.write(data);
            }
            int code = conn.getResponseCode();
            if (code >= 200 && code < 300) {
                return "http://" + publicHost + "/oss/files/" + key;
            }
            return null;
        } catch (Exception e) {
            return null;
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    private static String publicHost(HttpExchange ex) {
        String host = ex.getRequestHeaders().getFirst("Host");
        return host == null || host.isEmpty() ? "localhost:8080" : host;
    }

    /**
     * 把 /sts/*、/oss/* 原样转发到内网服务，这样对外只需要暴露 8080。
     */
    private static void proxy(HttpExchange ex, String upstreamBase, String prefix) throws IOException {
        if (upstreamBase == null || upstreamBase.isEmpty()) {
            send(ex, 502, "application/json; charset=utf-8", "{\"error\":\"upstream not configured\"}");
            return;
        }

        String path = ex.getRequestURI().getRawPath();
        String rest = path.length() > prefix.length() ? path.substring(prefix.length()) : "/";
        String query = ex.getRequestURI().getRawQuery();
        String target = upstreamBase + rest + (query == null ? "" : "?" + query);

        HttpURLConnection conn = null;
        try {
            conn = (HttpURLConnection) new URL(target).openConnection();
            conn.setRequestMethod(ex.getRequestMethod());
            conn.setConnectTimeout(5000);
            conn.setReadTimeout(5000);
            conn.setInstanceFollowRedirects(false);

            for (Map.Entry<String, List<String>> header : ex.getRequestHeaders().entrySet()) {
                if (isHopByHop(header.getKey())) {
                    continue;
                }
                for (String value : header.getValue()) {
                    conn.addRequestProperty(header.getKey(), value);
                }
            }

            String method = ex.getRequestMethod();
            if (!"GET".equalsIgnoreCase(method) && !"HEAD".equalsIgnoreCase(method)) {
                byte[] body = readBytes(ex.getRequestBody());
                conn.setDoOutput(true);
                conn.setFixedLengthStreamingMode(body.length);
                try (OutputStream os = conn.getOutputStream()) {
                    os.write(body);
                }
            }

            int code = conn.getResponseCode();
            InputStream in = code >= 400 ? conn.getErrorStream() : conn.getInputStream();
            byte[] resp = in == null ? new byte[0] : readBytes(in);

            String contentType = conn.getContentType();
            ex.getResponseHeaders().set("Content-Type",
                    contentType == null ? "application/octet-stream" : contentType);
            ex.sendResponseHeaders(code, resp.length == 0 ? -1 : resp.length);
            if (resp.length > 0) {
                try (OutputStream os = ex.getResponseBody()) {
                    os.write(resp);
                }
            }
        } catch (Exception e) {
            String msg = escape(e.getClass().getSimpleName() + ": " + e.getMessage());
            send(ex, 502, "application/json; charset=utf-8", "{\"error\":\"" + msg + "\"}");
        } finally {
            if (conn != null) {
                conn.disconnect();
            }
        }
    }

    private static boolean isHopByHop(String name) {
        String n = name.toLowerCase();
        return n.equals("host") || n.equals("content-length") || n.equals("connection")
                || n.equals("transfer-encoding") || n.equals("accept-encoding")
                || n.equals("upgrade") || n.equals("keep-alive");
    }

    private static byte[] readBytes(InputStream in) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buf = new byte[4096];
        int n;
        while ((n = in.read(buf)) != -1) {
            out.write(buf, 0, n);
        }
        in.close();
        return out.toByteArray();
    }

    private static String param(String rawQuery, String key) {
        if (rawQuery == null) {
            return null;
        }
        for (String pair : rawQuery.split("&")) {
            int i = pair.indexOf('=');
            String k = i < 0 ? pair : pair.substring(0, i);
            if (!k.equals(key)) {
                continue;
            }
            String v = i < 0 ? "" : pair.substring(i + 1);
            try {
                return URLDecoder.decode(v, "UTF-8");
            } catch (Exception e) {
                return v;
            }
        }
        return null;
    }

    private static String escape(String s) {
        return s == null ? "" : s.replace("\\", "\\\\").replace("\"", "\\\"")
                .replace("\n", "\\n").replace("\r", "\\r");
    }

    private static String env(String key, String fallback) {
        String v = System.getenv(key);
        return v == null || v.isEmpty() ? fallback : v;
    }

    private static void send(HttpExchange ex, int code, String contentType, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type", contentType);
        ex.sendResponseHeaders(code, bytes.length);
        try (OutputStream os = ex.getResponseBody()) {
            os.write(bytes);
        }
    }
}
