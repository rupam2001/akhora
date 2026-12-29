#!/bin/bash
# Build everything the installer needs: the interface and a self-contained Python with locked packages.
set -euo pipefail
cd "$(dirname "$0")/.."

(cd ../frontend && npm run build)

lock=$(cat ../backend/uv.lock ../backend/.python-version | shasum | cut -d' ' -f1)
if [ "$(cat out/python/.lock 2>/dev/null)" != "$lock" ]; then
  rm -rf out/python && mkdir -p out
  version=$(cat ../backend/.python-version)
  uv python install "$version"
  cp -R "$(dirname "$(dirname "$(readlink -f "$(uv python find --managed-python --no-project "$version")")")")" out/python
  rm -f out/python/lib/python3.11/EXTERNALLY-MANAGED
  uv export --project ../backend --frozen --no-dev --no-hashes --quiet -o out/requirements.txt
  uv pip install --quiet --python out/python/bin/python3.11 --link-mode copy --compile-bytecode -r out/requirements.txt
  # Not used at run time.
  rm -rf out/python/include out/python/share out/python/lib/{tcl*,tk*,itcl*,thread*} out/python/lib/python3.11/{test,idlelib,tkinter,ensurepip}
  rm -rf out/python/lib/python3.11/site-packages/torch/{include,test}
  find out/python -name '*.a' -delete
  # Apple Silicon refuses to load unsigned libraries, and a few packages ship them.
  find out/python -type f \( -name '*.so' -o -name '*.dylib' \) -print0 |
    xargs -0 -n1 -P8 sh -c 'codesign -v "$0" 2>/dev/null || codesign --force --sign - "$0"'
  echo "$lock" > out/python/.lock
fi
du -sh out/python
