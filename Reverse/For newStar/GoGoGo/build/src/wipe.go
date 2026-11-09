package main

// Best-effort zeroization helpers. Go does not guarantee that the compiler
// keeps these stores, but //go:noinline makes it less likely to elide them.

//go:noinline
func wipe32(p []uint32) {
	for i := range p {
		p[i] = 0
	}
}

//go:noinline
func wipe64(p []uint64) {
	for i := range p {
		p[i] = 0
	}
}

//go:noinline
func wipeBytes(p []byte) {
	for i := range p {
		p[i] = 0
	}
}
