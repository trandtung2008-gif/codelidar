"""Upstream compatibility imports for Excel and E57."""



try:

    import openpyxl

except PermissionError:

    import mimetypes

    mimetypes.init = lambda *args, **kwargs: None

    import openpyxl as openpyxl


try:
    import pye57
    HAS_PYE57 = True
except Exception:
    pye57 = None
    HAS_PYE57 = False
