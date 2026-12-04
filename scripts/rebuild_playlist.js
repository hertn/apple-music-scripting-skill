// osascript -l JavaScript rebuild_playlist.js "<playlist name>" ids.json
// Sets a normal playlist to exactly the persistent IDs in ids.json (a JSON array), in that order, and checks the result.
// Creates the playlist if missing (seeded with its first song: Music scripting cannot read an empty playlist, error -1728).
// Skips folders and smart playlists that share the name.
function run(a) {
  ObjC.import("Foundation");
  var ids = JSON.parse($.NSString.stringWithContentsOfFileEncodingError(a[1], $.NSUTF8StringEncoding, null).js);
  var app = Application("Music"), all = app.libraryPlaylists[0].tracks;
  var pick = function () { return app.userPlaylists().filter(function (p) { return p.name() == a[0] && p.specialKind() == "none" && !p.smart(); })[0]; };
  var pl = pick();
  if (!pl) { pl = app.make({ new: "playlist", withProperties: { name: a[0] } }); app.duplicate(all.whose({ persistentID: ids[0] })[0], { to: pl }); pl = pick(); }
  if (pl.tracks().length) app.delete(pl.tracks);
  var bad = 0;
  ids.forEach(function (p) { try { app.duplicate(all.whose({ persistentID: p })[0], { to: pl }); } catch (e) { bad++; } });
  var now = pl.tracks.persistentID();
  return JSON.stringify({ now: now.length, same: JSON.stringify(now) == JSON.stringify(ids), missing: bad });
}
