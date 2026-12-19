## 1. Introduction

Training a neural network is basically asking every single weight, "hey, if I nudge you a little, does the loss go up or down?" and then nudging it the other way. That "how much does the loss change" thing is the gradient.

You can derive gradients by hand (I did that for LSTMs, and my notebook still hasn't forgiven me). But the moment you change one layer, you get to derive everything again. No thanks. **Autograd** is the trick where the program remembers every operation you did, and then walks backwards through them applying the chain rule for you.

In this blog we'll build that idea from scratch, do the math for each operation, and then see how it actually works inside [TensedNet](https://github.com/tensednet/tensednet), the deep learning framework I'm writing in C++ with Python bindings.

## 2. The Math You Need (not much, promise)

### 2.1. Derivatives, the nudge test

The derivative of \( f \) at \( x \) tells you how much the output moves when you poke the input:
$$ f'(x) = \lim_{\epsilon \to 0} \frac{f(x+\epsilon) - f(x-\epsilon)}{2\epsilon} $$
Take \( f(x) = x^2 \) at \( x = 3 \). The derivative is \( 2x = 6 \), so nudging \( x \) by \( 0.001 \) moves the output by about \( 0.006 \).

You could train a network using just this formula, by poking every weight one at a time. It works, but a model with a million weights would need two million forward passes for a **single** update. You'd retire before it learns XOR. (The formula is still very useful for checking if your gradients are correct, and that's exactly what TensedNet's tests do.)

### 2.2. Chain Rule, the whole secret

If \( y = g(x) \) and \( L = f(y) \), then
$$ \frac{\partial L}{\partial x} = \frac{\partial L}{\partial y} \cdot \frac{\partial y}{\partial x} $$
Read it like this: how much \( x \) affects \( L \) = how much \( y \) affects \( L \), times how much \( x \) affects \( y \).

And if \( x \) reaches \( L \) through more than one path, say through \( y_1 \) and \( y_2 \), you **add them up**:
$$ \frac{\partial L}{\partial x} = \frac{\partial L}{\partial y_1}\frac{\partial y_1}{\partial x} + \frac{\partial L}{\partial y_2}\frac{\partial y_2}{\partial x} $$
Keep this \( + \) in your head, it shows up in the code later as a very important `+=`.

## 3. Computational Graphs

Let's take one tiny neuron with a squared error loss:
$$ L = \big(\text{relu}(xW + b) - y\big)^2 $$
Every operation becomes a node, and the arrows show who was made from whom:

```
x --\
     (@) -- p --\
W --/            (+) -- s -- (relu) -- pred --\
          b ----/                              (-) -- diff -- (diff * diff) -- L
                                          y --/
```

### 3.1. Forward Pass

Put in some numbers: \( x = [1, 2] \), \( W = [0.5, 1.0]^\top \), \( b = 0.5 \) and \( y = 1 \). Then just compute left to right:
$$
\begin{aligned}
p &= xW = 1(0.5) + 2(1.0) = 2.5 \\
s &= p + b = 3 \\
\text{pred} &= \text{relu}(s) = 3 \\
\text{diff} &= \text{pred} - y = 2 \\
L &= \text{diff}^2 = 4
\end{aligned}
$$

### 3.2. Backward Pass

Now go right to left. We start with \( \frac{\partial L}{\partial L} = 1 \) (the loss affects itself exactly as much as itself, deep stuff).

\( L = \text{diff} \cdot \text{diff} \), so `diff` is used **twice**. Each use sends back \( 1 \cdot \text{diff} = 2 \), and we add them:
$$ \frac{\partial L}{\partial \text{diff}} = 2 + 2 = 4 $$
Which is just \( 2 \cdot \text{diff} \), good old power rule. The rest is passing the message backwards:
$$
\begin{aligned}
\frac{\partial L}{\partial \text{pred}} &= 4 \cdot 1 = 4 \\
\frac{\partial L}{\partial s} &= 4 \cdot \mathbb{1}[s > 0] = 4 \\
\frac{\partial L}{\partial b} &= 4, \qquad \frac{\partial L}{\partial p} = 4 \\
\frac{\partial L}{\partial W} &= x^\top \cdot 4 = \begin{bmatrix} 4 \\ 8 \end{bmatrix}
\end{aligned}
$$
Notice that no node needs to know what the whole network looks like. Each one only takes the gradient coming from above, multiplies it with its own **local derivative**, and hands it to its parents. That's it, that's autograd. `:D`

This right-to-left style is called **reverse mode** autodiff. We have tons of inputs (weights) and one output (loss), so one backward pass gives us *every* gradient at once. Compare that with two million forward passes.

## 4. Local Gradients of Every Op

So if every op knows its own backward rule, we can chain them however we like. Let \( G = \frac{\partial L}{\partial C} \) be the gradient arriving at the output \( C \). Here is everything TensedNet v0.1.0 can do.

### 4.1. Element wise: add, subtract, multiply

$$
\begin{aligned}
C = A + B &\Rightarrow \delta A = G, &\quad \delta B = G \\
C = A - B &\Rightarrow \delta A = G, &\quad \delta B = -G \\
C = A \odot B &\Rightarrow \delta A = G \odot B, &\quad \delta B = G \odot A
\end{aligned}
$$
Here \( \delta A \) means \( \frac{\partial L}{\partial A} \), and \( \odot \) is elementwise multiplication.

### 4.2. Broadcasting

When you add a bias of shape \( (d) \) to a batch of shape \( (N, d) \), the same bias gets copied to all \( N \) rows. So it reaches the loss through \( N \) paths, and from 2.2 you already know what to do: add them up.
$$ \frac{\partial L}{\partial b_j} = \sum_{i=1}^{N} G_{ij} $$
Forget this and your gradient has the wrong shape, which is the friendly version of the bug.

### 4.3. Matrix Multiplication

This one looks scary but isn't. With \( C = AB \), one element of the output is
$$ C_{ij} = \sum_{k} A_{ik} B_{kj} $$
So \( A_{ik} \) only touches row \( i \) of \( C \), each time multiplied by \( B_{kj} \). Chain rule, summing over all the places it touched:
$$ \frac{\partial L}{\partial A_{ik}} = \sum_j G_{ij} B_{kj} = (G B^\top)_{ik} $$
Do the same for \( B \) and we get:
$$\boxed{\; \delta A = G B^\top, \qquad \delta B = A^\top G \;}$$
`:?` Can't remember which side gets the transpose? Just check the shapes. If \( A \) is \( (M, K) \) and \( B \) is \( (K, N) \), then \( G \) is \( (M, N) \), and there's only one way to get \( (M, K) \) out of \( G \) and \( B \).

### 4.4. ReLU, Sum and Mean

$$
\begin{aligned}
C = \text{relu}(A) &\Rightarrow \delta A = G \odot \mathbb{1}[A > 0] \\
c = \sum_{i=1}^{n} A_i &\Rightarrow \delta A_i = g \\
c = \frac{1}{n}\sum_{i=1}^{n} A_i &\Rightarrow \delta A_i = \frac{g}{n}
\end{aligned}
$$
ReLU is a bouncer: positive values let the gradient through, everyone else gets nothing.

## 5. How TensedNet Does It

Enough theory, let's open the C++. The plan is simple: while doing the forward pass, every output tensor writes down who its parents are and how to send gradients back to them.

### 5.1. What a tensor remembers

A `Tensor` is just a thin handle to a `TensorImpl`, where the real stuff lives:

```cpp
struct TensorImpl {
    std::shared_ptr<Storage> storage;
    int64_t offset{0};
    std::vector<int64_t> shape;
    std::vector<int64_t> strides;

    bool requires_grad{false};
    std::shared_ptr<Storage> grad_storage; // grads are just floats, no need for a whole tensor

    std::function<void()> backward_fn;

    std::vector<std::shared_ptr<TensorImpl>> parents;

    TensorImpl() = default;
};
```

`storage` holds the numbers, `grad_storage` holds \( \frac{\partial L}{\partial \text{this}} \) (created only when needed), `parents` are the edges of the graph, and `backward_fn` is the local backward rule from section 4, saved as a lambda. There's no separate graph object, the tensors *are* the graph.

### 5.2. Recording an operation

`+`, `-` and `*` are the same thing wearing different hats, so all three go through one `binary_op`. Each of them only supplies the op and its two local derivatives:

```cpp
Tensor Tensor::operator*(const Tensor& other) const {
    return binary_op(*this, other,
        [](float a, float b) { return a * b; },
        [](float, float b) { return b; },    // d(ab)/da = b
        [](float a, float) { return a; });   // d(ab)/db = a
}
```

And inside `binary_op`, after computing the output, we record the backward rule:

```cpp
if (out.requires_grad()) {
    auto a = x.impl, b = y.impl;
    // raw pointer on purpose, o owns this lambda so a shared_ptr here would never die (memory leak arc)
    TensorImpl* o = out.impl.get();
    o->parents = {a, b};
    o->backward_fn = [a, b, o, ia, ib, da, db]() {
        const float* og = o->grad_storage->ptr.get();
        const float* ad = a->storage->ptr.get() + a->offset;
        const float* bd = b->storage->ptr.get() + b->offset;
        int64_t n = (int64_t)ia.size();
        // if something was broadcasted its grads pile up in the same slot
        if (a->requires_grad) {
            std::vector<float> contrib(numel_from_shape(a->shape), 0.0f);
            for (int64_t i = 0; i < n; ++i) contrib[ia[i]] += og[i] * da(ad[ia[i]], bd[ib[i]]);
            accumulate_grad(a, contrib.data(), (int64_t)contrib.size());
        }
        if (b->requires_grad) {
            std::vector<float> contrib(numel_from_shape(b->shape), 0.0f);
            for (int64_t i = 0; i < n; ++i) contrib[ib[i]] += og[i] * db(ad[ia[i]], bd[ib[i]]);
            accumulate_grad(b, contrib.data(), (int64_t)contrib.size());
        }
    };
}
```

`ia` and `ib` answer "which element of the input made this element of the output?". For broadcasted dimensions many outputs point to the same input, so `contrib[ia[i]] +=` is exactly the sum from 4.2, for free.

Also see that `o` is a raw pointer. The output owns this lambda, so if the lambda also held a `shared_ptr` to the output, they'd keep each other alive forever. Very romantic, very memory leak.

### 5.3. Accumulating gradients

Remember the \( + \) from 2.2? Here it is:

```cpp
static void accumulate_grad(const std::shared_ptr<TensorImpl>& node, const float* contrib, int64_t count) {
    if (!node->grad_storage) node->grad_storage = std::make_shared<Storage>(count);
    float* g = node->grad_storage->ptr.get();
    for (int64_t i = 0; i < count; ++i) g[i] += contrib[i];
}
```

If this was `=` instead of `+=`, any tensor used twice would keep only the last gradient. Your model would still "train", just badly, and you'd blame the learning rate for three days.

### 5.4. backward()

There is one catch. A node must not send gradients to its parents until it has received gradients from **all** of its children. Otherwise it sends a half cooked value.

The fix is a **topological sort**: do a DFS over the parents, push a node only after all of its parents are pushed, and then walk that list in reverse.

```cpp
void Tensor::backward() {
    if (!impl->requires_grad)
        throw std::runtime_error("backward() on a tensor that doesn't require grad, nothing to do here");
    if (numel() != 1)
        throw std::runtime_error("backward() only works on a scalar loss, got " + shape_str());

    // build the grpah in topological order using dfs
    // this makes sure that before a node's backward_fn runs
    // every node that depnds on it has alr been added to node->grad
    std::vector<TensorImpl*> topo;
    std::unordered_set<TensorImpl*> visited;

    std::function<void(const std::shared_ptr<TensorImpl>&)> build =
        [&](const std::shared_ptr<TensorImpl>& t) {
            if (!t || visited.count(t.get())) return;
            visited.insert(t.get());
            for (auto& p : t->parents) build(p);
            topo.push_back(t.get());
        };
    build(impl);

    // wipe old grads of the in-between nodes, otherwise calling backward() twice double counts them
    // leafs keep theirs, thats what zero_grad is for
    for (auto* node : topo)
        if (node->backward_fn) node->grad_storage.reset();

    // start this tensor's grad with 1s (dL/dL = 1)
    impl->grad_storage = std::make_shared<Storage>(numel());
    std::fill(impl->grad_storage->ptr.get(), impl->grad_storage->ptr.get() + numel(), 1.0f);

    for (auto it = topo.rbegin(); it != topo.rend(); ++it) {
        if ((*it)->backward_fn) (*it)->backward_fn();
    }
}
```

Two more things going on here:  

1. `backward()` only accepts a scalar, because "gradient of the loss" needs the loss to be one number.
2. Gradients of in-between nodes are wiped before every run, so calling it twice doesn't double count them. Leaf tensors (your weights) keep accumulating until you call `zero_grad()`.

## 6. Running It

Let's feed TensedNet the exact neuron from section 3 and see if it agrees with our hand math:

```python
import tensednet as tn

x = tn.Tensor([[1, 2]])
W = tn.Tensor([[0.5], [1.0]], requires_grad=True)
b = tn.Tensor([0.5], requires_grad=True)
y = tn.Tensor([[1]])

pred = (x @ W + b).relu()
diff = pred - y
loss = (diff * diff).mean()
loss.backward()

print("loss  :", loss.item())
print("W.grad:", W.grad.ravel())
print("b.grad:", b.grad)

# one step of gradient descent by hand
W.add_(W.grad, -0.1)
b.add_(b.grad, -0.1)
diff = (x @ W + b).relu() - y
print("new loss:", (diff * diff).mean().item())
```

Output:

```
loss  : 4.0
W.grad: [4. 8.]
b.grad: [4.]
new loss: 0.1600000262260437
```

Loss 4, gradients \( [4, 8] \) and \( 4 \), same as what we got by hand. And one step against the gradient already brings the loss way down. Lessgoo! :)

### 6.1. Training XOR

Stack a few layers, put it in a loop and you have a neural net learning XOR:

```python
import tensednet as tn
from tensednet import nn, optim

tn.manual_seed(42)

x = tn.Tensor([[0, 0], [0, 1], [1, 0], [1, 1]])
y = tn.Tensor([[0], [1], [1], [0]])

model = nn.Sequential(nn.Linear(2, 16), nn.ReLU(), nn.Linear(16, 1))
opt = optim.SGD(model.parameters(), lr=0.1)

for epoch in range(2000):
    loss = nn.mse_loss(model(x), y)
    opt.zero_grad()
    loss.backward()
    opt.step()

    if epoch % 200 == 0:
        print(f"epoch {epoch:4d}  loss {loss.item():.6f}")

print("predictions:", model(x).data.round(2).ravel())
```

The order matters: forward builds a fresh graph, `zero_grad()` clears the old weight gradients, `backward()` fills new ones and `step()` does \( w \leftarrow w - \eta \, \frac{\partial L}{\partial w} \). The update itself is not recorded in the graph, we don't want to backprop through our own optimizer (not today, at least).

## 7. What's Missing

It's v0.1.0, so let's be honest:  

- Gradients are plain floats and not tensors, so no higher order derivatives.
- The DFS is recursive, so a ridiculously deep graph could overflow the stack.
- There is no `no_grad` yet, so inference also builds a graph.
- If you modify a tensor in place between forward and backward, you get wrong gradients and no warning.

All of these are fun problems for later versions.

Thanks for reading till the end, you absolute legend!  
Your gradients have safely reached the first paragraph. `(•̀ᴗ•́)و`  
Until next time, happy learning!
