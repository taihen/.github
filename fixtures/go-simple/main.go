// Package main is the selftest fixture for go-ci.yml.
package main

import "fmt"

// version is the -X main.version target of go-release-semantic.yml's selftest.
var version = "dev"

func main() {
	fmt.Println(greeting("world"))
}

func greeting(name string) string {
	return "hello, " + name
}
