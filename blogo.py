# Blogging isn't really my forte, but I can sure write one at something related to my forte! - VintellX

import json
import os
from datetime import datetime, timezone
from email.utils import format_datetime

# paths come from where this file lives, not from wherever gunicorn decides to wake up
BASEDIR = os.path.dirname(os.path.abspath(__file__))
BLOGSJSON = os.path.join(BASEDIR, 'static/assets/blogs/blogs.json')

# json gets re-read only when I touch it, so no restarting the server for every typo fix
jsonCacheo = {}

def load_json(path):
    mtime = os.path.getmtime(path)
    if path not in jsonCacheo or jsonCacheo[path][0] != mtime:
        with open(path) as json_file:
            jsonCacheo[path] = (mtime, json.load(json_file))
    return jsonCacheo[path][1]

def load_blogs():
    return load_json(BLOGSJSON)

def find_blog(blog_id):
    for blog in load_blogs():
        if blog['id'] == blog_id:
            return blog
    return None

def tags_count():
    MyBigDic = {}
    for blog in load_blogs():
        for tagItem in blog['info']['tags']:
            MyBigDic[tagItem] = MyBigDic.get(tagItem, 0) + 1
    return MyBigDic

# "July 26, 2026" is for humans, sitemaps and google want 2026-07-26
def iso_date(blog):
    return datetime.strptime(blog['info']['date'], '%B %d, %Y').date().isoformat()

# and rss readers want the email style "Sun, 26 Jul 2026 00:00:00 +0000", because of course they do
def rfc822_date(blog):
    day = datetime.strptime(blog['info']['date'], '%B %d, %Y').replace(tzinfo=timezone.utc)
    return format_datetime(day)

# other posts that share tags with this one, most shared tags first. ties go to the newer post since blogs.json is newest first
# skip is for the posts already sitting in the newer/older links, no point showing the same title twice
def related_blogs(blog, skip=(), limit=3):
    mine = set(blog['info']['tags'])
    scored = []
    for other in load_blogs():
        if other['id'] == blog['id'] or other['id'] in skip:
            continue
        shared = [tagItem for tagItem in other['info']['tags'] if tagItem in mine]
        if shared:
            scored.append((other, shared))
    scored.sort(key=lambda pair: len(pair[1]), reverse=True)   # sort is stable, so newest stays first on ties
    return scored[:limit]
