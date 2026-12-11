#!/usr/bin/env bash
#
# Builds libyices from the SRI-CSL/yices2 sources and installs it under PREFIX,
# so that the tests can run against it (see .github/workflows/tests.yml).
#
# usage: build-libyices.sh REF PREFIX
#   REF     a branch, a tag or a commit of the yices2 repository
#   PREFIX  where to install; the library ends up in PREFIX/lib
#
# The repository defaults to https://github.com/SRI-CSL/yices2.git, set YICES_REPO to use another one.
# Needs a C compiler, GNU make, autoconf, gperf and the GMP library and headers.
# MCSAT is not enabled: the Python tests do not need it, and it would need libpoly and CUDD.

set -euo pipefail

ref=${1:?usage: build-libyices.sh REF PREFIX}
prefix=${2:?usage: build-libyices.sh REF PREFIX}
repo=${YICES_REPO:-https://github.com/SRI-CSL/yices2.git}

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# a shallow fetch of exactly REF; unlike "git clone --branch" this also takes a commit
git init --quiet "$work/yices2"
cd "$work/yices2"
git fetch --quiet --depth 1 "$repo" "$ref"
git checkout --quiet FETCH_HEAD
echo "building libyices from $(git rev-parse HEAD) ($ref)"

if [ "$(uname)" = "Darwin" ]; then
  # the Homebrew GMP is not on the default search paths
  brew_prefix=$(brew --prefix)
  export CPPFLAGS="-I$brew_prefix/include ${CPPFLAGS:-}"
  export LDFLAGS="-L$brew_prefix/lib ${LDFLAGS:-}"
  jobs=$(sysctl -n hw.ncpu)
else
  jobs=$(nproc)
fi

autoconf
./configure --prefix="$prefix"
make -j"$jobs"
make install

echo "installed in $prefix:"
ls -l "$prefix/lib"
