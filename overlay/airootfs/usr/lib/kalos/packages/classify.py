"""Sorts packages into store categories from their name and description.

The AUR and the repositories carry no categories, so these are educated guesses. A package that is
not an app (libraries, language modules, headers, translations…), or that matches nothing, is left
out of the categories; search still finds it.
"""
import re

# (key, title, colour, icon, words that decide it). The first category that matches wins, so the
# more specific ones come first.
RULES = [
    ("drivers", "Drivers and hardware", "#64748b", "preferences-system",
     r"-dkms\b|\bdkms\b|\bdrivers?\b|\bfirmware\b|\bkernel modules?\b|\bprinter\b|\bscanner\b|\brgb\b|\bfan control|\boverclock"),
    ("fonts", "Fonts", "#a855f7", "preferences-desktop-font",
     r"^(ttf|otf|woff2?)-|-fonts?\b|\bfont family\b|\btypeface\b|\bfonts?\b(?!.*(editor|manager))"),
    ("themes", "Themes and looks", "#ec4899", "preferences-desktop-theme",
     r"\b(gtk|kde|plasma|icon|cursor|sddm|grub|kvantum|colou?r) ?themes?\b|-theme\b|-icons?(-theme)?\b|-cursors?\b|\bwallpapers?\b|\bwidget for (kde|plasma)|\bplasmoid\b|\bconky\b"),
    ("emulators", "Emulators and compatibility", "#7c3aed", "applications-other",
     r"\bemulat(or|ion|es)\b|\bvirtual machine\b|\bvirtuali[sz]ation\b|\bwine\b|\bproton\b|\blibretro\b|\bretroarch\b"),
    ("games", "Games", "#16a34a", "applications-games",
     r"\bgames?\b|\bgaming\b|\bminecraft\b|\brpg\b|\broguelike\b|\barcade\b|\bplatformer\b|\bpuzzle\b|\bshooter\b|\bchess\b|\blauncher for\b.*\b(steam|epic|gog)\b|\bsteam\b"),
    ("browsers", "Browsers", "#2563eb", "firefox",
     r"\bweb ?browsers?\b|\bbrowser\b(?!.*(extension|plugin|file|database))"),
    ("email", "Email", "#0ea5e9", "thunderbird",
     r"\be-?mail\b|\bmail (client|and news|reader)|\bimap\b|\bmailbox\b"),
    ("communication", "Chat and calls", "#6d28d9", "discord",
     r"\bchat\b|\bmessag(e|ing|enger)\b|\birc client\b|\bmatrix client\b|\bvoip\b|\bvideo (call|conferenc)|\bdiscord\b|\btelegram\b|\bslack\b|\bwhatsapp\b|\bmastodon\b|\bsocial\b"),
    ("security", "Security and privacy", "#dc2626", "keepassxc",
     r"\bpassword (manager|safe)\b|\bencrypt|\bantivirus\b|\bfirewall\b|\bsecurity (tool|scanner|audit)|\bprivacy\b|\b2fa\b|\botp\b|\bauthenticator\b|\bpenetration\b|\bforensic|\bmalware\b"),
    ("vpn", "VPN and networking", "#0891b2", "network-workgroup",
     r"\bvpn\b|\bwireguard\b|\bnetwork (monitor|manager|scanner|tool|analy)|\bproxy\b|\bdns\b|\bssh client\b|\bremote desktop\b|\bwi-?fi\b|\bbluetooth\b|\bpacket\b"),
    ("downloads", "Downloads and sharing", "#0d9488", "qbittorrent",
     r"\bdownload(er|s| manager)\b|\b(bit)?torrent|\bfile (sharing|transfer)\b|\bftp client\b|\bsync(hroni[sz])?\b|\bcloud storage\b|\bbackup\b"),
    ("music", "Music and audio", "#d946ef", "multimedia-audio-player",
     r"\bmusic\b|\baudio (player|editor|recorder|workstation|files)|\b(edit|record)(s|ing)? (and edit )?audio|\bpodcasts?\b|\bsynth(esi[sz]er)?\b|\bspotify\b|\bmp3\b|\bequali[sz]er\b|\bmidi\b|\bdaw\b|\bsound\b"),
    ("video", "Video and TV", "#e11d48", "vlc",
     r"\bvideos?\b|\b(multi)?media (player|center|centre)\b|\bstreaming\b|\bscreen (recorder|cast)|\bsubtitles?\b|\biptv\b|\byoutube\b|\btv\b|\bmovies?\b|\banime\b"),
    ("photos", "Photos and viewing", "#f97316", "gwenview",
     r"\b(image|photo|picture) (viewer|manager|organi[sz]er|gallery)\b|\bphotos?\b|\bscreenshots?\b|\braw (developer|converter|processing)\b|\bcamera\b|\bwebcam\b"),
    ("graphics", "Graphics and design", "#ea580c", "gimp",
     r"\bdraw(ing)?\b|\bpaint(ing)?\b|\b(image|photo|vector|svg|pixel art) editor\b|\bimage manipulation\b|\b3d (model|render|cad)|\bcad\b|\banimation\b|\bdesign tool\b|\bdiagrams?\b|\bwhiteboard\b|\bgraphics editor\b"),
    ("notes", "Notes and productivity", "#ca8a04", "obsidian",
     r"\bnote[- ]?taking\b|\bnotes?\b|\bto-?do\b|\btask (manager|list)\b(?!.*process)|\bcalendar\b|\bmind ?map|\bpomodoro\b|\btime track|\bknowledge base\b|\bjournal(ing)?\b|\bproductivity\b"),
    ("office", "Office and documents", "#d97706", "libreoffice-startcenter",
     r"\boffice suite\b|\bword processor\b|\bspreadsheet\b|\bpresentation\b|\bpdf\b|\be-?book\b|\bepub\b|\bdocument (viewer|editor|reader)\b|\bcomic\b|\blatex editor\b|\btranslat(e|or|ion tool)\b|\bdictionary\b"),
    ("finance", "Money", "#65a30d", "accessories-calculator",
     r"\baccounting\b|\bfinance\b|\bbudget\b|\bcrypto ?currenc|\bwallet\b|\bbitcoin\b|\bethereum\b|\btrading\b|\binvoic"),
    ("education", "Education", "#84cc16", "applications-education",
     r"\beducation(al)?\b|\blearn(ing)? (to|app|tool)\b|\bflash ?cards?\b|\btyping tutor\b|\blanguage learning\b|\bquiz\b|\bastronomy\b|\bplanetarium\b"),
    ("science", "Science and maths", "#14b8a6", "applications-science",
     r"\bscientific\b|\bmathemat|\bcalculator\b|\bplot(ting)?\b|\bstatistic|\bphysics\b|\bchemistry\b|\bbiology\b|\bbioinformatic|\bsimulat(or|ion)\b|\bgis\b|\bnumerical\b|\bmachine learning\b"),
    ("editors", "Code editors", "#0f9d8a", "visual-studio-code",
     r"\b(code|text|source) editor\b|\bide\b|\bintegrated development\b|\bvim\b|\bemacs\b|\bneovim\b|\bvisual studio code\b"),
    ("terminals", "Terminals and shells", "#475569", "utilities-terminal",
     r"\bterminal (emulator|multiplexer)\b|\bshell (prompt|plugin)\b|^zsh-|^fish-|\bcommand[- ]line shell\b"),
    ("development", "Developer tools", "#059669", "applications-development",
     r"\bcompiler\b|\bdebugger\b|\bsdk\b|\bgit\b|\bdeveloper tool|\bbuild (system|tool)\b|\bdatabase (client|manager|tool|gui)\b|\bapi (client|testing)\b|\blint(er)?\b|\bformatter\b|\bdocker\b|\bkubernetes\b|\bprofiler\b|\bprogramming\b|\bcode (review|generator|analy)"),
    ("files", "Files and archives", "#3b82f6", "system-file-manager",
     r"\bfile manager\b|\barchiv(e|er|ing)\b|\bcompress|\bextract(or)?\b|\bduplicate files?\b|\brename(r)?\b|\bfile search\b|\bdisk usage\b"),
    ("system", "System tools", "#6b7280", "utilities-system-monitor",
     r"\bsystem (monitor|information|tool|tray|settings|cleaner|utility)\b|\bprocess (viewer|monitor|manager)\b|\bmonitoring\b|\bpartition|\bboot(loader| manager)?\b|\bpackage (manager|helper)\b|\baur helper\b|\bpower management\b|\bbattery\b|\bclipboard\b|\bapp(lication)? launcher\b|\bwindow manager\b|\bdisplay manager\b|\bnotification daemon\b|\bstatus bar\b"),
]

CATEGORIES = [{"key": key, "title": title, "tint": tint, "symbol": symbol} for key, title, tint, symbol, _ in RULES]
KEYS = [c["key"] for c in CATEGORIES]
_COMPILED = [(key, re.compile(words)) for key, _, _, _, words in RULES]

# Not apps: parts that other software uses.
_NOT_AN_APP = re.compile(
    r"^(python2?|perl|ruby|haskell|nodejs|ocaml|rust|golang|go|php|lua\d*|r|java|dotnet|mingw-w64|lib32|aarch64|arm|riscv\d*|gst)-"
    r"|^lib(?!re)[a-z0-9]|-(headers|devel|dev|docs?|i18n|l10n|debug|data|common|bindings|sdk-docs|lang|assets|completions)(-git|-bin)?$|-i18n-"
    r"|-(mod|plugin|plugins|extension|addon)(-|$)|^(vim|emacs|nvim|aspell|hunspell|hyphen|mythes|gambas3|akonadi)-|-connector$|-integration$|-(web)?(engine|kit|view)(-git|-bin)?$|-webengine|^webkit")
_PART_WORDS = re.compile(r"\b(library|libraries|bindings?|header files|headers for|module for (python|perl|ruby|node)|python (module|package|wrapper)|(plugin|extension|add-?on|integration|completions?) (for|to)|message bus|provides support for|(rendering|browser|web) engine|webview|language pack|spell(ing)? ?check(er)? dictionar(y|ies))\b")


def category(name, about):
    """The category key, or "" when the package is not an app or nothing fits."""
    if _NOT_AN_APP.search(name):
        return ""
    text = about.lower()
    if _PART_WORDS.search(text):
        return ""
    # the name says more than a passing word in the description
    for key, words in _COMPILED:
        if words.search(name):
            return key
    for key, words in _COMPILED:
        if words.search(text):
            return key
    return ""
