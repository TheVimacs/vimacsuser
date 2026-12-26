# I keep PHP in my FLASK - VintellX
# Why the hell am I using Flask? I don't know. I'm not even a Web Developer by profession. xD

import os
import json
from datetime import date
from xml.sax.saxutils import escape
from flask import Flask, render_template, abort, url_for, Response, make_response, redirect
from markupsafe import Markup
from xdspotify import nowPlaying
from blogo import BASEDIR, load_json, load_blogs, find_blog, tags_count, iso_date, rfc822_date, related_blogs
from markdowno import md_to_html, prettify

SITE = "https://vintellx.com"
POSTSDIR = os.path.join(BASEDIR, 'templates/blogo')

app = Flask(__name__)
# /blog/ and /blog are the same page, not a 404 for the one with the slash
app.url_map.strict_slashes = False

# static files used to be re-checked on every visit. fonts never change (a year), css/js/pictures get a day
def static_age(filename):
    return 31536000 if filename and filename.startswith('fonts/') else 86400
app.get_send_file_max_age = static_age

# every template wants these, so they live here instead of 7 copy pastes. (the footer said 2025 in 2026, ouch)
@app.context_processor
def globalo():
    year = date.today().year
    return dict(site=SITE, years="2025" if year == 2025 else f"2025 - {year}")

@app.errorhandler(404)
def nothere(e):
    return render_template('404.html'), 404

# '/' is the only real home. /about and /index used to share this function (and url_for picked /about, fun times), now they redirect, see oldhome()
@app.route('/')
def index():
    # blogs.json is newest first, so [0] is the latest. home shows it so the site doesn't look dead
    return render_template('index.html', latest=load_blogs()[0])

# the old addresses still work, but they send people (and google) to the one real home page
@app.route('/about')
@app.route('/index')
def oldhome():
    return redirect(url_for('index'), 301)

@app.route('/blog')
def blog():
    return render_template('blog.html', blogs=load_blogs(), tags=tags_count())

# a post is either a .md (new way, just write) or a .html (old way, my first three posts), md wins if both exist
# rendered once, redone only when I touch the file
postcacheo = {}

def post_body(blog_id):
    mdpath = os.path.join(POSTSDIR, f'{blog_id}.md')
    path = mdpath if os.path.exists(mdpath) else os.path.join(POSTSDIR, f'{blog_id}.html')
    mtime = os.path.getmtime(path)
    if blog_id not in postcacheo or postcacheo[blog_id][0] != mtime:
        if path == mdpath:
            with open(mdpath) as f:
                body, hasmath = md_to_html(f.read())
        else:
            body, hasmath = render_template(f'blogo/{blog_id}.html'), False  # these ones load MathJax themselves
        postcacheo[blog_id] = (mtime, Markup(prettify(body)), hasmath)
    return postcacheo[blog_id][1:]

@app.route('/blog/<blog_id>')
def blogo(blog_id):
    blog = find_blog(blog_id)
    if blog is None:
        abort(404)
    body, hasmath = post_body(blog_id)
    # blogs.json is newest first, so the one before me is newer and the one after is older
    allblogs = load_blogs()
    i = allblogs.index(blog)
    newer = allblogs[i - 1] if i > 0 else None
    older = allblogs[i + 1] if i + 1 < len(allblogs) else None
    # every post gets its own preview picture from makeog.py, the default one is the fallback for a post I forgot to draw
    ogimg = f'assets/og/{blog_id}.png'
    if not os.path.exists(os.path.join(BASEDIR, 'static', ogimg)):
        ogimg = 'assets/og/default.png'
    # for google, so my posts show up as posts and not as "some page"
    ldjson = json.dumps({
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": blog['title'],
        "description": blog['description'],
        "image": f"{SITE}/static/{ogimg}",
        "datePublished": iso_date(blog),
        "keywords": ", ".join(blog['info']['tags']),
        "url": f"{SITE}/blog/{blog_id}",
        "author": {"@type": "Person", "name": "Vinayak Pandey", "url": f"{SITE}/"},
        "mainEntityOfPage": f"{SITE}/blog/{blog_id}",
    }).replace('</', '<\\/')
    crumbs = json.dumps({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Blog", "item": f"{SITE}/blog"},
            {"@type": "ListItem", "position": 3, "name": blog['title']},
        ],
    }).replace('</', '<\\/')
    # "more like this" is parked until I have enough posts for it to say something new. to bring it back: uncomment the first line, delete the second
    # related = related_blogs(blog, skip=[p['id'] for p in (newer, older) if p])
    related = []
    return render_template('blogbase.html', body=body, hasmath=hasmath, title=blog['title'], description=blog['description'],
                           date=blog['info']['date'], readtime=blog['info']['readtime'],
                           tags=blog['info']['tags'], ldjson=ldjson, crumbs=crumbs, ogimg=ogimg, newer=newer, older=older,
                           related=related)

@app.route('/blog/tags/<tag>')
def blogTag(tag):
    tagged_blogs = [blog for blog in load_blogs() if tag in blog['info']['tags']]
    if not tagged_blogs:
        abort(404)
    return render_template('blogtag.html', blogs=tagged_blogs, tags=tags_count(), tagItem=tag, totalblogs=len(tagged_blogs))

@app.route('/pubkey')
def pubkey():
    # the key itself goes on the page as text (the old <embed> was tiny and phones just refused to show it)
    with open(os.path.join(BASEDIR, 'static/assets/pubkey/VintellX-PubKey.txt')) as f:
        return render_template('pubkey.html', key=f.read().strip())

@app.route('/projects')
def projects():
    data = load_json(os.path.join(BASEDIR, 'static/assets/projects.json'))
    web = github = youtube = paper = 0
    for project in data:
        links = project.get('links', {})
        paper += bool(project.get('paper'))
        web += bool(links.get('web'))
        github += bool(links.get('github'))
        youtube += bool(links.get('youtube'))
    return render_template('projects.html', projects=data, total=web + github + youtube + paper,
                           github=github, web=web, youtube=youtube, paper=paper)

# never cached by the browser or whatever sits in front of the site, a "now playing" that's an hour old is a lie
def nocache(html):
    resp = make_response(html)
    resp.headers['Cache-Control'] = 'no-store'
    return resp

@app.route('/spotify')
def spotify():
    return nocache(render_template('spotify.html', song=nowPlaying()))

# just the song part, that's what the page asks for every 15s
@app.route('/spotify/now')
def spotifyNow():
    return nocache(render_template('spotify_now.html', song=nowPlaying()))

@app.route('/robots.txt')
def robots():
    return Response(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n", mimetype='text/plain')

@app.route('/sitemap.xml')
def sitemap():
    # (path, lastmod), only blogs have a date, the rest of the pages are whenever I feel like it
    urls = [(url_for(page), None) for page in ('index', 'projects', 'pubkey', 'blog', 'spotify')]
    urls += [(url_for('blogo', blog_id=blog['id']), iso_date(blog)) for blog in load_blogs()]
    # tags with one post are noindex (see blogtag.html), so they stay out of the sitemap too
    urls += [(url_for('blogTag', tag=tagItem), None) for tagItem, n in tags_count().items() if n > 1]

    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for path, lastmod in urls:
        xml += f'  <url><loc>{SITE}{path}</loc>'
        if lastmod:
            xml += f'<lastmod>{lastmod}</lastmod>'
        xml += '</url>\n'
    return Response(xml + '</urlset>\n', mimetype='application/xml')

# rss for the people who still have a feed reader (respect). only title + description go in, the full post is one click away
@app.route('/feed.xml')
def feed():
    blogs = load_blogs()
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n<channel>\n'
    xml += '  <title>VintellX | Blog</title>\n'
    xml += f'  <link>{SITE}{url_for("blog")}</link>\n'
    xml += '  <description>Machine learning, math and systems posts by Vinayak Pandey (VintellX).</description>\n'
    xml += '  <language>en</language>\n'
    xml += f'  <atom:link href="{SITE}{url_for("feed")}" rel="self" type="application/rss+xml"/>\n'
    if blogs:
        xml += f'  <lastBuildDate>{rfc822_date(blogs[0])}</lastBuildDate>\n'
    for blog in blogs:
        link = f'{SITE}{url_for("blogo", blog_id=blog["id"])}'
        xml += '  <item>\n'
        xml += f'    <title>{escape(blog["title"])}</title>\n'
        xml += f'    <link>{escape(link)}</link>\n'
        xml += f'    <guid isPermaLink="true">{escape(link)}</guid>\n'
        xml += f'    <pubDate>{rfc822_date(blog)}</pubDate>\n'
        xml += f'    <description>{escape(blog["description"])}</description>\n'
        for tagItem in blog['info']['tags']:
            xml += f'    <category>{escape(tagItem)}</category>\n'
        xml += '  </item>\n'
    return Response(xml + '</channel>\n</rss>\n', mimetype='application/rss+xml')

if __name__ == '__main__':
    app.run(debug=True)
