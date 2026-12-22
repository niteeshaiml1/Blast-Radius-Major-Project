package auth

import "strings"

func Valid(token string) bool { return strings.HasPrefix(token, "tok_") }
