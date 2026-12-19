# I think I might not be on the right track, but I love listening to HOT SINGLES on Spotify. - VintellX
import os
import time
import requests
from base64 import b64encode

spotifyRefreshTokeno = os.environ.get("SPOTIFY_REFRESH_TOKEN")
currentlyPlayingURL = "https://api.spotify.com/v1/me/player/currently-playing"
recentlyPlayedURL = "https://api.spotify.com/v1/me/player/recently-played?limit=1"
spotifyTokeno = ""
refreshTokenURL = "https://accounts.spotify.com/api/token"
SPOTIFY_CLIENT_ID = os.environ.get("SPOTIFY_CLIENT_ID")
SPOTIFY_SECRET_ID = os.environ.get("SPOTIFY_SECRET_ID")

# spotify being slow shouldn't take my whole website down with it
TIMEOUTO = 5
# everyone hitting /spotify should not mean everyone hitting spotify
CACHETIME = 30
cacheo = {"when": 0, "xd": None}

def getAuth():
    return b64encode(f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_SECRET_ID}".encode()).decode(
        "ascii"
    )

def refreshToken():
    data = {
        "grant_type": "refresh_token",
        "refresh_token": spotifyRefreshTokeno,
    }

    headers = {"Authorization": "Basic {}".format(getAuth())}
    response = requests.post(
        refreshTokenURL, data=data, headers=headers, timeout=TIMEOUTO).json()

    try:
        return response["access_token"]
    except KeyError:
        raise KeyError(str(response))

def fetchresp(url):
    global spotifyTokeno

    if (spotifyTokeno == ""):
        spotifyTokeno = refreshToken()

    response = requests.get(
        url, headers={"Authorization": f"Bearer {spotifyTokeno}"}, timeout=TIMEOUTO)

    if response.status_code == 401:
        # token expired (they last an hour and I always forget that), get a new one and go again
        spotifyTokeno = refreshToken()
        response = requests.get(
            url, headers={"Authorization": f"Bearer {spotifyTokeno}"}, timeout=TIMEOUTO)

    if response.status_code == 204:
        raise Exception(f"{url} returned nothing.")
    response.raise_for_status()
    return response.json()

def ms2time(xd):
    xd = int(xd)
    seconds = int((xd/1000)%60)
    minutes = int((xd/(1000*60))%60)
    hours = int((xd/(1000*60*60))%24)
    if hours == 0:
        return f"{minutes:02d}:{seconds:02d}"
    else:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

class Vinify:
    def __init__(self):
        self.data = None
        try:
            self.data = fetchresp(currentlyPlayingURL)
        except Exception:
            # nothing playing (204) or spotify being spotify, peek at the history instead
            try:
                self.data = fetchresp(recentlyPlayedURL)
            except Exception:
                pass

    def fetchplaying(self):
        data = self.data
        if data is None:
            return {'status': "down"}

        if "items" in data:
            # this one is the history json
            if not data["items"]:
                return {'status': "not_playing"}
            item = data["items"][0]["track"]
            xdstatus = "last_played"
        elif data.get("currently_playing_type") != 'track':
            # podcasts, and ads too if I'm on a bad day
            return {'status': "episode"}
        else:
            item = data["item"]
            xdstatus = "is_playing" if data.get("is_playing") else "last_played"

        artist = item["artists"][0]
        images = item["album"]["images"]
        # 0 is the huge one, 1 is the medium one that I actually want
        image = images[1]["url"] if len(images) > 1 else (images[0]["url"] if images else None)
        return {
            'status': xdstatus,
            'song': item["name"],
            'artist': artist["name"],
            'image': image,
            'duration': ms2time(item["duration_ms"]),
            'songLink': item["external_urls"]["spotify"],
            'artistLink': artist["external_urls"]["spotify"],
        }

def nowPlaying():
    if time.time() - cacheo["when"] > CACHETIME:
        cacheo["xd"] = Vinify().fetchplaying()
        cacheo["when"] = time.time()
    return cacheo["xd"]
