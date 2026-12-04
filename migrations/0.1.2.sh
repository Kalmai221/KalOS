# Window title bars are now drawn by org.kalos.decoration: move people still on the old KalOS theme.
shopt -s nullglob
for config in /home/*/.config/kwinrc; do
  grep -qx 'theme=__aurorae__svg__KalOS' "$config" || continue
  # as the file's owner, so it stays theirs
  runuser -u "$(stat -c %U "$config")" -- sed -i '/^\[org\.kde\.kdecoration2\]/,/^\[/ {
    s/^library=.*/library=org.kde.kwin.aurorae/
    s/^theme=.*/theme=org.kalos.decoration/
  }' "$config"
done

# Menus are drawn by the widget theme, which each person has a copy of: give them the new one.
theme='.config/Kvantum/KvArcDark#'
for home in /home/*; do
  [[ -d $home/$theme && -d /etc/skel/$theme ]] || continue
  runuser -u "$(stat -c %U "$home/$theme")" -- cp -- /etc/skel/"$theme"/* "$home/$theme/"
done
