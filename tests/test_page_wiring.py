"""Page wiring: every element app.js looks for exists in the markup."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def ids_the_page_looks_for():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    return set(re.findall(r'getElementById\("([^"]+)"\)', source))


def stage_bar(html):
    """The stage's top bar and the rest of the top row: status, title, switches."""

    start = html.index('id="stage-bar"')

    return html[start:html.index("</section>", start)]


def test_the_page_looks_for_something():
    assert ids_the_page_looks_for()


def test_every_element_the_page_looks_for_exists():
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    present = set(re.findall(r'id="([^"]+)"', html))

    assert ids_the_page_looks_for() - present == set()


def test_the_video_carries_its_own_controls():
    # The browser does not allow starting sound outside a press: autoplay after
    # the daemon's answer is rejected silently, and without built-in buttons the
    # viewer is left with a black frame and no way to do anything.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    tag = re.search(r"<video[^>]*>", html)

    assert tag is not None
    assert "controls" in tag.group(0)


def test_the_layer_repaints_when_cues_arrive():
    # A pause where the translation is awaited is the page's main scenario.
    # While no frames run, timeupdate is silent, so a new translation must
    # repaint the layer by itself.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("function handleMessage"):source.index("function takeSnapshot")]

    assert "paint()" in body


def test_the_viewer_can_switch_each_line_off():
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")

    assert 'id="toggle-target"' in html
    assert 'id="toggle-study"' in html


def test_the_layer_obeys_the_switches():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("function paint"):source.index("function startClock")]

    assert "visibleLines" in body


def test_the_home_screen_starts_with_the_link_field_not_the_app_name():
    # The heading "yt-trans" above the list took a line and said nothing: the
    # page is already open, and the first thing needed is a field for a link.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")

    assert "<h1" not in html
    assert "yt-trans</h1>" not in html


def test_the_stage_is_left_by_the_browser_history():
    # The episode list is the same address: without pushState and popstate,
    # browser history would take you off the page entirely.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert "history.pushState" in source
    assert "popstate" in source


def test_the_stage_goes_back_to_the_list_by_its_own_arrow():
    # On a tablet there is nowhere to look for the browser's "back" button, and
    # leaving the stage is the most frequent action. The arrow stands first in
    # the bar, before "fullscreen".
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    bar = stage_bar(html)

    assert 'id="back"' in bar
    assert bar.index('id="back"') < bar.index('id="fullscreen"')

    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    # The return goes the same way as the browser button: the history step laid
    # on entering the video is removed rather than left hanging.
    assert 'els.back.addEventListener("click"' in source
    assert "history.back()" in source


def test_the_title_is_attached_to_the_back_arrow_on_the_left():
    # On the left of the bar only the arrow and the video's title remain: the
    # title is what the viewer came for, so it sits right next to the way back.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    bar = stage_bar(html)

    assert 'id="title"' in bar
    assert bar.index('id="back"') < bar.index('id="title"')
    assert bar.index('id="title"') < bar.index('id="status"')

    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")
    title = re.search(r"#title \{(.*?)\}", css, re.S).group(1)

    assert "text-align: left" in title
    assert "white-space: nowrap" in title
    assert "text-overflow: ellipsis" in title
    # The title no longer hangs over the frame: its place is in the top bar.
    assert "position: absolute" not in title
    assert "bottom:" not in title


def test_the_frame_buttons_close_the_row_past_the_switches():
    # The whole-frame buttons — copy and ⛶ — stand behind the line switches and
    # the size list, at the far right of the row: the status keeps the right end
    # of the bar, and the frame buttons are what the row ends with.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    start = html.index('id="stage-top"')
    row = html[start:html.index("</section>", start)]

    assert row.index('id="status"') < row.index('id="lines"')
    assert row.index('id="font-size"') < row.index('id="cache"')
    assert row.index('id="font-size"') < row.index('id="fullscreen"')
    # The last of them is ⛶: after the copy comes the whole-frame switch.
    assert row.index('id="cache"') < row.index('id="fullscreen"')

    # The buttons belong to the right group: they fade with the switches, not
    # with the bar, and the group makes no reserve for them.
    lines = row[row.index('<div id="lines">'):row.index("</div>", row.index('<div id="lines">'))]
    assert 'id="cache"' in lines
    assert 'id="fullscreen"' in lines

    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    assert re.search(r"#stage-bar \{[^}]*display: flex", css, re.S)
    assert re.search(r"#status \{[^}]*margin-left: auto", css, re.S)


def test_the_switches_close_the_top_row_without_a_reserve():
    # The bar used to reserve a fixed strip for the line switches and left a
    # void before them. Now both live in one row: the status ends where the
    # toggles begin, and the frame buttons close the row behind them.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    start = html.index('id="stage-top"')
    row = html[start:html.index("</section>", start)]

    assert 'id="stage-bar"' in row
    assert 'id="lines"' in row
    assert row.index('id="stage-bar"') < row.index('id="lines"')

    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    assert re.search(r"#stage-top \{[^}]*display: flex", css, re.S)

    bar = re.search(r"#stage-bar \{(.*?)\}", css, re.S).group(1)

    # No absolute placement and no 268 px strip for the switches: the bar takes
    # the space that is left, and the title gives way first.
    assert "position: absolute" not in bar
    assert "right:" not in bar
    assert "flex: 1" in bar


def test_the_players_fullscreen_turns_into_the_whole_stage():
    # The native fullscreen mode expands the <video> itself, while the line
    # layer is a neighbouring element: without switching to the stage the
    # subtitles are not drawn there at all.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert "fullscreenchange" in source
    assert "requestFullscreen" in source


def test_the_players_own_fullscreen_button_is_hidden():
    # It expands the bare <video>, while the line layer is a neighbouring
    # element and is not drawn in that mode. Our own button expands the whole
    # stage.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    tag = re.search(r"<video[^>]*>", html)

    assert tag is not None
    assert 'controlslist="nofullscreen"' in tag.group(0)


def test_the_stage_goes_fullscreen_by_the_pages_own_button():
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'id="fullscreen"' in html
    assert "els.stage.requestFullscreen" in source


def test_the_page_is_installable_as_an_app():
    # Android shows the app in the share dialog only when installed, and
    # installation requires a manifest with a name, a launch screen and icons.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    manifest = json.loads((ROOT / "page" / "manifest.json").read_text(encoding="utf-8"))

    assert 'rel="manifest"' in html
    assert manifest["start_url"] == "/"
    assert manifest["display"] == "standalone"
    assert {"192x192", "512x512"} <= {icon["sizes"] for icon in manifest["icons"]}


def test_the_manifest_icons_are_really_there():
    manifest = json.loads((ROOT / "page" / "manifest.json").read_text(encoding="utf-8"))

    for icon in manifest["icons"]:
        assert (ROOT / "page" / icon["src"].lstrip("/")).is_file(), icon["src"]


def test_the_share_sheet_opens_the_page_itself():
    manifest = json.loads((ROOT / "page" / "manifest.json").read_text(encoding="utf-8"))
    target = manifest["share_target"]

    assert target["action"] == "/"
    assert target["method"] == "GET"
    assert target["params"] == {"title": "title", "text": "text", "url": "url"}


def test_a_shared_link_is_added_like_a_typed_one():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert "sharedUrl(new URLSearchParams(location.search))" in source
    assert 'api("/v1/links", { method: "POST"' in source
    # Otherwise reloading the page would add the same link a second time.
    assert "history.replaceState" in source


def test_the_saved_links_can_be_searched_by_name():
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'id="links-filter"' in html
    assert "filterLinks(" in source
    assert 'els.linksFilter.addEventListener("input"' in source


def test_the_search_knows_the_names_of_the_videos_too():
    # A playlist's title does not say what is inside: one usually searches for
    # a video, and a link with a matching video must stay in the grid.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    logic = (ROOT / "page" / "logic.js").read_text(encoding="utf-8")

    assert "filterLinks(items, linksQuery, videosFor)" in source
    body = source[source.index("function videosFor"):source.index("function drawLinks")]
    # Known names — from the read playlist and from the copies on the device.
    assert "linkVideos.get(" in body
    assert "savedForLink(" in body
    # The playlist videos' names have not been read yet — they are requested
    # for the duration of the search. The walk goes over all links, not over the
    # visible ones: a link without a title match has already been filtered out,
    # and nobody would ask for its videos.
    drawn = source[source.index("function drawLinks"):source.index("function drawAll")]
    assert "loadVideos(link)" in drawn
    assert "for (const link of items)" in drawn
    # While the videos are being read, "nothing found" would be a lie.
    assert "searching the videos" in drawn


def test_a_video_tile_carries_no_type_icon():
    # The cover already says "a video": YouTube's "television" in front of every
    # name only repeated the preview. What stays is the length, the marks and the
    # trash.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    tile = source[source.index("function linkTile"):source.index("function tileOpen")]

    assert "title-icon" not in source
    assert 'iconMarkup("video")' not in source

    assert "timeMark(" in tile
    assert "videoMarks(link," in tile
    assert "trashButton(" in tile


def test_a_cover_comes_from_the_daemon_not_from_the_outside():
    # The page pulls nothing from the outside network: the tablet may have no
    # network of its own, and the covers are kept by the daemon. A missing
    # cover is not a failure to report — the blank behind it is enough.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    preview = source[source.index("function preview"):source.index("function timeMark")]

    assert "`/v1/thumbs/${encodeURIComponent(videoId)}`" in preview
    assert "i.ytimg.com" not in source
    # Lazy: a hundred covers must not be fetched for the first screen.
    assert 'loading = "lazy"' in preview
    assert 'addEventListener("error"' in preview


def test_the_marks_lie_on_the_cover_not_under_the_title():
    # The title stays under the cover on the dark strip; everything that used to
    # sit in the row under it now lies on the picture itself: the copy and state
    # marks in the top-left corner, the time in the bottom-left one. The dark
    # strip keeps the title alone.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    tile = source[source.index("function linkTile"):source.index("function tileOpen")]
    assert "marks," in tile
    assert "left," in tile
    assert "right," in tile

    opened = source[source.index("function tileOpen"):source.index("function preview")]
    assert "preview({ videoId, marks, left, right })" in opened
    # The title is not on the picture: it stands under it, on the dark strip.
    assert opened.index("node.append(preview(") < opened.index('name.className = "tile-title"')

    preview = source[source.index("function preview"):source.index("function timeMark")]
    assert '"preview-marks"' in preview
    assert '"preview-left"' in preview
    assert '"preview-right"' in preview

    # The cover anchors the corners: the marks above, the time below, each
    # pressed to its own corner of the picture. The three corners share one
    # plate rule — position, plate and type size — and differ only in offsets.
    assert re.search(r"\.preview \{[^}]*position: relative", css, re.S)
    assert re.search(
        r"\.preview-marks,\s*\.preview-left,\s*\.preview-right \{[^}]*position: absolute",
        css,
        re.S,
    )
    assert re.search(r"\.preview-marks \{[^}]*top: 6px", css, re.S)
    assert re.search(r"\.preview-marks \{[^}]*left: 6px", css, re.S)
    assert re.search(r"\.preview-left \{[^}]*bottom: 6px", css, re.S)
    assert re.search(r"\.preview-left \{[^}]*left: 6px", css, re.S)
    assert re.search(r"\.preview-right \{[^}]*bottom: 6px", css, re.S)
    assert re.search(r"\.preview-right \{[^}]*right: 6px", css, re.S)


def test_a_playlist_sign_stands_where_the_time_does():
    # A playlist has no length: its sign with the number of videos takes the
    # same bottom-left corner of the cover that a video's length takes.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    tile = source[source.index("function linkTile"):source.index("function tileOpen")]

    assert "left = playlistMark(playlistCount(link))" in tile


def test_a_downloaded_copy_shows_its_size_on_the_cover():
    # The number of megabytes a copy costs on the tablet stands in the
    # bottom-right corner: it belongs to the copy, not to the link, and it
    # appears only where a copy actually lies.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    mark = source[source.index("function sizeMark"):source.index("function playlistMark")]
    assert '"copy-size"' in mark
    assert "formatBytes(" in mark

    tile = source[source.index("function linkTile"):source.index("function tileOpen")]
    assert "sizeMark(saved[0].size)" in tile

    child = source[source.index("function videoTile"):source.index("function savedTiles")]
    assert "sizeMark(saved.size)" in child

    copy = source[source.index("function copyTile"):source.index("function openPlaylist")]
    assert "sizeMark(record.size)" in copy

    assert re.search(r"\.copy-size \{[^}]*flex: none", css, re.S)


def test_a_playlist_tile_opens_the_children_screen():
    # A playlist is a place: pressing its tile shows the videos instead of
    # playing anything. A video tile, by contrast, plays at once.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    tile = source[source.index("function linkTile"):source.index("function tileOpen")]

    assert "playlist ? openPlaylist(link) : openLink(link.id)" in tile


def test_a_playlist_tile_carries_the_playlist_sign_and_its_count():
    # A playlist has no cover of its own that could say it is a list: the
    # playlist sign stands first in the marks, with the number of videos inside,
    # and the trash closes the row.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    icons = source[source.index("const ICONS"):source.index("function iconMarkup")]
    assert "playlist:" in icons

    tile = source[source.index("function linkTile"):source.index("function tileOpen")]
    assert "playlistMark(playlistCount(link))" in tile

    # The count is not invented: it appears only when the videos are known,
    # from a stored list or from copies on the device.
    count = source[source.index("function playlistCount"):source.index("function firstChildId")]
    assert "linkVideos.has(" in count
    assert "savedForLink(" in count

    # The sign is quiet grey: a playlist is a place, not a state.
    assert re.search(r"\.playlist-mark \{[^}]*display: inline-flex", css, re.S)


def test_a_picture_on_disk_is_a_floppy_and_a_downloading_one_spins():
    # "Ready" as a word repeated in every row of the list. A check would say
    # "everything is ready", although it meant only a copy — so a copy is
    # labelled by a floppy, and while the picture is downloading a spinner turns
    # in its place: the motion is visible without a word.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    icons = source[source.index("const ICONS"):source.index("};", source.index("const ICONS"))]
    assert "disk:" in icons
    assert "spinner:" in icons
    assert 'preparing: "spinner"' in source
    assert 'ready: "check"' not in source
    words_at = source.index("const VIDEO_STATE_WORDS")
    words = source[words_at:source.index("};", words_at)]
    assert "ready" not in words
    assert "preparing" not in words

    marks = source[source.index("function iconStateMark"):source.index("function translationMark")]
    assert "iconMarkup" in marks
    assert "VIDEO_STATE_ICONS" in marks

    tile = source[source.index("function linkTile"):source.index("function tileOpen")]
    assert "videoMarks(link," in tile

    child = source[source.index("function videoTile"):source.index("function savedTiles")]
    assert "videoMarks(video," in child

    assert re.search(r"\.tile \.state-mark \{[^}]*display: inline-flex", css, re.S)
    assert re.search(r"\.state-mark\.spin \.icon \{[^}]*animation", css, re.S)
    assert "@keyframes spin" in css


def test_a_picture_standing_in_line_shows_the_clock_not_the_spinner():
    # Downloads go one at a time: the videos behind the one in flight are not being
    # prepared right now. The spinner would promise work that is not happening; the
    # clock says "waiting its turn", exactly as it does for a translation in the queue.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'waiting: "clock"' in source
    assert "the picture is waiting its turn" in source
    assert 'current.state === "waiting"' in source
    assert "waiting for the picture's turn" in source


def test_the_floppy_means_a_copy_on_the_device_not_the_daemons_cache():
    # The viewer does not care about the server cache: the floppy answers the
    # question "what will play even without the computer". That is why the copy
    # on the device sets it, and the finished picture on the server draws no
    # icon at all any more.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'ready: "disk"' not in source

    marks = source[source.index("function videoMarks"):source.index("async function openLink")]
    assert "onDevice" in marks
    assert "copyMark()" in marks
    assert "stateMark(video.state)" in marks

    copy = source[source.index("function copyMark"):source.index("function stateMark")]
    assert 'iconStateMark("disk"' in copy
    assert "copy on the device" in copy

    tile = source[source.index("function linkTile"):source.index("function tileOpen")]
    assert "videoMarks(link, saved.length > 0)" in tile

    child = source[source.index("function videoTile"):source.index("function savedTiles")]
    assert "videoMarks(video, Boolean(saved))" in child


def test_a_translation_is_a_check_a_spinner_or_a_clock():
    # The card answers about the translation the same way it does about the
    # picture: a check for a ready track, a spinner while the job works, a
    # clock while it waits its turn. "Not translated" alone cannot tell a
    # working job from a video nobody has opened yet.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    icons = source[source.index("const ICONS"):source.index("function iconMarkup")]
    assert "clock:" in icons

    table = source[source.index("const TRANSLATION_MARKS"):source.index("function iconStateMark")]
    assert 'done: ["check", "translation ready"' in table
    assert 'working: ["spinner", "the translation is being prepared", true]' in table
    assert 'queued: ["clock", "the translation is waiting its turn"' in table

    mark = source[source.index("function translationMark"):source.index("function newMark")]
    assert "TRANSLATION_MARKS[translation]" in mark
    assert 'classList.toggle("spin", spins)' in mark
    # The picture's spinner already says that work is under way: the same ring
    # twice would only take room.
    assert "pictureSpins" in mark

    bridge = source[source.index("function translationState"):source.index("function translationMark")]
    assert "video.translation" in bridge
    # A playlist read before the field existed lies on the tablet: the old flag
    # still answers for it.
    assert "video.translated" in bridge
    assert '"done"' in bridge

    marks = source[source.index("function videoMarks"):source.index("async function openLink")]
    assert "translationState(video)" in marks
    assert "translationMark(translation, " in marks


def test_one_clock_is_enough_when_both_the_picture_and_the_translation_wait():
    # The picture stands behind the download in flight, the translation behind the
    # one translator: two identical clocks side by side repeat the same word and do
    # not tell which is which. The card keeps one clock — the picture's.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    mark = source[source.index("function translationMark"):source.index("function newMark")]
    assert "pictureWaits" in mark
    assert 'translation === "queued"' in mark

    marks = source[source.index("function videoMarks"):source.index("async function openLink")]
    assert 'video.state === "waiting"' in marks
    assert "translationMark(translation, pictureSpins, pictureWaits)" in marks


def test_an_untouched_video_is_marked_new():
    # "new" — nothing has been done to the video yet: neither a picture nor a
    # translation. As soon as even one mark appears, the icon disappears by
    # itself.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    mark = source[source.index("function newMark"):source.index("function videoMarks")]
    assert '"new"' in mark
    assert "aria-label" in mark

    marks = source[source.index("function videoMarks"):source.index("async function openLink")]
    assert 'video.state === "absent"' in marks
    assert 'translation === "none"' in marks
    assert "newMark()" in marks

    assert re.search(r"\.tile \.new-mark", css)


def test_the_list_rereads_the_picture_state_on_the_way_back():
    # The picture is being prepared while the viewer is on the stage: on return
    # the list must show the fresh readiness, not the one from when the app was
    # opened.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("function leaveStage"):source.index("async function registerWorker")]

    assert "loadLinks(" in body

    # The copy could have been deleted in another tab or via DevTools: the
    # floppy is now set by the copy, and the list of copies in memory must be
    # reread, otherwise it would promise "on the device" what is no longer there.
    assert "openCache()" in body
    assert "drawAll(knownLinks" in body


def test_the_playlist_cards_are_reread_every_time_the_screen_is_shown():
    # The cards promise what the daemon is doing: a clock while a translation
    # waits, a check when it is ready. The list was read once per session, so a
    # video queued after that read still said "new" — the viewer queued it, came
    # back, and the card knew nothing. The screen asks again every time it is
    # shown; the answer costs a trip to YouTube, so a redraw and a search still
    # do not ask twice.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    loader = source[source.index("async function loadVideos"):source.index("async function prefetchVideos")]
    assert "reread" in loader
    # Showing the screen again clears the "asked" mark; the mark itself stays
    # for redraws and for the search.
    assert "askedVideos.delete(link.id)" in loader
    assert "askedVideos.has(link.id)" in loader

    opened = source[source.index("function openPlaylist"):source.index("function closePlaylist")]
    assert "loadVideos(link, reread)" in opened

    # Back from the stage lands on the playlist screen, and its videos are
    # exactly the ones the daemon has just been working on.
    leaving = source[source.index("function leaveStage"):source.index("async function registerWorker")]
    assert "loadVideos(link, true)" in leaving
    assert "knownLinks.find(" in leaving


def test_a_playlist_opens_its_own_screen():
    # A playlist is a place with children: a tile that grew in place pushed the
    # rest of the grid down, and a list inside a card is exactly what the tiles
    # left behind. Its videos take the place of the grid instead.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")

    assert 'id="playlist-view"' in html
    assert 'id="playlist-head"' in html
    assert 'id="playlist-back"' in html
    assert 'id="playlist-links"' in html

    opened = source[source.index("function openPlaylist"):source.index("function closePlaylist")]
    assert "history.pushState({ playlist: link.id }" in opened
    assert "els.home.hidden = true" in opened
    assert "els.playlistView.hidden = false" in opened
    # The videos could be unknown even with a live daemon: the tile was pressed
    # before the prefetch answered. Shown again, the screen re-reads them: see
    # test_the_playlist_cards_are_reread_every_time_the_screen_is_shown.
    assert "loadVideos(link, reread)" in opened

    closed = source[source.index("function closePlaylist"):source.index("function drawPlaylist")]
    assert "els.playlistView.hidden = true" in closed
    assert "els.home.hidden = false" in closed


def test_the_playlist_screen_returns_by_the_browser_history():
    # The head's arrow goes the same way as the browser's "back": the history
    # step laid down on entering the playlist is removed rather than left
    # hanging. The browser's own back restores the screen from the step.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'els.playlistBack.addEventListener("click", () => history.back())' in source

    popstate = source[source.index('window.addEventListener("popstate"'):source.index("watchFullscreen();")]
    # A step back from the stage lands on the playlist screen underneath, not on
    # the grid: the open playlist decides where the viewer returns.
    assert "if (state.videoId) {" in popstate
    assert "leaveStage();" in popstate
    # A step forward onto a playlist restores it without laying the same step
    # down again.
    assert "openPlaylist(link, false)" in popstate
    assert "closePlaylist();" in popstate


def test_the_saved_links_scroll_while_the_fields_stay_in_place():
    # The link field and search must stay in place: on a tablet with a hundred
    # saved ones, page scrolling would carry them off the screen.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    library = re.search(r'<div id="library">(.*?)</div>', html, re.S)

    assert library is not None
    assert 'id="links"' in library.group(1)
    assert 'id="links-filter"' not in library.group(1)
    assert re.search(r"#home \{[^}]*height: 100dvh", css, re.S)
    assert re.search(r"#library \{[^}]*overflow-y: auto", css, re.S)


def test_the_search_and_the_link_field_share_one_row():
    # Two full-width rows took a line from the grid for nothing: the search and
    # the link field stand in one row. The search comes first — it is used at
    # every visit, while a link is added once — and the app's own sign opens the
    # row.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    row = re.search(r'<div id="home-top">(.*?)</div>', html, re.S)

    assert row is not None
    body = row.group(1)
    assert body.index('id="app-icon"') < body.index('id="links-filter"')
    assert body.index('id="links-filter"') < body.index('id="link-form"')
    assert 'src="/icon-192.png"' in body
    # Both fields take half of the row; neither is a full-width row of its own.
    assert re.search(r"#home-top \{[^}]*display: flex", css, re.S)
    assert re.search(r"#link-form \{[^}]*flex: 1", css, re.S)
    assert re.search(r"#links-filter \{[^}]*flex: 1", css, re.S)
    assert not re.search(r"#links-filter \{[^}]*width: 100%", css, re.S)


def test_the_viewer_picks_the_subtitle_size():
    # From a tablet in another room 22px is not readable, and on a phone 34px
    # does not fit. The size is chosen from several options rather than guessed
    # from the screen width.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")

    assert 'id="font-size"' in html
    for size in ("tiny", "small", "normal", "large"):
        assert f'value="{size}"' in html
    assert 'value="huge"' not in html


def test_the_chosen_size_survives_a_reload_and_shapes_the_layer():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    assert "readFontSize(" in source
    assert "fontSize" in source
    assert 'addEventListener("change"' in source
    # The size is set on the stage by a flag: the layer itself is in the shadow
    # root, and the rules for it live in style.css next to the rest of the line
    # look.
    assert re.search(r"#stage\[data-font=", css)
    assert re.search(r'#stage\[data-font="tiny"\]', css)
    assert 'data-font="huge"' not in css
    # The lines are drawn in the shadow root: external rules do not get inside,
    # so the multiplier must stand in LAYER_CSS next to var(--font).
    layer = source[source.index("const LAYER_CSS"):source.index("function layerNodes")]
    assert "var(--font" in layer
    assert "--overlay-scale" in layer


def test_the_stage_has_a_cache_switch_next_to_fullscreen():
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    bar = stage_bar(html)

    assert 'id="cache"' in bar
    assert 'id="fullscreen"' in bar
    # By default the cache is off: without a press nothing settles on the device.
    assert 'aria-pressed="false"' in bar


def test_the_cache_switch_is_an_icon_that_says_the_state_or_the_size():
    # On the stage the "cache" caption argued with the frame. Downloading is an
    # icon; when the copy lies on the device, the floppy stays with its size on
    # the button.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("function drawCacheButton"):source.index("function toggleCache")]

    assert "ICON_DOWNLOAD" in body
    # A ready copy is the same floppy as in the list: a copy on the device. A
    # check would mean a translation, and two different icons would speak of the
    # same thing.
    assert "saved ? ICON_DISK : ICON_DOWNLOAD" in body
    assert "ICON_CHECK" not in body
    # A ready copy writes its size next to the floppy: the same megabytes the
    # list shows, so the viewer does not go back to the list to check.
    assert "formatBytes(saved.size)" in body
    # The state still comes from logic.js: percentages, waiting, failure.
    assert "copyState(" in body
    # An icon without a word: the name for the finger and the hint change
    # together with the copy.
    assert "copy on the device" in body
    assert "cancel copying" in body


def test_the_cache_switch_copies_the_rolled_video():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    logic = (ROOT / "page" / "logic.js").read_text(encoding="utf-8")

    assert 'els.cache.addEventListener("click"' in source
    for name in (
        "copyState(", "copyVerdict(", "formatBytes(", "percent(", "mergeCues(",
        "SPARE_BYTES", "downloadVideo(", "putVideo(", "freeBytes(", "askPersist(",
    ):
        assert name in source, name
    # The icon is drawn by the page, and the caption for it — still logic.js.
    assert "export function copyState" in logic
    # A repeated press during copying cancels it and removes what was not fully
    # downloaded.
    assert "controller.abort()" in source
    assert "copy = null" in source


def test_the_base_is_named_in_one_place():
    # The database and table names live in cache.js; the page does not repeat
    # them, otherwise a single rename would have to be hunted down in two files.
    cache = (ROOT / "page" / "cache.js").read_text(encoding="utf-8")
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'DB_NAME = "yt-trans"' in cache
    assert '"yt-trans"' not in source
    assert "openDb(" in source


def test_the_copy_keeps_the_rolled_video_subscribed():
    # Leaving the stage with a copy in progress — the subtitles must keep being
    # written further, otherwise what was saved would break off at the moment of
    # leaving.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("function leaveStage"):source.index("// --- Launch")]

    assert body.index("copy") < body.index("unwatchMessage")


def test_the_copy_catches_cues_its_own_video():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("function handleMessage"):source.index("function takeSnapshot")]

    assert "rememberCues(" in body
    assert body.index("rememberCues(") < body.index("isForVideo(")


def test_the_saved_cues_keep_arriving_after_the_picture_is_stored():
    # The translation takes longer than the download: by the end of the
    # translation both the picture and all the lines must lie on the device, not
    # only those that made it by the end of the download.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert "let follow = null" in source
    assert "followSoon(" in source
    assert "FOLLOW_MS" in source


def test_the_stage_bar_holds_both_buttons():
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    assert re.search(r"#stage-bar \{[^}]*display: flex", css, re.S)


def test_the_copy_confirmation_does_not_repeat_the_floppy():
    # The floppy with megabytes already says the video is on the device, and
    # the status line stays for what changes.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'note("saved on the device")' not in source


def test_the_status_is_one_bulleted_line_in_the_top_bar():
    # The status hung over the frame in separate lines and argued with the
    # subtitles. Now it is in the top bar next to the buttons, and dots divide
    # the messages: "preparation is under way", "what is wrong", "the video's
    # language" read as one.
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")
    bar = stage_bar(html)

    assert 'id="status"' in bar

    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    render = source[source.index("function render()"):source.index("// --- Subtitle layer")]

    assert 'join(" • ")' in render
    assert "replaceChildren" not in render


def test_the_bar_and_the_title_hide_like_the_players_controls():
    # The bar with the status and the title fade after the same 2.5 seconds of
    # rest as the player's own controls, and come back on a touch. On pause they
    # stay: the controls do not disappear on pause either.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    assert "CONTROLS_IDLE_MS = 2500" in source
    idle = source[source.index("function wakeStage"):source.index("function leaveStage")]
    assert "paused" in idle
    assert "setTimeout" in idle
    assert 'classList.add("idle")' in idle
    assert 'classList.remove("idle")' in idle
    # A touch, the mouse and a key bring the bar back: nobody will wait for it.
    assert "pointermove" in source
    assert "pointerdown" in source
    assert "keydown" in source
    assert re.search(r"#stage\.idle #stage-bar", css)
    assert re.search(r"#stage\.idle #title", css)


def test_the_language_toggles_and_size_list_hide_with_the_bar():
    # The RU/CNR toggles and the size list lie over the frame like the bar does:
    # they fade after the same rest and come back on a touch. Leaving them on
    # screen kept the toggles and the list over the picture long after
    # everything else went.
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    transitioned = re.search(r"#stage-bar,\s*#title(.*?)\{", css, re.S).group(1)
    assert "#lines" in transitioned

    idle = re.search(r"#stage\.idle #stage-bar(.*?)\{([^}]*)\}", css, re.S)
    assert "#lines" in idle.group(1)
    assert "opacity: 0" in idle.group(2)
    assert "pointer-events: none" in idle.group(2)


def test_the_list_icons_are_one_tone():
    # One tone, told apart by the glyph: the floppy is not blue any more, the
    # check is not green and the trash is not yellow. Over the cover the colours
    # fought the picture, and the marks read as a row of stops rather than a
    # quiet layer above it. The shape of the icon says which one it is.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")
    root = re.search(r":root \{(.*?)\}", css, re.S).group(1)

    for gone in ("--ok:", "--alert:", "--copy:", "--warn:"):
        assert gone not in root, gone

    # The icon still knows whose it is: the class comes from the icon's name,
    # not from its place in the list.
    assert 'mark.className = `state-mark is-${icon}`' in source
    assert "trashButton(" in source

    # No mark keeps a colour of its own.
    assert not re.search(r"\.tile \.state-mark\.is-[a-z]+ \{\s*color:", css)
    assert not re.search(r"\.tile \.icon-only\.trash \{[^}]*color:", css)

    def colour(selector):
        block = re.search(re.escape(selector) + r" \{(.*?)\}", css, re.S)
        assert block is not None, selector
        found = re.search(r"color: var\((--[a-z]+)\)", block.group(1))
        assert found is not None, selector

        return found.group(1)

    assert colour(".tile .icon-only") == "--muted"
    assert colour(".playlist-mark") == "--muted"


def test_a_saved_video_plays_from_the_device():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert "URL.createObjectURL" in source
    assert "URL.revokeObjectURL" in source
    assert "switchToCopy(" in source
    assert "playLocal(" in source
    assert "playSource(" in source


def test_the_copy_carries_its_cues_without_the_daemon():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert "seedCues(" in source
    assert "mergeCues(" in source
    assert "no daemon — playing the saved copy" in source


def test_offline_says_why_a_rolled_video_does_not_play():
    # Spec: without a copy the stage does not open offline at all — the message
    # stays on the home page, so that a black screen does not pretend to be a
    # breakdown.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("function play("):source.index("async function createJob")]

    assert "no daemon, this video is not on the device" in body
    assert body.index("playSource(") < body.index("els.home.hidden = true")


def test_an_evicted_copy_does_not_lie_in_the_list():
    # The browser is free to evict a Blob: there is a record in the database,
    # nothing to play.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function playLocal"):source.index("function switchToCopy")]

    assert "savedVideos.delete(" in body
    assert "deleteVideo(" in body


def test_the_home_stays_with_the_saved_copy_when_the_daemon_is_gone():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function loadLinks"):source.index("function savedForLink")]

    # A silent daemon is not a refusal: the previous list is drawn at once, and
    # the request to the daemon gets a short deadline and replaces it when it
    # answers.
    assert "AbortSignal.timeout(LINKS_TIMEOUT_MS)" in body
    assert 'getMeta(db, "links")' in body
    assert body.index("getMeta") < body.index("api(")
    # Offline is "the daemon did not answer at all", not every failed response:
    # the difference is decided by api(), by setting daemonAlive.
    assert "offline = !daemonAlive" in body
    assert "savedForLink(" in source
    assert "on the device" in source


def test_a_saved_video_is_marked_in_the_list_and_can_be_deleted():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert "deleteVideo(" in source
    assert "dropCopy(" in source
    # Deleting is a trash: a word in every tile took room from what the tile is
    # read for (runtime, status).
    assert "ICON_TRASH" in source
    assert 'trashButton("delete copy", () => dropCopy(record))' in source


def test_a_saved_copy_stands_as_its_own_tile():
    # A copy with no link of its own on screen has nowhere above to take its
    # title from: the tile carries the title once, in its pressable part, and
    # only the marks under it. Repeating the title in the marks would take room
    # from what the row is read for: the length and the state.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    tile = source[source.index("function copyTile"):source.index("function openPlaylist")]

    assert "record.title || record.videoId" in tile
    assert "timeMark(record.duration)" in tile
    assert "copyMark()" in tile
    assert "trashButton(" in tile

    # The title is in the pressable part, and nowhere else: there is no row
    # under it any more.
    assert tile.index("tileOpen(") < tile.index("record.title")
    assert "tile-meta" not in tile


def test_a_link_tile_carries_the_length_of_its_only_copy():
    # The copy's length wins over what the daemon remembered when the link was
    # added. A playlist has no single length, and its tile shows none.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    logic = (ROOT / "page" / "logic.js").read_text(encoding="utf-8")

    assert "export function linkSeconds(" in logic
    tile = source[source.index("function linkTile"):source.index("function tileOpen")]
    assert "linkSeconds(link, saved[0])" in tile
    assert "timeMark(seconds)" in tile


def test_the_trash_stands_outside_the_pressable_part_of_a_tile():
    # A button cannot hold buttons: the pressable part is the cover with the
    # marks on it and the title under it, while the trash lies over the cover's
    # top-right corner as its own button. It is pressed to that corner rather
    # than standing in a row of its own: the title keeps the whole dark strip.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")
    tile = source[source.index("function linkTile"):source.index("function tileOpen")]

    assert "trashButton(" in tile
    assert "item.append(" in tile
    # No row under the title: the trash is a sibling of the pressable part.
    assert "meta" not in tile
    opened = source[source.index("function tileOpen"):source.index("function preview")]
    assert "trashButton(" not in opened
    assert "playlistMark(" not in opened

    # The tile anchors the corner the trash is pressed to.
    assert re.search(r"\.tile \{[^}]*position: relative", css, re.S)
    trash = re.search(r"\.tile \.trash \{(.*?)\}", css, re.S).group(1)
    assert "position: absolute" in trash
    assert "top: 6px" in trash
    assert "right: 6px" in trash
    assert ".tile-meta" not in css


def test_a_playlist_keeps_its_videos_on_its_own_screen():
    # The children are drawn on the playlist screen, in place of the grid; the
    # home grid stays a grid of links. A separate episodes screen is still not
    # needed: this is the playlist's own screen.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "page" / "index.html").read_text(encoding="utf-8")

    assert 'id="episodes"' not in html
    assert 'kind === "playlist"' in source
    assert "linkVideos" in source
    assert "function videoTile" in source

    drawn = source[source.index("function drawPlaylist"):source.index("async function fetchVideos")]
    assert "videoTile(video, link)" in drawn
    assert "copyTile(record)" in drawn


def test_a_playlist_keeps_its_videos_on_the_device():
    # The videos used to live in the page's memory until a reload. A silent
    # daemon then left the playlist a title with nothing under it, and the
    # videos could not be watched offline. Now they are written to the device
    # as soon as the daemon gives them.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    fetch = source[source.index("async function fetchVideos"):source.index("async function saveVideos")]
    assert "linkVideos.set(" in fetch
    assert "await saveVideos()" in fetch

    save = source[source.index("async function saveVideos"):source.index("async function loadVideos")]
    assert 'putMeta(db, "videos"' in save
    # An error is not knowledge: only a list that was actually read is stored.
    assert "Array.isArray(entry.videos)" in save


def test_the_stored_playlist_is_read_before_the_daemon_answers():
    # The device's copy comes off the disk before the first request: the list
    # is usable while the daemon is silent, not only after its answer.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    opened = source[source.index("async function openCache"):source.index("function drawCacheButton")]

    assert 'getMeta(db, "videos")' in opened
    assert "linkVideos.set(" in opened

    start = source[source.index("async function start()"):source.index("async function consumeShare")]
    assert start.index("openCache()") < start.index("loadLinks()")


def test_every_playlist_is_stored_whole_when_the_list_arrives():
    # "Store everything at once": the children are requested right after the
    # list of links arrives, not when a card happens to be expanded.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    links = source[source.index("async function loadLinks"):source.index("function savedForLink")]

    assert "prefetchVideos(links)" in links

    prefetch = source[source.index("async function prefetchVideos"):source.index("async function loadLinks")]

    assert 'link.kind === "playlist"' in prefetch
    # What already lies on the device is not asked for again; one playlist at
    # a time, because the daemon goes to YouTube for each answer.
    assert "!linkVideos.has(link.id)" in prefetch
    assert "await loadVideos(link)" in prefetch


def test_a_failed_refresh_keeps_the_stored_playlist():
    # A list read yesterday is better than an error row about a list that is
    # still on the device: an error is written only where there is nothing.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function loadVideos"):source.index("async function prefetchVideos")]

    assert "if (!linkVideos.has(link.id))" in body


def test_a_stored_playlist_opens_without_the_daemon():
    # Pressing a playlist tile offline used to end with a message. The videos
    # lie on the device, so its screen opens instead; a video's copy plays at
    # once; and only a link with nothing under it gets the message.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function openLink"):source.index("// --- Stage")]

    start = body.index("if (!daemonAlive) {")
    offline = body[start:body.rindex("if (playlist) {")]

    assert "linkVideos.has(id) || saved.length" in offline
    assert "openPlaylist(link)" in offline
    assert "saved[0]" in offline
    assert "no daemon — the playlist videos are not on the device" in offline


def test_the_playlist_trash_takes_its_copies_with_it():
    # The card's trash removes both the link and everything under it: otherwise
    # a deleted playlist would leave its videos on the device with no way to
    # find them.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function dropLink"):source.index("async function dropCopy")]

    assert "savedForLink(link.id)" in body
    # Copies are forgotten the same way as a single one: the database and the
    # list must not diverge because of two different deletion paths.
    assert "forgetCopy(record.videoId)" in body
    assert "deleteVideo(" in source[source.index("async function forgetCopy"):source.index("async function dropLink")]
    # The stored videos go with the link as well: otherwise they would still be
    # on the device under an id that nothing points to.
    assert "linkVideos.delete(" in body
    assert "saveVideos()" in body


def test_every_trash_asks_before_deleting():
    # A copy is hundreds of megabytes on the tablet, and a link is a record in
    # the list; one wrong touch must not carry them off.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    for start, end in (
        ("async function dropLink", "async function dropCopy"),
        ("async function dropCopy", "async function addLink"),
    ):
        body = source[source.index(start):source.index(end)]

        assert "confirm(" in body, start


def test_the_home_is_a_grid_of_tiles_with_covers():
    # A page of tiles instead of one long list: a cover says faster than a title
    # what the video is about, and the grid uses the width of a tablet. The
    # cover keeps its 16:9 shape while loading, so the grid does not jump when
    # covers arrive one by one.
    css = (ROOT / "page" / "style.css").read_text(encoding="utf-8")

    assert re.search(r"#links,\s*#playlist-links \{[^}]*display: grid", css, re.S)
    assert re.search(r"grid-template-columns: repeat\(auto-fill, minmax\(220px, 1fr\)\)", css)
    assert re.search(r"\.preview \{[^}]*aspect-ratio: 16 / 9", css, re.S)
    # The title is cut after three lines rather than run on, and a smaller type
    # keeps the taller block from crowding the cover.
    assert re.search(r"\.tile-title \{[^}]*-webkit-line-clamp: 3", css, re.S)
    assert re.search(r"\.tile-title \{[^}]*font-size: 14px", css, re.S)
    # A message is not a tile: it takes the whole width above them.
    assert re.search(r"#links \.empty,\s*#playlist-links \.empty \{[^}]*grid-column: 1 / -1", css, re.S)


def test_every_row_in_the_list_deletes_with_a_trash_icon():
    # "Delete" as a word took half the row, and the trash was already there by
    # the copy: two different buttons of the same kind guarantee that the wrong
    # one is pressed.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'button("Delete"' not in source
    assert 'trashButton("delete link", () => dropLink(link))' in source
    assert 'trashButton("delete copy", () => dropCopy(record))' in source


def test_a_shared_link_does_not_wipe_the_saved_home():
    # With a dead daemon, sharing from YouTube must not leave an empty screen:
    # what is saved with its marks matters more than a failed addition.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function consumeShare"):source.index("function row(")]

    assert "drawLinks(knownLinks" in body


def test_the_shell_is_kept_for_the_day_the_computer_is_off():
    worker = (ROOT / "page" / "sw.js").read_text(encoding="utf-8")
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'serviceWorker.register("/sw.js")' in source
    assert "registerWorker()" in source
    for name in ("/app.js", "/logic.js", "/cache.js", "/style.css", "/manifest.json"):
        assert name in worker
    # The daemon's live data and the certificate are not the shell.
    assert 'startsWith("/v1/")' in worker
    assert "/ca.crt" in worker


def test_a_browser_without_a_worker_says_so_once():
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert "workerMissing = true" in source
    assert '"yt-trans-no-worker"' in source
    assert "will not keep the page for offline" in source


def test_a_broken_answer_is_not_taken_for_an_empty_daemon():
    # The response body may break off (the daemon died, the deadline passed),
    # and then the page must not take the break for "nothing there": an empty
    # list would wipe the links saved on the device.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    cache = (ROOT / "page" / "cache.js").read_text(encoding="utf-8")

    assert ".json().catch" not in source
    assert "readJson(" in source
    assert "export async function readJson" in cache

    body = source[source.index("async function loadLinks"):source.index("function savedForLink")]

    assert "Array.isArray(data.links)" in body
    # An answer without a list goes to refusal before the list could land on the
    # device: otherwise one crooked answer would replace the saved links with
    # emptiness.
    assert body.index("if (!Array.isArray(data.links))") < body.index('putMeta(db, "links"')


def test_a_failed_request_does_not_wipe_the_rows_already_drawn():
    # A failed request is no reason to wipe the home: the links are already
    # drawn (from the device or by the previous answer), and the error row
    # stands above them. By drawing an empty list instead, the page left only
    # the saved copies on the screen, and the video rows disappeared, although
    # the links themselves had not gone anywhere.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert re.search(r"drawLinks\(\s*\[\s*\]", source) is None
    assert "drawAll(last && last.length ? last : knownLinks" in source


def test_an_offline_home_does_not_wait_for_a_sleeping_daemon():
    # A sleeping computer does not answer for minutes: an action with a known
    # dead daemon must say at once that there is no daemon rather than hang.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    for name in ("addLink", "dropLink", "consumeShare"):
        start = source.index(f"async function {name}(")
        body = source[start:source.index("await api(", start)]

        assert "!daemonAlive" in body, name

    # openLink goes to the daemon through fetchVideos rather than api(): the
    # known-dead daemon is answered before that request as well.
    start = source.index("async function openLink(")
    body = source[start:source.index("// --- Stage", start)]

    assert "!daemonAlive" in body
    assert body.index("!daemonAlive") < body.index("fetchVideos(")


def test_the_copy_stays_subscribed_after_a_reconnect():
    # A copy and its subtitles survive leaving the stage: after a reconnect the
    # subscription is needed both by them and by the copy, otherwise the record
    # would break off on reconnection.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[
        source.index('opening.addEventListener("open"'):source.index('opening.addEventListener("message"')
    ]

    assert "copy && copy.videoId" in body
    assert "follow && follow.videoId" in body


def test_an_evicted_copy_disappears_from_the_list():
    # There is a record, but the browser has evicted the Blob: the list row must
    # no longer promise "on the device".
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function playLocal"):source.index("function switchToCopy")]

    assert "drawAll(knownLinks" in body


def test_a_video_with_nothing_to_play_closes_the_stage():
    # The copy was evicted, there is no daemon: the stage would open empty, so
    # the message stays on the home page.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function prepareVideo"):source.index("// --- Video cache on the device")]

    assert "leaveStage(" in body


def test_the_saved_copy_is_marked_while_the_daemon_is_alive():
    # Otherwise the copy can be neither seen nor deleted while the computer works.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("function linkTile"):source.index("function tileOpen")]

    assert "if (offline)" not in body
    assert "savedForLink(link.id)" in body
    # The marks are about the copy as much as about the video: they are drawn
    # while the daemon is alive, not only offline.
    assert "if (saved.length || daemonAlive)" in body


def test_a_saved_copy_keeps_collecting_cues_while_the_daemon_is_alive():
    # The copy could have been taken before the translation finished: its record
    # must keep growing during ordinary viewing too, otherwise offline only the
    # subtitles from the moment of copying would remain.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function playLocal"):source.index("function switchToCopy")]

    assert "follow = {" in body
    assert "daemonAlive" in body


def test_opening_a_video_rereads_the_copies_from_the_database():
    # The copy could have been deleted in another window (the installed app and
    # a browser tab are two instances of the page). This window's memory then
    # lies: the row promises "on the device", but there is nothing to play, and
    # offline all that remains is the message "this video is not on the device".
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function play("):source.index("async function createJob")]

    assert "await openCache()" in body
    assert body.index("await openCache()") < body.index("playSource(")


def test_the_copies_list_is_rebuilt_and_not_only_extended():
    # openCache is called on every opening of a video: topping up would leave in
    # memory what is no longer in the database.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function openCache("):source.index("function drawCacheButton")]

    assert "savedVideos.clear()" in body


def test_deleting_a_copy_redraws_the_cache_switch():
    # The switch on the stage lives by its own caption: without a redraw it
    # would keep showing the size of the deleted copy.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function dropCopy"):source.index("async function addLink")]

    assert "drawCacheButton()" in body


def test_returning_to_the_window_refreshes_the_copies():
    # A tab is hidden and one returns to it: while it was gone, the copy could
    # have been deleted.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert 'document.addEventListener("visibilitychange"' in source


def test_the_app_shows_without_asking_for_anything():
    # The token screen is gone: the daemon is open to whoever Origin lets in,
    # and the app is visible from the first frame. Worker registration follows
    # and still delays neither the screen nor what is saved.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function boot("):source.index("boot();", source.index("async function boot("))]

    assert "els.app.hidden = false" in body
    assert "start()" in body
    assert body.index("els.app.hidden = false") < body.index("await registerWorker()")


def test_the_page_keeps_no_token_to_send():
    # There is no token in the page's storage, nor in headers, nor in the file
    # address: a leftover from the input screen would otherwise lead the viewer
    # back into a dead end.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    assert "TOKEN_KEY" not in source
    assert "Authorization" not in source
    assert "token=" not in source


def test_a_missing_worker_is_reported_over_the_drawn_list():
    # Registration goes after the screen, so the list of links could have been
    # drawn before its answer. The warning must appear above what is already
    # drawn, otherwise it would never be learned about.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")
    body = source[source.index("async function boot("):source.index("boot();", source.index("async function boot("))]

    assert "drawLinks(knownLinks, warning)" in body
    # The list on load carries this warning too: registration could have
    # answered before the daemon's answer arrived.
    links = source[source.index("async function loadLinks"):source.index("function savedForLink")]
    assert "workerNote()" in links
    # A registration that failed without a network is not a verdict on the
    # browser: the shell could already be standing, and the page opened offline
    # precisely out of it.
    worker = source[source.index("async function registerWorker"):source.index("function workerNote")]
    assert "!navigator.serviceWorker.controller" in worker


def test_the_page_imports_every_helper_it_uses():
    # A name missing from the import is visible only in the browser: node
    # --check does not know names, while the markup and text stay in place. That
    # is why the names are checked as a list: everything the page calls from
    # logic.js and cache.js must be in its import.
    source = (ROOT / "page" / "app.js").read_text(encoding="utf-8")

    for module in ("logic.js", "cache.js"):
        text = (ROOT / "page" / module).read_text(encoding="utf-8")
        block = re.search(rf'import \{{([^}}]*)\}} from "\./{re.escape(module)}";', source)
        names = {name.strip() for name in block.group(1).replace("\n", " ").split(",") if name.strip()}
        exported = set(re.findall(r"export (?:async )?function (\w+)", text))
        exported |= set(re.findall(r"export const (\w+)", text))

        for name in sorted(exported):
            if re.search(rf"\b{name}\(", source):
                assert name in names, f"{module}: {name}"
