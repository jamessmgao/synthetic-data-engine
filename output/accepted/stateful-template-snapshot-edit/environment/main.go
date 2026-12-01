package main

import (
"bufio"
"fmt"
"os"
)

func main() {
e := newEngine()
scanner := bufio.NewScanner(os.Stdin)
scanner.Buffer(make([]byte, 1024*1024), 1024*1024)
out := bufio.NewWriter(os.Stdout)
defer out.Flush()

for scanner.Scan() {
line := scanner.Text()
result, err := e.handle(line)
if err != nil {
fmt.Fprintf(out, "error: %s\n", err)
out.Flush()
os.Exit(1)
}
if result != "" {
fmt.Fprintln(out, result)
}
}
if err := scanner.Err(); err != nil {
fmt.Fprintf(os.Stderr, "error: %s\n", err)
os.Exit(1)
}
}
