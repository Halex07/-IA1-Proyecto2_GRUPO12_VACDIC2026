// Tarjeta de Base de datos. Los permisos los decide PostgreSQL (roles.sql);
// este servidor solo elige el usuario de BD según el rol del token.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"slices"
	"strings"

	"github.com/golang-jwt/jwt/v5"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

var pools = map[string]*pgxpool.Pool{}

func env(k, def string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return def
}

type Tabla struct {
	Columnas []string `json:"columnas"`
	Filas    [][]any  `json:"filas"`
	Total    int      `json:"total"`
	SQL      string   `json:"sql"`
	Cortado  bool     `json:"cortado"`
}

func soloSelect(sql string) error {
	f := strings.Fields(strings.ToLower(sql))
	if len(f) == 0 || (f[0] != "select" && f[0] != "with") {
		return fmt.Errorf("solo se permite una sentencia SELECT")
	}
	return nil
}

// ejecutar corre UNA sentencia (protocolo extendido) en una transacción de solo
// lectura que siempre se revierte, con tiempo máximo y límite de filas.
func ejecutar(ctx context.Context, rol, sql string, limite int, args ...any) (Tabla, error) {
	t := Tabla{Filas: [][]any{}, SQL: sql}
	tx, err := pools[rol].BeginTx(ctx, pgx.TxOptions{AccessMode: pgx.ReadOnly})
	if err != nil {
		log.Print(err)
		return t, fmt.Errorf("no se pudo conectar a la base de datos")
	}
	defer tx.Rollback(context.Background())
	if _, err = tx.Exec(ctx, "SET LOCAL statement_timeout = '5s'"); err != nil {
		return t, err
	}
	rows, err := tx.Query(ctx, sql, args...)
	if err != nil {
		return t, err
	}
	defer rows.Close()
	for _, c := range rows.FieldDescriptions() {
		t.Columnas = append(t.Columnas, c.Name)
	}
	for rows.Next() {
		if len(t.Filas) == limite {
			t.Cortado = true
			break
		}
		v, err := rows.Values()
		if err != nil {
			return t, err
		}
		t.Filas = append(t.Filas, v)
	}
	t.Total = len(t.Filas)
	if t.Cortado {
		return t, nil
	}
	return t, rows.Err()
}

const vistas = `SELECT c.relname AS nombre,
  CASE c.relkind WHEN 'v' THEN 'vista' ELSE 'tabla' END AS tipo
  FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'farmacia' AND c.relkind IN ('r','v')
  AND has_any_column_privilege(c.oid, 'SELECT') ORDER BY 1`

const columnas = `SELECT a.attname AS columna, format_type(a.atttypid, a.atttypmod) AS tipo
  FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'farmacia' AND c.relname = $1 AND a.attnum > 0 AND NOT a.attisdropped
  AND has_column_privilege(c.oid, a.attnum, 'SELECT') ORDER BY a.attnum`

func describir(ctx context.Context, rol, nombre string) (Tabla, error) {
	t, err := ejecutar(ctx, rol, columnas, 500, nombre)
	if err == nil && t.Total == 0 {
		err = fmt.Errorf("la vista %q no existe o su rol no puede verla", nombre)
	}
	return t, err
}

type Nada struct{}
type Nombre struct {
	Nombre string `json:"nombre"`
}
type Consulta struct {
	SQL    string `json:"sql"`
	Limite int    `json:"limite,omitempty"`
}

func servidor(rol string) *mcp.Server {
	s := mcp.NewServer(&mcp.Implementation{Name: "basedatos", Version: "1.0.0"}, nil)
	mcp.AddTool(s, &mcp.Tool{Name: "listar_vistas", Description: "Tablas y vistas que su rol puede leer."},
		func(ctx context.Context, _ *mcp.CallToolRequest, _ Nada) (*mcp.CallToolResult, Tabla, error) {
			t, err := ejecutar(ctx, rol, vistas, 500)
			return nil, t, err
		})
	mcp.AddTool(s, &mcp.Tool{Name: "describir_vista", Description: "Columnas y tipos de una tabla o vista."},
		func(ctx context.Context, _ *mcp.CallToolRequest, in Nombre) (*mcp.CallToolResult, Tabla, error) {
			t, err := describir(ctx, rol, in.Nombre)
			return nil, t, err
		})
	mcp.AddTool(s, &mcp.Tool{Name: "consultar", Description: "Ejecuta un SELECT de solo lectura (máximo 500 filas)."},
		func(ctx context.Context, _ *mcp.CallToolRequest, in Consulta) (*mcp.CallToolResult, Tabla, error) {
			if err := soloSelect(in.SQL); err != nil {
				return nil, Tabla{}, err
			}
			if in.Limite <= 0 {
				in.Limite = 100
			}
			t, err := ejecutar(ctx, rol, in.SQL, min(in.Limite, 500))
			return nil, t, err
		})
	if rol == "gerente" {
		mcp.AddTool(s, &mcp.Tool{Name: "explicar_consulta", Description: "Plan de ejecución (EXPLAIN sin ANALYZE)."},
			func(ctx context.Context, _ *mcp.CallToolRequest, in Consulta) (*mcp.CallToolResult, Tabla, error) {
				if err := soloSelect(in.SQL); err != nil {
					return nil, Tabla{}, err
				}
				t, err := ejecutar(ctx, rol, "EXPLAIN "+in.SQL, 500)
				return nil, t, err
			})
	}
	recurso := func(ctx context.Context, r *mcp.ReadResourceRequest) (*mcp.ReadResourceResult, error) {
		uri := r.Params.URI
		var v any
		if uri == "bd://vistas" {
			t, err := ejecutar(ctx, rol, vistas, 500)
			if err != nil {
				return nil, err
			}
			var l []string
			for _, f := range t.Filas {
				l = append(l, fmt.Sprintf("%v: %v de la farmacia disponible para el rol %s", f[0], f[1], rol))
			}
			v = l
		} else {
			n := strings.TrimPrefix(uri, "bd://vistas/")
			t, err := describir(ctx, rol, n)
			if err != nil {
				return nil, err
			}
			v = map[string]any{"vista": n, "columnas": t.Filas, "ejemplo": "SELECT * FROM " + pgx.Identifier{n}.Sanitize() + " LIMIT 5"}
		}
		b, _ := json.Marshal(v)
		return &mcp.ReadResourceResult{Contents: []*mcp.ResourceContents{{URI: uri, MIMEType: "application/json", Text: string(b)}}}, nil
	}
	s.AddResource(&mcp.Resource{URI: "bd://vistas", Name: "vistas"}, recurso)
	s.AddResourceTemplate(&mcp.ResourceTemplate{URITemplate: "bd://vistas/{nombre}", Name: "vista"}, recurso)
	s.AddPrompt(&mcp.Prompt{Name: "pregunta_a_sql", Description: "De pregunta a SQL", Arguments: []*mcp.PromptArgument{{Name: "pregunta", Required: true}}},
		func(_ context.Context, r *mcp.GetPromptRequest) (*mcp.GetPromptResult, error) {
			texto := "Antes de escribir la consulta revisa describir_vista. Usa solo columnas que existan y muestra el SQL usado. Pregunta: " + r.Params.Arguments["pregunta"]
			return &mcp.GetPromptResult{Messages: []*mcp.PromptMessage{{Role: "user", Content: &mcp.TextContent{Text: texto}}}}, nil
		})
	return s
}

func rol(r *http.Request) string {
	c := jwt.MapClaims{}
	t, ok := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
	if !ok {
		return ""
	}
	_, err := jwt.ParseWithClaims(t, c, func(*jwt.Token) (any, error) { return []byte(os.Getenv("JWT_SECRET")), nil },
		jwt.WithValidMethods([]string{"HS256"}), jwt.WithExpirationRequired())
	v, _ := c["rol"].(string)
	if err != nil || (v != "cliente" && v != "farmaceutico" && v != "gerente") {
		return ""
	}
	return v
}

func proteger(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if o := r.Header.Get("Origin"); o != "" && !slices.Contains(strings.Split(env("ORIGINS", "http://localhost:6274"), ","), o) {
			http.Error(w, "origen no permitido", http.StatusForbidden)
		} else if rol(r) == "" {
			http.Error(w, "token inválido", http.StatusUnauthorized)
		} else {
			h.ServeHTTP(w, r)
		}
	})
}

func main() {
	if len(os.Getenv("JWT_SECRET")) < 32 {
		log.Fatal("JWT_SECRET debe tener al menos 32 caracteres")
	}
	servidores := map[string]*mcp.Server{}
	for _, r := range []string{"cliente", "farmaceutico", "gerente"} {
		cfg, err := pgxpool.ParseConfig(fmt.Sprintf("host=%s port=%s dbname=%s user=robotin_%s",
			env("DB_HOST", "localhost"), env("DB_PORT", "5433"), env("DB_NAME", "farmacia"), r))
		if err != nil {
			log.Fatal("configuración de base de datos inválida")
		}
		cfg.ConnConfig.Password = os.Getenv(strings.ToUpper(r) + "_PW")
		cfg.ConnConfig.DefaultQueryExecMode = pgx.QueryExecModeDescribeExec
		if pools[r], err = pgxpool.NewWithConfig(context.Background(), cfg); err != nil {
			log.Fatal("no se pudo crear el grupo de conexiones")
		}
		servidores[r] = servidor(r)
	}
	h := mcp.NewStreamableHTTPHandler(func(r *http.Request) *mcp.Server { return servidores[rol(r)] },
		&mcp.StreamableHTTPOptions{Stateless: true})
	http.Handle("/mcp", proteger(h))
	log.Print("Base de datos escuchando")
	log.Fatal(http.ListenAndServe(env("ADDR", ":8004"), nil))
}
