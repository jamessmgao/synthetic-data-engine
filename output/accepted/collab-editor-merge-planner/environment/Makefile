CC = gcc
CFLAGS = -std=c11 -O2 -Wall -Wextra
SRCS = $(wildcard *.c)

syncplan: $(SRCS) sync.h
	$(CC) $(CFLAGS) -o syncplan $(SRCS)
