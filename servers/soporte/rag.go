package main

import (
	"bufio"
	"bytes"
	"encoding/csv"
	"encoding/json"
	"fmt"
	"math"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"
)

type Trozo struct {
	Doc      string            `json:"documento"`
	Lugar    string            `json:"lugar"`
	Texto    string            `json:"texto"`
	Producto map[string]string `json:"producto,omitempty"`
	Vector   []float64         `json:"vector,omitempty"`
	Puntaje  float64           `json:"similitud,omitempty"`
}

type Indice struct {
	Fecha  time.Time `json:"fecha"`
	Modelo string    `json:"modelo"`
	Umbral float64   `json:"umbral"`
	Trozos []Trozo   `json:"trozos"`
}

type Embed func(texto string) ([]float64, error)

func ollama(url, modelo string) Embed {
	cliente := &http.Client{Timeout: 60 * time.Second}
	return func(t string) ([]float64, error) {
		cuerpo, _ := json.Marshal(map[string]string{"model": modelo, "input": t})
		r, err := cliente.Post(url+"/api/embed", "application/json", bytes.NewReader(cuerpo))
		if err != nil {
			return nil, err
		}
		defer r.Body.Close()
		var res struct {
			Embeddings [][]float64 `json:"embeddings"`
		}
		if err := json.NewDecoder(r.Body).Decode(&res); err != nil || len(res.Embeddings) == 0 {
			return nil, fmt.Errorf("ollama no devolvió embeddings (%s)", r.Status)
		}
		return res.Embeddings[0], nil
	}
}

// leer convierte cada fila del CSV y cada línea útil de los .md en un trozo.
func leer(dir string) ([]Trozo, error) {
	archivos, err := os.ReadDir(dir)
	if err != nil {
		return nil, err
	}
	var out []Trozo
	for _, a := range archivos {
		ruta := filepath.Join(dir, a.Name())
		switch filepath.Ext(a.Name()) {
		case ".csv":
			f, err := os.Open(ruta)
			if err != nil {
				return nil, err
			}
			filas, err := csv.NewReader(f).ReadAll()
			f.Close()
			if err != nil {
				return nil, err
			}
			for i := 1; i < len(filas); i++ {
				p, partes := map[string]string{}, []string{}
				for j, col := range filas[0] {
					col = strings.TrimPrefix(col, "\ufeff")
					p[col] = filas[i][j]
					partes = append(partes, col+": "+filas[i][j])
				}
				out = append(out, Trozo{Doc: a.Name(), Lugar: fmt.Sprintf("fila %d", i+1),
					Texto: strings.Join(partes, "; "), Producto: p})
			}
		case ".md":
			f, err := os.Open(ruta)
			if err != nil {
				return nil, err
			}
			s, seccion := bufio.NewScanner(f), ""
			for n := 1; s.Scan(); n++ {
				l := strings.TrimSpace(s.Text())
				if strings.HasPrefix(l, "#") {
					seccion = strings.TrimSpace(strings.TrimLeft(l, "#"))
				} else if l != "" && strings.Trim(l, "|-: ") != "" {
					out = append(out, Trozo{Doc: a.Name(), Lugar: fmt.Sprintf("%s, línea %d", seccion, n),
						Texto: seccion + ": " + l})
				}
			}
			f.Close()
		}
	}
	if len(out) == 0 {
		return nil, fmt.Errorf("no hay documentos en %s", dir)
	}
	return out, nil
}

func indexar(dir, modelo string, umbral float64, e Embed) (*Indice, error) {
	trozos, err := leer(dir)
	if err != nil {
		return nil, err
	}
	for i := range trozos {
		if trozos[i].Vector, err = e("search_document: " + trozos[i].Texto); err != nil {
			return nil, err
		}
	}
	return &Indice{time.Now(), modelo, umbral, trozos}, nil
}

func coseno(a, b []float64) float64 {
	if len(a) != len(b) {
		return 0
	}
	var p, x, y float64
	for i := range a {
		p, x, y = p+a[i]*b[i], x+a[i]*a[i], y+b[i]*b[i]
	}
	if x == 0 || y == 0 {
		return 0
	}
	return p / math.Sqrt(x*y)
}

// buscar devuelve los k trozos más parecidos que superan el umbral.
func (ix *Indice) buscar(consulta string, k int, soloPoliticas bool, e Embed) ([]Trozo, error) {
	v, err := e("search_query: " + consulta)
	if err != nil {
		return nil, err
	}
	res := []Trozo{}
	for _, t := range ix.Trozos {
		if soloPoliticas && t.Producto != nil {
			continue
		}
		t.Puntaje, t.Vector = coseno(v, t.Vector), nil
		if t.Puntaje >= ix.Umbral {
			res = append(res, t)
		}
	}
	sort.Slice(res, func(i, j int) bool { return res[i].Puntaje > res[j].Puntaje })
	return res[:min(max(k, 0), len(res))], nil
}

var sinTildes = strings.NewReplacer("á", "a", "é", "e", "í", "i", "ó", "o", "ú", "u", " ", "")

func norm(s string) string { return sinTildes.Replace(strings.ToLower(s)) }

// precio solo acepta coincidencia exacta de nombre: nunca un precio aproximado.
func (ix *Indice) precio(producto, presentacion string) []Trozo {
	res := []Trozo{}
	for _, t := range ix.Trozos {
		if t.Producto != nil && norm(t.Producto["producto"]) == norm(producto) &&
			(presentacion == "" || norm(t.Producto["presentacion"]) == norm(presentacion)) {
			t.Vector = nil
			res = append(res, t)
		}
	}
	return res
}
