""" Browser (pygbag / emscripten) detection, isolated from the rest of the app. """

import sys

IS_WEB = sys.platform == 'emscripten'
