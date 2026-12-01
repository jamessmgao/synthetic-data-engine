package main

import (
	"fmt"
	"strconv"
	"strings"
)

type engine struct {
	vars      map[string]int
	templates map[string]*template
	sources   map[string]string
	parsed    map[string]*template
}

func newEngine() *engine {
	return &engine{
		vars:      make(map[string]int),
		templates: make(map[string]*template),
		sources:   make(map[string]string),
		parsed:    make(map[string]*template),
	}
}

func (e *engine) handle(line string) (string, error) {
	line = strings.TrimSpace(line)
	if line == "" || strings.HasPrefix(line, "#") {
		return "", nil
	}
	cmd, rest, found := strings.Cut(line, " ")
	if !found {
		rest = ""
	}
	switch cmd {
	case "set":
		return e.handleSet(rest)
	case "tmpl":
		return e.handleDefine(rest, false)
	case "edit":
		return e.handleDefine(rest, true)
	case "snap":
		return e.handleCapture(rest)
	case "render":
		return e.render(strings.TrimSpace(rest))
	default:
		return "", fmt.Errorf("unknown command %q", cmd)
	}
}

func (e *engine) handleSet(rest string) (string, error) {
	name, exprText, found := strings.Cut(rest, "=")
	if !found {
		return "", fmt.Errorf("malformed set command")
	}
	tree, err := parseExpressionString(strings.TrimSpace(exprText))
	if err != nil {
		return "", err
	}
	value, err := evalExpr(tree, e.vars)
	if err != nil {
		return "", err
	}
	e.vars[strings.TrimSpace(name)] = value
	return "", nil
}

func (e *engine) handleDefine(rest string, incremental bool) (string, error) {
	name, source, found := strings.Cut(rest, "=")
	if !found {
		return "", fmt.Errorf("malformed template command")
	}
	name = strings.TrimSpace(name)
	source = strings.TrimSpace(source)
	if incremental {
		return "", e.editTemplate(name, source)
	}
	return "", e.defineTemplate(name, source)
}

func (e *engine) handleCapture(rest string) (string, error) {
	dst, src, found := strings.Cut(rest, "=")
	if !found {
		return "", fmt.Errorf("malformed snapshot command")
	}
	return "", e.capture(strings.TrimSpace(dst), strings.TrimSpace(src))
}

func (e *engine) defineTemplate(name, source string) error {
	if t, ok := e.parsed[source]; ok {
		e.templates[name] = t
		e.sources[name] = source
		return nil
	}
	t, err := Parse(source)
	if err != nil {
		return err
	}
	e.parsed[source] = t
	e.templates[name] = t
	e.sources[name] = source
	return nil
}

func (e *engine) editTemplate(name, source string) error {
	old := e.templates[name]
	parts, err := partsForEdit(old, source)
	if err != nil {
		return err
	}
	if old == nil {
		e.templates[name] = &template{parts: parts}
		e.sources[name] = source
		return nil
	}
	for i := range parts {
		if i < len(old.parts) {
			*old.parts[i] = *parts[i]
		} else {
			old.parts = append(old.parts, parts[i])
		}
	}
	old.parts = old.parts[:len(parts)]
	e.sources[name] = source
	return nil
}

func (e *engine) capture(dst, src string) error {
	t, ok := e.templates[src]
	if !ok {
		return fmt.Errorf("unknown template %q", src)
	}
	parts := make([]*part, len(t.parts))
	copy(parts, t.parts)
	e.templates[dst] = &template{parts: parts}
	e.sources[dst] = e.sources[src]
	return nil
}

func partsForEdit(old *template, source string) ([]*part, error) {
	fresh, err := Parse(source)
	if err != nil {
		return nil, err
	}
	if old == nil {
		return fresh.parts, nil
	}
	reused := 0
	for i := 0; i < len(old.parts) && i < len(fresh.parts); i++ {
		op := old.parts[i]
		np := fresh.parts[i]
		if op.kind == np.kind && ((op.kind == partText && op.text == np.text && op.start == np.start && op.end == np.end) || (op.kind == partField && sameExpression(op.expr, np.expr))) {
			reused++
		} else {
			break
		}
	}
	parts := make([]*part, 0, len(fresh.parts))
	parts = append(parts, old.parts[:reused]...)
	parts = append(parts, fresh.parts[reused:]...)
	return parts, nil
}

func (e *engine) render(name string) (string, error) {
	t, ok := e.templates[name]
	if !ok {
		return "", fmt.Errorf("unknown template %q", name)
	}
	var b strings.Builder
	for _, p := range t.parts {
		if p.kind == partText {
			b.WriteString(p.text)
			continue
		}
		value, err := evalExpr(p.expr, e.vars)
		if err != nil {
			return "", err
		}
		b.WriteString(strconv.Itoa(value))
	}
	return b.String(), nil
}

func parseExpressionString(source string) (*expr, error) {
	tokens, err := LexExpression(source)
	if err != nil {
		return nil, err
	}
	p := &tokenParser{tokens: tokens}
	tree, err := p.parseExpression(0)
	if err != nil {
		return nil, err
	}
	if p.pos != len(tokens) {
		return nil, fmt.Errorf("unexpected token at %d", tokens[p.pos].start)
	}
	return tree, nil
}

func evalExpr(node *expr, vars map[string]int) (int, error) {
	switch node.kind {
	case exprNumber:
		return node.value, nil
	case exprIdent:
		value, ok := vars[node.text]
		if !ok {
			return 0, fmt.Errorf("undefined variable %q", node.text)
		}
		return value, nil
	case exprBinary:
		left, err := evalExpr(node.left, vars)
		if err != nil {
			return 0, err
		}
		right, err := evalExpr(node.right, vars)
		if err != nil {
			return 0, err
		}
		switch node.op {
		case '+':
			return left + right, nil
		case '-':
			return left - right, nil
		case '*':
			return left * right, nil
		case '/':
			if right == 0 {
				return 0, fmt.Errorf("division by zero")
			}
			return left / right, nil
		}
	}
	return 0, fmt.Errorf("invalid expression")
}

func sameExpression(left, right *expr) bool {
	if left == nil || right == nil {
		return left == right
	}
	return left.kind == right.kind && left.text == right.text && left.value == right.value && left.op == right.op && sameExpression(left.left, right.left) && sameExpression(left.right, right.right)
}
