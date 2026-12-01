.RECIPEPREFIX := >
CC = gcc
CFLAGS = -O2 -Wall -Wextra

matchmaker: main.o players.o planner.o
>$(CC) $(CFLAGS) -o $@ $^

main.o: main.c mm.h
>$(CC) $(CFLAGS) -c -o $@ $<

players.o: players.c mm.h
>$(CC) $(CFLAGS) -c -o $@ $<

planner.o: planner.c mm.h
>$(CC) $(CFLAGS) -c -o $@ $<

clean:
>rm -f *.o matchmaker
