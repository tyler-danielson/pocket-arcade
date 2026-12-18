#!/usr/bin/env python3
"""Optional, bounded LAN TCP relay to the existing Pi Companion service.

No HTTP headers, cookies, bodies or authorization decisions are modified. The Pi
must explicitly allow the relay hostname/IP in its private public_hosts config.
"""
import argparse
import ipaddress
import json
from pathlib import Path
import select
import socket
import socketserver
import threading


class Relay(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, listen, target, networks, limit=32, idle_seconds=120):
        self.target = target
        self.networks = tuple(ipaddress.ip_network(value) for value in networks)
        self.capacity = threading.BoundedSemaphore(limit)
        self.idle_seconds = idle_seconds
        super().__init__(listen, Connection)

    def verify_request(self, request, client_address):
        peer = ipaddress.ip_address(client_address[0])
        return any(peer in network for network in self.networks) and self.capacity.acquire(False)

    def process_request(self, request, client_address):
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.capacity.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.capacity.release()


class Connection(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            with socket.create_connection(self.server.target, timeout=5) as upstream:
                downstream = self.request
                downstream.settimeout(10)
                upstream.settimeout(10)
                peers = {downstream:upstream, upstream:downstream}
                readers = list(peers)
                while readers:
                    ready, _, _ = select.select(readers, [], [], self.server.idle_seconds)
                    if not ready:
                        return
                    for source in ready:
                        data = source.recv(65536)
                        if data:
                            peers[source].sendall(data)
                        else:
                            readers.remove(source)
                            peers[source].shutdown(socket.SHUT_WR)
        except OSError:
            # A dead Pi or disconnected browser cannot terminate the listener.
            pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text())
    target = str(ipaddress.IPv4Address(config['pi_address']))
    port = int(config.get('port',8088))
    target_port = int(config.get('pi_port',8088))
    if not 1 <= port <= 65535 or not 1 <= target_port <= 65535:
        raise SystemExit('Choose valid TCP ports')
    with Relay((config.get('listen','0.0.0.0'),port), (target,target_port),
               config['allowed_networks']) as server:
        server.serve_forever()


if __name__ == '__main__':
    main()
