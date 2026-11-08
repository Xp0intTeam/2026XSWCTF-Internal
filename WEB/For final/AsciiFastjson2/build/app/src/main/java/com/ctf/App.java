package com.ctf;

import com.alibaba.fastjson2.JSON;
import com.alibaba.fastjson2.JSONArray;
import com.alibaba.fastjson2.JSONObject;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.Charset;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Map;

@SpringBootApplication
@RestController
public class App {

    static final Path REPORT_DIR = Paths.get(System.getenv().getOrDefault("REPORT_DIR", "/tmp/reports"))
            .toAbsolutePath().normalize();
    static final Charset REPORT_CHARSET = Charset.forName("GBK");
    static final int MAX_CONTENT = 2 * 1024 * 1024;
    static final String NAME_PATTERN = "[A-Za-z0-9_一-鿿-]{1,40}";

    static volatile boolean LOCKED = false;

    public static void main(String[] args) throws Exception {
        Files.createDirectories(REPORT_DIR);
        SpringApplication.run(App.class, args);
    }

    public static class ReportRequest {
        public String id;
        public String content;
    }

    @PostMapping("/api/report")
    public String report(@RequestBody ReportRequest request) {
        if (LOCKED) {
            return "locked";
        }
        if (request == null || request.id == null || !request.id.matches(NAME_PATTERN)) {
            return "bad id";
        }
        String content = request.content == null ? "" : request.content;
        if (content.length() > MAX_CONTENT) {
            return "content too large";
        }
        for (int i = 0; i < content.length(); i++) {
            if (content.charAt(i) > 127) {
                return "only ascii accepted";
            }
        }
        String text = "# report " + request.id + "\n" + content + "\n# end\n";
        try {
            byte[] data = text.getBytes(REPORT_CHARSET);
            Files.write(REPORT_DIR.resolve(request.id), data);
            return "saved " + REPORT_DIR + "/" + request.id + " " + data.length;
        } catch (Exception e) {
            return "err";
        }
    }

    @GetMapping("/health")
    public String health() {
        return "ok";
    }

    @PostMapping("/api/unlock")
    public String unlock() {
        LOCKED = false;
        return "ok";
    }

    @PostMapping("/api/load")
    public String load(@RequestBody String body) {
        if (body.length() > MAX_CONTENT) {
            return "blocked";
        }
        JSONObject root;
        try {
            root = JSON.parseObject(body);
        } catch (Throwable t) {
            return "blocked";
        }
        if (root == null || !validateTypes(root)) {
            return "blocked";
        }
        LOCKED = true;
        String safeBody = root.toJSONString();

        Thread thread = Thread.currentThread();
        ClassLoader previous = thread.getContextClassLoader();
        thread.setContextClassLoader(previous.getParent());
        try {
            JSON.parseObject(safeBody, Object.class);
            return "ok";
        } catch (Throwable t) {
            return "error";
        } finally {
            thread.setContextClassLoader(previous);
        }
    }

    private static boolean validateTypes(Object node) {
        if (node instanceof JSONObject) {
            for (Map.Entry<String, Object> entry : ((JSONObject) node).entrySet()) {
                if ("@type".equals(entry.getKey())) {
                    Object value = entry.getValue();
                    if (!(value instanceof String) || !validType((String) value)) {
                        return false;
                    }
                }
                if (!validateTypes(entry.getValue())) {
                    return false;
                }
            }
        } else if (node instanceof JSONArray) {
            for (Object value : (JSONArray) node) {
                if (!validateTypes(value)) {
                    return false;
                }
            }
        }
        return true;
    }

    private static boolean validType(String type) {
        if (!type.startsWith("jar:file:")) {
            return false;
        }
        return !type.contains("http:") && !type.contains("https:");
    }
}
