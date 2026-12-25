"""
Embed Helpers
~~~~~~~~~~~~~
The rendering every embed does and none of them owns: a span of
seconds as words, an on/off state, a progress bar, a unit that agrees
with its count.

A helper lands here once a second module wants it, or once it is
worth reading on its own away from the embed that happened to need it
first. Anything one embed uses and no other stays in that embed's
module.

These take `icons` where they resolve a glyph and read nothing else.
Like the embeds themselves, they are handed what they render.
"""
from .format import *
from .render import *
