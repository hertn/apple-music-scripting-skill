// osascript -l JavaScript apply_tags.js changes.json: sets fields on tracks. changes = [[persistentID, {field: value, ...}], ...]
// Each track is looked up by its persistent ID (stable). Never address tracks by list index: Music re-sorts the
// library after a name change, so "track i" can become a different song between two writes.
ObjC.import("Foundation");
function run(argv) {
  var raw = $.NSString.stringWithContentsOfFileEncodingError(argv[0], $.NSUTF8StringEncoding, null).js;
  var lib = Application("Music").libraryPlaylists[0], done = 0, bad = [];
  JSON.parse(raw).forEach(function (c) {
    try {
      var t = lib.fileTracks.whose({persistentID: c[0]})[0], id = t.databaseID();
      var ref = lib.fileTracks.whose({databaseID: id})[0];
      for (var k in c[1]) { ref[k] = c[1][k]; }
      if (ref.persistentID() !== c[0]) throw "landed on wrong track";
      done++;
    } catch (e) { bad.push(c[0] + ": " + e); }
  });
  return JSON.stringify({set: done, failed: bad});
}
