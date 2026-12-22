package main

import (
	"fmt"
	"net/http"

	"example.com/notes/internal/auth"
	"example.com/notes/internal/store"
)

func handler(s *store.Store) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if !auth.Valid(r.Header.Get("Authorization")) {
			w.WriteHeader(401)
			return
		}
		n, _ := s.Get(r.URL.Query().Get("id"))
		fmt.Fprint(w, n.Text)
	}
}

func main() {
	s := store.New()
	http.Handle("/note", handler(s))
	http.ListenAndServe(":8080", nil)
}
