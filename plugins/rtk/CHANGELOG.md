# Changelog

## 0.2.0

New plugin. Its hook gives the output of each Bash command to rtk after the run, so rtk changes no command and auto mode refuses no call because of a rewrite. `/rtk:setup` installs rtk 1.4.0 with a fixed checksum, turns the rewrite off, and removes the old rtk hooks from the user settings, with a question before each change.
