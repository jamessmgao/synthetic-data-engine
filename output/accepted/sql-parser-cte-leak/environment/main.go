package main

import (
"fmt"
"os"
)

func main() {
if len(os.Args) != 2 {
fmt.Println("usage: sqlplanner FILE")
os.Exit(2)
}
data, err := os.ReadFile(os.Args[1])
if err != nil {
fmt.Println("read error")
os.Exit(2)
}
parser := NewParser(string(data))
results := parser.ParseProgram()
db := NewDatabase()
failed := false
for i, result := range results {
if result.Err != "" {
fmt.Printf("statement %d: parse error: %s\n", i+1, result.Err)
failed = true
continue
}
output := db.Execute(result.Stmt)
fmt.Printf("statement %d: %s\n", i+1, output)
}
if failed {
os.Exit(1)
}
}
