"""The apps the installers offer, by category.

source: "included" is already on the image (unticking removes it)
        "repo"     official repositories of the pinned snapshot
        "multilib" Arch's 32-bit repository (switched on when needed)
        "aur"      the Arch User Repository, built with yay. Community-made, not part of the
                   snapshot, and the installer does not review the build scripts.
Everything except "included" needs an internet connection during installation.
"""

# (package, name, what it is, launcher file, rough size in MB, source)
CATEGORIES = [
    ("browser", "Browsers", [
        ("firefox", "Firefox", "Private and open source", "firefox.desktop", 310, "repo"),
        ("microsoft-edge-stable-bin", "Microsoft Edge", "Microsoft's browser", "microsoft-edge.desktop", 600, "aur"),
        ("google-chrome", "Google Chrome", "Google's browser", "google-chrome.desktop", 400, "aur"),
        ("brave-bin", "Brave", "Blocks ads and trackers", "brave-browser.desktop", 450, "aur"),
        ("zen-browser-bin", "Zen", "Calm, Firefox-based", "zen.desktop", 300, "aur"),
        ("vivaldi", "Vivaldi", "Very customisable", "vivaldi-stable.desktop", 470, "repo"),
        ("chromium", "Chromium", "The open base of Chrome", "chromium.desktop", 450, "repo"),
        ("falkon", "Falkon", "Small and light", "org.kde.falkon.desktop", 16, "repo"),
    ]),
    ("communication", "Communication", [
        ("discord", "Discord", "Voice and text chat", "discord.desktop", 300, "repo"),
        ("telegram-desktop", "Telegram", "Messaging", "org.telegram.desktop.desktop", 175, "repo"),
        ("signal-desktop", "Signal", "Private messaging", "signal.desktop", 355, "repo"),
        ("element-desktop", "Element", "Chat on Matrix", "io.element.Element.desktop", 50, "repo"),
        ("slack-desktop", "Slack", "Work chat", "slack.desktop", 300, "aur"),
        ("zoom", "Zoom", "Video meetings", "Zoom.desktop", 600, "aur"),
        ("teams-for-linux-bin", "Teams for Linux", "Unofficial Microsoft Teams app", "teams-for-linux.desktop", 330, "aur"),
        ("thunderbird", "Thunderbird", "Email and calendar", "org.mozilla.Thunderbird.desktop", 320, "repo"),
    ]),
    ("editor", "Editors and development", [
        ("kate", "Kate", "Text editor with code tools", "org.kde.kate.desktop", 36, "included"),
        ("visual-studio-code-bin", "Visual Studio Code", "Microsoft's code editor", "code.desktop", 450, "aur"),
        ("code", "Code - OSS", "VS Code, open build", "code-oss.desktop", 770, "repo"),
        ("zed", "Zed", "Fast code editor", "dev.zed.Zed.desktop", 300, "repo"),
        ("sublime-text-4", "Sublime Text", "Quick editor (paid)", "sublime_text.desktop", 60, "aur"),
        ("geany", "Geany", "Light programming editor", "geany.desktop", 17, "repo"),
        ("gnome-text-editor", "Text Editor", "Plain and simple", "org.gnome.TextEditor.desktop", 3, "repo"),
        ("mousepad", "Mousepad", "Very light", "org.xfce.mousepad.desktop", 3, "repo"),
        ("neovim", "Neovim", "Editor for the terminal", "nvim.desktop", 31, "repo"),
    ]),
    ("office", "Office and notes", [
        ("libreoffice-fresh", "LibreOffice", "Documents, sheets, slides", "libreoffice-startcenter.desktop", 425, "repo"),
        ("onlyoffice-bin", "ONLYOFFICE", "Looks like Microsoft Office", "onlyoffice-desktopeditors.desktop", 1100, "aur"),
        ("obsidian", "Obsidian", "Linked notes", "obsidian.desktop", 300, "repo"),
        ("okular", "Okular", "PDF and book reader", "org.kde.okular.desktop", 20, "repo"),
    ]),
    ("media", "Music and video", [
        ("spotify", "Spotify", "Music streaming", "spotify.desktop", 350, "aur"),
        ("vlc", "VLC", "Plays almost anything", "vlc.desktop", 42, "repo"),
        ("mpv", "mpv", "Minimal video player", "mpv.desktop", 7, "repo"),
        ("haruna", "Haruna", "Modern video player", "org.kde.haruna.desktop", 7, "repo"),
        ("elisa", "Elisa", "Music library", "org.kde.elisa.desktop", 7, "repo"),
    ]),
    ("create", "Pictures and creating", [
        ("gwenview", "Gwenview", "Picture viewer", "org.kde.gwenview.desktop", 12, "repo"),
        ("gimp", "GIMP", "Photo editing", "gimp.desktop", 150, "repo"),
        ("krita", "Krita", "Digital painting", "org.kde.krita.desktop", 200, "repo"),
        ("inkscape", "Inkscape", "Vector drawing", "org.inkscape.Inkscape.desktop", 190, "repo"),
        ("kdenlive", "Kdenlive", "Video editing", "org.kde.kdenlive.desktop", 95, "repo"),
        ("obs-studio", "OBS Studio", "Recording and streaming", "com.obsproject.Studio.desktop", 27, "repo"),
        ("blender", "Blender", "3D modelling", "blender.desktop", 445, "repo"),
        ("audacity", "Audacity", "Sound editing", "audacity.desktop", 43, "repo"),
    ]),
    ("games", "Games", [
        ("steam", "Steam", "Game store", "steam.desktop", 500, "multilib"),
        ("heroic-games-launcher-bin", "Heroic", "Epic, GOG and Amazon games", "heroic.desktop", 620, "aur"),
        ("lutris", "Lutris", "Game manager", "net.lutris.Lutris.desktop", 15, "repo"),
        ("prismlauncher", "Prism Launcher", "Minecraft launcher", "org.prismlauncher.PrismLauncher.desktop", 13, "repo"),
    ]),
    ("tools", "Tools", [
        ("keepassxc", "KeePassXC", "Password safe", "org.keepassxc.KeePassXC.desktop", 33, "repo"),
        ("qbittorrent", "qBittorrent", "Torrent downloads", "org.qbittorrent.qBittorrent.desktop", 15, "repo"),
        ("kcalc", "KCalc", "Calculator", "org.kde.kcalc.desktop", 3, "repo"),
        ("filelight", "Filelight", "What fills your disk", "org.kde.filelight.desktop", 2, "repo"),
        ("partitionmanager", "Partition Manager", "Disks and partitions", "org.kde.partitionmanager.desktop", 7, "repo"),
    ]),
]

APPS = {package: {"id": package, "name": name, "about": about, "desktop": desktop, "size": size,
                  "source": source, "included": source == "included", "category": key}
        for key, _, apps in CATEGORIES for package, name, about, desktop, size, source in apps}

# ticked to begin with: what is on the image, and a web browser (downloaded, as none is on the image)
DEFAULT = [package for package, app in APPS.items() if app["included"] or package == "firefox"]

_WEB = ["x-scheme-handler/http", "x-scheme-handler/https", "text/html"]
_VIDEO = ["video/mp4", "video/x-matroska", "video/webm"]
_AUDIO = ["audio/mpeg", "audio/flac", "audio/ogg"]
# What the first chosen app of a kind (in the order above) is made the default for
MIMES = {p: _WEB for p, a in APPS.items() if a["category"] == "browser"}
MIMES.update({p: ["text/plain"] for p, a in APPS.items() if a["category"] == "editor" and p != "neovim"})
MIMES.update({"okular": ["application/pdf"], "vlc": _VIDEO, "mpv": _VIDEO, "haruna": _VIDEO, "elisa": _AUDIO,
              "gwenview": ["image/png", "image/jpeg", "image/webp", "image/gif"],
              "thunderbird": ["x-scheme-handler/mailto"]})


def plan(chosen):
    """({source: packages to download}, included packages to remove) for a list of chosen apps."""
    add = {source: [p for p in APPS if p in chosen and APPS[p]["source"] == source]
           for source in ("repo", "multilib", "aur")}
    remove = [p for p in APPS if p not in chosen and APPS[p]["included"]]
    return add, remove


def downloads(chosen):
    return [p for packages in plan(chosen)[0].values() for p in packages]


def first(chosen, category):
    return next((p for p in APPS if p in chosen and APPS[p]["category"] == category), None)
