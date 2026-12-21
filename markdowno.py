# Markdown in, blog post out. Because writing <p class="texto blogTexto"> 400 times was not my best idea - VintellX

import html
import os
import re
import struct
import markdown
from markdown.preprocessors import Preprocessor
from markdown.extensions import Extension
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name
from pygments.util import ClassNotFound
from blogo import BASEDIR

# what the label above a code block says. anything not in here just gets .upper()'d
LANGNAMES = {'cpp': 'C++', 'c++': 'C++', 'python': 'Python', 'py': 'Python', 'bash': 'Bash', 'sh': 'Bash',
             'diff': 'Diff', 'js': 'JavaScript', 'json': 'JSON', 'cmake': 'CMake'}

# \( inline \), \[ display \] and $$ display $$. NOT single $, I write "$5" far too often to let that go wrong.
# the first alternative eats `code spans` whole so a \( inside backticks is left alone
MATHO = re.compile(r'(`[^`\n]*`)|(\$\$.+?\$\$|\\\[.+?\\\]|\\\(.+?\\\))', re.S)

class MathProtector(Preprocessor):
    # markdown loves eating _ and * and \\, which is exactly what LaTeX is made of.
    # so the math goes into the stash and MathJax gets it back untouched at the very end
    def run(self, lines):
        self.md.hasmath = False

        def stashit(m):
            if m.group(1):
                return m.group(1)
            self.md.hasmath = True
            return self.md.htmlStash.store(html.escape(m.group(2), quote=False))

        return MATHO.sub(stashit, '\n'.join(lines)).split('\n')

class MathExtension(Extension):
    def extendMarkdown(self, md):
        # 20 = after fenced code blocks are stashed (25), so math inside a code block stays code
        md.preprocessors.register(MathProtector(md), 'mathprotect', 20)

def highlight_code(code, lang):
    try:
        lexer = get_lexer_by_name(lang, stripnl=False)
    except ClassNotFound:
        return html.escape(code)
    return highlight(code, lexer, HtmlFormatter(nowrap=True))

CODEO = re.compile(r'<pre>\s*<code class="language-([\w+#-]+)">(.*?)</code>\s*</pre>', re.S)

def codebox(m):
    lang, code = m.group(1), html.unescape(m.group(2))
    label = LANGNAMES.get(lang, lang.upper())
    return ('<div class="codebox"><div class="codebar"><span class="codelang">' + label + '</span>'
            '<button type="button" class="copybtn">copy</button></div>'
            f'<pre><code class="language-{lang}">' + highlight_code(code, lang) + '</code></pre></div>')

# so the page doesn't jump around while an image loads, I need width and height on every <img>. reading them from the file header keeps pillow off the server
def imgsize(src):
    if not src.startswith('/static/'):
        return None
    try:
        with open(os.path.join(BASEDIR, src.lstrip('/')), 'rb') as f:
            head = f.read(26)
            if head[:8] == b'\x89PNG\r\n\x1a\n':
                return struct.unpack('>II', head[16:24])
            if head[:2] == b'\xff\xd8':   # jpeg: hop from marker to marker until the one that holds the size
                f.seek(2)
                while True:
                    marker, size = struct.unpack('>xBH', f.read(4))
                    if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                        h, w = struct.unpack('>xHH', f.read(5))
                        return w, h
                    f.seek(size - 2, 1)
    except (OSError, struct.error):
        pass
    return None

def sizedimg(m):
    tag = m.group(0)
    if ' width=' in tag:
        return tag
    size = imgsize(m.group(1))
    dims = f' width="{size[0]}" height="{size[1]}"' if size else ''
    return tag[:-1].rstrip('/ ') + f'{dims} loading="lazy" decoding="async">'

def prettify(body):
    # old posts and new posts both end up here, so they look the same
    body = CODEO.sub(codebox, body)
    # tables and wide stuff would otherwise break the layout on phones
    body = re.sub(r'<img [^>]*?src="([^"]+)"[^>]*>', sizedimg, body)
    body = body.replace('<table>', '<div class="tablebox"><table>').replace('</table>', '</table></div>')
    return body

def md_to_html(text):
    md = markdown.Markdown(
        extensions=['fenced_code', 'tables', 'toc', 'sane_lists', 'smarty', MathExtension()],
        extension_configs={'fenced_code': {'lang_prefix': 'language-'}, 'toc': {'toc_depth': '2-4'}},
    )
    # my notes-to-self in <!-- --> shouldn't end up in view-source. code blocks are escaped by now so only real comments match
    body = re.sub(r'<!--.*?-->', '', md.convert(text), flags=re.S)
    # ## is a section, ### a subsection, #### a subsubsection. a single # is the title and that comes from blogs.json
    body = re.sub(r'<h([2-4]) id="', lambda m: f'<h{m.group(1)} class="subHead-{int(m.group(1)) - 1}" id="', body)
    body = body.replace('<p>', '<p class="texto blogTexto">')
    return '<div class="md">' + body + '</div>', md.hasmath
