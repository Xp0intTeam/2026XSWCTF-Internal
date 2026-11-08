package main

import (
	"bufio"
	"fmt"
	"os"
	"strings"
)

func validBody(s string) ([]byte, bool) {
	prefix := reveal(sealedPrefix)
	suffix := reveal(sealedSuffix)
	if !strings.HasPrefix(s, prefix) || !strings.HasSuffix(s, suffix) {
		return nil, false
	}
	body := []byte(s[len(prefix) : len(s)-len(suffix)])
	if len(body) != bodySize {
		return nil, false
	}
	for _, b := range body {
		if b < 0x21 || b > 0x7e {
			return nil, false
		}
	}
	return body, true
}

func checkFlag(s string) bool {
	body, ok := validBody(s)
	if !ok {
		return false
	}
	key := loadMasterKey()
	c := newCipher(key)
	wipe32(key[:])
	got := c.encryptMode(body)
	var diff byte
	for i := range got {
		diff |= got[i] ^ targetBlock[i]
	}
	wipe32(c.rk[:])
	return diff == 0
}

func main() {
	fmt.Print(reveal(sealedPrompt))
	line, _ := bufio.NewReader(os.Stdin).ReadString('\n')
	line = strings.TrimRight(line, "\r\n")
	if checkFlag(line) {
		fmt.Println(reveal(sealedOK))
	} else {
		fmt.Println(reveal(sealedBad))
	}
}
