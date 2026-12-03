"""Opens KalOS Settings wherever the desktop asks for KDE System Settings or one of its modules.

usage: open.py [anything] [kcm_name …]
"""
import os
import sys

MODULES = {
    "kcm_access": "accessibility",
    "kcm_activities": "workspace",
    "kcm_animations": "appearance",
    "kcm_autostart": "apps",
    "kcm_baloofile": "search",
    "kcm_bluetooth": "bluetooth",
    "kcm_cellular_network": "network",
    "kcm_clock": "clock",
    "kcm_colors": "look",
    "kcm_componentchooser": "apps",
    "kcm_cursortheme": "themes",
    "kcm_desktoppaths": "storage",
    "kcm_desktoptheme": "look",
    "kcm_device_automounter": "storage",
    "kcm_feedback": "search",
    "kcm_filetypes": "apps",
    "kcm_fontinst": "fonts",
    "kcm_fonts": "fonts",
    "kcm_gamecontroller": "devices",
    "kcm_icons": "themes",
    "kcm_kaccounts": "about",
    "kcm_kded": "workspace",
    "kcm_keyboard": "keyboard",
    "kcm_keys": "shortcuts",
    "kcm_kscreen": "display",
    "kcm_kwin_effects": "effects",
    "kcm_kwin_scripts": "effects",
    "kcm_kwin_virtualdesktops": "windows",
    "kcm_kwindecoration": "look",
    "kcm_kwinoptions": "behaviour",
    "kcm_kwinrules": "behaviour",
    "kcm_kwinscreenedges": "behaviour",
    "kcm_kwintabbox": "behaviour",
    "kcm_kwintouchscreen": "devices",
    "kcm_kwinxwayland": "behaviour",
    "kcm_landingpage": "appearance",
    "kcm_lookandfeel": "look",
    "kcm_mobile_hotspot": "network",
    "kcm_mobile_power": "power",
    "kcm_mobile_wifi": "network",
    "kcm_mobile_wired": "network",
    "kcm_mouse": "mouse",
    "kcm_netpref": "network",
    "kcm_networkmanagement": "network",
    "kcm_nightlight": "appearance",
    "kcm_nighttime": "appearance",
    "kcm_notifications": "notifications",
    "kcm_plasmasearch": "search",
    "kcm_powerdevilprofilesconfig": "power",
    "kcm_proxy": "network",
    "kcm_pulseaudio": "sound",
    "kcm_qtquicksettings": "workspace",
    "kcm_recentFiles": "search",
    "kcm_regionandlang": "region",
    "kcm_screenlocker": "power",
    "kcm_sddm": "login",
    "kcm_smserver": "workspace",
    "kcm_solid_actions": "storage",
    "kcm_soundtheme": "look",
    "kcm_spellchecking": "region",
    "kcm_splashscreen": "look",
    "kcm_style": "look",
    "kcm_tablet": "devices",
    "kcm_touchpad": "mouse",
    "kcm_touchscreen": "devices",
    "kcm_users": "users",
    "kcm_virtualkeyboard": "keyboard",
    "kcm_wallpaper": "appearance",
    "kcm_webshortcuts": "search",
    "kcm_workspace": "workspace",
}


def page_for(arguments):
    for argument in arguments:
        name = os.path.basename(argument).removesuffix(".desktop")
        for candidate in (name, "kcm_" + name):
            if candidate in MODULES:
                return MODULES[candidate]
    return "appearance"


if __name__ == "__main__":
    main = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main.py")
    os.execv(sys.executable, [sys.executable, main, page_for(sys.argv[1:])])
