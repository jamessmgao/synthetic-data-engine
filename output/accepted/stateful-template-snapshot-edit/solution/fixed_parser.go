package main

import (
	"fmt"
	"strconv"
)

type partKind int

const (
	partText partKind = iota
	partField
)

type part struct {
	kind  partKind
	text  string
	start int
	end   int
	expr  *expr
}

type exprKind int

const (
	exprNumber exprKind = iota
	exprIdent
	exprBinary
)

type expr struct {
	kind  exprKind
	text  string
	value int
	op    byte
	left  *expr
	right *expr
	start int
	end   int
}

type template struct {
	parts []*part
}

func (t *template) rebuild() *template {
	result := &template{parts: make([]*part, len(t.parts))}
	for i, current := range t.parts {
		result.parts[i] = current.rebuild()
	}
	return result
}

func (p *part) rebuild() *part {
	result := *p
	if p.expr != nil {
		result.expr = p.expr.rebuild()
	}
	return &result
}

func (n *expr) rebuild() *expr {
	result := *n
	if n.left != nil {
		result.left = n.left.rebuild()
	}
	if n.right != nil {
		result.right = n.right.rebuild()
	}
	return &result
}

type tokenParser struct {
	tokens []token
	pos    int
}

func Parse(source string) (*template, error) {
	tokens, err := Lex(source)
	if err != nil {
		return nil, err
	}
	return ParseTokens(tokens)
}

func ParseTokens(tokens []token) (*template, error) {
	p := &tokenParser{tokens: tokens}
	result := &template{parts: make([]*part, 0, 8)}

	for p.pos < len(p.tokens) {
		current := p.tokens[p.pos]
		switch current.kind {
		case tokenText:
			result.parts = append(result.parts, &part{
				kind:  partText,
				text:  current.text,
				start: current.start,
				end:   current.end,
			})
			p.pos++
		case tokenFieldOpen:
			open := current
			p.pos++
			start := p.pos
			for p.pos < len(p.tokens) && p.tokens[p.pos].kind != tokenFieldClose {
				p.pos++
			}
			if p.pos >= len(p.tokens) {
				return nil, fmt.Errorf("missing field close at %d", open.start)
			}
			close := p.tokens[p.pos]
			body := p.tokens[start:p.pos]
			p.pos++
			if len(body) == 0 {
				return nil, fmt.Errorf("empty field at %d", open.start)
			}
			inner := &tokenParser{tokens: body}
			tree, err := inner.parseExpression(0)
			if err != nil {
				return nil, err
			}
			if inner.pos != len(body) {
				return nil, fmt.Errorf("unexpected token at %d", body[inner.pos].start)
			}
			result.parts = append(result.parts, &part{
				kind:  partField,
				start: open.start,
				end:   close.end,
				expr:  tree,
			})
		default:
			return nil, fmt.Errorf("unexpected token at %d", current.start)
		}
	}
	return result, nil
}

func (p *tokenParser) peek() (token, bool) {
	if p.pos < len(p.tokens) {
		return p.tokens[p.pos], true
	}
	return token{}, false
}

func (p *tokenParser) parseExpression(minPrecedence int) (*expr, error) {
	left, err := p.parsePrimary()
	if err != nil {
		return nil, err
	}
	for {
		current, ok := p.peek()
		if !ok {
			return left, nil
		}
		precedence, valid := operatorInfo(current.kind)
		if !valid || precedence < minPrecedence {
			return left, nil
		}
		op := current.text[0]
		p.pos++
		right, err := p.parseExpression(precedence + 1)
		if err != nil {
			return nil, err
		}
		left = &expr{
			kind:  exprBinary,
			op:    op,
			left:  left,
			right: right,
			start: left.start,
			end:   right.end,
		}
	}
}

func operatorInfo(kind tokenKind) (int, bool) {
	switch kind {
	case tokenPlus, tokenMinus:
		return 1, true
	case tokenStar, tokenSlash:
		return 2, true
	default:
		return 0, false
	}
}

func (p *tokenParser) parsePrimary() (*expr, error) {
	current, ok := p.peek()
	if !ok {
		return nil, fmt.Errorf("missing expression")
	}
	switch current.kind {
	case tokenNumber:
		p.pos++
		value, err := strconv.Atoi(current.text)
		if err != nil {
			return nil, fmt.Errorf("invalid number at %d", current.start)
		}
		return &expr{kind: exprNumber, text: current.text, value: value, start: current.start, end: current.end}, nil
	case tokenIdent:
		p.pos++
		return &expr{kind: exprIdent, text: current.text, start: current.start, end: current.end}, nil
	case tokenMinus:
		p.pos++
		next, err := p.parsePrimary()
		if err != nil {
			return nil, err
		}
		return &expr{kind: exprBinary, op: '-', left: &expr{kind: exprNumber, value: 0, start: current.start, end: current.start}, right: next, start: current.start, end: next.end}, nil
	case tokenLeftParen:
		p.pos++
		inner, err := p.parseExpression(0)
		if err != nil {
			return nil, err
		}
		closing, ok := p.peek()
		if !ok || closing.kind != tokenRightParen {
			return nil, fmt.Errorf("missing closing parenthesis at %d", current.start)
		}
		p.pos++
		inner.start = current.start
		inner.end = closing.end
		return inner, nil
	default:
		return nil, fmt.Errorf("unexpected token at %d", current.start)
	}
}
