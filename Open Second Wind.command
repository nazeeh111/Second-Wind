#!/bin/zsh
set -eu
cd -- "${0:A:h}"
umask 077
if ! python3 -B -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  print -u2 "Second Wind needs Python 3.11 or newer on your PATH."
  exit 1
fi
open_second_wind_browser() {
  print "Opening the local web edition."
  exec python3 -B -m secondwind serve --open --port 0
}
if ! command -v swiftc >/dev/null || ! xcrun --find swiftc >/dev/null 2>&1; then
  open_second_wind_browser
fi
mkdir -p .state
if [[ ! -x .state/SecondWind || mac/SecondWind.swift -nt .state/SecondWind ]]; then
  print "Preparing the Mac window…"
  next=".state/SecondWind.next.$$"
  if swiftc -swift-version 5 -module-cache-path .state/swift-cache mac/SecondWind.swift -o "$next"; then
    mv "$next" .state/SecondWind
  else
    print -u2 "Swift could not build the desktop window."
    open_second_wind_browser
  fi
fi
exec .state/SecondWind
