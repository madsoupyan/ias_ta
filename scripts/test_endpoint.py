#!/usr/bin/env python3
"""Local debug receiver for camera payloads.

Starts an HTTP server on port 8000 that prints the headers and JSON body of
every POST it receives, so you can point a camera (or the simulator) at it and
inspect the raw payload before wiring it to the real ingest endpoint.

    python3 scripts/test_endpoint.py

Then configure the camera's HTTP POST target to http://<your-ip>:8000/ and
watch the console output.
"""

from http.server import HTTPServer, BaseHTTPRequestHandler


class SimpleHTTPRequestHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)

        print("\n--- Received POST Request ---")
        print(f"Headers:\n{self.headers}")
        print(f"Body:\n{post_data.decode('utf-8')}")

        # Respond back to the client
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(b'{"status": "success", "message": "Data received!"}')


def main():
    # Bind to 0.0.0.0 so it accepts connections from any device on the network
    server_address = ('0.0.0.0', 8000)
    httpd = HTTPServer(server_address, SimpleHTTPRequestHandler)
    print("Listening on all interfaces at port 8000...")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
