# Blogging isn't really my forte, but I can sure write one at something related to my forte! - VintellX

import json
import os
from datetime import datetime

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
