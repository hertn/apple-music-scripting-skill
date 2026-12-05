"""Plan the default folder layout for a music folder. Moves nothing: it writes a plan you can check first.

usage: python3 plan_layout.py snapshot.json /Volumes/Drive/MP3 plan.json

  <ROOT>/<Top>/<Artist>/<Album> (<Year>)/<NN - Title>                album with its own folder
  <ROOT>/<Top>/<Artist>/<Album> (<Year>)/<D-NN - Title>              multi-disc album
  <ROOT>/<Top>/Various Artists/<Album> (<Year>)/<NN - Artist - Title>  compilation
  <ROOT>/<Top>/<Artist>/<Artist - Title>                             every other song, loose in the artist folder

- An album gets its own folder when MORE THAN HALF of its numbered tracks are in the library (at least 2 songs).
  Songs without a track number don't count either way.
- Top = the top-level folder under ROOT where most of the artist's own (non-compilation) songs already are,
  otherwise the artist's most common genre tag, otherwise "Other". Compilations go to their songs' most common Top.
- Year = the most common song year of the album (ties: the earlier one).
- Names: characters FAT/exFAT refuse are replaced, accents kept, NFC. A name already taken gets " (2)".
- Only files under ROOT are planned. A file already at its planned path stays.

plan.json = {"moves": [{"pid", "from", "to"}, ...]}. Move the files, then re-point Music to the new paths and check
that no track is missing its file (see SKILL.md, rule 4).
"""
import collections, json, os, re, sys, unicodedata, urllib.parse

VA = {"va", "variousartists", "various"}
nfc = lambda s: unicodedata.normalize("NFC", s or "")


def norm(s):
    s = "".join(c for c in unicodedata.normalize("NFKD", (s or "").lower()) if not unicodedata.combining(c))
    return re.sub(r"[\W_]", "", s.replace("&", "and"))


def main_artist(a):
    return re.split(r"\s+(?:feat\.?|ft\.?|featuring|with)\s+", a or "", flags=re.I)[0].strip() or (a or "")


def clean(s, maxlen=150):
    s = re.sub(r"[\x00-\x1f]", "", nfc(s))
    s = re.sub(r'[\\/:|]', "-", s)
    s = re.sub(r'[*?"<>]', "", s)
    s = re.sub(r"\s+", " ", s).strip().strip(".").strip()
    return s[:maxlen].rstrip(" .") or "Unknown"


def has_own_folder(tracks):
    """tracks = [(disc, track, trackCount)]. More than half of the album's tracks present -> own folder."""
    tracks = [t for t in tracks if t[1] > 0]
    if len(tracks) < 2:
        return False
    want, have = collections.defaultdict(int), set()
    for dn, tn, tc in tracks:
        want[dn or 1] = max(want[dn or 1], tc or 0, tn)
        have.add((dn or 1, tn))
    nums = [tn for _, tn in have]
    total = max(want.values()) if len(nums) == len(set(nums)) and len(want) > 1 else sum(want.values())  # numbering runs on across discs
    return len(have) * 2 > total


def plan(d, root):
    root = nfc(root.rstrip("/")) + "/"
    loc = [nfc(urllib.parse.unquote(x[7:]) if x.startswith("file://") else x) for x in d["loc"]]
    live = [i for i in range(len(d["p"])) if loc[i].startswith(root)]
    comp = lambda i: bool(d["c"][i]) or norm(d["aa"][i]) in VA
    artist = lambda i: main_artist(d["ar"][i]) if comp(i) else ((d["aa"][i] or "").strip() or main_artist(d["ar"][i]) or "Unknown Artist")
    top_now = lambda i: loc[i][len(root):].split("/")[0] if "/" in loc[i][len(root):] else None
    votes, genres, spell = (collections.defaultdict(collections.Counter) for _ in range(3))
    for i in live:
        k = norm(artist(i))
        spell[k][artist(i)] += 1
        if d["g"][i]:
            genres[k][clean(d["g"][i])] += 1
        if not comp(i) and top_now(i):
            votes[k][top_now(i)] += 1

    def top(k):
        return (votes[k] or genres[k] or collections.Counter({"Other": 1})).most_common(1)[0][0]

    album_key = lambda i: ("VA" if comp(i) else norm(artist(i)), norm(d["al"][i]))
    members = collections.defaultdict(list)
    for i in live:
        if (d["al"][i] or "").strip():
            members[album_key(i)].append(i)
    album_dir = {}
    for key, ix in members.items():
        if not has_own_folder([(d["dn"][i], d["tn"][i], d["tc"][i]) for i in ix]):
            continue
        name = collections.Counter(d["al"][i] for i in ix).most_common(1)[0][0]
        years = collections.Counter(d["y"][i] for i in ix if d["y"][i])
        y = min(years, key=lambda v: (-years[v], v)) if years else 0
        name = re.sub(rf"\s*[\(\[]{y}[\)\]]\s*$", "", name) if y else name  # year already in the album tag
        folder = clean(f"{name} ({y})" if y else name)
        if key[0] == "VA":
            t = collections.Counter(top(norm(artist(i))) for i in ix).most_common(1)[0][0]
            album_dir[key] = f"{root}{clean(t)}/Various Artists/{folder}"
        else:
            k = key[0]
            album_dir[key] = f"{root}{clean(top(k))}/{clean(spell[k].most_common(1)[0][0])}/{folder}"
    want = {}
    for i in live:
        ext = os.path.splitext(loc[i])[1].lower()
        title = d["n"][i] or os.path.splitext(os.path.basename(loc[i]))[0]
        key = album_key(i)
        if key in album_dir:
            tn, dn = d["tn"][i], d["dn"][i] or 1
            num = "" if tn <= 0 else f"{dn}-{tn:02d} - " if ((d["dc"][i] or 1) > 1 or dn > 1) else f"{tn:02d} - "
            name = f"{num}{d['ar'][i]} - {title}" if key[0] == "VA" else f"{num}{title}"
            want[i] = f"{album_dir[key]}/{clean(name, 180)}{ext}"
        else:
            k = norm(artist(i))
            want[i] = f"{root}{clean(top(k))}/{clean(spell[k].most_common(1)[0][0])}/{clean((d['ar'][i] or artist(i)) + ' - ' + title, 180)}{ext}"
    taken, moves = set(), []
    for i in sorted(live, key=lambda i: (want[i] != loc[i], loc[i])):  # files already in place keep their name
        base, ext = os.path.splitext(want[i])
        to, n = want[i], 2
        while to.lower() in taken:
            to, n = f"{base} ({n}){ext}", n + 1
        taken.add(to.lower())
        if to != loc[i]:
            moves.append({"pid": d["p"][i], "from": loc[i], "to": to})
    return moves, len(album_dir)


if __name__ == "__main__":
    assert clean('AC/DC: "Back" in Black?') == "AC-DC- Back in Black" and clean("Björk") == "Björk"
    assert has_own_folder([(1, 1, 10), (1, 2, 10), (1, 3, 10), (1, 4, 10), (1, 5, 10), (1, 6, 10)])
    assert not has_own_folder([(1, 1, 10), (1, 2, 10)]) and not has_own_folder([(1, 3, 3)])
    assert has_own_folder([(1, 1, 2), (2, 1, 2), (2, 2, 2)])
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    moves, n_albums = plan(json.load(open(sys.argv[1])), sys.argv[2])
    json.dump({"moves": moves}, open(sys.argv[3], "w"), ensure_ascii=False, indent=0)
    print(f"album folders {n_albums}, files to move {len(moves)}")
