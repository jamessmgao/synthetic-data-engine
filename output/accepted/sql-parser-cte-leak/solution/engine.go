package main

import "strings"

type Table struct {
Name    string
Columns []string
Rows    [][]int
}

type Relation struct {
Name    string
Columns []string
Rows    [][]int
}

type Database struct {
tables map[string]*Table
}

func NewDatabase() *Database {
return &Database{tables: make(map[string]*Table)}
}

func (d *Database) Execute(stmt Stmt) string {
switch s := stmt.(type) {
case *CreateTableStmt:
if _, exists := d.tables[s.Name]; exists {
return "table already exists"
}
d.tables[s.Name] = &Table{Name: s.Name, Columns: s.Columns}
return "created " + s.Name
case *InsertStmt:
t, ok := d.tables[s.Table]
if !ok {
return "table not found"
}
for _, row := range s.Rows {
if len(row) != len(t.Columns) {
return "column count mismatch"
}
t.Rows = append(t.Rows, row)
}
return "inserted"
case *SelectStmt:
rel, err := d.evaluateSelect(s)
if err != "" {
return err
}
return formatRows(rel)
case *WithStmt:
if s.CTE == nil || s.CTE.Query == nil {
return "invalid common table expression"
}
		if _, err := d.evaluateSelect(s.CTE.Query); err != "" {
return err
}
outer := *s.Query
if outer.From == nil {
return "missing source"
}
if outer.From.Name != s.CTE.Name {
return "source not found"
}
outer.From.Kind = "cte"
outer.From.CTE = s.CTE
		outer.From.ScopeID = s.CTE.ScopeID
rel, qerr := d.evaluateSelect(&outer)
if qerr != "" {
return qerr
}
return formatRows(rel)
default:
return "unsupported statement"
}
}

func (d *Database) sourceRelation(ref *TableRef) (Relation, string) {
if ref == nil {
return Relation{}, "missing source"
}
if ref.Kind == "cte" && ref.CTE != nil && ref.ScopeID == ref.CTE.ScopeID {
if ref.CTE.Query == nil {
return Relation{}, "invalid common table expression"
}
return d.evaluateSelect(ref.CTE.Query)
}
name := ref.Name
t, ok := d.tables[name]
if !ok {
return Relation{}, "table not found"
}
return Relation{Name: name, Columns: append([]string(nil), t.Columns...), Rows: append([][]int(nil), t.Rows...)}, ""
}

func (d *Database) evaluateSelect(sel *SelectStmt) (Relation, string) {
if sel == nil {
return Relation{}, "invalid query"
}
rel, err := d.sourceRelation(sel.From)
if err != "" {
return rel, err
}
var keep [][]int
for _, row := range rel.Rows {
if sel.Where == nil || matchesCondition(sel.Where, rel, row) {
keep = append(keep, row)
}
}
rel.Rows = keep
out, oerr := projectColumns(sel, rel)
if oerr != "" {
return Relation{}, oerr
}
if sel.Distinct {
out.Rows = distinctRows(out.Rows)
}
if sel.OrderBy != "" {
idx := indexOf(out.Columns, sel.OrderBy)
if idx < 0 {
return Relation{}, "order column not found"
}
stableLess(out.Rows, idx)
}
return out, ""
}

func projectColumns(sel *SelectStmt, rel Relation) (Relation, string) {
out := Relation{Name: rel.Name}
if len(sel.Columns) == 1 && sel.Columns[0].Star {
out.Columns = append(out.Columns, rel.Columns...)
out.Rows = append(out.Rows, rel.Rows...)
return out, ""
}
for _, col := range sel.Columns {
expr, ok := col.Expr.(*ColumnExpr)
if !ok {
return out, "only column projections are supported"
}
if expr.Table != "" {
source := rel.Name
if expr.Table != source {
return out, "column source not found"
}
}
idx := indexOf(rel.Columns, expr.Name)
if idx < 0 {
return out, "column not found"
}
name := expr.Name
if col.Alias != "" {
name = col.Alias
}
out.Columns = append(out.Columns, name)
for i := range out.Rows {
out.Rows[i] = append(out.Rows[i], 0)
}
for i, row := range rel.Rows {
if i >= len(out.Rows) {
out.Rows = append(out.Rows, []int{row[idx]})
} else {
out.Rows[i][len(out.Columns)-1] = row[idx]
}
}
}
return out, ""
}

func matchesCondition(cond *Condition, rel Relation, row []int) bool {
li := indexOf(rel.Columns, cond.Left.Name)
if li < 0 {
return false
}
left := row[li]
switch right := cond.Right.(type) {
case *LiteralExpr:
return left == right.Value
case *ColumnExpr:
ri := indexOf(rel.Columns, right.Name)
return ri >= 0 && left == row[ri]
default:
return false
}
}

func indexOf(values []string, want string) int {
for i, value := range values {
if value == want {
return i
}
}
return -1
}

func distinctRows(rows [][]int) [][]int {
var out [][]int
for _, row := range rows {
dup := false
for _, old := range out {
if sameRow(old, row) {
dup = true
break
}
}
if !dup {
out = append(out, row)
}
}
return out
}

func sameRow(a, b []int) bool {
if len(a) != len(b) {
return false
}
for i := range a {
if a[i] != b[i] {
return false
}
}
return true
}

func stableLess(rows [][]int, idx int) {
for i := 1; i < len(rows); i++ {
for j := i; j > 0 && rows[j][idx] < rows[j-1][idx]; j-- {
rows[j], rows[j-1] = rows[j-1], rows[j]
}
}
}

func formatRows(rel Relation) string {
parts := make([]string, len(rel.Rows))
for i, row := range rel.Rows {
parts[i] = joinInts(row)
}
return "rows: " + strings.Join(parts, ",")
}

func joinInts(values []int) string {
parts := make([]string, len(values))
for i, value := range values {
parts[i] = itoa(value)
}
return strings.Join(parts, " ")
}

func itoa(v int) string {
if v == 0 {
return "0"
}
neg := v < 0
if neg {
v = -v
}
var b []byte
for v > 0 {
b = append([]byte{byte('0' + v%10)}, b...)
v /= 10
}
if neg {
return "-" + string(b)
}
return string(b)
}
