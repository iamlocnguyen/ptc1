"""V1 Endpoints (Legacy Shim - Re-exporting from server.app.controllers)."""
import sys
from server.app import controllers

sys.modules[__name__] = controllers
