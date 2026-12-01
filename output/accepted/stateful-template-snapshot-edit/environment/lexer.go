package main

import "fmt"

type tokenKind int

const (
tokenText tokenKind = iota
tokenFieldOpen
tokenFieldClose
tokenIdent
tokenNumber
tokenPlus
tokenMinus
tokenStar
tokenSlash
tokenLeftParen
tokenRightParen
)

type token struct {
kind tokenKind
text string
start int
end   int
}

type lexMode int

const (
lexText lexMode = iota
lexExpression
)

func isIdentStart(c byte) bool {
return c == '_' || (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z')
}

func isIdentPart(c byte) bool {
return isIdentStart(c) || (c >= '0' && c <= '9')
}

func isNumberStart(c byte) bool {
return c >= '0' && c <= '9'
}

func Lex(source string) ([]token, error) {
tokens := make([]token, 0, 16)
mode := lexText
textStart := 0
i := 0

flushText := func(end int) {
if end > textStart {
tokens = append(tokens, token{
kind: tokenText,
text: source[textStart:end],
start: textStart,
end: end,
})
}
}

for i < len(source) {
c := source[i]
if mode == lexText {
if c == '$' && i+1 < len(source) && source[i+1] == '{' {
flushText(i)
tokens = append(tokens, token{
kind: tokenFieldOpen,
text: source[i : i+2],
start: i,
end: i + 2,
})
i += 2
mode = lexExpression
continue
}
i++
continue
}

switch {
case c == ' ' || c == '\t' || c == '\r' || c == '\n':
i++
case c == '}':
tokens = append(tokens, token{
kind: tokenFieldClose,
text: "}",
start: i,
end: i + 1,
})
i++
mode = lexText
textStart = i
case c == '+':
tokens = append(tokens, token{tokenPlus, "+", i, i + 1})
i++
case c == '-':
tokens = append(tokens, token{tokenMinus, "-", i, i + 1})
i++
case c == '*':
tokens = append(tokens, token{tokenStar, "*", i, i + 1})
i++
case c == '/':
tokens = append(tokens, token{tokenSlash, "/", i, i + 1})
i++
case c == '(':
tokens = append(tokens, token{tokenLeftParen, "(", i, i + 1})
i++
case c == ')':
tokens = append(tokens, token{tokenRightParen, ")", i, i + 1})
i++
case isIdentStart(c):
start := i
for i < len(source) && isIdentPart(source[i]) {
i++
}
tokens = append(tokens, token{tokenIdent, source[start:i], start, i})
case isNumberStart(c):
start := i
for i < len(source) && isNumberStart(source[i]) {
i++
}
tokens = append(tokens, token{tokenNumber, source[start:i], start, i})
default:
return nil, fmt.Errorf("unexpected character %q at %d", c, i)
}
}

if mode == lexExpression {
return nil, fmt.Errorf("unfinished field at %d", len(source))
}
flushText(len(source))
return tokens, nil
}

func LexExpression(source string) ([]token, error) {
wrapped := "${" + source + "}"
tokens, err := Lex(wrapped)
if err != nil {
return nil, err
}
if len(tokens) < 3 || tokens[0].kind != tokenFieldOpen || tokens[len(tokens)-1].kind != tokenFieldClose {
return nil, fmt.Errorf("invalid expression")
}
return tokens[1 : len(tokens)-1], nil
}
