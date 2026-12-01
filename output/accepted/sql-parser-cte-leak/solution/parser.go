package main

import (
	"strconv"
	"strings"
)

type Stmt interface{}

type CreateTableStmt struct {
Name    string
Columns []string
}

type InsertStmt struct {
Table string
Rows  [][]int
}

type SelectColumn struct {
	Expr  Expr
Star  bool
Table string
Name  string
Alias string
}

type Expr interface{}

type ColumnExpr struct {
Table string
Name  string
}

type LiteralExpr struct {
Value int
}

type SelectStmt struct {
Distinct bool
Columns  []SelectColumn
From     *TableRef
Where    *Condition
OrderBy  string
}

type Condition struct {
Left  *ColumnExpr
Op    string
Right Expr
}

type TableRef struct {
	Name         string
	Alias        string
	ResolvedName string
	Kind         string
	CTE          *CTE
	ScopeID      int
}

type CTE struct {
	Name    string
	Query   *SelectStmt
	ScopeID int
}

type WithStmt struct {
CTE   *CTE
Query *SelectStmt
}

type ParseResult struct {
Stmt Stmt
Err  string
}

type token struct {
typ string
val string
}

func isLetter(c byte) bool {
return c >= 'a' && c <= 'z' || c >= 'A' && c <= 'Z' || c == '_'
}

func isDigit(c byte) bool {
return c >= '0' && c <= '9'
}

func tokenize(src string) []token {
var toks []token
i := 0
for i < len(src) {
c := src[i]
if c == ' ' || c == '\t' || c == '\n' || c == '\r' {
i++
continue
}
if c == '-' && i+1 < len(src) && src[i+1] == '-' {
for i < len(src) && src[i] != '\n' {
i++
}
continue
}
if isLetter(c) {
j := i
for j < len(src) && (isLetter(src[j]) || isDigit(src[j]) || src[j] == '_') {
j++
}
toks = append(toks, token{"ident", strings.ToLower(src[i:j])})
i = j
continue
}
if isDigit(c) {
j := i
for j < len(src) && isDigit(src[j]) {
j++
}
toks = append(toks, token{"number", src[i:j]})
i = j
continue
}
toks = append(toks, token{"punct", string(c)})
i++
}
toks = append(toks, token{"eof", ""})
return toks
}
type Parser struct {
	toks    []token
	pos     int
	ctes    map[string]*CTE
	scopeID int
}

func NewParser(src string) *Parser {
	return &Parser{toks: tokenize(src), ctes: make(map[string]*CTE)}
}

func (p *Parser) beginStatement() {
	p.scopeID++
	p.ctes = make(map[string]*CTE)
}

func (p *Parser) cur() token {
return p.toks[p.pos]
}

func (p *Parser) next() token {
t := p.cur()
if t.typ != "eof" {
p.pos++
}
return t
}

func (p *Parser) accept(val string) bool {
if p.cur().val == val {
p.next()
return true
}
return false
}

func (p *Parser) expect(val string) string {
if p.cur().val != val {
return "expected " + val
}
p.next()
return ""
}

func (p *Parser) expectIdent() (string, string) {
if p.cur().typ != "ident" {
return "", "expected identifier"
}
return p.next().val, ""
}

func (p *Parser) ParseProgram() []ParseResult {
var results []ParseResult
for p.cur().typ != "eof" {
if p.accept(";") {
continue
}
p.beginStatement()
		res := p.parseStatement()
if res.Err != "" {
results = append(results, res)
p.recoverToSemicolon()
continue
}
p.accept(";")
results = append(results, res)
}
return results
}

func (p *Parser) recoverToSemicolon() {
for p.cur().typ != "eof" {
if p.cur().val == ";" {
p.next()
break
}
p.next()
}
}

func (p *Parser) parseStatement() ParseResult {
switch p.cur().val {
case "create":
return p.parseCreate()
case "insert":
return p.parseInsert()
case "with":
return p.parseWith()
case "select":
sel, err := p.parseSelect()
if err != "" {
return ParseResult{Err: err}
}
return ParseResult{Stmt: sel}
default:
return ParseResult{Err: "unexpected token"}
}
}

func (p *Parser) parseCreate() ParseResult {
p.next()
if e := p.expect("table"); e != "" {
return ParseResult{Err: e}
}
name, err := p.expectIdent()
if err != "" {
return ParseResult{Err: err}
}
if e := p.expect("("); e != "" {
return ParseResult{Err: e}
}
var cols []string
for {
col, cerr := p.expectIdent()
if cerr != "" {
return ParseResult{Err: cerr}
}
cols = append(cols, col)
if p.cur().typ == "ident" {
p.next()
}
if !p.accept(",") {
break
}
}
if e := p.expect(")"); e != "" {
return ParseResult{Err: e}
}
return ParseResult{Stmt: &CreateTableStmt{Name: name, Columns: cols}}
}

func (p *Parser) parseInsert() ParseResult {
p.next()
if e := p.expect("into"); e != "" {
return ParseResult{Err: e}
}
name, err := p.expectIdent()
if err != "" {
return ParseResult{Err: err}
}
if e := p.expect("values"); e != "" {
return ParseResult{Err: e}
}
var rows [][]int
for {
if e := p.expect("("); e != "" {
return ParseResult{Err: e}
}
var vals []int
for {
if p.cur().typ != "number" {
return ParseResult{Err: "expected number in values"}
}
n, _ := strconv.Atoi(p.next().val)
vals = append(vals, n)
if !p.accept(",") {
break
}
}
if e := p.expect(")"); e != "" {
return ParseResult{Err: e}
}
rows = append(rows, vals)
if !p.accept(",") {
break
}
}
return ParseResult{Stmt: &InsertStmt{Table: name, Rows: rows}}
}

func (p *Parser) parseWith() ParseResult {
p.next()
name, err := p.expectIdent()
if err != "" {
return ParseResult{Err: err}
}
if e := p.expect("as"); e != "" {
return ParseResult{Err: e}
}
if e := p.expect("("); e != "" {
return ParseResult{Err: e}
}
cte := &CTE{Name: name, ScopeID: p.scopeID}
p.ctes[name] = cte
query, qerr := p.parseSelect()
cte.Query = query
if qerr != "" {
return ParseResult{Err: qerr}
}
if e := p.expect(")"); e != "" {
return ParseResult{Err: e}
}
main, merr := p.parseSelect()
if merr != "" {
return ParseResult{Err: merr}
}
return ParseResult{Stmt: &WithStmt{CTE: cte, Query: main}}
}

func (p *Parser) parseSelect() (*SelectStmt, string) {
sel := &SelectStmt{}
if e := p.expect("select"); e != "" {
return sel, e
}
if p.cur().val == "distinct" {
p.next()
sel.Distinct = true
}
cols, cerr := p.parseSelectColumns()
sel.Columns = cols
if cerr != "" {
return sel, cerr
}
if e := p.expect("from"); e != "" {
return sel, e
}
ref, ferr := p.parseTableRef()
sel.From = ref
if ferr != "" {
return sel, ferr
}
if p.accept("where") {
cond, werr := p.parseCondition()
sel.Where = cond
if werr != "" {
return sel, werr
}
}
if p.accept("order") {
if e := p.expect("by"); e != "" {
return sel, e
}
if p.cur().typ != "ident" {
return sel, "expected column after order by"
}
sel.OrderBy = p.next().val
}
return sel, ""
}

func (p *Parser) parseSelectColumns() ([]SelectColumn, string) {
if p.accept("*") {
return []SelectColumn{{Star: true}}, ""
}
var cols []SelectColumn
for {
col, err := p.parseSelectColumn()
if err != "" {
return cols, err
}
cols = append(cols, col)
if !p.accept(",") {
break
}
}
return cols, ""
}

func (p *Parser) parseSelectColumn() (SelectColumn, string) {
e, err := p.parseExpr()
if err != "" {
return SelectColumn{}, err
}
col := SelectColumn{Expr: e}
if p.accept("as") {
alias, aerr := p.expectIdent()
if aerr != "" {
return col, aerr
}
col.Alias = alias
}
return col, ""
}

func (p *Parser) parseExpr() (Expr, string) {
if p.cur().typ == "number" {
n, _ := strconv.Atoi(p.next().val)
return &LiteralExpr{Value: n}, ""
}
if p.cur().typ == "ident" {
name := p.next().val
if p.accept(".") {
if p.cur().typ != "ident" {
return &ColumnExpr{Table: name}, "expected column after ."
}
col := p.next().val
return &ColumnExpr{Table: name, Name: col}, ""
}
return &ColumnExpr{Name: name}, ""
}
return nil, "expected expression"
}

func (p *Parser) parseColumn() (*ColumnExpr, string) {
e, err := p.parseExpr()
if err != "" {
return nil, err
}
c, ok := e.(*ColumnExpr)
if !ok {
return nil, "expected column"
}
return c, ""
}

func (p *Parser) parseCondition() (*Condition, string) {
left, err := p.parseColumn()
if err != "" {
return nil, err
}
op := p.cur().val
if op != "=" {
return nil, "expected = in condition"
}
p.next()
right, rerr := p.parseExpr()
if rerr != "" {
return nil, rerr
}
return &Condition{Left: left, Op: op, Right: right}, ""
}

func (p *Parser) parseTableRef() (*TableRef, string) {
name, err := p.expectIdent()
if err != "" {
return nil, err
}
ref := &TableRef{Name: name, ResolvedName: name, Kind: "table", ScopeID: p.scopeID}
if p.accept("as") {
alias, aerr := p.expectIdent()
if aerr != "" {
return nil, aerr
}
ref.Alias = alias
}
if cte, ok := p.ctes[name]; ok {
ref.Kind = "cte"
ref.CTE = cte
}
return ref, ""
}
