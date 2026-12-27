package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestSoloSelect(t *testing.T) {
	if soloSelect("SELECT 1") != nil || soloSelect("DELETE FROM venta") == nil {
		t.Fatal("filtro de SELECT incorrecto")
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
