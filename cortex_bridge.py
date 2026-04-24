import asyncio
import json
import ssl
import websockets
import sys
import argparse

class CortexBridge:
    def __init__(self, client_id, client_secret, subscriptions, local_port=8080):
        self.client_id = client_id
        self.client_secret = client_secret
        self.subscriptions = subscriptions
        self.local_port = local_port
        self.cortex_url = "wss://localhost:6868"
        self.token = None
        self.session_id = None
        self.headset_id = None
        self.clients = set()
        
        # Events to synchronize with Cortex notifications
        self.scan_finished_event = asyncio.Event()
        self.connection_confirmed_event = asyncio.Event()
        
        # SSL context for self-signed certificates used by Cortex
        self.ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.ssl_context.check_hostname = False
        self.ssl_context.verify_mode = ssl.CERT_NONE

    async def register_local_client(self, websocket):
        """Handle incoming local WebSocket connections."""
        print(f"Local client connected: {websocket.remote_address}")
        self.clients.add(websocket)
        try:
            await websocket.wait_closed()
        finally:
            self.clients.remove(websocket)
            print(f"Local client disconnected: {websocket.remote_address}")

    async def broadcast(self, message):
        """Send message to all connected local clients."""
        if not self.clients:
            return
        # Create a list of send tasks
        tasks = [asyncio.create_task(client.send(message)) for client in self.clients]
        if tasks:
            await asyncio.wait(tasks)

    async def call(self, ws, method, params=None, msg_id=1):
        """Generic JSON-RPC call helper."""
        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "id": msg_id
        }
        if params:
            payload["params"] = params
        
        await ws.send(json.dumps(payload))
        # For setup, we wait for the specific response matching the ID
        while True:
            response_str = await ws.recv()
            response = json.loads(response_str)
            
            # We also need to catch warnings here if they arrive during setup
            if "warning" in response:
                self.handle_warning(response["warning"])
                continue # Keep waiting for the actual RPC response
                
            if response.get("id") == msg_id:
                return response

    def handle_warning(self, warning):
        code = warning.get("code")
        message = warning.get("message")
        print(f"[Cortex Warning] {code}: {message}")
        if code == 142:
            self.scan_finished_event.set()
        elif code == 104:
            self.connection_confirmed_event.set()

    async def run(self):
        # Start local WS server
        local_server = await websockets.serve(self.register_local_client, "0.0.0.0", self.local_port)
        print(f"Local rebroadcast server started on ws://localhost:{self.local_port}")

        async with websockets.connect(self.cortex_url, ssl=self.ssl_context) as ws:
            print(f"Connected to Cortex at {self.cortex_url}")

            # 1. Request Access (optional but good practice)
            print("Requesting access...")
            await self.call(ws, "requestAccess", {
                "clientId": self.client_id,
                "clientSecret": self.client_secret
            }, msg_id=1)

            # 2. Authorize
            print("Authorizing...")
            auth_resp = await self.call(ws, "authorize", {
                "clientId": self.client_id,
                "clientSecret": self.client_secret
            }, msg_id=2)
            
            if "error" in auth_resp:
                print(f"Auth failed: {auth_resp['error']}")
                return
            
            self.token = auth_resp["result"]["cortexToken"]
            print("Authorization successful.")

            # 3. Query Headsets
            print("Querying headsets...")
            query_resp = await self.call(ws, "queryHeadsets", msg_id=3)
            
            # According to user: wait for warning 142 (Scan Finished)
            print("Waiting for scan to finish (warning 142)...")
            try:
                await asyncio.wait_for(self.scan_finished_event.wait(), timeout=10.0)
            except asyncio.TimeoutError:
                print("Wait for scan timed out, proceeding with current results.")

            # Re-query if needed or use the results from query_resp
            headsets = query_resp.get("result", [])
            if not headsets:
                # Try querying again after scan
                query_resp = await self.call(ws, "queryHeadsets", msg_id=4)
                headsets = query_resp.get("result", [])

            if not headsets:
                print("No headsets found.")
                return

            self.headset_id = headsets[0]["id"]
            print(f"Found {len(headsets)} headset(s). Selecting the first one: {self.headset_id}")

            # 4. Connect Headset
            print(f"Connecting to headset {self.headset_id}...")
            await self.call(ws, "controlDevice", {
                "command": "connect",
                "headset": self.headset_id
            }, msg_id=5)

            # Wait for warning 104 (Connected)
            print("Waiting for connection confirmation (warning 104)...")
            try:
                await asyncio.wait_for(self.connection_confirmed_event.wait(), timeout=20.0)
            except asyncio.TimeoutError:
                print("Wait for connection confirmation timed out.")

            # 5. Create Session
            print("Creating session...")
            session_resp = await self.call(ws, "createSession", {
                "cortexToken": self.token,
                "headset": self.headset_id,
                "status": "active"
            }, msg_id=6)
            
            if "error" in session_resp:
                print(f"Failed to create session: {session_resp['error']}")
                return
            
            self.session_id = session_resp["result"]["id"]
            print(f"Session created: {self.session_id}")

            # 6. Subscribe
            print(f"Subscribing to streams: {self.subscriptions}...")
            sub_resp = await self.call(ws, "subscribe", {
                "cortexToken": self.token,
                "session": self.session_id,
                "streams": self.subscriptions
            }, msg_id=7)
            
            if "error" in sub_resp:
                print(f"Subscription failed: {sub_resp['error']}")
                return

            print("Subscription active. Rebroadcasting data...")

            # 7. Rebroadcast Loop
            async for message in ws:
                # We need to handle warnings even during data stream
                data = json.loads(message)
                print(data) # User added this print
                if "warning" in data:
                    self.handle_warning(data["warning"])
                
                # Rebroadcast the raw message to all local clients
                await self.broadcast(message)

def main():
    parser = argparse.ArgumentParser(description="Emotiv Cortex Bridge for TouchDesigner and other clients")
    parser.add_argument("--client_id", required=True, help="Emotiv Client ID")
    parser.add_argument("--client_secret", required=True, help="Emotiv Client Secret")
    parser.add_argument("--subscriptions", nargs="+", default=["eeg", "met", "dev"], help="List of streams to subscribe to")
    parser.add_argument("--port", type=int, default=8080, help="Local WebSocket port")
    
    args = parser.parse_args()

    bridge = CortexBridge(args.client_id, args.client_secret, args.subscriptions, args.port)
    
    try:
        asyncio.run(bridge.run())
    except KeyboardInterrupt:
        print("\nStopping bridge...")

if __name__ == "__main__":
    main()
