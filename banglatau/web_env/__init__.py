"""Local Synthetic Web Portals & Browser Sandbox (`banglatau/web_env`, `v6.0`)."""

from banglatau.web_env.driver import (
    WebDriver,
    WebTelemetry,
    compute_web_metrics,
    make_web_tools,
    replay_web_script,
)
from banglatau.web_env.server import BD_LOCATIONS, PortalApp, PortalHTTPServer, PortalResponse

__all__ = [
    "BD_LOCATIONS",
    "PortalApp",
    "PortalHTTPServer",
    "PortalResponse",
    "WebDriver",
    "WebTelemetry",
    "compute_web_metrics",
    "make_web_tools",
    "replay_web_script",
]
