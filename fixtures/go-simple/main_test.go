package main

import "testing"

func TestVersion(t *testing.T) {
	if version == "" {
		t.Fatal("version is empty")
	}
}

func TestGreeting(t *testing.T) {
	if got, want := greeting("world"), "hello, world"; got != want {
		t.Fatalf("greeting() = %q, want %q", got, want)
	}
}
