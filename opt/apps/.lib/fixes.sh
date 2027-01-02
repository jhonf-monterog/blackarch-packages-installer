# shellcheck shell=bash
# fixes.sh - what the scripts of fixes/ use (not run on its own).
#
# Some packages do not work as BlackArch publishes them. Each script of fixes/ has the name of
# a package and leaves it working: env/ runs it, as root, inside the environments that have
# that package when they are built, so what it installs or changes is only seen in them.

python_version="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
export site="/usr/lib/python$python_version/site-packages" site2=/usr/lib/python2.7/site-packages
export PIP_ROOT_USER_ACTION=ignore PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1 PIP_NO_INPUT=1 PYTHONWARNINGS=ignore
# GCC no longer accepts what the C of old libraries does
export CFLAGS='-O2 -std=gnu17 -Wno-incompatible-pointer-types -Wno-implicit-function-declaration -Wno-implicit-int -Wno-int-conversion'

# libraries of PyPI, for Python 3 and for Python 2
pypi() { python3 -m pip install --quiet --break-system-packages --prefix /usr "$@"; }
pypi2() {
  # BlackArch's pip does not work with the libraries that it was separated from: the original does
  [ -d "$site2/pip/_vendor/urllib3" ] || python2 -m pip install --quiet --prefix /usr --ignore-installed pip==20.3.4
  python2 -m pip install --quiet --prefix /usr "$@"
}

# the program uses the libraries of DIRECTORY/venv, and its package does not get to install them:
# it uses those of the environment
venv() { python3 -m venv --clear --system-site-packages "$1/venv"; }
venv2() { python2 -m virtualenv --quiet --clear --system-site-packages "$1/venv"; }

# the program only works with the Python and the libraries of its time: an environment with them,
# as they were on DATE:
#   old_venv DIRECTORY PYTHON DATE LIBRARIES...
old_venv() {
  local venv="$1/venv" python="$2" date="$3"
  shift 3
  export UV_PYTHON_INSTALL_DIR=/usr/lib/old-python UV_PYTHON_INSTALL_MIRROR=https://github.com/astral-sh/python-build-standalone/releases/download
  export UV_PYTHON_PREFERENCE=only-managed UV_SYSTEM_CERTS=1 UV_NO_CACHE=1 UV_LINK_MODE=copy
  uv venv --quiet --clear --python "$python" "$venv"
  uv pip install --quiet --python "$venv/bin/python" --exclude-newer "$date" "$@"
}

# libraries of Ruby, from rubygems.org
gems() { gem install --quiet --no-document --no-user-install --install-dir "$(gem environment gemdir)" --bindir /usr/bin "$@"; }

# the libraries of DIRECTORY/Gemfile, that the package could not install, and others that it
# does not declare:
#   gemfile DIRECTORY [GEMS...]
gemfile() (
  local gem
  cd "$1" || exit
  shift
  sed --in-place 's|gems.ruby-china.com|rubygems.org|; /add.*dependency.*bundler/d; /^gem .bundler/d' Gemfile ./*.gemspec 2> /dev/null || true
  # Ruby used to bring these
  for gem in base64 csv erb getoptlong ostruct logger benchmark bigdecimal mutex_m drb observer cgi rexml webrick "$@"; do
    grep --quiet "[\"']${gem}[\"']" Gemfile ./*.gemspec 2> /dev/null || echo "gem '$gem'" >> Gemfile
  done
  rm -f Gemfile.lock
  bundle config set --local path vendor/bundle
  bundle config set --local without 'development test docs spec prof'
  # with the libraries of the system, and not the copies that these two unpack on their own: they
  # would give their files to the user that made them, as unpack explains
  bundle config set --local build.nokogiri --use-system-libraries
  bundle config set --local build.sqlite3 --enable-system-libraries
  bundle install --quiet
)

# libraries of Perl, from cpan.org
cpan() { /usr/bin/vendor_perl/cpanm --quiet --notest --mirror https://www.cpan.org --mirror-only "$@"; }

# a file that a package lacks:
#   download URL SHA256 FILE
download() {
  mkdir --parents "$(dirname "$3")"   # the ones that curl makes are only for root
  curl --fail --silent --show-error --location --retry 5 --retry-all-errors --output "$3" "$1"
  sha256sum --check --quiet <<< "$2  $3"
}

# the files of an archive. They are root's: an archive says who made it, with a number that can
# be the one of a user of this system, who could then change what stays in the environment:
#   unpack FILE DIRECTORY [WHAT AND OPTIONS OF BSDTAR...]
unpack() { bsdtar --extract --no-same-owner --file "$1" --directory "$2" "${@:3}"; }

# libraries of an old version of an Arch package, which a program built with it still needs:
#   archive PACKAGE-VERSION-ARCHITECTURE SHA256 [EXTENSION] [FILES]
# Only its lib*.so.VERSION go in: the ones of the system have another version and stay
archive() {
  local file="$1.pkg.tar.${3:-zst}" name="${1%-*-*-*}"
  download "https://archive.archlinux.org/packages/${name:0:1}/$name/$file" "$2" "/tmp/$file"
  unpack "/tmp/$file" / --include "${4:-usr/lib/lib*.so.*}"
  rm "/tmp/$file"
}

# the code was written for an old Python 3: what Python has removed since then, back
old_python() {
  install -m 644 /opt/apps/.lib/compat.py "$site/blackarch_compat.py"
  echo "import blackarch_compat" > "$site/blackarch-compat.pth"
}

# the versions of the libraries that a Python program asks for are not the ones there are, and it
# works with them: it stops asking for a version
any_version() {
  local name
  for name; do
    rm -f {"$site","$site2"}/"$name"-*.egg-info/requires.txt
    sed --in-place '/^Requires-Dist/d' {"$site","$site2"}/"$name"-*.{dist-info/METADATA,egg-info/PKG-INFO} 2> /dev/null || true
  done
}

# Ruby has removed File.exists? and Dir.exists?: now they are exist?
old_ruby() { grep --recursive --files-with-matches --null 'exists?' "$@" | xargs --null --no-run-if-empty sed --in-place 's/\b\(File\|Dir\|FileTest\)\(\.\|::\)exists?/\1\2exist?/g'; }

# the command opens its program with Python 2, and the code is already for Python 3:
#   to_python3 COMMAND...
to_python3() { (cd /usr/bin && sed --in-place --follow-symlinks 's/python2\(\.7\)\?\|python23/python3/' "$@"); }

# the command looks for its program where it is not:
#   launch COMMAND DIRECTORY PROGRAM...
launch() {
  local command="/usr/bin/$1" directory="$2"
  shift 2
  rm -f "$command"
  printf '#!/bin/bash\ncd %q && exec env %s "$@"\n' "$directory" "$*" > "$command"
  chmod 755 "$command"
}
