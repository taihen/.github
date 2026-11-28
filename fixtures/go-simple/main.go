// Package main is the selftest fixture for go-ci.yml.
package main

import "fmt"

func main() {
	fmt.Println(greeting("world"))
}

func greeting(name string) string {
	return "hello, " + name
}
