import logging
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler

logger = logging.getLogger(__name__)


class HealthCheckHandler(SimpleHTTPRequestHandler):
    """
    Custom HTTP handler designed strictly to satisfy infrastructure health checks
    (e.g., Hugging Face Spaces, Docker, Kubernetes) without polluting system logs.
    """

    def do_GET(self) -> None:
        """Responds with a simple HTTP 200 OK and a plaintext confirmation."""
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()

        response_message = "Azaphis AI Core is running successfully! 🚀"
        self.wfile.write(response_message.encode("utf-8"))

    def log_message(self, format: str, *args) -> None:
        """
        Overrides the base method to silence standard access logs.

        Why: Cloud platforms ping the health endpoint every few seconds.
        Logging these requests would flood the console, increase storage costs,
        and obscure real application errors in the telemetry pipeline.
        """
        pass


def _run_server(port: int) -> None:
    """Instantiates and blocks on the HTTP server loop."""
    try:
        # Bind to all interfaces (0.0.0.0) to ensure external infrastructure routers can reach the port
        server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
        logger.info(f"Health Check HTTP server active on port {port}.")
        server.serve_forever()
    except Exception as e:
        logger.critical(f"Fatal error in the Health Check server: {e}", exc_info=True)


def start_health_check(port: int = 7860) -> None:
    """
    Spawns the HTTP health server in a background daemon thread.

    Why: This ensures the 'serve_forever' blocking call does not halt the main
    application initialization. Using daemon=True guarantees the application
    can shut down gracefully without waiting for this thread to exit.
    """
    thread = threading.Thread(target=_run_server, args=(port,), daemon=True)
    thread.start()
