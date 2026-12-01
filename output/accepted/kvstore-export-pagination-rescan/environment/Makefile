.RECIPEPREFIX := >
CC = gcc
CFLAGS = -O2 -std=c11 -Wall -Wextra -D_POSIX_C_SOURCE=200809L

kvstore: kvstore.o store.o export.o checkpoint.o
>$(CC) $(CFLAGS) -o kvstore kvstore.o store.o export.o checkpoint.o

%.o: %.c store.h export.h checkpoint.h
>$(CC) $(CFLAGS) -c $<

clean:
>rm -f kvstore *.o
