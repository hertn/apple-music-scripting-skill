// osascript -l JavaScript snapshot.js /path/out.json  -- full library snapshot: every file track (tags, location, play count, rating) and every playlist (kind, smart, folder, track IDs in order)
function run(argv){ObjC.import("Foundation");var app=Application("Music");var ft=app.libraryPlaylists[0].fileTracks;
var m={p:"persistentID",al:"album",aa:"albumArtist",ar:"artist",n:"name",tn:"trackNumber",tc:"trackCount",dn:"discNumber",dc:"discCount",y:"year",c:"compilation",g:"genre",du:"duration",pc:"playedCount",rt:"rating",lv:"favorited"},o={};
for(var k in m){try{o[k]=ft[m[k]]();}catch(e){o[k]=null;}}o.loc=ft.location().map(function(x){return x?x.toString():"";});
o.pls=[];app.userPlaylists().forEach(function(p){var g="";try{g=p.parent().name();}catch(e){}var ids=[];try{ids=p.tracks.persistentID();}catch(e){}
o.pls.push({name:p.name(),kind:p.specialKind(),smart:p.smart(),folder:g,pid:p.persistentID(),ids:ids});});
$.NSString.alloc.initWithUTF8String(JSON.stringify(o)).writeToFileAtomicallyEncodingError(argv[0],true,$.NSUTF8StringEncoding,null);return o.p.length+" tracks, "+o.pls.length+" playlists";}