package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"sync"

	"github.com/golang-jwt/jwt/v5"
	"github.com/modelcontextprotocol/go-sdk/mcp"
)

func env(k, def string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return def
}

var (
	mu      sync.RWMutex
	indice  *Indice
	dir     = env("CATALOGO_DIR", "documentos")
	archivo = env("INDICE", "indice.json")
	modelo  = env("EMBED_MODEL", "nomic-embed-text")
	embed   = ollama(env("OLLAMA_URL", "http://localhost:11434"), modelo)
)

func actual() *Indice { mu.RLock(); defer mu.RUnlock(); return indice }

func reindexar(ruta string) (*Indice, error) {
	if ruta != "" && !filepath.IsLocal(ruta) {
		return nil, fmt.Errorf("la ruta debe estar dentro de la carpeta del catálogo")
	}
	umbral, err := strconv.ParseFloat(env("UMBRAL", "0.6"), 64)
	if err != nil {
		return nil, err
	}
	ix, err := indexar(filepath.Join(dir, ruta), modelo, umbral, embed)
	if err != nil {
		return nil, err
	}
	b, _ := json.Marshal(ix)
	if err := os.WriteFile(archivo, b, 0o600); err != nil {
		return nil, err
	}
	mu.Lock()
	indice = ix
	mu.Unlock()
	return ix, nil
}

type Salida struct {
	Encontrado bool    `json:"encontrado"`
	Resultados []Trozo `json:"resultados"`
}

func salida(t []Trozo, err error) (*mcp.CallToolResult, Salida, error) {
	return nil, Salida{len(t) > 0, t}, err
}

type Buscar struct {
	Consulta string `json:"consulta"`
	K        int    `json:"k,omitempty"`
}
type Precio struct {
	Producto     string `json:"producto"`
	Presentacion string `json:"presentacion,omitempty"`
}
type Politica struct {
	Pregunta string `json:"pregunta"`
}
type Reindex struct {
	Ruta string `json:"ruta,omitempty"`
}
type Conteo struct {
	Documentos int `json:"documentos"`
	Fragmentos int `json:"fragmentos"`
}

func documentos(ix *Indice) []string {
	var d []string
	for _, t := range ix.Trozos {
		if !slices.Contains(d, t.Doc) {
			d = append(d, t.Doc)
		}
	}
	return d
}

func leerRecurso(_ context.Context, r *mcp.ReadResourceRequest) (*mcp.ReadResourceResult, error) {
	uri, ix := r.Params.URI, actual()
	var v any
	switch {
	case uri == "soporte://indice":
		v = map[string]any{"fecha": ix.Fecha, "documentos": len(documentos(ix)), "fragmentos": len(ix.Trozos),
			"modelo": ix.Modelo, "fragmentacion": "una fila CSV o línea md", "umbral": ix.Umbral}
	case uri == "soporte://documentos":
		v = documentos(ix)
	default:
		var t []string
		for _, x := range ix.Trozos {
			if x.Doc == strings.TrimPrefix(uri, "soporte://documentos/") {
				t = append(t, x.Lugar+" | "+x.Texto)
			}
		}
		if t == nil {
			return nil, mcp.ResourceNotFoundError(uri)
		}
		v = t
	}
	b, _ := json.Marshal(v)
	return &mcp.ReadResourceResult{Contents: []*mcp.ResourceContents{{URI: uri, MIMEType: "application/json", Text: string(b)}}}, nil
}

func prompt(s *mcp.Server, nombre, plantilla string, args ...string) {
	p := &mcp.Prompt{Name: nombre, Description: nombre}
	for _, a := range args {
		p.Arguments = append(p.Arguments, &mcp.PromptArgument{Name: a, Required: true})
	}
	s.AddPrompt(p, func(_ context.Context, r *mcp.GetPromptRequest) (*mcp.GetPromptResult, error) {
		var v []any
		for _, a := range args {
			v = append(v, r.Params.Arguments[a])
		}
		return &mcp.GetPromptResult{Messages: []*mcp.PromptMessage{{Role: "user",
			Content: &mcp.TextContent{Text: fmt.Sprintf(plantilla, v...)}}}}, nil
	})
}

func servidor(gerente bool) *mcp.Server {
	s := mcp.NewServer(&mcp.Implementation{Name: "soporte", Version: "1.0.0"}, nil)
	mcp.AddTool(s, &mcp.Tool{Name: "buscar_producto", Description: "Busca productos parecidos en el catálogo, con fuente y similitud."},
		func(_ context.Context, _ *mcp.CallToolRequest, in Buscar) (*mcp.CallToolResult, Salida, error) {
			if in.K <= 0 {
				in.K = 5
			}
			return salida(actual().buscar(in.Consulta, in.K, false, embed))
		})
	mcp.AddTool(s, &mcp.Tool{Name: "consultar_precio", Description: "Precio exacto de un producto según el catálogo."},
		func(_ context.Context, _ *mcp.CallToolRequest, in Precio) (*mcp.CallToolResult, Salida, error) {
			return salida(actual().precio(in.Producto, in.Presentacion), nil)
		})
	mcp.AddTool(s, &mcp.Tool{Name: "consultar_politica", Description: "Políticas de la farmacia: horarios, devoluciones, recetas, pagos."},
		func(_ context.Context, _ *mcp.CallToolRequest, in Politica) (*mcp.CallToolResult, Salida, error) {
			return salida(actual().buscar(in.Pregunta, 4, true, embed))
		})
	if gerente {
		mcp.AddTool(s, &mcp.Tool{Name: "reindexar_catalogo", Description: "Reconstruye el índice. Modifica datos."},
			func(_ context.Context, _ *mcp.CallToolRequest, in Reindex) (*mcp.CallToolResult, Conteo, error) {
				ix, err := reindexar(in.Ruta)
				if err != nil {
					return nil, Conteo{}, err
				}
				return nil, Conteo{len(documentos(ix)), len(ix.Trozos)}, nil
			})
	}
	for _, n := range []string{"indice", "documentos"} {
		s.AddResource(&mcp.Resource{URI: "soporte://" + n, Name: n}, leerRecurso)
	}
	s.AddResourceTemplate(&mcp.ResourceTemplate{URITemplate: "soporte://documentos/{id}", Name: "documento"}, leerRecurso)
	prompt(s, "atencion_cliente", "Responde solo con lo que devuelvan las herramientas de soporte, citando la fuente de cada dato. Si no hay información, di \"no lo sé\". Pregunta: %s", "pregunta")
	prompt(s, "comparar_productos", "Compara presentación, principio activo si aparece en la fuente, y precio de %s y %s usando consultar_precio. Cita ambas fuentes y no inventes datos.", "producto_a", "producto_b")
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
	solo := flag.Bool("reindex", false, "reindexar y salir")
	flag.Parse()
	if len(os.Getenv("JWT_SECRET")) < 32 && !*solo {
		log.Fatal("JWT_SECRET debe tener al menos 32 caracteres")
	}
	b, err := os.ReadFile(archivo)
	if err == nil && !*solo {
		err = json.Unmarshal(b, &indice)
	} else {
		_, err = reindexar("")
	}
	if err != nil {
		log.Fatal(err)
	}
	if *solo {
		log.Printf("indexados %d fragmentos", len(indice.Trozos))
		return
	}
	normal, gerente := servidor(false), servidor(true)
	h := mcp.NewStreamableHTTPHandler(func(r *http.Request) *mcp.Server {
		if rol(r) == "gerente" {
			return gerente
		}
		return normal
	}, &mcp.StreamableHTTPOptions{Stateless: true})
	http.Handle("/mcp", proteger(h))
	log.Fatal(http.ListenAndServe(env("ADDR", ":8002"), nil))
}
