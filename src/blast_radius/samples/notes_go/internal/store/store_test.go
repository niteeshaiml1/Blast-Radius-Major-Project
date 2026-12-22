package store

import "testing"

func TestSave(t *testing.T) { s := New(); s.Save(Note{ID: "1"}); if _, ok := s.Get("1"); !ok { t.Fatal("missing") } }
