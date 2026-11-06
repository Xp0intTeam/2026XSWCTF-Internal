CC     = gcc
CFLAGS = -O2 -no-pie
TARGET = hashlock

all: $(TARGET)

$(TARGET): hashlock.c table.h
	$(CC) $(CFLAGS) -o $(TARGET) hashlock.c
	strip $(TARGET)
	mkdir -p ../player
	cp $(TARGET) ../player/$(TARGET)

clean:
	rm -f $(TARGET) ../player/$(TARGET)

.PHONY: all clean
