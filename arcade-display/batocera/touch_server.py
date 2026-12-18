#!/usr/bin/env python3
"""Add touchscreen routes while running the existing companion unchanged."""
import sys
import server
from touch_controls import Controls, TouchKeyboard, make_handler


def main():
    keyboard = TouchKeyboard()
    controls = Controls(server.STATE.snapshot, keyboard)
    server.Handler = make_handler(server.Handler, controls)
    if keyboard.error:
        server.log('touch.keyboard.unavailable', error=keyboard.error)
    try:
        return server.serve()
    finally:
        keyboard.close()


if __name__ == '__main__':
    sys.exit(main())
