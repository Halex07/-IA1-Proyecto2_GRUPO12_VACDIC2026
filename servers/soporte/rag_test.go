package main

import (
	"net/http"
	"net/http/httptest"
	"os"
	"testing"
)

func TestPrecioExacto(t *testing.T) {
	d := t.TempDir()
	os.WriteFile(d+"/c.csv", []byte("producto,presentacion,precio_q\nIbuprofeno,tabletas,15.00\n"), 0o600)
	ix, err := indexar(d, "x", 0.5, func(string) ([]float64, error) { return []float64{1}, nil })
	if err != nil {
		t.Fatal(err)
	}
	if r := ix.precio("ibuprofeno", ""); len(r) != 1 || r[0].Producto["precio_q"] != "15.00" {
		t.Fatal("precio incorrecto", r)
	}
	if len(ix.precio("Ibupro", "")) != 0 {
		t.Fatal("no debe aproximar")
	}
}

func TestTokenInvalido(t *testing.T) {
	w := httptest.NewRecorder()
	r := httptest.NewRequest(http.MethodPost, "/mcp", nil)
	r.Header.Set("Authorization", "Bearer falso")
	proteger(http.NotFoundHandler()).ServeHTTP(w, r)
	if w.Code != 401 {
		t.Fatal(w.Code)
	}
}
