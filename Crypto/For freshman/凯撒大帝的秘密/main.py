cipher = "EZDJAM{d31jvt3_a0_jyfwa0}"

for shift in range(26):
    result = ""
    for c in cipher:
        if 'a' <= c <= 'z':
            result += chr((ord(c) - ord('a') - shift) % 26 + ord('a'))
        elif 'A' <= c <= 'Z':
            result += chr((ord(c) - ord('A') - shift) % 26 + ord('A'))
        else:
            result += c

    print(f"Shift {shift:2d}: {result}")