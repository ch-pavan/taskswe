# Dev Notes:
# - Python's regex syntax doesn't have '\z', so I'm using '\Z'. I'm
#   not yet sure if there implications with this. Compare 'pydoc sre'
#   and 'perldoc perlre'.
__version_info__ = (2, 5, 7)
__version__ = '.'.join(map(str, __version_info__))
__author__ = "Trent Mick"
