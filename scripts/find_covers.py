"""Find the front cover for every album in a library snapshot and plan the artwork writes.

usage: uv run --with pillow --with mutagen find_covers.py snapshot.json out-dir
       (DISCOGS_TOKEN=... in the environment adds Discogs as the last source)

Reads the snapshot from snapshot.js. For each album (album artist + album; compilations as "Various Artists") it tries
Deezer, Cover Art Archive (via a MusicBrainz release-group search), iTunes Search, then Discogs, and takes the first
source where artist AND album title match (case, accents and edition labels like "Remastered" ignored).
Writes out-dir/<n>.jpg, out-dir/covers.json (album -> source, file) and out-dir/art.tsv (persistentID <TAB> file) for
set_artwork.applescript. Songs whose embedded picture already looks the same (dHash distance <= 10 of 64) are left out
of art.tsv. Look at the covers before you apply them: a match can still be the wrong release.
Re-running skips albums already in covers.json.
"""
import io, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request
from PIL import Image

UA = {"User-Agent": "apple-music-scripting-skill/1.1 (local library cover lookup)"}
VA = {"va", "variousartists", "various"}


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c))


EDITION = r"\s*[\(\[][^)\]]*(?:remaster|deluxe|edition|expanded|anniversary|version|bonus)[^)\]]*[\)\]]"


def bare(s):  # "Nevermind (Remastered)" -> "Nevermind", for searching
    return re.sub(EDITION, "", s or "", flags=re.I).strip()


def norm(s):
    s = re.sub(EDITION, "", fold(s), flags=re.I)
    return re.sub(r"[\W_]", "", s.lower().replace("&", "and"))


def artist_ok(want, got):
    w, g = norm(want), norm(got)
    if w in VA:
        return g in VA
    return bool(w) and (w == g or w in g or g in w)


def fetch(url, tries=3):
    for _ in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(3)
        except Exception:
            time.sleep(3)
    return None


def js(url):
    b = fetch(url)
    try:
        return json.loads(b) if b else {}
    except ValueError:
        return {}


def deezer(artist, album):
    q = f'album:"{album}"' if norm(artist) in VA else f'artist:"{artist}" album:"{album}"'
    for x in js("https://api.deezer.com/search/album?" + urllib.parse.urlencode({"q": q, "limit": 15})).get("data", []):
        if norm(x.get("title")) == norm(album) and artist_ok(artist, x.get("artist", {}).get("name")) and x.get("cover_xl"):
            return x["cover_xl"]


def caa(artist, album):
    q = f'releasegroup:"{album}"' + ("" if norm(artist) in VA else f' AND artist:"{artist}"')
    time.sleep(1.1)  # MusicBrainz allows one request a second
    for x in js("https://musicbrainz.org/ws/2/release-group/?" + urllib.parse.urlencode({"query": q, "fmt": "json", "limit": 10})).get("release-groups", []):
        credit = "".join(c.get("name", "") + c.get("joinphrase", "") for c in x.get("artist-credit", []))
        if norm(x.get("title")) == norm(album) and artist_ok(artist, credit):
            return f"https://coverartarchive.org/release-group/{x['id']}/front-500"


def itunes(artist, album):
    term = f"{'' if norm(artist) in VA else artist} {album}".strip()
    d = js("https://itunes.apple.com/search?" + urllib.parse.urlencode({"term": term, "entity": "album", "limit": 15}))
    time.sleep(3)  # iTunes allows about 20 searches a minute
    for x in d.get("results", []):
        if norm(x.get("collectionName")) == norm(album) and artist_ok(artist, x.get("artistName")) and x.get("artworkUrl100"):
            return x["artworkUrl100"].replace("100x100bb", "1000x1000bb")


def discogs(artist, album):
    tok = os.environ.get("DISCOGS_TOKEN")
    if not tok:
        return None
    q = {"type": "release", "release_title": album, "per_page": 15, "token": tok}
    if norm(artist) not in VA:
        q["artist"] = artist
    time.sleep(1.2)  # 60 requests a minute with a token
    for x in js("https://api.discogs.com/database/search?" + urllib.parse.urlencode(q)).get("results", []):
        a, _, t = x.get("title", "").partition(" - ")
        if norm(t) == norm(album) and artist_ok(artist, a) and "spacer.gif" not in x.get("cover_image", "spacer.gif"):
            return x["cover_image"]


SOURCES = [("deezer", deezer), ("coverartarchive", caa), ("itunes", itunes), ("discogs", discogs)]


def image(data):
    try:
        return Image.open(io.BytesIO(data)).convert("RGB") if data else None
    except Exception:
        return None


def dhash(img):
    p = img.convert("L").resize((9, 8)).tobytes()
    return sum(1 << i for i in range(64) if p[(i // 8) * 9 + i % 8] > p[(i // 8) * 9 + i % 8 + 1])


def alike(a, b):
    return bin(dhash(a) ^ dhash(b)).count("1") <= 10


def embedded(path):
    """The picture already inside the file, or None (needs mutagen)."""
    try:
        import mutagen
        f = mutagen.File(path)
        tags = getattr(f, "tags", None) or {}
        for k in tags.keys():
            if k.startswith("APIC") or k == "covr":
                v = tags[k]
                return image(v.data if hasattr(v, "data") else bytes(v[0]))
        pics = getattr(f, "pictures", None)  # FLAC
        return image(pics[0].data) if pics else None
    except Exception:
        return None


def albums(snap):
    out = {}
    for i, pid in enumerate(snap["p"]):
        al = (snap["al"][i] or "").strip()
        if not al:
            continue
        comp = snap["c"][i] or norm(snap["aa"][i]) in VA
        artist = "Various Artists" if comp else (snap["aa"][i] or snap["ar"][i] or "").strip()
        out.setdefault(f"{artist}\t{al}", []).append(i)
    return out


def path_of(loc):
    return urllib.parse.unquote(loc[7:]) if loc.startswith("file://") else loc


def main(snap_path, outdir):
    os.makedirs(outdir, exist_ok=True)
    snap = json.load(open(snap_path))
    cache_path = os.path.join(outdir, "covers.json")
    cache = json.load(open(cache_path)) if os.path.exists(cache_path) else {}
    groups = albums(snap)
    for n, key in enumerate(groups):
        if key in cache:
            continue
        artist, album = key.split("\t")
        album = bare(album)
        cache[key] = {"source": None, "file": None}
        for name, fn in SOURCES:
            url = fn(artist, album)
            im = image(fetch(url)) if url else None
            if im and min(im.size) >= 300:
                im.thumbnail((1000, 1000))
                f = f"{len(cache):05d}.jpg"
                im.save(os.path.join(outdir, f), "JPEG", quality=90)
                cache[key] = {"source": name, "file": f}
                break
        if n % 20 == 0:
            json.dump(cache, open(cache_path, "w"), ensure_ascii=False, indent=0)
            print(n, "/", len(groups), artist, "-", album, cache[key]["source"], flush=True)
    json.dump(cache, open(cache_path, "w"), ensure_ascii=False, indent=0)
    rows, same = [], 0
    for key, ix in groups.items():
        f = cache.get(key, {}).get("file")
        if not f:
            continue
        new = Image.open(os.path.join(outdir, f))
        for i in ix:
            old = embedded(path_of(snap["loc"][i]))
            if old is not None and alike(old, new):
                same += 1
            else:
                rows.append(f"{snap['p'][i]}\t{f}")
    open(os.path.join(outdir, "art.tsv"), "w").write("\n".join(rows) + "\n")
    found = sum(1 for v in cache.values() if v["file"])
    print(f"albums {len(groups)}, covers found {found}, songs to update {len(rows)}, already the same {same}")


if __name__ == "__main__":
    assert norm("Nevermind (Remastered)") == norm("nevermind") and norm("Bamboléo") == norm("Bamboleo")
    assert artist_ok("Various Artists", "VA") and not artist_ok("Various Artists", "Madonna") and artist_ok("Jay-Z", "JAY-Z")
    a = Image.new("RGB", (100, 100), "white"); a.paste((0, 0, 0), (0, 0, 50, 100))
    assert alike(a, a.resize((300, 300))) and not alike(a, a.transpose(Image.FLIP_LEFT_RIGHT))
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:3])
