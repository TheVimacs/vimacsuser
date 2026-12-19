# I think I might not be on the right track, but I love listening to HOT SINGLES on Spotify. - VintellX
import logging
import os
import time
import requests
from base64 import b64encode

log = logging.getLogger("xdspotify")

spotifyRefreshTokeno = os.environ.get("SPOTIFY_REFRESH_TOKEN")
currentlyPlayingURL = "https://api.spotify.com/v1/me/player/currently-playing"
recentlyPlayedURL = "https://api.spotify.com/v1/me/player/recently-played?limit=1"
spotifyTokeno = ""
refreshTokenURL = "https://accounts.spotify.com/api/token"
SPOTIFY_CLIENT_ID = os.environ.get("SPOTIFY_CLIENT_ID")
SPOTIFY_SECRET_ID = os.environ.get("SPOTIFY_SECRET_ID")

# spotify being slow shouldn't take my whole website down with it
TIMEOUTO = 5
# short on purpose, the page asks again every 15s and I want it to follow my songs, but a bunch of visitors shouldn't mean a bunch of spotify calls
CACHETIME = 10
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
        # spotify says why in here (invalid_client = wrong id/secret, invalid_grant = dead refresh token). no secrets in it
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
        return None  # nothing playing, that's not an error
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
            if self.data is None:
                # nothing playing, peek at the history. it only decides what the page says, never shows an old song
                self.data = fetchresp(recentlyPlayedURL)
        except Exception:
            # the page just says I'm not listening (same as before), but the reason lands in the server logs so I can actually find it
            log.exception("spotify call failed")

    def fetchplaying(self):
        data = self.data
        # no data, or the history json (it has "items", the playing one doesn't) = not listening
        if not data or "items" in data or "is_playing" not in data:
            return {'status': "not_playing"}
        if data.get("currently_playing_type") != 'track' or not data.get("item"):
            # podcasts, and ads too if I'm on a bad day
            return {'status': "episode"}

        item = data["item"]
        artist = item["artists"][0]
        images = item["album"]["images"]
        # 0 is the huge one, 1 is the medium one that I actually want
        image = images[1]["url"] if len(images) > 1 else (images[0]["url"] if images else None)
        return {
            'status': "is_playing",
            'playing': bool(data["is_playing"]),  # paused still shows the song, like it always did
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

if __name__ == "__main__":
    # `python xdspotify.py` on the server (with the env vars set) tells me in 2 seconds if spotify is working and if not, why
    logging.basicConfig(level=logging.INFO)
    print(Vinify().fetchplaying())
