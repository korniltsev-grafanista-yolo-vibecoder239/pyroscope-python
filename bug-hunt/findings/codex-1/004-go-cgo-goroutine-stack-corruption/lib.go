package main

import "C"
import "sync"

//go:noinline
func rec(n int) int {
	var pad [64]byte
	pad[n%64] = byte(n)
	if n == 0 {
		return int(pad[0])
	}
	return rec(n-1) + int(pad[n%64])
}

// Work burns CPU in Go code for iters rounds, on the calling thread and on nG goroutines.
//export Work
func Work(iters C.int, nG C.int) C.long {
	var wg sync.WaitGroup
	var mu sync.Mutex
	total := 0
	for g := 0; g < int(nG); g++ {
		wg.Add(1)
		go func(g int) {
			defer wg.Done()
			s := 0
			if g%2 == 0 {
				// shallow: stays on the initial small goroutine stack
				for i := 0; i < int(iters)*2000; i++ {
					s += i * i ^ g
				}
			} else {
				for i := 0; i < int(iters); i++ {
					s += rec(i%200 + g)
				}
			}
			mu.Lock(); total += s; mu.Unlock()
		}(g)
	}
	s := 0
	for i := 0; i < int(iters); i++ {
		s += rec(i % 200)
	}
	wg.Wait()
	return C.long(s + total)
}

func main() {}

//go:noinline
func leaf(i int) int { return i*i ^ (i >> 3) }

// Shallow burns CPU in Go on the calling (cgo callback) goroutine with almost no stack use.
//export Shallow
func Shallow(iters C.int) C.long {
	s := 0
	for i := 0; i < int(iters)*100000; i++ {
		s += leaf(i)
	}
	return C.long(s)
}
