-- osascript folders.applescript map.tsv : lines "folder<TAB>playlist"; makes missing folders, moves each playlist (never a folder) into its folder
on run argv
	set out to ""
	set AppleScript's text item delimiters to tab
	repeat with ln in paragraphs of (read (POSIX file (item 1 of argv)) as «class utf8»)
		set ln to contents of ln
		if (count of text items of ln) is 2 then
			set {fn, pn} to text items of ln
			try
				tell application "Music"
					if (count of (folder playlists whose name is fn)) is 0 then make new folder playlist with properties {name:fn}
					set f to first folder playlist whose name is fn
					set p to first user playlist whose name is pn and special kind is none
					move p to f
				end tell
				set out to out & "ok " & pn & " -> " & fn & linefeed
			on error e
				set out to out & "ERR " & pn & ": " & e & linefeed
			end try
		end if
	end repeat
	return out
end run
