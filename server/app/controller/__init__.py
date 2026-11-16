# Alias module to support 'from server.app.controller import ...' as well as 'from server.app.controllers import ...'
import sys
from server.app import controllers

sys.modules[__name__] = controllers
