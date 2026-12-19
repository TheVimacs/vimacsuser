## 1. Introduction

The worst bugs are the loud ones that crash, right? Wrong. Those at least have the decency to tell you something is broken. The ones that really hurt are quiet: the loss goes down, the tests pass, the gradients match the hand math, and your RAM quietly climbs like it's training for Everest.

That was [TensedNet](https://github.com/tensednet/tensednet), the deep learning framework I'm building in C++, right before its first release. Everything *worked*. It just never let go of anything. A small test loop was eating about 6 MB per iteration and giving none of it back.

In this blog we'll go through how `std::shared_ptr` decides when to free memory, how I accidentally built a tensor that owns itself, how I caught it with three different tricks, and the three-line fix. It's a short one, I promise. Unlike my RAM usage.

## 2. A Quick Refresher on shared_ptr

### 2.1. Reference counting

A `shared_ptr` is a pointer with a counter attached. Every copy of the pointer adds 1 to the counter, and every destroyed copy subtracts 1. The moment the counter hits 0, the object is deleted.

```cpp
auto a = std::make_shared<int>(42);   // count = 1
auto b = a;                            // count = 2
b.reset();                             // count = 1
a.reset();                             // count = 0 -> int is deleted
```

Nobody has to remember to call `delete`, which is why we love it. It also means the object's lifetime is decided **only** by "does anyone still hold a pointer to me?".

### 2.2. The catch: cycles

Now imagine two objects, each holding a `shared_ptr` to the other. Even after you drop every outside pointer, each one is still held by its partner, so both counters stay at 1 and neither can reach 0. They are alive only because the other one is alive. It's like two people each waiting for the other to hang up first.

Counting can't see this. Languages like Python add a separate garbage collector that hunts for cycles. C++ doesn't, so the cycle is yours to avoid. And a cycle doesn't need two objects: **one object holding a `shared_ptr` to itself is enough**.

## 3. How TensedNet Stores the Graph

(I explained this in detail in the [autograd blog](/blog/autograd-math), so here's the short version.)

Every operation like `a + b` creates a new tensor and records how to backpropagate through it. That record is a lambda stored in the output tensor's `backward_fn`, and the lambda needs to know three things: the two inputs, and the output itself (to read the gradient that arrived from above). The inputs are also stored in `parents`, so `backward()` can walk the graph.

## 4. The Bug

### 4.1. The code

This is `operator+` as it looked before the fix. Spot the problem:

```cpp
if (out.impl->requires_grad) {
    auto a = impl, b = other.impl, o = out.impl;
    o->parents = {a, b};
    o->backward_fn = [a, b, o]() {
        int64_t n = numel_of(o);
        const float* og = o->grad_storage->ptr.get();
        if (a->requires_grad) accumulate_grad(a, og, n); // d(a+b)/da = 1
        if (b->requires_grad) accumulate_grad(b, og, n); // d(a+b)/db = 1
    };
}
```

Look at the first line inside the `if`: `o = out.impl` makes `o` a **shared_ptr to the output tensor**, and then the lambda captures `o` by value. That lambda is then stored inside... the output tensor. So the output owns a function, which owns a pointer to the output.

### 4.2. Counting by hand

Let's say you run `Tensor loss = a + b;` and trace the counter of the output's `TensorImpl`:

```
 loss ---(+1)---> [ out ] ---owns---> [ backward_fn ] ---owns---> [ o ]
                    ^                                               |
                    +-------------------(+1)------------------------+
```

1. `make_impl` creates the output, and your variable `loss` points to it. Count = 1.
2. The lambda captures `o`. Count = 2.
3. Your loop iteration ends and `loss` goes out of scope. Count = 1.

The only thing left holding the output is the lambda, and the only thing holding the lambda is the output. Nobody outside can reach either of them, but the counter says 1, so nobody frees them. And since the lambda also holds `a` and `b` (and `parents` holds them too), the **entire graph behind it** stays alive: every intermediate tensor, its data, and its gradient.

Why did nothing look wrong? Because the numbers were right. The forward pass, the backward pass, the gradients, all correct. A leak never changes the answer, it only changes how long you can keep asking.

## 5. Catching It

I found it by staring at that lambda for too long, but I wanted proof. Here are three ways to catch it, from "obvious" to "surgical". All of these ran on the exact commit before the fix.

### 5.1. Watch the memory

A fake training loop: build a graph, run backward, throw it all away, repeat. A `512 x 512` float tensor is exactly 1 MB, so the numbers are easy to read:

```cpp
// pretend training loop: build graph, backward, throw it away, repeat
#include "tensednet/tensor.h"
#include <cstdio>
#include <fstream>
#include <string>
using tensednet::Tensor;

static long rss_mb() {
    std::ifstream f("/proc/self/status");
    std::string line;
    while (std::getline(f, line))
        if (line.rfind("VmRSS:", 0) == 0) return std::stol(line.substr(6)) / 1024;
    return -1;
}

int main() {
    Tensor w = Tensor::rand({512, 512}, true);
    Tensor x = Tensor::rand({512, 512});
    std::printf("start        : %ld MB\n", rss_mb());
    for (int i = 1; i <= 100; ++i) {
        Tensor loss = ((x * w) + w).relu().mean();
        loss.backward();
        w.zero_grad();
        if (i % 25 == 0) std::printf("after %3d it : %ld MB\n", i, rss_mb());
    }
}
```

Before the fix:

```
start        : 5 MB
after  25 it : 156 MB
after  50 it : 306 MB
after  75 it : 456 MB
after 100 it : 606 MB
```

After the fix:

```
start        : 5 MB
after  25 it : 11 MB
after  50 it : 12 MB
after  75 it : 11 MB
after 100 it : 13 MB
```

Roughly 6 MB per iteration, and the math checks out: three intermediate tensors (`x * w`, `+ w` and `relu`), each with 1 MB of data and 1 MB of gradient. Everything except the weights was being kept forever. With a real model, a real dataset and a few thousand iterations, you get an out-of-memory error at 3 AM.

### 5.2. Plant a spy (weak_ptr)

A `weak_ptr` watches an object without keeping it alive, and it can tell you if the object is gone. So we can ask a very direct question: *after the graph goes out of scope, is it actually dead?*

```cpp
// the graph is out of scope, is it actually dead?
#include "tensednet/tensor.h"
#include <cstdio>
#include <memory>
using tensednet::Tensor;
int main() {
    Tensor w = Tensor::rand({4}, true);
    std::weak_ptr<tensednet::TensorImpl> spy;
    {
        Tensor loss = (w * w).mean();
        loss.backward();
        spy = loss.impl;
        std::printf("inside scope  : use_count = %ld\n", spy.use_count());
    }
    std::printf("after scope   : use_count = %ld, expired = %s\n", spy.use_count(), spy.expired() ? "yes" : "no");
}
```

Before the fix:

```
inside scope  : use_count = 2
after scope   : use_count = 1, expired = no
```

After the fix:

```
inside scope  : use_count = 1
after scope   : use_count = 0, expired = yes
```

There it is: the count is 2 inside the scope (your variable plus the lambda) and the lambda's copy refuses to leave afterwards. In the fixed version it goes 1 and then 0, and the object is dead. I like this one because it needs no tools, and it works nicely as a unit test.

### 5.3. Let a sanitizer do it

The lazy and most powerful option is compiling with `-fsanitize=address`, which turns on AddressSanitizer along with LeakSanitizer. When the program exits, it checks for heap memory that nobody can reach anymore:

```bash
g++ -std=c++17 -g -fsanitize=address -Icore/include spy.cpp core/src/tensor.cpp -o spy
./spy
```

For that tiny 4-element example, it ended with:

```
==545==ERROR: LeakSanitizer: detected memory leaks
SUMMARY: AddressSanitizer: 1128 byte(s) leaked in 29 allocation(s).
```

That's 29 leaked allocations from a program that creates three tensors. (The full report also prints a stack trace for each allocation, which tells you exactly where it was created. Very handy, a little loud.) On the fixed version it prints nothing at all, and silence is the sound of a working program.

## 6. The Fix

### 6.1. What I did

The lambda doesn't need to *own* the output, it only needs to *look* at it. So the fix is to capture a raw pointer instead:

```diff
-   auto a = impl, b = other.impl, o = out.impl;
+   auto a = impl, b = other.impl;
+   // raw pointer on purpose, o owns this lambda so a shared_ptr here would never die
+   TensorImpl* o = out.impl.get();
```

Raw pointers make people nervous, so let's check if it's safe. A dangling pointer needs the pointee to die *while* the lambda is still alive. But the lambda lives inside `o->backward_fn`, so when the output dies, the lambda dies with it. The lambda can't outlive the thing it points to. The only way to break this is to copy the `std::function` out of the tensor and keep it somewhere else, which the code never does.

The inputs `a` and `b` stay as `shared_ptr`, since the output really does need to keep them alive until the backward pass.

(I also had to change the tiny `numel_of` helper to take a raw pointer, otherwise the compiler asks very politely for a `shared_ptr` that I no longer have.)

### 6.2. Other ways to do it

**Option A: capture a `weak_ptr`.** Safe by construction, but every backward call has to upgrade it first, and handle the "what if it's gone" case that can never really happen here.

```cpp
std::weak_ptr<TensorImpl> o = out.impl;
out.impl->backward_fn = [a, b, o]() {
    auto self = o.lock();   // might be null
    if (!self) return;
    // ... same as before, using self
};
```

**Option B: pass the node in as an argument.** No capture at all, so no cycle is even possible. I think this is the cleanest design, and when I start refactoring it's what I'll probably move to.

```cpp
std::function<void(TensorImpl&)> backward_fn;   // in TensorImpl
// ...
node->backward_fn(*node);                       // in backward()
```

As far as I understand, frameworks like PyTorch go out of their way for the same reason: when an op needs to save its own output for the backward pass, it takes special care to avoid exactly this kind of loop.

I went with the raw pointer for v0.1.0 because it's a one-line change per op and every test already passed. Simple fix first, nicer design later.

## 7. Takeaways

1. **If something stores a callback, ask who owns the callback.** If the callback captures a `shared_ptr` to its own owner, you have a cycle.
2. **Passing tests doesn't mean no leaks.** Add a `weak_ptr` test that checks the graph really dies, it's about ten lines.
3. **Run your tests with `-fsanitize=address` once in a while.** It costs nothing, and it's the cheapest code review you'll ever get.
4. **Ownership should point one way.** Parents are owned by children (a child needs its parents to backpropagate). The child must never be owned by its own lambda. Draw the arrows, and if you find a loop, that's the bug.

Thanks for reading till the end, you absolute legend!  
No memory was harmed in the making of this fix (anymore). `(•̀ᴗ•́)و`  
Until next time, happy learning!
