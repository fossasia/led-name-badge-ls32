#!/usr/bin/env python3
# -*- encoding: utf-8 -*-
#
# (C) 2019 juergen@fabmail.org
#
# This is an upload tool for e.g.
# https://www.sertronics-shop.de/computer/pc-peripheriegeraete/usb-gadgets/led-name-tag-11x44-pixel-usb
# The font_11x44[] data was downloaded from such a device.
#
# Ubuntu install:
# ---------------
#  sudo apt-get install python3-usb
#
# Optional for image support:
#  sudo apt-get install python3-pil
#
# Windows install:
# ----------------
# For Windows, we need to set up the libusb API for the LED badge device.
# The way described here, uses [libusb-win32](https://github.com/mcuee/libusb-win32/wiki)
# in a quite low level way and in a quite old version:
#
# - Please use version 1.2.6.0 of 'libusb-win32`. It's still available on the
#   [old project repo on SourceForge](https://sourceforge.net/projects/libusb-win32/files/libusb-win32-releases/1.2.6.0/)
# - Then
#     - Extract the downloaded zip file and go to the directory `libusb-win32-bin-1.2.6.0\bin`
#     - Right click on `inf-wizard.exe` and `Run as Administrator`
#     - `Next` -> Select `0x0416 0x5020 LS32 Custm HID` (or similar with the same IDs)
#     - `Next` -> `Next` -> Save as dialog `LS32_Sustm_HID.inf` -> `Save` (just to proceed, we don't need that file)
#     - `Install Now...` -> Driver Install Complete -> `OK`
#
# There are other - meanwhile recommended, but untested here - ways to install and setup
# newer versions of `libusb-win32`: use
# [Zadig](https://zadig.akeo.ie/) (it is also available from the old libusb-win32 repo on
# [GitHub repo](https://github.com/mcuee/libusb-win32/releases) of newer releases)
# or [libusbK](https://libusbk.sourceforge.net/UsbK3/index.html)
#
# Of course, Python is needed:
#
# - Download latest python from [python.org](https://www.python.org/downloads/),
# or specific versions from [here](https://www.python.org/downloads/windows/)
#     - Checkmark the following options
#         - `[x]` install Launcher for all Users
#         - `[x]` Add Python X.Y to PATH
#     - Click the `Install Now ...` text message.
#     - Optionally click on the 'Disable path length limit' text message. This is always a good thing to do.
#
# Install needed the Python packages. On some systems (esp. those with Python 2
# *and* 3 installed), you have to address Python 3 explicitly by using the
# command `pip3` instead of `pip`.
#
# - Run cmd.exe as Administrator, enter:
#
#         pip install pyusb
#         pip install pillow

#
# v0.1, 2019-03-05, jw  initial draught. HID code is much simpler than expected.
# v0.2, 2019-03-07, jw  support for loading bitmaps added.
# v0.3              jw  option -p to preload graphics for inline use in text.
# v0.4, 2019-03-08, jw  Warning about unused images added. Examples added to the README.
# v0.5,             jw  Deprecated -p and CTRL-characters. We now use embedding within colons(:)
#                       Added builtin icons and -l to list them.
# v0.6, 2019-03-14, jw  Added --mode-help with hints and example for making animations.
#                       Options -b --blink, -a --ants added. Removed -p from usage.
# v0.7, 2019-05-20, jw  Support pyhidapi, fallback to usb.core. Added python2 compatibility.
# v0.8, 2019-05-23, jw  Support usb.core on windows via libusb-win32
# v0.9, 2019-07-17, jw  Support 48x12 configuration too.
# v0.10, 2019-09-09, jw Support for loading monochrome images. Typos fixed.
# v0.11, 2019-09-29, jw New option --brightness added.
# v0.12, 2019-12-27, jw hint at pip3 -- as discussed in https://github.com/jnweiger/led-name-badge-ls32/issues/19
# v0.13, 2023-11-14, bs modularization.
#     Some comments about this big change:
#     * I wanted to keep this one-python-file-for-complete-command-line-usage, but also needed to introduce importable
#       classes for writing own content to the device (my upcoming GUI editor). Therefore, the file was renamed to an
#       importable python file, and forwarding python files are introduced with the old file names for full
#       compatibility.
#     * A bit of code rearranging and cleanup was necessary for that goal, but I hope the original parts are still
#       recognizable, as I tried to keep all this refactoring as less, as possible and sense-making, but did not do
#       the full clean-codish refactoring. Keeping the classes in one file is part of that refactoring-omittance.
#     * There is some initialization code executed in the classes not needed, if not imported. This is nagging me
#       somehow, but it is acceptable, as we do not need to save every processor cycle, here :)
#     * Have fun!
# v0.14, 2024-06-02, bs extending write methods.
#     * Preparation for further or updated write methods, like bluetooth.
#     * Automatic or manual write method and device selection, See -M and -D (substituting -H) resp.
#       get_available_methods() and get_available_device_ids().
# v0.15, 2026-12-26     Animated GIFs (and other multi-frame images) can be uploaded directly, see --frame-width.
#                       Images are scaled down to fit. New options --invert and --preview.
#                       Palette colors and transparency of images are respected.


import argparse
import difflib
import errno
import os
import re
import struct
import sys
import time
import unicodedata
import zlib
from array import array
from datetime import datetime


__version = "0.15"


class SimpleTextAndIcons:
    font_11x44 = (
        # 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
        0x00, 0x38, 0x6c, 0xc6, 0xc6, 0xfe, 0xc6, 0xc6, 0xc6, 0xc6, 0x00,
        0x00, 0xfc, 0x66, 0x66, 0x66, 0x7c, 0x66, 0x66, 0x66, 0xfc, 0x00,
        0x00, 0x7c, 0xc6, 0xc6, 0xc0, 0xc0, 0xc0, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0xfc, 0x66, 0x66, 0x66, 0x66, 0x66, 0x66, 0x66, 0xfc, 0x00,
        0x00, 0xfe, 0x66, 0x62, 0x68, 0x78, 0x68, 0x62, 0x66, 0xfe, 0x00,
        0x00, 0xfe, 0x66, 0x62, 0x68, 0x78, 0x68, 0x60, 0x60, 0xf0, 0x00,
        0x00, 0x7c, 0xc6, 0xc6, 0xc0, 0xc0, 0xce, 0xc6, 0xc6, 0x7e, 0x00,
        0x00, 0xc6, 0xc6, 0xc6, 0xc6, 0xfe, 0xc6, 0xc6, 0xc6, 0xc6, 0x00,
        0x00, 0x3c, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x3c, 0x00,
        0x00, 0x1e, 0x0c, 0x0c, 0x0c, 0x0c, 0x0c, 0xcc, 0xcc, 0x78, 0x00,
        0x00, 0xe6, 0x66, 0x6c, 0x6c, 0x78, 0x6c, 0x6c, 0x66, 0xe6, 0x00,
        0x00, 0xf0, 0x60, 0x60, 0x60, 0x60, 0x60, 0x62, 0x66, 0xfe, 0x00,
        0x00, 0x82, 0xc6, 0xee, 0xfe, 0xd6, 0xc6, 0xc6, 0xc6, 0xc6, 0x00,
        0x00, 0x86, 0xc6, 0xe6, 0xf6, 0xde, 0xce, 0xc6, 0xc6, 0xc6, 0x00,
        0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0xfc, 0x66, 0x66, 0x66, 0x7c, 0x60, 0x60, 0x60, 0xf0, 0x00,
        0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xd6, 0xde, 0x7c, 0x06,
        0x00, 0xfc, 0x66, 0x66, 0x66, 0x7c, 0x6c, 0x66, 0x66, 0xe6, 0x00,
        0x00, 0x7c, 0xc6, 0xc6, 0x60, 0x38, 0x0c, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0x7e, 0x7e, 0x5a, 0x18, 0x18, 0x18, 0x18, 0x18, 0x3c, 0x00,
        0x00, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x6c, 0x38, 0x10, 0x00,
        0x00, 0xc6, 0xc6, 0xc6, 0xc6, 0xd6, 0xfe, 0xee, 0xc6, 0x82, 0x00,
        0x00, 0xc6, 0xc6, 0x6c, 0x7c, 0x38, 0x7c, 0x6c, 0xc6, 0xc6, 0x00,
        0x00, 0x66, 0x66, 0x66, 0x66, 0x3c, 0x18, 0x18, 0x18, 0x3c, 0x00,
        0x00, 0xfe, 0xc6, 0x86, 0x0c, 0x18, 0x30, 0x62, 0xc6, 0xfe, 0x00,

        # 'abcdefghijklmnopqrstuvwxyz'
        0x00, 0x00, 0x00, 0x00, 0x78, 0x0c, 0x7c, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0xe0, 0x60, 0x60, 0x7c, 0x66, 0x66, 0x66, 0x66, 0x7c, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x7c, 0xc6, 0xc0, 0xc0, 0xc6, 0x7c, 0x00,
        0x00, 0x1c, 0x0c, 0x0c, 0x7c, 0xcc, 0xcc, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x7c, 0xc6, 0xfe, 0xc0, 0xc6, 0x7c, 0x00,
        0x00, 0x1c, 0x36, 0x30, 0x78, 0x30, 0x30, 0x30, 0x30, 0x78, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x76, 0xcc, 0xcc, 0x7c, 0x0c, 0xcc, 0x78,
        0x00, 0xe0, 0x60, 0x60, 0x6c, 0x76, 0x66, 0x66, 0x66, 0xe6, 0x00,
        0x00, 0x18, 0x18, 0x00, 0x38, 0x18, 0x18, 0x18, 0x18, 0x3c, 0x00,
        0x0c, 0x0c, 0x00, 0x1c, 0x0c, 0x0c, 0x0c, 0x0c, 0xcc, 0xcc, 0x78,
        0x00, 0xe0, 0x60, 0x60, 0x66, 0x6c, 0x78, 0x78, 0x6c, 0xe6, 0x00,
        0x00, 0x38, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x3c, 0x00,
        0x00, 0x00, 0x00, 0x00, 0xec, 0xfe, 0xd6, 0xd6, 0xd6, 0xc6, 0x00,
        0x00, 0x00, 0x00, 0x00, 0xdc, 0x66, 0x66, 0x66, 0x66, 0x66, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0x00, 0x00, 0x00, 0xdc, 0x66, 0x66, 0x7c, 0x60, 0x60, 0xf0,
        0x00, 0x00, 0x00, 0x00, 0x7c, 0xcc, 0xcc, 0x7c, 0x0c, 0x0c, 0x1e,
        0x00, 0x00, 0x00, 0x00, 0xde, 0x76, 0x60, 0x60, 0x60, 0xf0, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x7c, 0xc6, 0x70, 0x1c, 0xc6, 0x7c, 0x00,
        0x00, 0x10, 0x30, 0x30, 0xfc, 0x30, 0x30, 0x30, 0x34, 0x18, 0x00,
        0x00, 0x00, 0x00, 0x00, 0xcc, 0xcc, 0xcc, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0x00, 0x00, 0x00, 0xc6, 0xc6, 0xc6, 0x6c, 0x38, 0x10, 0x00,
        0x00, 0x00, 0x00, 0x00, 0xc6, 0xd6, 0xd6, 0xd6, 0xfe, 0x6c, 0x00,
        0x00, 0x00, 0x00, 0x00, 0xc6, 0x6c, 0x38, 0x38, 0x6c, 0xc6, 0x00,
        0x00, 0x00, 0x00, 0x00, 0xc6, 0xc6, 0xc6, 0x7e, 0x06, 0x0c, 0xf8,
        0x00, 0x00, 0x00, 0x00, 0xfe, 0x8c, 0x18, 0x30, 0x62, 0xfe, 0x00,

        # '0987654321^ !"\0$%&/()=?` °\\}][{'
        0x00, 0x7c, 0xc6, 0xce, 0xde, 0xf6, 0xe6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0x7e, 0x06, 0x06, 0xc6, 0x7c, 0x00,
        0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0x7c, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0xfe, 0xc6, 0x06, 0x0c, 0x18, 0x30, 0x30, 0x30, 0x30, 0x00,
        0x00, 0x7c, 0xc6, 0xc0, 0xc0, 0xfc, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0xfe, 0xc0, 0xc0, 0xfc, 0x06, 0x06, 0x06, 0xc6, 0x7c, 0x00,
        0x00, 0x0c, 0x1c, 0x3c, 0x6c, 0xcc, 0xfe, 0x0c, 0x0c, 0x1e, 0x00,
        0x00, 0x7c, 0xc6, 0x06, 0x06, 0x3c, 0x06, 0x06, 0xc6, 0x7c, 0x00,
        0x00, 0x7c, 0xc6, 0x06, 0x0c, 0x18, 0x30, 0x60, 0xc6, 0xfe, 0x00,
        0x00, 0x18, 0x38, 0x78, 0x18, 0x18, 0x18, 0x18, 0x18, 0x7e, 0x00,
        0x38, 0x6c, 0xc6, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x40, 0x3c, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x18, 0x3c, 0x3c, 0x3c, 0x18, 0x18, 0x00, 0x18, 0x18, 0x00,
        0x66, 0x66, 0x22, 0x22, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x7c, 0x04, 0x14, 0x18, 0x10, 0x10, 0x20,
        0x10, 0x7c, 0xd6, 0xd6, 0x70, 0x1c, 0xd6, 0xd6, 0x7c, 0x10, 0x10,
        0x00, 0x60, 0x92, 0x96, 0x6c, 0x10, 0x6c, 0xd2, 0x92, 0x0c, 0x00,
        0x00, 0x38, 0x6c, 0x6c, 0x38, 0x76, 0xdc, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0x00, 0x02, 0x06, 0x0c, 0x18, 0x30, 0x60, 0xc0, 0x80, 0x00,
        0x00, 0x0c, 0x18, 0x30, 0x30, 0x30, 0x30, 0x30, 0x18, 0x0c, 0x00,
        0x00, 0x30, 0x18, 0x0c, 0x0c, 0x0c, 0x0c, 0x0c, 0x18, 0x30, 0x00,
        0x00, 0x00, 0x00, 0x7e, 0x00, 0x00, 0x7e, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x7c, 0xc6, 0xc6, 0x0c, 0x18, 0x18, 0x00, 0x18, 0x18, 0x00,
        0x18, 0x18, 0x10, 0x08, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x7c, 0x10, 0x10, 0x10, 0x10, 0x10, 0x10, 0x7c,
        0x00, 0x10, 0x28, 0x28, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x80, 0xc0, 0x60, 0x30, 0x18, 0x0c, 0x06, 0x02, 0x00, 0x00,
        0x00, 0x70, 0x18, 0x18, 0x18, 0x0e, 0x18, 0x18, 0x18, 0x70, 0x00,
        0x00, 0x3c, 0x0c, 0x0c, 0x0c, 0x0c, 0x0c, 0x0c, 0x0c, 0x3c, 0x00,
        0x00, 0x3c, 0x30, 0x30, 0x30, 0x30, 0x30, 0x30, 0x30, 0x3c, 0x00,
        0x00, 0x0e, 0x18, 0x18, 0x18, 0x70, 0x18, 0x18, 0x18, 0x0e, 0x00,

        # "@ ~ |<>,;.:-_#'+* "
        0x00, 0x00, 0x3c, 0x42, 0x9d, 0xa5, 0xad, 0xb6, 0x40, 0x3c, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xc0, 0xc0, 0x00, 0x00, 0x00,
        0x00, 0x76, 0xdc, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x08, 0x08, 0x7c, 0x08, 0x08, 0x18, 0x18, 0x28, 0x28, 0x48, 0x18,
        0x00, 0x18, 0x18, 0x18, 0x18, 0x00, 0x18, 0x18, 0x18, 0x18, 0x00,
        0x00, 0x06, 0x0c, 0x18, 0x30, 0x60, 0x30, 0x18, 0x0c, 0x06, 0x00,
        0x00, 0x60, 0x30, 0x18, 0x0c, 0x06, 0x0c, 0x18, 0x30, 0x60, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x30, 0x30, 0x10, 0x20,
        0x00, 0x00, 0x00, 0x18, 0x18, 0x00, 0x00, 0x18, 0x18, 0x08, 0x10,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x30, 0x30, 0x00,
        0x00, 0x00, 0x00, 0x18, 0x18, 0x00, 0x00, 0x18, 0x18, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0xfe, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xff,
        0x00, 0x6c, 0x6c, 0xfe, 0x6c, 0x6c, 0xfe, 0x6c, 0x6c, 0x00, 0x00,
        0x18, 0x18, 0x08, 0x10, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x18, 0x18, 0x7e, 0x18, 0x18, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x66, 0x3c, 0xff, 0x3c, 0x66, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,

        # "äöüÄÖÜß"
        0x00, 0xcc, 0xcc, 0x00, 0x78, 0x0c, 0x7c, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0xc6, 0xc6, 0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0xcc, 0xcc, 0x00, 0xcc, 0xcc, 0xcc, 0xcc, 0xcc, 0x76, 0x00,
        0xc6, 0xc6, 0x38, 0x6c, 0xc6, 0xfe, 0xc6, 0xc6, 0xc6, 0xc6, 0x00,
        0xc6, 0xc6, 0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0xc6, 0xc6, 0x00, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0x3c, 0x66, 0x66, 0x66, 0x7c, 0x66, 0x66, 0x66, 0x6c, 0x60,

        # "àäòöùüèéêëôöûîïÿç"
        0x00, 0x60, 0x18, 0x00, 0x78, 0x0c, 0x7c, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0x6c, 0x6c, 0x00, 0x78, 0x0c, 0x7c, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0x60, 0x18, 0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0x6c, 0x6c, 0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0x60, 0x18, 0x00, 0xcc, 0xcc, 0xcc, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0x6c, 0x6c, 0x00, 0xcc, 0xcc, 0xcc, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0x60, 0x18, 0x00, 0x7c, 0xc6, 0xfe, 0xc0, 0xc6, 0x7c, 0x00,
        0x00, 0x18, 0x60, 0x00, 0x7c, 0xc6, 0xfe, 0xc0, 0xc6, 0x7c, 0x00,
        0x00, 0x10, 0x6c, 0x00, 0x7c, 0xc6, 0xfe, 0xc0, 0xc6, 0x7c, 0x00,
        0x00, 0x6c, 0x6c, 0x00, 0x7c, 0xc6, 0xfe, 0xc0, 0xc6, 0x7c, 0x00,
        0x00, 0x10, 0x6c, 0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0x6c, 0x6c, 0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,
        0x00, 0x10, 0x6c, 0x00, 0xcc, 0xcc, 0xcc, 0xcc, 0xcc, 0x76, 0x00,
        0x00, 0x10, 0x6c, 0x00, 0x38, 0x18, 0x18, 0x18, 0x18, 0x3c, 0x00,
        0x00, 0x6c, 0x6c, 0x00, 0x38, 0x18, 0x18, 0x18, 0x18, 0x3c, 0x00,
        0x00, 0x6c, 0x6c, 0x00, 0xc6, 0xc6, 0xc6, 0x7e, 0x06, 0x0c, 0xf8,
        0x00, 0x00, 0x00, 0x7c, 0xc6, 0xc0, 0xc0, 0xc6, 0x7c, 0x10, 0x30,

        # "ÀÅÄÉÈÊËÖÔÜÛÙŸ"
        0x60, 0x18, 0x38, 0x6c, 0xc6, 0xfe, 0xc6, 0xc6, 0xc6, 0xc6, 0x00,
        0x10, 0x6c, 0x38, 0x6c, 0xc6, 0xfe, 0xc6, 0xc6, 0xc6, 0xc6, 0x00,
        0x6c, 0x6c, 0x38, 0x6c, 0xc6, 0xfe, 0xc6, 0xc6, 0xc6, 0xc6, 0x00,
        0x18, 0x60, 0xfe, 0x62, 0x68, 0x78, 0x68, 0x62, 0x66, 0xfe, 0x00,
        0x60, 0x18, 0xfe, 0x62, 0x68, 0x78, 0x68, 0x62, 0x66, 0xfe, 0x00,
        0x10, 0x6c, 0xfe, 0x62, 0x68, 0x78, 0x68, 0x62, 0x66, 0xfe, 0x00,
        0x6c, 0x6c, 0xfe, 0x62, 0x68, 0x78, 0x68, 0x62, 0x66, 0xfe, 0x00,
        0x6c, 0x6c, 0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,  # Ö
        0x10, 0x6c, 0x00, 0x7c, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,  # Ô
        0x6c, 0x6c, 0x00, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,  # Ü
        0x10, 0x6c, 0x00, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,  # Û
        0x60, 0x18, 0x00, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0xc6, 0x7c, 0x00,  # Ù
        0x66, 0x66, 0x00, 0x66, 0x66, 0x66, 0x3c, 0x18, 0x18, 0x3c, 0x00,  # Ÿ
    )

    charmap = u'ABCDEFGHIJKLMNOPQRSTUVWXYZ' + \
              u'abcdefghijklmnopqrstuvwxyz' + \
              u'0987654321^ !"\0$%&/()=?` °\\}][{' + \
              u"@ ~ |<>,;.:-_#'+* " + \
              u"äöüÄÖÜß" + \
              u"àäòöùüèéêëôöûîïÿç" + \
              u"ÀÅÄÉÈÊËÖÔÜÛÙŸ"

    char_offsets = {}
    for i in range(len(charmap)):
        char_offsets[charmap[i]] = 11 * i
        # print(i, charmap[i], char_offsets[charmap[i]])

    bitmap_named = {
        'ball':      (array('B', (
            0b00000000,
            0b00000000,
            0b00111100,
            0b01111110,
            0b11111111,
            0b11111111,
            0b11111111,
            0b11111111,
            0b01111110,
            0b00111100,
            0b00000000
        )), 1, '\x1e'),
        'happy':     (array('B', (
            0b00000000,  # 0x00
            0b00000000,  # 0x00
            0b00111100,  # 0x3c
            0b01000010,  # 0x42
            0b10100101,  # 0xa5
            0b10000001,  # 0x81
            0b10100101,  # 0xa5
            0b10011001,  # 0x99
            0b01000010,  # 0x42
            0b00111100,  # 0x3c
            0b00000000  # 0x00
        )), 1, '\x1d'),
        'happy2':    (array('B', (0x00, 0x08, 0x14, 0x08, 0x01, 0x00, 0x00, 0x61, 0x30, 0x1c, 0x07,
                                  0x00, 0x20, 0x50, 0x20, 0x00, 0x80, 0x80, 0x86, 0x0c, 0x38, 0xe0)), 2, '\x1c'),
        'heart':     (array('B', (0x00, 0x00, 0x6c, 0x92, 0x82, 0x82, 0x44, 0x28, 0x10, 0x00, 0x00)), 1, '\x1b'),
        'HEART':     (array('B', (0x00, 0x00, 0x6c, 0xfe, 0xfe, 0xfe, 0x7c, 0x38, 0x10, 0x00, 0x00)), 1, '\x1a'),
        'heart2':    (array('B', (0x00, 0x0c, 0x12, 0x21, 0x20, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01,
                                  0x00, 0x60, 0x90, 0x08, 0x08, 0x08, 0x10, 0x20, 0x40, 0x80, 0x00)), 2, '\x19'),
        'HEART2':    (array('B', (0x00, 0x0c, 0x1e, 0x3f, 0x3f, 0x3f, 0x1f, 0x0f, 0x07, 0x03, 0x01,
                                  0x00, 0x60, 0xf0, 0xf8, 0xf8, 0xf8, 0xf0, 0xe0, 0xc0, 0x80, 0x00)), 2, '\x18'),
        'fablab':    (array('B', (0x07, 0x0e, 0x1b, 0x03, 0x21, 0x2c, 0x2e, 0x26, 0x14, 0x1c, 0x06,
                                  0x80, 0x60, 0x30, 0x80, 0x88, 0x38, 0xe8, 0xc8, 0x10, 0x30, 0xc0)), 2, '\x17'),
        'bicycle':   (array('B', (0x01, 0x02, 0x00, 0x01, 0x07, 0x09, 0x12, 0x12, 0x10, 0x08, 0x07,
                                  0x00, 0x87, 0x81, 0x5f, 0x22, 0x94, 0x49, 0x5f, 0x49, 0x80, 0x00,
                                  0x00, 0x80, 0x00, 0x80, 0x70, 0xc8, 0x24, 0xe4, 0x04, 0x88, 0x70)), 3, '\x16'),
        'bicycle_r': (array('B', (0x00, 0x00, 0x00, 0x00, 0x07, 0x09, 0x12, 0x13, 0x10, 0x08, 0x07,
                                  0x00, 0xf0, 0x40, 0xfd, 0x22, 0x94, 0x49, 0xfd, 0x49, 0x80, 0x00,
                                  0x40, 0xa0, 0x80, 0x40, 0x70, 0xc8, 0x24, 0x24, 0x04, 0x88, 0x70)), 3, '\x15'),
        'owncloud':  (array('B', (0x00, 0x01, 0x02, 0x03, 0x06, 0x0c, 0x1a, 0x13, 0x11, 0x19, 0x0f,
                                  0x78, 0xcc, 0x87, 0xfc, 0x42, 0x81, 0x81, 0x81, 0x81, 0x43, 0xbd,
                                  0x00, 0x00, 0x00, 0x80, 0x80, 0xe0, 0x30, 0x10, 0x28, 0x28, 0xd0)), 3, '\x14'),
    }

    bitmap_builtin = {}
    for i in bitmap_named:
        bitmap_builtin[bitmap_named[i][2]] = bitmap_named[i]

    # Frames per second of the animation mode (5) for the speeds 1..8, by frame width.
    # 48: as listed in --mode-help for the original firmware.
    # 44: from the source code of https://github.com/fossasia/badgemagic-firmware (5 steps of 200ms..25ms per frame).
    animation_fps = {
        48: (1.2, 1.3, 2.0, 2.4, 2.8, 4.5, 7.5, 15.0),
        44: (1.0, 1.1, 1.3, 1.6, 2.0, 2.7, 4.0, 8.0),
    }

    # Image formats that are treated as an animation, if they contain more than one frame. (Others, like the
    # MPO files of some phone cameras, have additional pictures that are not meant as an animation.)
    animation_formats = ('GIF', 'PNG', 'WEBP')

    # Files with these endings are never taken as text. Windows paths may begin with a drive.
    image_file_pattern = re.compile(r'^([a-z]:[\\/])?[^:]+\.(gif|png|jpe?g|webp|bmp|tiff?)$', re.IGNORECASE)

    def __init__(self, frame_width=44, invert=False, is_12x48=False):
        """frame_width is the number of pixel columns the firmware shows per animation frame. It is only used for
            images with more than one frame.
            invert lights the dark pixels of image files instead of the bright ones.
            is_12x48 tells the type of the device. Animations are fitted to its size and memory.
        """
        if frame_width not in SimpleTextAndIcons.animation_fps:
            raise ValueError("Unsupported frame width: " + str(frame_width))
        self.frame_width = frame_width
        self.invert = invert
        self.display_width = 48 if is_12x48 else 44
        # The device memory holds 8192 bytes, including a header of 64 bytes.
        self.max_byte_columns = (8192 - 64) // (12 if is_12x48 else 11)
        self.bitmap_preloaded = [([], 0)]
        self.bitmaps_preloaded_unused = False

    def add_preload_img(self, filename):
        """Still used by main, but deprecated. PLease use ":"-notation for bitmap() / bitmap_text()"""
        self.bitmap_preloaded.append(SimpleTextAndIcons.bitmap_img(filename, self.invert))
        self.bitmaps_preloaded_unused = True

    def are_preloaded_unused(self):
        """Still used by main, but deprecated. PLease use ":"-notation for bitmap() / bitmap_text()"""
        return self.bitmaps_preloaded_unused is True

    @staticmethod
    def _get_named_bitmaps_keys():
        return SimpleTextAndIcons.bitmap_named.keys()

    def bitmap_char(self, ch):
        """Returns a tuple of 11 bytes, it is the bitmap data of given character.
            Example: ch = '_' returns (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 255).
            The bits in each byte are horizontal, highest bit is left.
        """
        if ord(ch) < 32:
            if ch in SimpleTextAndIcons.bitmap_builtin:
                return SimpleTextAndIcons.bitmap_builtin[ch][:2]

            if 0 < ord(ch) < len(self.bitmap_preloaded):
                self.bitmaps_preloaded_unused = False
                return self.bitmap_preloaded[ord(ch)]

            raise IndexError(
                "no preloaded image #%d; escape colons as '::' if you meant literal text" % ord(ch)
            )

        o = SimpleTextAndIcons.char_offsets[ch]
        return SimpleTextAndIcons.font_11x44[o:o + 11], 1

    # Icons to suggest for unsupported characters with these words in their unicode name
    icon_suggestions = (('HEART', ':HEART:'), ('SMIL', ':happy:'), ('GRINNING', ':happy:'), ('BICYCL', ':bicycle:'))

    # Emojis may contain these: variation selectors and skin tones
    emoji_modifiers = re.compile(u'[\ufe00-\ufe0f\U0001f3fb-\U0001f3ff]')

    @staticmethod
    def _print_text(text):
        """Prints text with any characters, even if the terminal does not support them. Control characters are escaped,
            because the terminal could take them as commands.
        """
        text = ''.join('\\x%02x' % ord(ch) if unicodedata.category(ch) == 'Cc' else ch for ch in text)
        encoding = getattr(sys.stdout, 'encoding', None) or 'utf-8'
        print(text.encode(encoding, 'backslashreplace').decode(encoding))

    def _is_supported_char(self, ch):
        if ord(ch) < 32:
            return ch in SimpleTextAndIcons.bitmap_builtin or 0 < ord(ch) < len(self.bitmap_preloaded)
        return ch in SimpleTextAndIcons.char_offsets

    def _remove_unsupported(self, text):
        """Returns the text without the characters we have no bitmap for, and prints which ones are left out.
            Unsupported white space, like line breaks, is replaced by a space.
        """
        text = unicodedata.normalize('NFC', text)
        result = ''
        left_out = []
        seen = set()
        for ch in text:
            if self._is_supported_char(ch):
                result += ch
            elif ch.isspace():
                result += ' '
            elif ch not in seen:
                seen.add(ch)
                left_out.append(ch)

        # Invisible characters do not need to be mentioned
        visible = [ch for ch in left_out if unicodedata.category(ch) not in ('Cc', 'Cf')
                   and not SimpleTextAndIcons.emoji_modifiers.match(ch)]
        if visible:
            names = [(ch, unicodedata.name(ch, 'U+%04X' % ord(ch))) for ch in visible]
            SimpleTextAndIcons._print_text("These characters are not supported and are left out: " +
                                           ', '.join('%s (%s)' % (ch, name.lower()) if len(names) <= 3 else ch
                                                     for ch, name in names))
            icons = [icon for word, icon in SimpleTextAndIcons.icon_suggestions if any(word in n for _, n in names)]
            for icon in sorted(set(icons)):
                print("  You can use the icon %s instead." % icon)
        return result

    @staticmethod
    def _print_icon_hint(name):
        """Prints a hint, if name (the text between two colons) looks like a mistyped icon or a missing image."""
        if SimpleTextAndIcons.image_file_pattern.match(name):
            SimpleTextAndIcons._print_text("':%s:' is shown as text, because there is no such image file." % name)
        elif re.match(r'^[A-Za-z]\w*$', name):
            icons = {}
            for icon in SimpleTextAndIcons.bitmap_named:
                icons.setdefault(icon.lower(), []).append(':%s:' % icon)
            similar = difflib.get_close_matches(name.lower(), sorted(icons), 1)
            hint = "Did you mean %s?" % ' or '.join(i for s in similar for i in icons[s]) if similar \
                else "Option -l lists all icons."
            SimpleTextAndIcons._print_text("':%s:' is shown as text, because there is no such icon. %s" % (name, hint))

    def bitmap_text(self, text):
        """Returns a tuple of (buffer, length_in_byte_columns_aka_chars)
          We preprocess the text string for substitution patterns
          "::" is replaced with a single ":"
          ":1: is replaced with CTRL-A referencing the first preloaded or loaded image.
          ":happy:" is replaced with a reference to a builtin smiley glyph
          ":heart:" is replaced with a reference to a builtin heart glyph
          ":gfx/logo.png:" preloads the file gfx/logo.png and is replaced the corresponding control char.
          Numeric references :N: only substitute when an image N is actually preloaded.
          Other text between colons (e.g. clock strings like "23:18:35") passes through as literal text.
          Unsupported characters are left out. A message about them is printed.
        """

        def replace_symbolic(m):
            name = m.group(1)
            if name == '':
                return ':'
            if name in SimpleTextAndIcons.bitmap_named:
                return SimpleTextAndIcons.bitmap_named[name][2]
            if re.match('^[0-9]+$', name):  # py3 name.isdecimal()
                idx = int(name)
                if 0 < idx < len(self.bitmap_preloaded):
                    return chr(idx)
                return m.group(0)
            if '.' in name:
                if SimpleTextAndIcons._is_image_file(name):
                    self.bitmap_preloaded.append(SimpleTextAndIcons.bitmap_img(name, self.invert))
                    return chr(len(self.bitmap_preloaded) - 1)
                return m.group(0)
            return m.group(0)

        # A colon that does not start a replacement is literal text. The next one may start a replacement, though.
        pattern = re.compile(r':([^:]*):')
        result, pos = '', 0
        while pos < len(text):
            m = pattern.match(text, pos)
            replacement = replace_symbolic(m) if m else None
            if m and replacement != m.group(0):
                result += replacement
                pos = m.end()
            else:
                if m:
                    SimpleTextAndIcons._print_icon_hint(m.group(1))
                result += text[pos]
                pos += 1
        text = self._remove_unsupported(result)
        buf = array('B')
        cols = 0
        for c in text:
            (b, n) = self.bitmap_char(c)
            buf.extend(b)
            cols += n
        return buf, cols

    @staticmethod
    def bitmap_img(file, invert=False):
        """Returns a tuple of (buffer, length_in_byte_columns) representing the given image file.
            Images higher than 11 pixels are scaled down, smaller ones are centered vertically.
            It has to be an 8-bit grayscale image or a color image with 8 bit per channel. Color pixels are converted to
            grayscale by arithmetic mean. Threshold for an active led is then > 127. Transparent pixels are off.
            Only the first frame of an animated image is used, see animation() for all of them.
            If the width is not a multiple on 8 it will be padded with empty pixel-columns.
        """
        im = SimpleTextAndIcons._open_image(file)
        print("fetching bitmap from file %s -> (%d x %d)" % (file, im.width, im.height))
        if SimpleTextAndIcons._is_animated(im):
            print("%s: using the first of %d frames only. To see the animation, do not combine it with text."
                  % (file, im.n_frames))
        prepared = SimpleTextAndIcons._flatten(im, invert)
        if im.height != 11:
            size = SimpleTextAndIcons._fit_size(im.size)
            prepared = SimpleTextAndIcons._place(prepared, size, (size[0], 11), (0, (11 - size[1]) // 2))
            print("%s: image height is not 11px, picture is now %d x %d" % (file, size[0], size[1]))
        result = SimpleTextAndIcons._image_to_bitmap(prepared, file)
        SimpleTextAndIcons._print_invert_hint(result[0], prepared.width * 11, file)
        im.close()
        return result

    @staticmethod
    def _open_image(file):
        try:
            from PIL import Image
        except:
            print("If you like to use images, the module pillow is needed. Try:")
            print("$ pip install pillow")
            LedNameBadge._print_common_install_hints('pillow', 'python3-pillow')
            sys.exit(1)
        return Image.open(file)

    @staticmethod
    def _is_animated(im):
        return im.format in SimpleTextAndIcons.animation_formats and getattr(im, 'n_frames', 1) > 1

    @staticmethod
    def _flatten(im, invert=False):
        """Resolves palette colors, transparency and inversion. Transparent pixels are off in any case.
            Images that need none of that are returned unchanged.
        """
        has_alpha = im.mode in ('P', 'PA', 'LA', 'RGBA') or 'transparency' in im.info
        if not has_alpha and not invert:
            return im
        from PIL import Image, ImageOps
        if has_alpha:
            rgba = im.convert('RGBA')
            background = Image.new('RGBA', rgba.size, (255, 255, 255, 255) if invert else (0, 0, 0, 255))
            im = Image.alpha_composite(background, rgba)
        im = im.convert('RGB')
        return ImageOps.invert(im) if invert else im

    @staticmethod
    def _fit_size(size, max_width=None):
        """Returns the size scaled down to 11 pixels height and to max_width, keeping the proportions.
            Smaller images are not enlarged.
        """
        scale = min(1.0, 11.0 / size[1])
        if max_width:
            scale = min(scale, float(max_width) / size[0])
        return max(1, int(round(size[0] * scale))), max(1, int(round(size[1] * scale)))

    @staticmethod
    def _place(im, size, canvas_size, position):
        """Scales the image to size and puts it on an otherwise dark canvas."""
        from PIL import Image
        im = im.convert('RGB')
        if im.size != size:
            im = im.resize(size, Image.BOX)
        canvas = Image.new('RGB', canvas_size)
        canvas.paste(im, position)
        return canvas

    @staticmethod
    def _print_invert_hint(buf, pixels, file):
        lit = sum(bin(b).count('1') for b in buf)
        if lit == 0 or lit * 2 > pixels:
            print("%s: %s of the pixels are lit. If that is not intended, try again with(out) option --invert."
                  % (file, 'None' if lit == 0 else 'More than half'))

    @staticmethod
    def _image_to_bitmap(im, file):
        buf = array('B')
        cols = int((im.width + 7) / 8)
        for col in range(cols):
            for row in range(11):  # [0..10]
                byte_val = 0
                for bit in range(8):  # [0..7]
                    bit_val = 0
                    x = 8 * col + bit
                    if x < im.width and row < im.height:
                        pixel_color = im.getpixel((x, row))
                        if isinstance(pixel_color, tuple):
                            monochrome_color = sum(pixel_color[:3]) / len(pixel_color[:3])
                        elif isinstance(pixel_color, int):
                            monochrome_color = pixel_color
                        else:
                            sys.exit("%s: Unknown pixel format detected (%s)!" % (file, pixel_color))
                        if monochrome_color > 127:
                            bit_val = 1 << (7 - bit)
                        byte_val += bit_val
                buf.append(byte_val)
        return buf, cols

    @staticmethod
    def _is_image_file(path):
        """Returns True, if path is an existing image. Other existing files are no images, unless their name says so:
            then we stop here instead of sending the file name as text.
        """
        if not os.path.isfile(path):
            return False
        try:
            SimpleTextAndIcons._open_image(path).close()
            return True
        except IOError as e:
            if SimpleTextAndIcons.image_file_pattern.match(path):
                sys.exit("%s: cannot read the image: %s" % (path, e))
            return False

    @staticmethod
    def _animation_file(arg):
        """Returns the file name, if arg is nothing but an image file with more than one frame, given either as a path
            or in ":"-notation. Otherwise, returns None.
        """
        file = arg
        if not SimpleTextAndIcons._is_image_file(arg):
            m = re.match(r'^:([^:]*\.[^:]*):$', arg)
            if not m or not SimpleTextAndIcons._is_image_file(m.group(1)):
                return None
            file = m.group(1)
        im = SimpleTextAndIcons._open_image(file)
        animated = SimpleTextAndIcons._is_animated(im)
        im.close()
        return file if animated else None

    def animation(self, arg):
        """If arg is nothing but an animated image file (e.g. a GIF), returns a tuple of (buffer,
            length_in_byte_columns, speed). Otherwise, returns None.
            The frames are placed side by side, each filled up with empty columns to the frame width.
            Larger frames are scaled down. Frames being only up to 4 columns too wide are cropped instead.
            The speed (1..8) is the one closest to the average timing of the file. Use it together with mode 5.
        """
        file = SimpleTextAndIcons._animation_file(arg)
        if file is None:
            return None
        from PIL import Image

        im = SimpleTextAndIcons._open_image(file)
        width = self.frame_width
        print("fetching animation from file %s -> %d frames (%d x %d)" % (file, im.n_frames, im.width, im.height))
        if im.height <= 11 and im.width <= width + 4:
            size = im.size
        else:
            size = SimpleTextAndIcons._fit_size(im.size, min(width, self.display_width))
            print("%s: frames do not fit, scaling them to %d x %d" % (file, size[0], size[1]))
        # Center small pictures on the columns the display really has, and crop pictures being slightly too wide.
        x = (width - size[0]) // 2 if size[0] > width else max(0, (min(width, self.display_width) - size[0]) // 2)
        position = (x, (11 - size[1]) // 2)
        max_frames = self.max_byte_columns * 8 // width
        if width % 8:
            max_frames -= max_frames % 2  # Only an even number of frames is stored, see below
        if im.n_frames > max_frames:
            sys.exit("%s: at most %d frames fit on the device. Seen %d" % (file, max_frames, im.n_frames))

        frames = []
        duration = 0
        for i in range(im.n_frames):
            im.seek(i)
            im.load()  # WebP files only have their duration after loading
            frame_duration = im.info.get('duration', 0)
            # Like web browsers do: files without a usable timing run at 10 fps
            duration += frame_duration if frame_duration > 10 else 100
            frames.append(SimpleTextAndIcons._place(
                SimpleTextAndIcons._flatten(im, self.invert), size, (width, 11), position))
        im.close()
        fps = 1000.0 * len(frames) / duration

        if len(frames) * width % 8:
            # The data is organized in columns of 8 pixels. The padding would be shown as an additional empty frame.
            if len(frames) * 2 <= max_frames:
                frames = frames * 2
            else:
                frames.append(frames[-1])

        strip = Image.new('RGB', (len(frames) * width, 11))
        for i, frame in enumerate(frames):
            strip.paste(frame, (i * width, 0))
        buf, cols = SimpleTextAndIcons._image_to_bitmap(strip, file)

        SimpleTextAndIcons._print_invert_hint(buf, strip.width * 11, file)

        speeds = SimpleTextAndIcons.animation_fps[width]
        speed = min(range(8), key=lambda i: abs(1 / speeds[i] - 1 / fps)) + 1
        print("%s: the file runs at %.1f fps, closest speed is %d (ca. %.1f fps)" % (
            file, fps, speed, speeds[speed - 1]))
        return buf, cols, speed

    @staticmethod
    def preview(bitmap, width=80):
        """Returns the given bitmap as printable text, cut into blocks of the given number of pixel columns.
            bitmap is a tuple of (buffer, length_in_byte_columns) with 11 bytes per byte-column.
        """
        buf, cols = bitmap
        rows = []
        for row in range(11):
            bits = ''.join('{:08b}'.format(buf[col * 11 + row]) for col in range(cols))
            rows.append(bits.replace('0', '.').replace('1', '#'))
        return '\n\n'.join('\n'.join(r[x:x + width] for r in rows) for x in range(0, cols * 8, width))

    def bitmap(self, arg):
        """If arg is nothing but an animated image file, we load all of its frames, see animation().
            If arg is a valid and existing path name, we load it as an image.
            Otherwise, we take it as a string (with ":"-notation, see bitmap_text()).
            Note: Literal colons in text (such as clock strings "23:18:35") pass
            through unchanged unless matching a valid icon or preloaded image.
            Colons can also be explicitly escaped as "::".
        """
        animation = self.animation(arg)
        if animation:
            return animation[:2]
        if SimpleTextAndIcons._is_image_file(arg):
            return SimpleTextAndIcons.bitmap_img(arg, self.invert)
        return self.bitmap_text(arg)


class WriteMethod:
    """Base class for a write method. That is a way to communicate with a device. Think of using different access
    libraries or interfaces for communication. Basically it implements the common parts of the functionalities
    'device detection' and 'write data' and defines te interfaces to the user and the concrete write method class.
    """

    def __init__(self):
        """Call it from your concrete class in your __init__ method with!
        """
        self.devices = {}

    def __del__(self):
        self.close()

    def get_name(self):
        """Returns the name of the write method.
        This method is to be implemented in your concrete class. It should just return a short and unique name.
        """
        raise NotImplementedError()

    def get_description(self):
        """Returns a description of the write method.
        This method is to be implemented in your concrete class. It should just return a short description
        of how the write method communicates with the device (think of libraries and interfaces).
        """
        raise NotImplementedError()

    def open(self, device_id):
        """Opens the communication channel to the device, similar to open a file. The device id is one of the ids
        returned by get_available_devices() or 'auto', which selects just the first device in that dict.
        It is the common part of the opening process. The concrete open is done in _open() and is to be implemented
        individually.
        """
        if self.is_ready() and self.is_device_present():
            actual_device_id = None
            if device_id == 'auto':
                actual_device_id = sorted(self.devices.keys())[0]
            else:
                if device_id in self.devices.keys():
                    actual_device_id = device_id

            if actual_device_id:
                return self._open(actual_device_id)
        return False

    def close(self):
        """Close the communication channel to the device, similar to closing a file.
        This method is to be implemented in your concrete class. It should close and free all handles and resources.
        """
        raise NotImplementedError()

    def get_available_devices(self):
        """Get all devices available via the concrete write method. It returns a dict with the device ids as keys
        and the device descriptions as values. These device ids are used with 'open()' to specify the wanted device.
        It the common part of this process. The concrete part is to be implemented in _get_available_devices()
        individually.
        """
        if self.is_ready() and not self.devices:
            self.devices = self._get_available_devices()
        return {did: data[0] for did, data in self.devices.items()}

    def is_device_present(self):
        """Returns True if there is one or more devices available via the concrete write method, False otherwise.
        """
        self.get_available_devices()
        return self.devices and len(self.devices) > 0

    def _open(self, device_id):
        """The concrete open action. This method is to be implemented in your concrete class. It shall open
        the communication channel to the device with the specified id, which is one of the ids returned by
        _get_available_devices(). It shall return True, if successful, otherwise False. The special id 'auto'
        is handled in open(). So, this method is called only with device ids from the dict returned by
        _get_available_devices().
        """
        raise NotImplementedError()

    def _get_available_devices(self):
        """The concrete get-the-list action. This method is to be implemented in your concrete class. It shall
        Return a dict with one entry per available device. The key of an entry is the device id, like it will be
        used in open() / _open(). The value af an entry is a tuple with any data according to the needs of your
        write method. The only defined element is the first one, which shall be a description of the individual
        device (e.g. manufacturer or bus number / address). E.g. { '1:5': ('Nametag 5 on bus 1', any, data)}
        """
        raise NotImplementedError()

    def is_ready(self):
        """Returns True, if the concrete write method is basically ready for operation, otherwise False.
        This method is to be implemented in your concrete class. Basically, if the import instruction for the
        needed Python modules and potentially a library / module initialization was successful, it shall return True.
        This method does not make any statement about concrete devices or device availability.
        """
        raise NotImplementedError()

    def has_device(self):
        """Returns True, if there is at least one device available with the concrete write method, otherwise False.
        This method is to be implemented in your concrete class.
        """
        raise NotImplementedError()

    def write(self, buf):
        """Call this to write data to the opened device.
        The concrete write action is to be implemented in _write()."""
        self.add_padding(buf, 64)
        self.check_length(buf, 8192)
        self._write(buf)

    @staticmethod
    def add_padding(buf, block_size):
        """The given data array will be extended with zeros according to the given block size. SO, afterwards the
        length of the array is a multiple of block_size.
        """
        need_padding = len(buf) % block_size
        if need_padding:
            buf.extend((0,) * (block_size - need_padding))

    @staticmethod
    def check_length(buf, max_size):
        """Just checks the length of the given data array and abort the program execution if it exceeds max_size.
        """
        if len(buf) > max_size:
            print("Writing more than %d bytes damages the display! Nothing written." % (max_size,))
            sys.exit(1)

    def _write(self, buf):
        """Write the given data array to the opened device.
        This method is to be implemented in your concrete class. It shall write the given data array to the opened
        device.
        """
        raise NotImplementedError()

    def get_product(self):
        """Returns the product name the opened device reports about itself, or None if it is not known.
        Nothing is sent to the device for that. It tells the firmware apart, see BadgeMovie.
        """
        return None

    def write_reports(self, buf):
        """Write the given data to the opened device as it is, in reports of 64 bytes and without the pauses and the
        size limit of write(). The length has to be a multiple of 64.
        Only for firmware that is known to take it, see BadgeMovie. To be implemented in the concrete class, if the
        write method can also read.
        """
        raise NotImplementedError()

    def read_report(self, timeout_ms):
        """Returns the next report of 64 bytes from the opened device, or None if there is none within the given
        time. To be implemented in the concrete class together with write_reports().
        """
        raise NotImplementedError()


class WriteLibUsb(WriteMethod):
    """Write to a device using pyusb and libusb. The device ids consist of the bus number, the device number on that bus
    and the endpoint number.
    """
    _module_loaded = False
    try:
        import usb.core
        import usb.util
        _module_loaded = True
        print("Module usb.core detected")
    except:
        pass

    def __init__(self):
        WriteMethod.__init__(self)
        self.description = None
        self.dev = None
        self.endpoint = None
        self.endpoint_in = None

    def get_name(self):
        return 'libusb'

    def get_description(self):
        return 'Program a device connected via USB using the pyusb package and libusb.'

    def _open(self, device_id):
        self.description = self.devices[device_id][0]
        self.dev = self.devices[device_id][1]
        self.endpoint = self.devices[device_id][2]
        print("Libusb device initialized")
        return True

    def close(self):
        if self.dev:
            self.dev.reset()
            WriteLibUsb.usb.util.dispose_resources(self.dev)
        self.description = None
        self.dev = None
        self.endpoint = None
        self.endpoint_in = None

    @staticmethod
    def _ensure_configured(dev):
        """Select the default configuration unless the device already has one.

        Setting it again is refused with "Resource busy" when another driver
        holds one of the interfaces, as cdc_acm does on the open firmware.
        """
        try:
            if dev.get_active_configuration() is not None:
                return
        except WriteLibUsb.usb.core.USBError:
            pass
        dev.set_configuration()

    def _get_available_devices(self):
        devs = WriteLibUsb.usb.core.find(idVendor=0x0416, idProduct=0x5020, find_all=True)
        devices = {}
        for d in devs:
            try:
                # win32: NotImplementedError: is_kernel_driver_active
                if d.is_kernel_driver_active(0):
                    d.detach_kernel_driver(0)
            except:
                pass
            try:
                WriteLibUsb._ensure_configured(d)
            except WriteLibUsb.usb.core.USBError:
                # TODO: use all the nice output in _find_write_method(), somehow.
                print("No read access to device list!")
                LedNameBadge._print_sudo_hints()
                sys.exit(1)

            cfg = d.get_active_configuration()[0, 0]
            eps = WriteLibUsb.usb.util.find_descriptor(
                cfg,
                find_all=True,
                custom_match=lambda e: WriteLibUsb.usb.util.endpoint_direction(e.bEndpointAddress) == WriteLibUsb.usb.util.ENDPOINT_OUT)
            for ep in eps:
                did = "%d:%d:%d" % (d.bus, d.address, ep.bEndpointAddress)
                descr = ("%s - %s (bus=%d dev=%d endpoint=%d)" %
                         (d.manufacturer, d.product, d.bus, d.address, ep.bEndpointAddress))
                devices[did] = (descr, d, ep)
        return devices

    def is_ready(self):
        return WriteLibUsb._module_loaded

    def has_device(self):
        return self.dev is not None

    def _write(self, buf):
        if not self.dev:
            return

        try:
            # win32: NotImplementedError: is_kernel_driver_active
            if self.dev.is_kernel_driver_active(0):
                self.dev.detach_kernel_driver(0)
        except:
            pass

        try:
            WriteLibUsb._ensure_configured(self.dev)
        except WriteLibUsb.usb.core.USBError:
            # TODO: use all the nice output in _find_write_method(), somehow.
            print("No write access to device!")
            LedNameBadge._print_sudo_hints()
            sys.exit(1)

        print("Write using %s via libusb" % (self.description,))
        for i in range(int(len(buf) / 64)):
            time.sleep(0.1)
            self.endpoint.write(buf[i * 64:i * 64 + 64])

    def get_product(self):
        try:
            return self.dev.product
        except (ValueError, WriteLibUsb.usb.core.USBError):
            return None

    def _prepare_reports(self):
        """Take the device from the kernel driver and find the endpoint to read from. Sends nothing to the badge
        firmware."""
        if self.endpoint_in is not None:
            return
        try:
            # win32: NotImplementedError: is_kernel_driver_active
            if self.dev.is_kernel_driver_active(0):
                self.dev.detach_kernel_driver(0)
        except:
            pass
        try:
            WriteLibUsb._ensure_configured(self.dev)
        except WriteLibUsb.usb.core.USBError:
            print("No write access to device!")
            LedNameBadge._print_sudo_hints()
            sys.exit(1)
        util = WriteLibUsb.usb.util
        self.endpoint_in = util.find_descriptor(
            self.dev.get_active_configuration()[0, 0],
            custom_match=lambda e: util.endpoint_direction(e.bEndpointAddress) == util.ENDPOINT_IN)

    def write_reports(self, buf):
        self._prepare_reports()
        # The badge holds the host back while it is busy storing, so give it time.
        self.endpoint.write(buf, timeout=10000)

    def read_report(self, timeout_ms):
        self._prepare_reports()
        if self.endpoint_in is None:
            return None
        try:
            data = self.endpoint_in.read(64, timeout=max(1, int(timeout_ms)))
        except WriteLibUsb.usb.core.USBError as e:
            timeout_error = getattr(WriteLibUsb.usb.core, 'USBTimeoutError', ())
            if isinstance(e, timeout_error) or e.errno == errno.ETIMEDOUT or 'timed out' in str(e).lower():
                return None
            raise
        return bytes(data) if len(data) else None


def _hidapi_compat():
    """Provide the pyhidapi functions used here on top of the module 'hid' from the maintained package 'hidapi',
    because pyhidapi is no longer available on PyPI."""
    import hid
    from types import SimpleNamespace

    def printable(text):
        # The names come from the device, so don't let them send control characters to the terminal.
        return ''.join(c if c.isprintable() else '?' for c in text or '')

    def hid_enumerate(vid=0, pid=0):
        return [SimpleNamespace(path=d['path'], interface_number=d['interface_number'],
                                manufacturer_string=printable(d['manufacturer_string']),
                                product_string=printable(d['product_string']))
                for d in hid.enumerate(vid, pid)]

    def hid_open_path(path):
        dev = hid.device()
        dev.open_path(path)
        return dev

    def hid_write(dev, data):
        # hidapi reports errors by the return value only: -1, or else the number of bytes written.
        written = dev.write(bytes(data))
        if written != len(data):
            raise OSError("Writing to the badge failed (%s of %d bytes): %s" % (written, len(data), dev.error()))
        return written

    def hid_read_timeout(dev, length, milliseconds):
        return bytes(dev.read(length, milliseconds))

    return SimpleNamespace(
        hid_init=lambda: None,
        hid_enumerate=hid_enumerate,
        hid_open_path=hid_open_path,
        hid_write=hid_write,
        hid_read_timeout=hid_read_timeout,
        hid_close=lambda dev: dev.close(),
    )


class WriteUsbHidApi(WriteMethod):
    """Write to a device connected to USB using pyhidapi and libhidapi. The device ids are simply the device paths as
    used by libhidapi.
    """
    _module_loaded = False
    _module_name = 'pyhidapi'
    try:
        try:
            import pyhidapi
        except ImportError:
            # Only on macOS. Other systems keep using libusb, if pyhidapi is missing.
            if not sys.platform.startswith('darwin'):
                raise
            pyhidapi = _hidapi_compat()
            _module_name = 'hidapi'
        pyhidapi.hid_init()
        _module_loaded = True
        print("Module %s detected" % (_module_name,))
    except:
        pass

    def __init__(self):
        WriteMethod.__init__(self)
        self.description = None
        self.path = None
        self.product = None
        self.dev = None

    def get_name(self):
        return 'hidapi'

    def get_description(self):
        return 'Program a device connected via USB using the %s package and libhidapi.' % (WriteUsbHidApi._module_name,)

    def _open(self, device_id):
        self.description = self.devices[device_id][0]
        self.path = self.devices[device_id][1]
        self.product = self.devices[device_id][2]
        self.dev = WriteUsbHidApi.pyhidapi.hid_open_path(self.path)
        if self.dev:
            print("Hidapi device initialized")

        return self.dev is not None

    def close(self):
        if self.dev is not None:
            WriteUsbHidApi.pyhidapi.hid_close(self.dev)
        self.description = None
        self.path = None
        self.dev = None

    def _get_available_devices(self):
        device_infos = WriteUsbHidApi.pyhidapi.hid_enumerate(0x0416, 0x5020)
        devices = {}
        for d in device_infos:
            did = "%s" % (str(d.path.decode('ascii')),)
            descr = "%s - %s (if=%d)" % (d.manufacturer_string, d.product_string, d.interface_number)
            devices[did] = (descr, d.path, d.product_string)
        return devices

    def is_ready(self):
        return WriteUsbHidApi._module_loaded

    def has_device(self):
        return self.dev is not None

    def _write(self, buf):
        if not self.dev:
            return

        print("Write using [%s] via hidapi" % (self.description,))
        for i in range(int(len(buf) / 64)):
            # sendbuf must contain "report ID" as first byte. "0" does the job here.
            sendbuf = array('B', [0])
            # Then, put the 64 payload bytes into the buffer
            sendbuf.extend(buf[i * 64:i * 64 + 64])
            WriteUsbHidApi.pyhidapi.hid_write(self.dev, sendbuf)

    def get_product(self):
        return self.product

    def write_reports(self, buf):
        for i in range(0, len(buf), 64):
            # The first byte is the "report ID", as in _write()
            WriteUsbHidApi.pyhidapi.hid_write(self.dev, bytes([0]) + bytes(buf[i:i + 64]))

    def read_report(self, timeout_ms):
        data = WriteUsbHidApi.pyhidapi.hid_read_timeout(self.dev, 64, max(1, int(timeout_ms)))
        return bytes(data) if data else None


class WriteSerial(WriteMethod):
    """Write to a device with the open-source firmware via the USB serial port using pyserial.
    """
    _module_loaded = False
    try:
        import serial
        _module_loaded = True
        print("Module pyserial detected")
    except:
        pass

    def __init__(self):
        WriteMethod.__init__(self)
        self.description = None
        self.path = None
        self.dev = None

    def get_name(self):
        return 'pyserial'

    def get_description(self):
        return 'Program a device with the open-source firmware, connected via USB, using the pyserial package.'

    def _open(self, device_id):
        import serial
        self.description = self.devices[device_id][0]
        self.path = self.devices[device_id][1]
        self.dev = serial.Serial(self.path)
        if self.dev:
            print("Pyserial device initialized")

        return self.dev is not None

    def close(self):
        if self.dev is not None:
            self.dev.close()
        self.description = None
        self.path = None
        self.dev = None

    def _get_available_devices(self):
        import serial.tools.list_ports
        ports = serial.tools.list_ports.comports()

        devices = {}
        for port, desc, hwid in ports:
            if desc == "n/a": 
                continue
            devices[port] = (f"{desc} ({hwid})", port)
        return devices

    def is_ready(self):
        return WriteSerial._module_loaded

    def has_device(self):
        return self.dev is not None

    def _write(self, buf):
        if not self.dev:
            return

        print("Write using [%s] via pyserial" % (self.description,))
        self.dev.write(buf)


class LedNameBadge:
    _protocol_header_template = (
        0x77, 0x61, 0x6e, 0x67, 0x00, 0x00, 0x00, 0x00, 0x40, 0x40, 0x40, 0x40, 0x40, 0x40, 0x40, 0x40,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
        0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00
    )

    @staticmethod
    def header(lengths, speeds, modes, blinks, ants, brightness=100, date=datetime.now()):
        """Create a protocol header
            * length, speeds, modes, blinks, ants are iterables with at least one element
            * lengths[0] is the number of chars/byte-columns of the first text/bitmap, lengths[1] of the second,
              and so on...
            * len(length) should match the designated bitmap data
            * speeds come in as 1..8, but will be decremented to 0..7, here.
            * modes: 0..8
            * blinks and ants: 0..1 or even False...True,
            * brightness, if given, is any number, but it'll be limited to 25, 50, 75, 100 (percent), here
            * date, if given, is a datetime object. It will be written in the header, but is not to be seen on the
              devices screen.
        """
        try:
            lengths_sum = sum(lengths)
        except:
            raise TypeError("Please give a list or tuple with at least one number: " + str(lengths))
        if lengths_sum > (8192 - len(LedNameBadge._protocol_header_template)) / 11 + 1:
            raise ValueError("The given lengths seem to be far too high: " + str(lengths))

        ants = LedNameBadge._prepare_iterable(ants, 0, 1)
        blinks = LedNameBadge._prepare_iterable(blinks, 0, 1)
        speeds = LedNameBadge._prepare_iterable(speeds, 1, 8)
        modes = LedNameBadge._prepare_iterable(modes, 0, 8)

        speeds = [x - 1 for x in speeds]

        h = list(LedNameBadge._protocol_header_template)

        if brightness <= 25:
            h[5] = 0x40
        elif brightness <= 50:
            h[5] = 0x20
        elif brightness <= 75:
            h[5] = 0x10
        # else default 100% == 0x00

        for i in range(8):
            h[6] += blinks[i] << i
            h[7] += ants[i] << i

        for i in range(8):
            h[8 + i] = 16 * speeds[i] + modes[i]

        for i in range(len(lengths)):
            h[17 + (2 * i) - 1] = lengths[i] // 256
            h[17 + (2 * i)] = lengths[i] % 256

        try:
            h[38 + 0] = date.year % 100
            h[38 + 1] = date.month
            h[38 + 2] = date.day
            h[38 + 3] = date.hour
            h[38 + 4] = date.minute
            h[38 + 5] = date.second
        except:
            raise TypeError("Please give a datetime object: " + str(date))

        return h

    @staticmethod
    def _prepare_iterable(iterable, min_, max_):
        try:
            iterable = [min(max(x, min_), max_) for x in iterable]
            iterable = tuple(iterable) + (iterable[-1],) * (8 - len(iterable))  # repeat last element
            return iterable
        except:
            raise TypeError("Please give a list or tuple with at least one number: " + str(iterable))

    @staticmethod
    def write(buf, method='auto', device_id='auto'):
        """Write the given buffer to the given device.
            It has to begin with a protocol header as provided by header() and followed by the bitmap data.
            In short: the bitmap data is organized in bytes with 8 horizontal pixels per byte and 11 resp. 12
            bytes per (8 pixels wide) byte-column. Then just put one byte-column after the other and one bitmap
            after the other.
            The two optional parameters specify the write method and device, which shall be programmed. See
            get_available_methods() and get_available_device_ids(). There are two special values each: 'list'
            will print the implemented / available write methods resp. the available devices, 'auto' (default) will
            choose an appropriate write method resp. the first device found.
        """
        write_method = LedNameBadge._find_write_method(method, device_id)
        if write_method:
            write_method.write(buf)
            write_method.close()

    @staticmethod
    def get_available_methods():
        """
        Returns the implemented / available write methods as a dict. Each entry has the method name as the key and a
        tuple as the value with the method description and a boolean indicating the readiness of that write method.
        Basically it is ready if all necessary libraries and Python modules could be loaded. The method name can be
        used as a parameter value for write().
        """
        auto_order_methods = LedNameBadge._get_auto_order_method_list()
        return {m.get_name(): (m.get_description(), m.is_ready()) for m in auto_order_methods}

    @staticmethod
    def get_available_device_ids(method):
        """Returns all devices available via the given write method as a dict. Each entry has the device id as the key
        and the device description as the value. The device id can be used as a parameter value for write().
        """
        auto_order_methods = LedNameBadge._get_auto_order_method_list()
        wanted_method = [m for m in auto_order_methods if m.get_name() == method]
        if wanted_method:
            return wanted_method[0].get_available_devices()
        return []

    @staticmethod
    def _find_write_method(method, device_id):
        """Here we try to concentrate all special cases, decisions and messages around the manual or automatic
        selection of write methods and device. This way it is a bit easier to extend or modify the different
        working run time environments (think of operating system, python version, installed libraries and python
        modules, ands so on.)"""
        auto_order_methods = LedNameBadge._get_auto_order_method_list()
        hidapi = [m for m in auto_order_methods if m.get_name() == 'hidapi'][0]
        libusb = [m for m in auto_order_methods if m.get_name() == 'libusb'][0]

        if method == 'list':
            LedNameBadge._print_available_methods(auto_order_methods)
            sys.exit(0)

        if method not in [m.get_name() for m in auto_order_methods] and method != 'auto':
            print("Unknown write method '%s'." % (method,))
            LedNameBadge._print_available_methods(auto_order_methods)
            sys.exit(1)

        if method == 'auto':
            if sys.version_info[0] < 3:
                method = libusb.get_name()
                print("Preferring method %s over %s with Python 2.x" % (libusb.get_name(), hidapi.get_name()))
                print("because of https://github.com/jnweiger/led-badge-ls32/issues/9")
            elif sys.platform.startswith('darwin'):
                method = hidapi.get_name()
                print("Selected method %s with MacOs" % (hidapi.get_name(),))
            elif sys.platform.startswith('win'):
                method = libusb.get_name()
                print("Selected method %s with Windows" % (libusb.get_name(),))
            elif not libusb.is_ready() and not hidapi.is_ready():
                if sys.version_info[0] < 3 or sys.platform.startswith('win'):
                    LedNameBadge._print_libusb_install_hints(libusb.get_name())
                    sys.exit(1)
                elif sys.platform.startswith('darwin'):
                    LedNameBadge._print_hidapi_install_hints(hidapi.get_name())
                    sys.exit(1)
                else:
                    print("One of the python packages 'pyhidapi' or 'pyusb' is needed to run this program (or both).")
                    LedNameBadge._print_libusb_install_hints(libusb.get_name())
                    LedNameBadge._print_hidapi_install_hints(hidapi.get_name())
                    sys.exit(1)

        if method == libusb.get_name():
            if sys.platform.startswith('darwin'):
                print("For MacOs, please use method '%s' or 'auto'." % (hidapi.get_name(),))
                print("Or help us implementing support for MacOs.")
                sys.exit(1)
            elif not libusb.is_ready():
                LedNameBadge._print_libusb_install_hints(libusb.get_name())
                sys.exit(1)

        if method == hidapi.get_name():
            if sys.version_info[0] < 3:
                print("Please use method '%s' or 'auto' with python-2.x" % (libusb.get_name(),))
                print("because of https://github.com/jnweiger/led-badge-ls32/issues/9")
                sys.exit(1)
            elif not hidapi.is_ready():
                LedNameBadge._print_hidapi_install_hints(hidapi.get_name())
                sys.exit(1)

            if sys.platform.startswith('win') and hidapi.is_ready():
                print("Method '%s' is not tested under Windows. If not working, please use '%s' or 'auto'" % (
                    hidapi.get_name(), libusb.get_name()))
                print("Or help us implementing support for Windows.")
                # But it is not forbidden

        first_method_found = None
        for m in auto_order_methods:
            if method == 'auto' or method == m.get_name():
                if not first_method_found:
                    first_method_found = m
                if device_id == 'list':
                    LedNameBadge._print_available_devices(m)
                    sys.exit(0)
                elif m.open(device_id):
                    return m

        device_id_str = ''
        if device_id != 'auto':
            device_id_str = ' with device_id %s' % (device_id,)

        print("The device is not available with write method '%s'%s." % (method, device_id_str))
        if first_method_found:
            LedNameBadge._print_available_devices(first_method_found)
        print("* Is a led tag device with vendorID 0x0416 and productID 0x5020 connected?")
        if device_id != 'auto':
            print("* Have you given the right device_id?")
            print("  Find the available device ids with option -D list")
        print("* If it is connected and still do not work:")
        LedNameBadge._print_sudo_hints()
        sys.exit(1)

    @staticmethod
    def _get_auto_order_method_list():
        return [WriteUsbHidApi(), WriteLibUsb(), WriteSerial()]

    @staticmethod
    def _print_available_methods(methods):
        print("Available write methods:")
        print("  'auto': selects the most appropriate of the available methods (default)")
        for m in methods:
            LedNameBadge._print_one_method(m)

    @staticmethod
    def _print_one_method(m):
        print("  '%s': %s" % (m.get_name(), m.get_description()))

    @staticmethod
    def _print_available_devices(method_obj):
        if method_obj.is_device_present():
            print("Known device ids with method '%s' are:" % (method_obj.get_name(),))
            for did, descr in sorted(method_obj.get_available_devices().items()):
                LedNameBadge._print_one_device(did, descr)
        else:
            print("No devices with method '%s' found." % (method_obj.get_name(),))

    @staticmethod
    def _print_one_device(did, descr):
        print("  '%s': %s" % (did, descr))

    @staticmethod
    def _print_libusb_install_hints(name):
        print("The method %s is not possible to be used:" % (name,))
        print("The modules 'usb.core' and 'usb.util' could not be loaded.")
        print("* Have you installed the corresponding python package 'pyusb'? Try:")
        print("  $ pip install pyusb")
        LedNameBadge._print_common_install_hints('pyusb', 'python3-usb')
        if sys.platform.startswith('win'):
            print("* Have you installed the libusb driver or libusb-filter for the device?")
        elif sys.platform.startswith('linux'):
            print("* Is the library itself installed? Try the following")
            print("  (or similar, suitable for your distro; the exact command and package name might be different):")
            print("  $ sudo apt-get install libusb-1.0-0")

    @staticmethod
    def _print_hidapi_install_hints(name):
        print("The method %s is not possible to be used:" % (name,))
        if sys.platform.startswith('darwin'):
            print("The module 'hid' could not be loaded.")
            print("* Have you installed the corresponding python package 'hidapi'? Try:")
            print("  $ pip install hidapi")
            print("  (If you use a virtual environment, activate it first. See README.md.)")
            return
        print("The module 'pyhidapi' could not be loaded.")
        print("* Have you installed the corresponding python package 'pyhidapi'? Try:")
        print("  $ pip install pyhidapi")
        LedNameBadge._print_common_install_hints('pyhidapi', 'python3-hidapi')
        if sys.platform.startswith('linux'):
            print("* Is the library itself installed? Try the following")
            print("  (or similar, suitable for your distro; the exact command and package name might be different):")
            print("  $ sudo apt-get install libhidapi-hidraw0")
            print("* If the library is still not found by the module. Try the following")
            print(
                "  (or similar, suitable for your distro; the exact command, library name and paths might be different):")
            print("  $ sudo ln -s /usr/lib/x86_64-linux-gnu/libhidapi-hidraw.so.0  /usr/local/lib/")

    @staticmethod
    def _print_common_install_hints(pip_package, pm_package):
        print("  (You may need to use pip3 or pip2 instead of pip depending on your python version.)")
        if sys.platform.startswith('win'):
            print("  (You may need to run cmd.exe as Administrator for system wide module installation.)")
        if sys.platform.startswith('linux'):
            print("  (You may need prepend 'sudo' for system wide module installation.)")
            print("  (You may also use your package manager. Try the following, e.g for %s)" % (pip_package,))
            print("  (or similar, suitable for your distro; the exact command and package name might be different):")
            print("  $ sudo apt install %s" % (pm_package,))

    @staticmethod
    def _print_sudo_hints():
        print("Maybe, you have to run this program with administrator rights.")
        if sys.platform.startswith('win'):
            print("* Open start menu, type 'cmd', click 'Run as Administrator'")
        if sys.platform.startswith('linux'):
            print("* If Try with sudo or")
            print("* If you run the program from a virtual env, you may need to open a root shell beforehand.")
            print("* Best: add a udev rule like described in README.md.")


class BadgeMovie:
    """A long animation for a badge running the movie firmware (fossasia/badgemagic-firmware built with MOVIE=1).
    That firmware plays one movie from its program flash and nothing else. Other firmware does not understand
    this upload, and the original firmware must not get that much data at all. So upload() looks at the name the
    badge reports before it sends anything.
    """
    WIDTH = 44
    HEIGHT = 11
    # 44 x 11 bits per frame. The pixel in column x, row y is bit x * 11 + y, least significant bit first.
    FRAME_BYTES = 61
    PRODUCT = 'Badge Movie'
    MAGIC = b'BDGMOVIE'
    STATUS_MAGIC = b'BDGMSTAT'
    VERSION = 1
    FORMAT_RAW = 0
    # Frame periods in microseconds the firmware plays: 100 frames per second down to one frame in 10 s.
    PERIOD_MIN = 10000
    PERIOD_MAX = 10000000

    ST_ACCEPTED, ST_DONE, ST_TOO_LARGE, ST_UNSUPPORTED, ST_CRC_MISMATCH, ST_FLASH_FAILED, ST_TIMEOUT = range(7)

    def __init__(self, payload, period_us):
        """payload holds the frames as made by pack_frame(), one after the other."""
        if not payload or len(payload) % BadgeMovie.FRAME_BYTES:
            raise ValueError("A movie is made of frames of %d bytes each." % (BadgeMovie.FRAME_BYTES,))
        if not BadgeMovie.PERIOD_MIN <= period_us <= BadgeMovie.PERIOD_MAX:
            raise ValueError("A movie runs at 0.1 to 100 frames per second. Seen %.3g." % (1e6 / period_us,))
        self.payload = bytes(payload)
        self.period_us = int(period_us)

    @property
    def frame_count(self):
        return len(self.payload) // BadgeMovie.FRAME_BYTES

    @property
    def seconds(self):
        return self.frame_count * self.period_us / 1e6

    @staticmethod
    def pack_frame(im):
        """Returns the 61 bytes of one frame. im is a PIL image of 44 x 11. Pixels brighter than half are lit, as
        with any other image."""
        rgb = im.convert('RGB').tobytes()
        frame = bytearray(BadgeMovie.FRAME_BYTES)
        for y in range(BadgeMovie.HEIGHT):
            for x in range(BadgeMovie.WIDTH):
                i = 3 * (y * BadgeMovie.WIDTH + x)
                if rgb[i] + rgb[i + 1] + rgb[i + 2] > 3 * 127:
                    n = x * BadgeMovie.HEIGHT + y
                    frame[n >> 3] |= 1 << (n & 7)
        return bytes(frame)

    @staticmethod
    def from_file(file, fps=None, invert=False):
        """Reads an animated image (GIF, PNG or WEBP) with frames of exactly 44 x 11.
        Without fps the timing of the file is kept: a frame that stays longer than the shortest one is repeated.
        With fps every frame of the file is shown once, at that rate.
        """
        if not os.path.exists(file):
            sys.exit("%s: file not found" % (file,))
        try:
            im = SimpleTextAndIcons._open_image(file)
        except IOError as e:
            sys.exit("%s: cannot read the image: %s" % (file, e))
        frames = []
        durations = []
        try:
            if im.size != (BadgeMovie.WIDTH, BadgeMovie.HEIGHT):
                sys.exit("%s: a movie needs frames of exactly %d x %d pixels. Seen %d x %d. See README.md for how "
                         "to make one from a video."
                         % (file, BadgeMovie.WIDTH, BadgeMovie.HEIGHT, im.width, im.height))
            if fps is not None and not 0.1 <= fps <= 100:
                sys.exit("--movie-fps takes 0.1 to 100 frames per second. Seen %s." % (fps,))
            for i in range(getattr(im, 'n_frames', 1)):
                im.seek(i)
                im.load()  # WebP files only have their duration after loading
                duration = im.info.get('duration', 0)
                # Like web browsers do: frames without a usable timing take 100 ms
                durations.append(duration if duration > 10 else 100)
                frames.append(BadgeMovie.pack_frame(SimpleTextAndIcons._flatten(im, invert)))
        finally:
            im.close()

        if fps is not None:
            return BadgeMovie(b''.join(frames), round(1e6 / fps))

        shortest = min(durations)
        if any(d % shortest for d in durations):
            sys.exit("%s: the frames take %s ms, which is no common frame rate. Give one with --movie-fps."
                     % (file, ', '.join(str(d) for d in sorted(set(durations)))))
        if shortest * 1000 > BadgeMovie.PERIOD_MAX:
            sys.exit("%s: a frame takes %d ms. At most 10 s are possible. Give a rate with --movie-fps."
                     % (file, shortest))
        return BadgeMovie(b''.join(f * (d // shortest) for f, d in zip(frames, durations)), shortest * 1000)

    def start_report(self):
        """The report that announces the movie. The badge stores its first 28 bytes as the header of the movie."""
        header = BadgeMovie.MAGIC + struct.pack('<BBBBIIII', BadgeMovie.VERSION, BadgeMovie.FORMAT_RAW,
                                                BadgeMovie.WIDTH, BadgeMovie.HEIGHT, self.period_us,
                                                self.frame_count, len(self.payload), zlib.crc32(self.payload))
        return header + bytes(64 - len(header))

    @staticmethod
    def parse_status(report):
        """Returns (status, capacity in bytes) of an answer of the badge, or None if the report is none."""
        if not report or len(report) < 20 or bytes(report[:8]) != BadgeMovie.STATUS_MAGIC:
            return None
        return report[8], struct.unpack('<I', bytes(report[12:16]))[0]

    @staticmethod
    def _read_status(write_method, timeout):
        """Waits for the next answer of the badge. Returns None if there is none in time."""
        deadline = time.time() + timeout
        while True:
            remaining = deadline - time.time()
            if remaining <= 0:
                return None
            status = BadgeMovie.parse_status(write_method.read_report(remaining * 1000))
            if status:
                return status

    def describe(self):
        return "%d frames at %.3g fps, %d:%04.1f, %d bytes" % (
            self.frame_count, 1e6 / self.period_us, int(self.seconds // 60), self.seconds % 60, len(self.payload))

    def upload(self, method='auto', device_id='auto'):
        """Store the movie on the badge. Returns when the badge has confirmed it, otherwise the program ends with
        a message. method and device_id are as for LedNameBadge.write().
        """
        write_method = LedNameBadge._find_write_method(method, device_id)
        if not write_method:
            sys.exit("No device found. Nothing was written.")
        try:
            self._upload(write_method)
        finally:
            write_method.close()

    def _upload(self, wm):
        product = wm.get_product()
        if product != BadgeMovie.PRODUCT:
            sys.exit("This badge does not run the movie firmware (it calls itself %r, not %r).\n"
                     "Nothing was sent to it. A movie needs the movie firmware, see README.md."
                     % (product, BadgeMovie.PRODUCT))

        try:
            # An answer to an earlier, interrupted upload may still wait there
            for _ in range(16):
                if wm.read_report(50) is None:
                    break
            wm.write_reports(self.start_report())
        except NotImplementedError:
            sys.exit("Write method '%s' cannot upload movies. Use 'hidapi' or 'libusb'." % (wm.get_name(),))

        answer = BadgeMovie._read_status(wm, 2.0)
        if answer is None:
            sys.exit("The badge did not answer. Nothing more was sent, and no movie was written.")
        status, capacity = answer
        if status == BadgeMovie.ST_TOO_LARGE:
            sys.exit("The movie is too long: %d frames, and %d fit on the badge (%.0f s at this frame rate)."
                     % (self.frame_count, capacity // BadgeMovie.FRAME_BYTES,
                        capacity // BadgeMovie.FRAME_BYTES * self.period_us / 1e6))
        if status == BadgeMovie.ST_FLASH_FAILED:
            sys.exit(BadgeMovie._flash_failed_message())
        if status != BadgeMovie.ST_ACCEPTED:
            sys.exit("The badge refused the movie (status %d). Its firmware may be older than this program."
                     % (status,))

        print("Writing movie: %s" % (self.describe(),))
        padded = self.payload + bytes(-len(self.payload) % 64)
        chunk = 64 * 64
        for offs in range(0, len(padded), chunk):
            wm.write_reports(padded[offs:offs + chunk])
            print("\r%3d%%" % (min(100, 100 * (offs + chunk) // len(padded)),), end='')
            sys.stdout.flush()
        print()

        # The badge reads everything back and compares, before it answers
        answer = BadgeMovie._read_status(wm, 30.0)
        if answer is None:
            sys.exit("The badge did not confirm the movie. It shows NO MOVIE if nothing was stored.")
        status = answer[0]
        if status == BadgeMovie.ST_DONE:
            print("Movie stored, the badge plays it now.")
        elif status == BadgeMovie.ST_FLASH_FAILED:
            sys.exit(BadgeMovie._flash_failed_message())
        elif status == BadgeMovie.ST_CRC_MISMATCH:
            sys.exit("The movie arrived damaged and was not stored. Please try again.")
        elif status == BadgeMovie.ST_TIMEOUT:
            sys.exit("The badge gave up waiting for data and stored nothing. Please try again.")
        else:
            sys.exit("The badge did not store the movie (status %d)." % (status,))

    @staticmethod
    def _flash_failed_message():
        return ("The badge could not write to its flash memory, no movie was stored.\n"
                "If this badge still has the chip configuration it was sold with, enter the bootloader and run\n"
                "  wchisp config reset\nthen flash the movie firmware again.")


def main():
    parser = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter,
                                     description='Upload messages or graphics to a 11x44 led badge via USB HID.\nVersion %s from https://github.com/jnweiger/led-badge-ls32\n -- see there for more examples and for updates.' % __version,
                                     epilog='Example combining image and text:\n sudo %s "I:HEART2:you"' % sys.argv[0])
    parser.add_argument('-t', '--type', default='11x44',
                        help="Type of display: supported values are 12x48 or (default) 11x44. Rename the program to led-badge-12x48, to switch the default.")
    parser.add_argument('-H',
                        '--hid',
                        default='0',
                        help="Deprecated, only for backwards compatibility, please use -M! Set to 1 to ensure connect via HID API, program will then not fallback to usb.core library.")
    parser.add_argument('-M',
                        '--method',
                        default='auto',
                        help="Force using the given write method. Use one of 'auto', 'list' or whatever list is printing.")
    parser.add_argument('-D',
                        '--device-id',
                        default='auto',
                        help="Force using the given device id, if ambiguous. Use one of 'auto', 'list' or whatever list is printing.")
    parser.add_argument('-s', '--speed', default=None,
                        help="Scroll speed (Range 1..8). Up to 8 comma-separated values. Default is 4, or the closest match to the timing of an animated image.")
    parser.add_argument('-B', '--brightness', default='100',
                        help="Brightness for the display in percent: 25, 50, 75, or 100.")
    parser.add_argument('-m', '--mode', default=None,
                        help="Up to 8 mode values: Scroll-left(0) -right(1) -up(2) -down(3); still-centered(4); animation(5); drop-down(6); curtain(7); laser(8); Default is 0, or 5 for an animated image. See '--mode-help' for more details.")
    parser.add_argument('-w', '--frame-width', type=int, choices=(44, 48), default=None,
                        help="Pixel columns per frame, when uploading an animated image. Default is 44, or 48 for type 12x48. Try the other value, if the animation moves sideways.")
    parser.add_argument('-i', '--invert', action='store_true',
                        help="Light the dark pixels of image files instead of the bright ones. Transparent pixels stay off.")
    parser.add_argument('-P', '--preview', action='store_true',
                        help="Print the messages as text and exit. Does not write anything to the device.")
    parser.add_argument('-b', '--blink', default='0', help="1: blinking, 0: normal. Up to 8 comma-separated values.")
    parser.add_argument('-a',
                        '--ants',
                        default='0',
                        help="1: animated border, 0: normal. Up to 8 comma-separated values.")
    parser.add_argument('-p', '--preload', metavar='FILE', action='append',
                        help=argparse.SUPPRESS)  # "Load bitmap images. Use ^A, ^B, ^C, ... in text messages to make them visible. Deprecated, embed within ':' instead")
    parser.add_argument('-l',
                        '--list-names',
                        action='version',
                        help="list named icons to be embedded in messages and exit.",
                        version=':' + ':  :'.join(SimpleTextAndIcons._get_named_bitmaps_keys()) + ':  ::  or e.g. :path/to/some_icon.png:')
    parser.add_argument('--movie', metavar='FILE',
                        help="Upload a long animation (GIF, PNG or WEBP with frames of exactly 44x11) to a badge running the movie firmware, instead of messages. With -P it is only checked. See README.md.")
    parser.add_argument('--movie-fps', type=float, metavar='FPS',
                        help="Frames per second of the movie, 0.1 to 100. Default is the timing of the file.")
    parser.add_argument('message', metavar='MESSAGE', nargs='*',
                        help="Up to 8 message texts with embedded builtin icons or loaded images within colons(:) -- See -l for a list of builtins.")
    parser.add_argument('--mode-help', action='version', help=argparse.SUPPRESS, version="""
    
    -m 5 "Animation"
    
     Animation frames are 6 character (or 48px) wide. Upload an animation of
     N frames as one image N*48 pixels wide, 11 pixels high.
     Frames run from left to right and repeat endless.
     Animated GIFs can be given directly. They are scaled down if needed and
     converted to such an image, but with 44 columns per frame by default (48 for
     type 12x48). Mode and speed are set automatically:
      sudo %s :animation.gif:
     If the animation moves sideways from frame to frame, try -w 48.
     Speeds [1..8] result in ca. [1.2 1.3 2.0 2.4 2.8 4.5 7.5 15] fps.
    
     Example of a slowly beating heart:
      sudo %s -s1 -m5 "  :heart2:    :HEART2:"
    
    -m 9 "Smooth"
    -m 10 "Rotate"
    
     These modes are mentioned in the BMP Badge software.
     Text is shown static, or sometimes (longer texts?) not shown at all.
     One significant difference is: The text of the first message stays visible after
     upload, even if the USB cable remains connected.
     (No "rotation" or "smoothing"(?) effect can be expected, though)
    """ % (sys.argv[0], sys.argv[0]))
    args = parser.parse_args()

    if args.movie:
        if args.message:
            parser.error("--movie replaces the messages, give either one or the other")
        movie = BadgeMovie.from_file(args.movie, args.movie_fps, args.invert)
        print("%s: %s" % (args.movie, movie.describe()))
        if args.preview:
            print("\nPreview only, nothing was written to the device.")
            sys.exit(0)
        movie.upload(args.method, args.device_id)
        return
    if args.movie_fps is not None:
        parser.error("--movie-fps needs --movie")
    if not args.message:
        parser.error("the following arguments are required: MESSAGE")

    is_12x48 = '12' in args.type or '12' in sys.argv[0]
    if not args.frame_width:
        args.frame_width = 48 if is_12x48 else 44
    creator = SimpleTextAndIcons(args.frame_width, args.invert, is_12x48)

    if args.preload:
        for filename in args.preload:
            creator.add_preload_img(filename)

    msg_bitmaps = []
    default_speeds = []
    default_modes = []
    for msg_arg in args.message:
        file = re.sub(r'^:([^:]*):$', r'\1', msg_arg)
        if SimpleTextAndIcons.image_file_pattern.match(file) and not os.path.exists(file):
            sys.exit("%s: file not found" % file)
        animation = creator.animation(msg_arg)
        if animation:
            msg_bitmaps.append(animation[:2])
            default_speeds.append(animation[2])
            default_modes.append(5)
        else:
            msg_bitmap = creator.bitmap(msg_arg)
            if msg_arg and not msg_bitmap[1]:
                sys.exit("There is nothing left to show in message %d. Nothing was written to the device."
                         % (len(msg_bitmaps) + 1))
            msg_bitmaps.append(msg_bitmap)
            default_speeds.append(4)
            default_modes.append(0)

    if creator.are_preloaded_unused():
        print(
            "\nWARNING:\n Your preloaded images are not used.\n Try without '-p' or embed the control character '^A' in your message.\n")

    speeds = split_to_ints(args.speed) if args.speed else default_speeds
    modes = split_to_ints(args.mode) if args.mode else default_modes

    if args.preview:
        for i, msg_bitmap in enumerate(msg_bitmaps):
            mode = modes[min(i, len(modes) - 1)]
            speed = speeds[min(i, len(speeds) - 1)]
            print("\nMessage %d (mode %d, speed %d):" % (i + 1, mode, speed))
            print(SimpleTextAndIcons.preview(msg_bitmap, args.frame_width if mode == 5 else 80))
        print("\nPreview only, nothing was written to the device.")
        sys.exit(0)

    if is_12x48:
        print("Type: 12x48")
        for msg_bitmap in msg_bitmaps:
            # trivial hack to support 12x48 badges:
            # patch extra empty lines into the message stream.
            for i in reversed(range(1, int(len(msg_bitmap[0]) / 11) + 1)):
                msg_bitmap[0][i * 11:i * 11] = array('B', [0])
    else:
        print("Type: 11x44")

    lengths = [b[1] for b in msg_bitmaps]
    blinks = split_to_ints(args.blink)
    ants = split_to_ints(args.ants)
    brightness = int(args.brightness)

    buf = array('B')
    buf.extend(LedNameBadge.header(lengths, speeds, modes, blinks, ants, brightness))

    for msg_bitmap in msg_bitmaps:
        buf.extend(msg_bitmap[0])

    # Translate -H to -M parameter
    method = args.method
    if args.hid == 1:
        print("Option -H is deprecated, please use -M!")
        if not method or method == 'auto':
            method = 'hidapi'
        else:
            sys.exit("Parameter values are ambiguous. Please use -M only.")

    LedNameBadge.write(buf, method, args.device_id)


def split_to_ints(list_str):
    return [int(x) for x in re.split(r'[\s,]+', list_str)]


if __name__ == '__main__':
    main()
