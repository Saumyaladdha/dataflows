# Hindi books: read Walkman-Chanakya text layers as Unicode in every process that imports lib.
# Pages without a Chanakya font are untouched (see lib/hindi_layer).
from . import hindi_layer as _hindi_layer

_hindi_layer.install()
