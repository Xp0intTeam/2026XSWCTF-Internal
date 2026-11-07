#!/usr/bin/env bash
# Generate the per-instance CA, server certificate, and operator client
# certificate.  The client PKCS#12 password is derived with the same seed and
# tagged SHA-256 chain as VaultClient.java.
set -euo pipefail

RUNTIME="${1:-/var/lib/vault}"
SANS="${VAULT_SANS:-DNS:vault.local,DNS:localhost,DNS:vault,IP:127.0.0.1}"

# Must match VaultClient.deriveMaterial()/deriveTagged()/derivePassword().
PASSWORD="$(python3 - <<'PY'
import base64
import hashlib

seed = [
    0x1D, 0x7A, 0x42, 0x9F, 0x33, 0xC8, 0x05, 0x6E,
    0xB1, 0x4C, 0x88, 0x27, 0xE3, 0x59, 0x70, 0x0A,
]
salt = bytes([
    0x8C, 0x41, 0xF2, 0x19, 0x6B, 0xD4, 0x03, 0x77,
    0x2E, 0xA9, 0x55, 0xCE, 0x10, 0x93, 0x64, 0x08,
])
material = bytearray()
for value in seed:
    material.append((value ^ 0x5A) & 0xFF)
    material.append((value >> 8) & 0xFF)
material.extend(salt)
base = hashlib.sha256(material).digest()

def derive(domain):
    return hashlib.sha256(base + bytes([domain])).digest()

def tagged(domain, tag):
    return hashlib.sha256(derive(domain) + bytes([tag])).digest()

print(base64.urlsafe_b64encode(tagged(1, 0x50)).decode().rstrip("=")[:24])
PY
)"

mkdir -p "$RUNTIME"
chmod 700 "$RUNTIME"

rm -f \
    "$RUNTIME/ca.key" "$RUNTIME/ca.crt" "$RUNTIME/ca.srl" \
    "$RUNTIME/server.key" "$RUNTIME/server.csr" "$RUNTIME/server.crt" \
    "$RUNTIME/server-chain.crt" "$RUNTIME/server.ext" \
    "$RUNTIME/client.key" "$RUNTIME/client.csr" "$RUNTIME/client.crt" \
    "$RUNTIME/client.p12" "$RUNTIME/client.ext"

# --- CA -------------------------------------------------------------------
openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 3650 \
    -keyout "$RUNTIME/ca.key" -out "$RUNTIME/ca.crt" \
    -subj "/CN=Everything Is Wrong CA/O=Everything Is Wrong" \
    -addext "basicConstraints=critical,CA:TRUE" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" >/dev/null 2>&1

# --- server certificate ---------------------------------------------------
openssl req -newkey rsa:2048 -nodes -sha256 \
    -keyout "$RUNTIME/server.key" -out "$RUNTIME/server.csr" \
    -subj "/CN=vault.local/O=Everything Is Wrong" >/dev/null 2>&1

cat >"$RUNTIME/server.ext" <<EOF
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=$SANS
EOF

openssl x509 -req -in "$RUNTIME/server.csr" -sha256 -days 3650 \
    -CA "$RUNTIME/ca.crt" -CAkey "$RUNTIME/ca.key" -CAcreateserial \
    -extfile "$RUNTIME/server.ext" -out "$RUNTIME/server.crt" >/dev/null 2>&1

# Send the CA along with the leaf so unauthenticated clients can obtain it.
cat "$RUNTIME/server.crt" "$RUNTIME/ca.crt" >"$RUNTIME/server-chain.crt"

# --- operator client certificate (EC P-256) ------------------------------
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 \
    -out "$RUNTIME/client.key" >/dev/null 2>&1
openssl req -new -key "$RUNTIME/client.key" \
    -out "$RUNTIME/client.csr" \
    -subj "/CN=alice/OU=vault-operators/O=Everything Is Wrong" >/dev/null 2>&1

cat >"$RUNTIME/client.ext" <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=clientAuth
EOF

openssl x509 -req -in "$RUNTIME/client.csr" -sha256 -days 3650 \
    -CA "$RUNTIME/ca.crt" -CAkey "$RUNTIME/ca.key" -CAcreateserial \
    -extfile "$RUNTIME/client.ext" -out "$RUNTIME/client.crt" >/dev/null 2>&1

openssl pkcs12 -export \
    -in "$RUNTIME/client.crt" -inkey "$RUNTIME/client.key" \
    -name k9 -out "$RUNTIME/client.p12" \
    -passout "pass:$PASSWORD" >/dev/null

# The CA private key is not needed after issuance.  The client's PEM key and
# certificate also live inside client.p12.
rm -f "$RUNTIME/ca.key" "$RUNTIME/ca.srl" \
    "$RUNTIME/server.csr" "$RUNTIME/server.ext" \
    "$RUNTIME/client.key" "$RUNTIME/client.csr" "$RUNTIME/client.crt" \
    "$RUNTIME/client.ext"

chmod 600 "$RUNTIME/server.key" "$RUNTIME/client.p12"
chmod 644 "$RUNTIME/ca.crt" "$RUNTIME/server.crt" "$RUNTIME/server-chain.crt"

echo "[certs] CA, server certificate, and client.p12 written to $RUNTIME"
