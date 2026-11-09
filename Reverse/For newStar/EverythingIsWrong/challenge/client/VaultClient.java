import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.PrintStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.CodeSource;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.util.Arrays;
import java.util.Base64;

public final class VaultClient {

    private static byte[] maskedSelfJar;
    private static byte[] clientKeystoreMasked;
    private static String session;

    private static final int[] KEY_SEED = {
        0x1D, 0x7A, 0x42, 0x9F, 0x33, 0xC8, 0x05, 0x6E,
        0xB1, 0x4C, 0x88, 0x27, 0xE3, 0x59, 0x70, 0x0A
    };
    private static final byte[] KEY_SALT = {
        (byte) 0x8C, 0x41, (byte) 0xF2, 0x19, 0x6B, (byte) 0xD4, 0x03, 0x77,
        0x2E, (byte) 0xA9, 0x55, (byte) 0xCE, 0x10, (byte) 0x93, 0x64, 0x08
    };

    private VaultClient() {
    }

    public static void main(String[] args) throws Exception {
        String host = "127.0.0.1";
        int port = 4433;
        String keystorePath = "/var/lib/vault/client.p12";
        String caPath = "/var/lib/vault/ca.crt";

        for (int i = 0; i < args.length; i++) {
            if (args[i].equals("--host")) {
                host = args[++i];
            } else if (args[i].equals("--port")) {
                port = Integer.parseInt(args[++i]);
            } else if (args[i].equals("--keystore")) {
                keystorePath = args[++i];
            } else if (args[i].equals("--ca")) {
                caPath = args[++i];
            } else {
                throw new IllegalArgumentException();
            }
        }

        maskSelfJar();
        SSLContext context = buildSslContext(keystorePath, caPath);
        try (SSLSocket socket = (SSLSocket) context.getSocketFactory().createSocket()) {
            socket.connect(new InetSocketAddress(host, port), 15_000);
            SSLParameters parameters = socket.getSSLParameters();
            parameters.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(parameters);
            socket.startHandshake();

            BufferedReader networkIn = new BufferedReader(
                    new InputStreamReader(socket.getInputStream(), StandardCharsets.UTF_8));
            OutputStream networkOut = socket.getOutputStream();

            if (!readFrame(networkIn, System.out)) {
                return;
            }
            System.out.flush();

            BufferedReader console = new BufferedReader(
                    new InputStreamReader(System.in, StandardCharsets.UTF_8));
            while (true) {
                System.out.print("vault> ");
                System.out.flush();
                String line = console.readLine();
                if (line == null) {
                    break;
                }
                line = line.trim();
                if (line.isEmpty()) {
                    continue;
                }
                if (line.equalsIgnoreCase("quit") || line.equalsIgnoreCase("exit")) {
                    sendLine(networkOut, "QUIT");
                    break;
                }
                if (line.equalsIgnoreCase("FLAG")) {
                    sendLine(networkOut, "FLAG " + proof());
                } else {
                    sendLine(networkOut, line);
                }
                if (!readFrame(networkIn, System.out)) {
                    break;
                }
                if (line.equalsIgnoreCase("FLAG")) {
                    scrubAfterProof();
                }
            }
        }
    }

    private static SSLContext buildSslContext(String keystorePath, String caPath) throws Exception {
        byte[] mask = deriveTagged((byte) 3, (byte) 0x4B);
        byte[] raw = Files.readAllBytes(Paths.get(keystorePath));
        byte[] masked = xorWithMask(raw, mask);
        Arrays.fill(raw, (byte) 0);
        clientKeystoreMasked = masked;

        byte[] plain = xorWithMask(masked, mask);
        Arrays.fill(mask, (byte) 0);

        char[] password = derivePassword();
        KeyStore keystore = KeyStore.getInstance("PKCS12");
        try (InputStream in = new ByteArrayInputStream(plain)) {
            keystore.load(in, password);
        } finally {
            Arrays.fill(plain, (byte) 0);
        }
        KeyManagerFactory keyManagers = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        keyManagers.init(keystore, password);
        Arrays.fill(password, '\0');

        X509Certificate ca;
        try (InputStream in = Files.newInputStream(Paths.get(caPath))) {
            ca = (X509Certificate) CertificateFactory.getInstance("X.509").generateCertificate(in);
        }
        KeyStore trustStore = KeyStore.getInstance(KeyStore.getDefaultType());
        trustStore.load(null, null);
        trustStore.setCertificateEntry("ca", ca);
        TrustManagerFactory trustManagers = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keyManagers.getKeyManagers(), trustManagers.getTrustManagers(), null);
        return context;
    }

    private static void maskSelfJar() throws Exception {
        byte[] raw = readSelfJar();
        if (raw == null) {
            maskedSelfJar = null;
            return;
        }
        byte[] mask = deriveTagged((byte) 2, (byte) 0x4A);
        byte[] masked = xorWithMask(raw, mask);
        Arrays.fill(raw, (byte) 0);
        Arrays.fill(mask, (byte) 0);
        maskedSelfJar = masked;
    }

    private static byte[] deriveMaterial(byte domain) throws Exception {
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        for (int value : KEY_SEED) {
            sha.update((byte) (value ^ 0x5A));
            sha.update((byte) ((value >>> 8) & 0xFF));
        }
        sha.update(KEY_SALT);
        byte[] base = sha.digest();
        sha.reset();
        sha.update(base);
        sha.update(domain);
        byte[] material = sha.digest();
        Arrays.fill(base, (byte) 0);
        return material;
    }

    private static byte[] deriveTagged(byte domain, byte tag) throws Exception {
        byte[] base = deriveMaterial(domain);
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        sha.update(base);
        sha.update(tag);
        byte[] material = sha.digest();
        Arrays.fill(base, (byte) 0);
        return material;
    }

    private static char[] derivePassword() throws Exception {
        byte[] material = deriveTagged((byte) 1, (byte) 0x50);
        String encoded = Base64.getUrlEncoder().withoutPadding().encodeToString(material);
        Arrays.fill(material, (byte) 0);
        return encoded.substring(0, 24).toCharArray();
    }

    private static byte[] xorWithMask(byte[] data, byte[] mask) {
        byte[] out = new byte[data.length];
        for (int i = 0; i < data.length; i++) {
            out[i] = (byte) (data[i] ^ mask[i % mask.length]);
        }
        return out;
    }

    private static String proof() throws Exception {
        byte[] key = deriveTagged((byte) 4, (byte) 0x46);
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));
        Arrays.fill(key, (byte) 0);
        byte[] digest = mac.doFinal((session == null ? "" : session)
                .getBytes(StandardCharsets.UTF_8));
        StringBuilder hex = new StringBuilder(digest.length * 2);
        for (byte value : digest) {
            hex.append(String.format("%02x", value & 0xFF));
        }
        return hex.toString();
    }

    private static volatile int scrubSink;

    // The JCE Mac/SecretKeySpec keep private copies of the derived HMAC key.
    // GC reclaims those objects but does not zero the bytes, so fill fresh
    // arrays over the freed heap region (and keep them live while doing so).
    private static void scrubAfterProof() {
        for (int round = 0; round < 4; round++) {
            byte[][] chunks = new byte[64][];
            for (int i = 0; i < chunks.length; i++) {
                chunks[i] = new byte[64 * 1024];
                Arrays.fill(chunks[i], (byte) 0x5A);
            }
            byte[][] small = new byte[8192][];
            for (int i = 0; i < small.length; i++) {
                small[i] = new byte[32];
                Arrays.fill(small[i], (byte) 0x5A);
            }
            scrubSink += chunks[0][0] + small[0][0];
            System.gc();
            chunks = null;
            small = null;
            System.gc();
        }
    }

    private static boolean readFrame(BufferedReader in, PrintStream out) throws IOException {
        String line;
        while ((line = in.readLine()) != null) {
            if (line.equals("<<END>>")) {
                return true;
            }
            String trimmed = line.trim();
            if (trimmed.startsWith("session")) {
                int separator = trimmed.indexOf(':');
                if (separator < 0) {
                    separator = trimmed.indexOf('=');
                }
                if (separator >= 0) {
                    session = trimmed.substring(separator + 1).trim();
                }
            }
            out.println(line);
        }
        return false;
    }

    private static void sendLine(OutputStream out, String line) throws IOException {
        out.write((line + "\n").getBytes(StandardCharsets.UTF_8));
        out.flush();
    }

    private static byte[] readSelfJar() {
        try {
            CodeSource source = VaultClient.class.getProtectionDomain().getCodeSource();
            if (source == null) {
                return null;
            }
            URI uri = source.getLocation().toURI();
            if (!"file".equals(uri.getScheme())) {
                return null;
            }
            Path jar = Paths.get(uri);
            return Files.isRegularFile(jar) ? Files.readAllBytes(jar) : null;
        } catch (Exception e) {
            return null;
        }
    }
}
