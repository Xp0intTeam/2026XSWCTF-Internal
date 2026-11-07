COUNT ?= 1
OUT ?= ../dist

.PHONY: setup build generate solve verify clean

setup:
	./setup.sh

build:
	./build.sh

generate:
	python3 tools/generate.py --count $(COUNT) --out $(OUT)

solve:
	python3 tools/solve.py ../player/attachment.zip

verify:
	python3 tools/solve.py ../player/attachment.zip

clean:
	rm -rf work target
	rm -f ../player/attachment.zip
	rm -f private/challenge.jar private/meta.json private/flag.txt
