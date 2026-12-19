<!--
  how to write a new post (future me, read this before you break something again):
  1. copy this file to templates/blogo/<id>.md  (the id is the one you put in blogs.json)
  2. add the post to static/assets/blogs/blogs.json, newest on top
  3. the title comes from blogs.json, so no single # in here
  4. ##  = section,  ###  = subsection,  ####  = subsubsection. the toc builds itself from them
  5. files starting with _ are ignored, this one is just a cheat sheet
-->

## 1. Introduction

Normal paragraphs are just paragraphs. **Bold**, *italic*, `inline code` and [links](https://vintellx.com) all work, and "smart quotes" -- plus dashes --- get prettified for free.

Math goes in `\( \)` for inline and `$$ $$` for display (write those delimiters inside backticks when you're *talking about* them, or they turn into math), and markdown won't touch the underscores and stars in it, like \( h_t = \tanh(W_h h_{t-1} + W_x x_t) \) here:

$$ \frac{\partial L}{\partial h_t} = \prod_{k=t+1}^{T} D_k W_h $$

A post without any math doesn't load MathJax at all.

## 2. Code

Put the language after the three backticks and you get colours, a language label and a copy button:

```cpp
// raw pointer on purpose, o owns this lambda so a shared_ptr here would never die
TensorImpl* o = out.impl.get();
o->backward_fn = [a, b, o]() {
    const float* og = o->grad_storage->ptr.get();
    accumulate_grad(a, og, numel_of(o));
};
```

```python
def sigmoid(x):
    return 1 / (1 + np.exp(-x))
```

No language (diagrams, program output) means a plain box with no copy button:

```
x --\
     (@) -- p --\
W --/            (+) -- s
```

### 2.1. A subsection

Lists, quotes and tables work too.

- first thing
- second thing
    - nested thing

1. one
2. two

> a quote, for when someone smarter than me said it better

| layer  | params |
|--------|--------|
| Linear | 200    |
| ReLU   | 0      |

#### 2.1.1. A subsubsection

That's all of it. Go write something.
