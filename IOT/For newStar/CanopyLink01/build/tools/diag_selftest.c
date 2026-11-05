/* Factory diagnostic self-test. The source is private; only the stripped ELF
 * and the EEPROM calibration blob are shipped in the OTA package. */
#include <openssl/hmac.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static const uint8_t mask[16] = {
    0x39, 0x72, 0x05, 0x61, 0x4b, 0x7e, 0x12, 0x3d,
    0x6a, 0x27, 0x55, 0x09, 0x71, 0x0c, 0x43, 0x5f
};
static const char serial[] = "CL01-0123ABCD";
static const uint32_t nonce = 0x1b2c3d4e;

int main(int argc, char **argv) {
    uint8_t blob[16], key[16], message[18], digest[32];
    unsigned int digest_len = 0;
    FILE *f;
    if (argc != 2 || (f = fopen(argv[1], "rb")) == NULL) {
        fprintf(stderr, "usage: %s <calibration.dat>\n", argv[0]);
        return 2;
    }
    if (fread(blob, 1, sizeof blob, f) != sizeof blob || fgetc(f) != EOF) {
        fclose(f);
        fprintf(stderr, "invalid calibration image\n");
        return 2;
    }
    fclose(f);
    for (size_t i = 0; i < sizeof key; i++) key[i] = blob[i] ^ mask[i];

    /* The colon is part of the message. Nonce words travel high byte first. */
    memcpy(message, serial, sizeof serial - 1);
    message[sizeof serial - 1] = ':';
    for (int i = 0; i < 4; i++)
        message[sizeof serial + i] = (uint8_t)(nonce >> (24 - 8 * i));
    if (!HMAC(EVP_sha256(), key, sizeof key, message, sizeof message,
              digest, &digest_len) || digest_len != sizeof digest)
        return 3;
    printf("%s %08X ", serial, nonce);
    for (int i = 0; i < 8; i++) printf("%02x", digest[i]);
    putchar('\n');
    return 0;
}
