#!/bin/sh
set -eu

install -Dm644 live/includes.chroot/etc/tinyproxy/tinyproxy.conf /etc/tinyproxy/tinyproxy.conf
install -Dm644 live/includes.chroot/etc/christos/allowed-domains.conf /etc/christos/allowed-domains.conf
install -Dm644 live/includes.chroot/usr/local/share/christos/blocked.html /usr/local/share/christos/blocked.html
nft -f live/includes.chroot/etc/nftables.conf

tinyproxy -d -c /etc/tinyproxy/tinyproxy.conf &
proxy_pid=$!
trap 'kill "$proxy_pid" 2>/dev/null || true' EXIT
sleep 1
proxy=http://127.0.0.1:8888
curl --fail --silent --show-error --max-time 25 --proxy "$proxy" -o /dev/null https://scripturemargins.com/
curl --fail --silent --show-error --max-time 25 --proxy "$proxy" -o /dev/null https://deb.debian.org/debian/dists/trixie/Release
denied=$(curl --silent --show-error --max-time 8 --proxy "$proxy" -o /dev/null -w '%{http_code}' http://example.org/)
test "$denied" = 403
if curl --noproxy '*' --silent --connect-timeout 4 --max-time 5 -o /dev/null https://1.1.1.1/; then
    echo "An ordinary network client reached a direct connection." >&2
    exit 1
fi
echo "Scripture Margins and Debian updates work through the proxy. An unapproved domain and direct connection are blocked."
