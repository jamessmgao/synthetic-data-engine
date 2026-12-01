.RECIPEPREFIX := >
CC := gcc
CFLAGS := -O2 -std=c11 -Wall -Wextra
OBJS := $(patsubst %.c,%.o,$(wildcard *.c))

reconcile: $(OBJS)
>$(CC) $(CFLAGS) -o $@ $(OBJS)

%.o: %.c reconcile.h
>$(CC) $(CFLAGS) -c $< -o $@

clean:
>rm -f reconcile *.o

.PHONY: clean
