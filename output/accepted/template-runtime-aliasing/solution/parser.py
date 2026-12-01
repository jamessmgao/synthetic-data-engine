import copy

class Symbol(str):
    pass


def tokenize(src):
    tokens = []
    i = 0
    n = len(src)
    while i < n:
        c = src[i]
        if c in " \t\r\n":
            i += 1
            continue
        if c == ";":
            while i < n and src[i] != "\n":
                i += 1
            continue
        if c == "(" or c == ")":
            tokens.append(c)
            i += 1
            continue
        if c == '"':
            j = i + 1
            chars = []
            while j < n and src[j] != '"':
                if src[j] == "\\" and j + 1 < n:
                    chars.append(src[j + 1])
                    j += 2
                else:
                    chars.append(src[j])
                    j += 1
            if j >= n:
                raise SyntaxError("unterminated string")
            tokens.append("".join(chars))
            i = j + 1
            continue
        j = i
        while j < n and src[j] not in " \t\r\n()\";":
            j += 1
        tokens.append(Symbol(src[i:j]))
        i = j
    return tokens


def parse_forms(tokens, pos=0):
    if pos >= len(tokens):
        raise SyntaxError("unexpected end of input")
    tok = tokens[pos]
    if tok == "(":
        forms = []
        pos += 1
        while pos < len(tokens) and tokens[pos] != ")":
            form, pos = parse_forms(tokens, pos)
            forms.append(form)
        if pos >= len(tokens):
            raise SyntaxError("missing closing paren")
        return forms, pos + 1
    if tok == ")":
        raise SyntaxError("unexpected closing paren")
    return atom(tok), pos + 1


def atom(tok):
    if isinstance(tok, Symbol):
        text = str(tok)
        if text and (text[0] == "-" and text[1:].isdigit() or text.isdigit()):
            return int(text)
        return tok
    return tok


def expr_from_form(form):
    if isinstance(form, Symbol):
        return {"kind": "var", "name": str(form)}
    if isinstance(form, (int, str)):
        return {"kind": "lit", "value": form}
    if not form:
        raise SyntaxError("empty expression")
    op = str(form[0])
    if op not in ("add", "mul", "eq", "tap", "once"):
        raise SyntaxError("unknown expression operator: " + op)
    return {"kind": "call", "op": op, "args": [expr_from_form(a) for a in form[1:]]}


def stmt_from_form(form):
    if not form or not isinstance(form[0], Symbol):
        raise SyntaxError("statement must begin with an operator")
    op = str(form[0])
    if op == "template":
        if len(form) < 3:
            raise SyntaxError("template needs name and params")
        name = str(form[1])
        params = [str(p) for p in form[2]]
        body = [stmt_from_form(f) for f in form[3:]]
        return {"kind": "template", "name": name, "params": params, "body": body}
    if op == "expand":
        if len(form) < 2:
            raise SyntaxError("expand needs a template name")
        return {"kind": "expand", "name": str(form[1]), "args": [expr_from_form(a) for a in form[2:]]}
    if op == "repeat":
        if len(form) < 3:
            raise SyntaxError("repeat needs a count and body")
        return {
            "kind": "repeat",
            "count": expr_from_form(form[1]),
            "body": [stmt_from_form(f) for f in form[2:]],
        }
    if op == "let":
        if len(form) != 3:
            raise SyntaxError("let needs name and expr")
        return {"kind": "let", "name": str(form[1]), "expr": expr_from_form(form[2])}
    if op == "emit":
        if len(form) != 2:
            raise SyntaxError("emit needs one expr")
        return {"kind": "emit", "expr": expr_from_form(form[1])}
    if op == "if":
        if len(form) != 4:
            raise SyntaxError("if needs cond then else")
        return {
            "kind": "if",
            "cond": expr_from_form(form[1]),
            "then": [stmt_from_form(form[2])],
            "else": [stmt_from_form(form[3])],
        }
    raise SyntaxError("unknown statement operator: " + op)


def parse_program(src):
    tokens = tokenize(src)
    forms = []
    pos = 0
    while pos < len(tokens):
        form, pos = parse_forms(tokens, pos)
        forms.append(form)
    return [stmt_from_form(f) for f in forms]


def collect_templates(stmts):
    templates = {}
    for stmt in stmts:
        if stmt["kind"] == "template":
            templates[stmt["name"]] = stmt
    return templates


def expand_stmts(stmts, templates):
    out = []
    for stmt in stmts:
        if stmt["kind"] == "template":
            continue
        if stmt["kind"] == "expand":
            if stmt["name"] not in templates:
                raise KeyError("unknown template: " + stmt["name"])
            tpl = templates[stmt["name"]]
            if len(stmt["args"]) != len(tpl["params"]):
                raise ValueError("wrong number of arguments for template: " + stmt["name"])
            for name, arg in zip(tpl["params"], stmt["args"]):
                out.append({"kind": "let", "name": name, "expr": arg})
            out.extend(expand_stmts(copy.deepcopy(tpl["body"]), templates))
            continue
        if stmt["kind"] == "if":
            out.append({
                "kind": "if",
                "cond": stmt["cond"],
                "then": expand_stmts(stmt["then"], templates),
                "else": expand_stmts(stmt["else"], templates),
            })
            continue
        if stmt["kind"] == "repeat":
            out.append({
                "kind": "repeat",
                "count": stmt["count"],
                "body": expand_stmts(stmt["body"], templates),
            })
            continue
        out.append(stmt)
    return out


def compile_program(src):
    stmts = parse_program(src)
    templates = collect_templates(stmts)
    return expand_stmts(stmts, templates)
