// KalOS layout: a slim top bar (search, current app, clock, status, power), a full-width taskbar
// at the bottom (KalOS menu and apps, centred), and the wallpaper.
// Plasma runs this once per user at login (it remembers the file name),
// replacing whatever panels exist. Users can still customise it afterwards.
panels().forEach(function (old) { old.remove(); });

var bar = new Panel;
bar.location = "top";
bar.height = 36;
bar.floating = false;
bar.opacity = "translucent";

// Left: search and overview, then the window you're using
bar.addWidget("org.kalos.start");
bar.addWidget("org.kalos.windowtitle");

// Middle: a spacer on each side keeps the clock centred
bar.addWidget("org.kde.plasma.panelspacer");
bar.addWidget("org.kalos.clock"); // options: KalOS Settings, Date & Time
bar.addWidget("org.kde.plasma.panelspacer");

// Right: status icons, notifications, Control Center, power
var tray = bar.addWidget("org.kde.plasma.systemtray");
// Sound and brightness live in the Control Center; their full menus stay under the tray arrow.
// Notifications are KalOS's own, so the tray gets its usual list minus Plasma's notifications applet.
// Listing that one as "known" stops the tray adding it back.
tray.currentConfigGroup = ["General"];
tray.writeConfig("hiddenItems", ["org.kde.plasma.volume", "org.kde.plasma.brightness"]);
var trayItems = ["kscreen", "plasma.battery", "plasma.bluetooth", "plasma.brightness", "plasma.cameraindicator",
    "plasma.clipboard", "plasma.devicenotifier", "plasma.dwellclicker", "plasma.keyboardlayout",
    "plasma.manage-inputmethod", "plasma.mediacontroller", "plasma.networkmanagement", "plasma.volume"
].map(function (name) { return "org.kde." + name; });
tray.writeConfig("extraItems", trayItems);
tray.writeConfig("knownItems", trayItems.concat(["org.kde.plasma.notifications"]));
bar.addWidget("org.kalos.notifications");
bar.addWidget("org.kalos.controlcenter");
bar.addWidget("org.kalos.power");

var taskbar = new Panel;
taskbar.location = "bottom";
taskbar.height = 48;
taskbar.floating = false;
taskbar.opacity = "translucent";
taskbar.lengthMode = "fill";
taskbar.hiding = "none";
// A spacer on each side centres the apps; KalOS Settings can put them on the left instead.
taskbar.addWidget("org.kde.plasma.panelspacer");
taskbar.addWidget("org.kalos.launcher"); // options: KalOS Settings, Launcher
var tasks = taskbar.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [
    "applications:org.kalos.files.desktop",
    "applications:firefox.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:org.kde.kate.desktop",
    "applications:org.kalos.settings.desktop",
    "applications:org.kalos.packages.desktop"
].filter(function (launcher) { return applicationExists(launcher.replace("applications:", "")); }));
taskbar.addWidget("org.kde.plasma.panelspacer");
taskbar.addWidget("org.kalos.desktop"); // thin strip in the far corner, as on Windows

desktops().forEach(function (desktop) {
    desktop.wallpaperPlugin = "org.kde.image";
    desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desktop.writeConfig("Image", "file:///usr/share/wallpapers/kalos.svg");
});
