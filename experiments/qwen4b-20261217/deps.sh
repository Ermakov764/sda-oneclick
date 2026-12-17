set -eu
cd "$HOME/qwen4b-20261217"
mkdir -p deps
cd deps
apt download libgomp1 > download.log 2>&1
for pkg in libgomp1*.deb; do dpkg-deb -x "$pkg" .; done
cd ..
LD_LIBRARY_PATH="$PWD/deps/usr/lib/x86_64-linux-gnu:$PWD/runtime" runtime/llama-server --help > help.txt 2>&1
