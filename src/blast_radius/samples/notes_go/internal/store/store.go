package store

type Note struct{ ID, Text string }

type Store struct{ notes map[string]Note }

func New() *Store { return &Store{notes: map[string]Note{}} }

func (s *Store) Save(n Note) { s.notes[n.ID] = n }

func (s *Store) Get(id string) (Note, bool) { n, ok := s.notes[id]; return n, ok }
