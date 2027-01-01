# shellcheck shell=sh
# Shortcuts to the BlackArch tools that live in an isolated environment or have no
# command of their own (/opt/apps/.bin). They go at the end of PATH: they never hide a
# system program, and inside the tool's environment the real one is used.
append_path '/opt/apps/.bin'
export PATH
