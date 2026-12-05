// osascript -l JavaScript regroup.js progress-file ["Album name"]
// Fixes an album that Music shows as two tiles (or as a blank tile) although every tag matches: its internal grouping is
// stale. Renaming ALL songs of the album, then setting them all back, makes Music regroup it. Renaming and restoring
// one song at a time does nothing. With an album name, only that album; without, every album with 2+ songs.
// Tracks are found by database ID (byId), never by list position.
function run(argv) {
  var app = Application("Music"); app.includeStandardAdditions = false;
  var only = argv[1] ? argv[1].toLowerCase() : null;
  var ft = app.libraryPlaylists[0].fileTracks;
  var ids = ft.id(), alb = ft.album(), aa = ft.albumArtist(), ar = ft.artist();
  var g = {};
  for (var i = 0; i < ids.length; i++) {
    if (!alb[i] || (only && alb[i].toLowerCase() !== only)) continue;
    var k = alb[i].toLowerCase() + "\t" + (aa[i] || ar[i]).toLowerCase();
    (g[k] = g[k] || []).push(i);
  }
  var keys = Object.keys(g).filter(function (k) { return only || g[k].length > 1; });
  var se = Application.currentApplication(); se.includeStandardAdditions = true;
  var done = 0, bad = 0;
  keys.forEach(function (k, n) {
    var ts = g[k].map(function (i) { try { return ft.byId(ids[i]); } catch (e) { bad++; return null; } });
    ts.forEach(function (t, j) { if (t) try { t.album = alb[g[k][j]] + " ~"; } catch (e) { bad++; } });
    ts.forEach(function (t, j) { if (t) try { t.album = alb[g[k][j]]; done++; } catch (e) { bad++; } });
    if (n % 50 == 0) se.doShellScript("echo " + n + "/" + keys.length + " " + done + " " + bad + " > " + JSON.stringify(argv[0]));
  });
  se.doShellScript("echo done " + keys.length + " albums " + done + " tracks " + bad + " failed > " + JSON.stringify(argv[0]));
  return "albums " + keys.length + ", tracks " + done + ", failed " + bad;
}
